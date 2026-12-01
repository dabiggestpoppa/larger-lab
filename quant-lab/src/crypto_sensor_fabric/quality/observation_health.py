"""SENSOR-B6-I04 — observation health (provider x venue x instrument x sensor x window).

``bloc_06/01`` §4.3 is the only level that may claim an individual observation is
usable, and it must never be derived from provider availability.  This module maps
one canonical T1 row plus its freshness assessment onto that snapshot.

Two laws are carried verbatim from Bloc 5:

* the eight frozen T1 quality dimensions are an INPUT.  ``t1_quality`` is copied
  into the snapshot unchanged and no dimension is rewritten here
  (``bloc_05/07`` §6);
* a blocked T1 row is never a zero and never a lifecycle statement.  Its typed
  ``missingness_reason`` is mapped through the frozen composition table, so
  ``BLOCKED_SEMANTICS`` cannot appear as a gap and a ``PROVIDER_EMPTY`` row cannot
  appear as ``VALID_ZERO``.
"""

from __future__ import annotations

from collections.abc import Sequence
from enum import Enum
from typing import NamedTuple

from ..contracts.base import coerce_utc
from ..contracts.enums import QualityFlag
from ..normalization.enums import (
    BLOCKED_STATUS_MISSINGNESS_REASON,
    NormalizationQualityFlag,
    NormalizationStatus,
    QualityDimensionState,
)
from ..normalization.models import T1BaseEnvelope
from ..storage.enums import RevisionState
from .enums import (
    MISSINGNESS_FROM_T1_CAUSE,
    DecisionReason,
    EmptySemantics,
    FreshnessState,
    HealthStatus,
    MissingnessState,
)
from .models import (
    BatchQualityPass,
    BatchRowAssessment,
    DecisionScope,
    DecisionVersions,
    FreshnessAssessment,
    ObservationExpectation,
    ObservationHealthSnapshot,
)

__all__ = [
    "BatchRow",
    "assess_observation_health",
    "health_of_dimension_states",
    "measured_zero_evidence",
    "run_batch_quality_pass",
]


def measured_zero_evidence(
    record: T1BaseEnvelope, expectation: ObservationExpectation
) -> bool:
    """Whether this row IS the provider's measured zero.

    Three conditions, all required: the endpoint declares measured-zero semantics,
    the row claims a canonical status, and every native quantity it carries is
    zero.  A row with no native value is not a zero.
    """
    if expectation.empty_semantics is not EmptySemantics.MEASURED_ZERO_SUPPORTED:
        return False
    if record.normalization_status not in (
        NormalizationStatus.NORMALIZED,
        NormalizationStatus.PARTIALLY_NORMALIZED,
    ):
        return False
    if not record.native_values:
        return False
    return all(quantity.native_value == 0 for quantity in record.native_values)


def health_of_dimension_states(
    *,
    integrity: QualityDimensionState,
    semantic: QualityDimensionState,
    revision: RevisionState,
    freshness: FreshnessState,
    status: NormalizationStatus,
    quarantined: bool = False,
) -> HealthStatus:
    """The observation-level health status, in frozen severity order.

    Order matters: an integrity failure cannot be hidden by fresh data, and a
    semantic review is more severe than staleness because a stale row is still
    interpretable while a semantically unresolved one is not.
    """
    if quarantined or integrity in (
        QualityDimensionState.BLOCKED,
        QualityDimensionState.QUARANTINED,
    ):
        return HealthStatus.INTEGRITY_FAILURE
    if revision is RevisionState.SOURCE_MUTATION:
        return HealthStatus.REVISION_CONFLICT
    if semantic in (
        QualityDimensionState.BLOCKED,
        QualityDimensionState.QUARANTINED,
    ):
        return HealthStatus.SEMANTIC_REVIEW_REQUIRED
    if semantic is QualityDimensionState.UNKNOWN:
        return HealthStatus.UNVERIFIED
    if freshness is FreshnessState.STALE:
        return HealthStatus.STALE
    if freshness is FreshnessState.NOT_EXPECTED:
        return HealthStatus.PARTIAL
    if freshness is FreshnessState.UNKNOWN_CADENCE:
        return HealthStatus.UNVERIFIED
    if status is NormalizationStatus.NATIVE_ONLY:
        return HealthStatus.DEGRADED
    if status is NormalizationStatus.PARTIALLY_NORMALIZED:
        return HealthStatus.PARTIAL
    if integrity is QualityDimensionState.ACCEPTABLE_WITH_FLAGS or (
        semantic is QualityDimensionState.ACCEPTABLE_WITH_FLAGS
    ):
        return HealthStatus.DEGRADED
    return HealthStatus.HEALTHY


def _missingness(
    *,
    record: T1BaseEnvelope,
    expectation: ObservationExpectation,
    freshness: FreshnessAssessment,
    quarantined: bool,
) -> tuple[MissingnessState, DecisionReason]:
    status = record.normalization_status
    if quarantined or status is NormalizationStatus.QUARANTINED:
        return MissingnessState.INTEGRITY_BLOCKED, DecisionReason.QUARANTINED
    if status in BLOCKED_STATUS_MISSINGNESS_REASON:
        reason = BLOCKED_STATUS_MISSINGNESS_REASON[status]
        mapped = MISSINGNESS_FROM_T1_CAUSE[reason.value]
        decision_reason = {
            MissingnessState.SEMANTIC_BLOCKED: DecisionReason.SEMANTIC_INCOMPATIBLE,
            MissingnessState.INTEGRITY_BLOCKED: DecisionReason.INTEGRITY_FAILED,
            MissingnessState.ACCESS_BLOCKED: DecisionReason.ACCESS_DISALLOWED,
            MissingnessState.UNSUPPORTED: DecisionReason.SENSOR_UNSUPPORTED,
            MissingnessState.HISTORY_UNAVAILABLE: DecisionReason.HISTORY_UNAVAILABLE,
            MissingnessState.GAP_DETECTED: DecisionReason.EXPECTED_EVIDENCE_ABSENT,
        }.get(mapped, DecisionReason.INTEGRITY_FAILED)
        return mapped, decision_reason
    if measured_zero_evidence(record, expectation):
        return MissingnessState.VALID_ZERO, DecisionReason.VALID_ZERO_CONFIRMED
    if freshness.state is FreshnessState.NOT_EXPECTED:
        return MissingnessState.NOT_EXPECTED, DecisionReason.EXPECTATION_NOT_APPLICABLE
    if freshness.state in (
        FreshnessState.STALE,
        FreshnessState.LATE_WITHIN_TOLERANCE,
    ):
        return MissingnessState.LATE, DecisionReason.FRESHNESS_LATE
    return MissingnessState.OBSERVED, DecisionReason.EXPECTED_OBSERVATION_PRESENT


def _flags(record: T1BaseEnvelope) -> tuple[QualityFlag, ...]:
    flags: list[QualityFlag] = []
    if NormalizationQualityFlag.UNIT_NATIVE_ONLY in record.quality_flags:
        flags.append(QualityFlag.UNIT_NATIVE_ONLY)
    if record.lineage_state.value == "LINEAGE_PARTIAL":
        flags.append(QualityFlag.HISTORICAL_DEPTH_UNVERIFIED)
    if NormalizationQualityFlag.SOURCE_DISAGREEMENT in record.quality_flags:
        flags.append(QualityFlag.CROSS_PROVIDER_DISAGREEMENT)
    if record.source_revision_state is RevisionState.SOURCE_MUTATION:
        flags.append(QualityFlag.DUPLICATE_SOURCE_RECORD)
    return tuple(flags)


def assess_observation_health(
    record: T1BaseEnvelope,
    *,
    expectation: ObservationExpectation,
    freshness: FreshnessAssessment,
    scope: DecisionScope,
    versions: DecisionVersions,
    observed_row_count: int = 1,
    completeness_ratio: float | None = None,
    quarantine_active: bool = False,
) -> ObservationHealthSnapshot:
    """Assess one canonical T1 row in its window.

    The scope is supplied by the caller rather than derived from the row: the
    universe tier, granularity and use case are the QUESTION, and a row cannot
    answer a question it was not asked (F2).
    """
    start = record.time.interval_start_at or record.time.source_event_at
    end = record.time.interval_end_at or record.time.source_event_at
    if start is None or end is None:
        raise ValueError(
            "an observation health assessment requires an interval or an event "
            "time; a row with no time cannot be placed in a window"
        )
    if scope.sensor_family is not record.sensor_family:
        raise ValueError(
            f"scope family {scope.sensor_family.value} does not match the row's "
            f"{record.sensor_family.value}: health is family-scoped (F2)"
        )

    missingness, decision_reason = _missingness(
        record=record,
        expectation=expectation,
        freshness=freshness,
        quarantined=quarantine_active,
    )
    quarantined = quarantine_active or (
        record.normalization_status is NormalizationStatus.QUARANTINED
    )
    status = health_of_dimension_states(
        integrity=record.quality.source_integrity_quality,
        semantic=record.quality.semantic_quality,
        revision=record.source_revision_state,
        freshness=freshness.state,
        status=record.normalization_status,
        quarantined=quarantined,
    )

    lineage_refs = (
        *record.lineage.raw_projection_refs,
        *record.lineage.acquisition_refs,
        *record.lineage.evidence_blob_hashes,
    )
    return ObservationHealthSnapshot(
        scope=scope,
        versions=versions,
        provider_id=record.provider,
        venue_id=record.venue,
        native_instrument=record.native_instrument,
        t1_record_id=record.t1_record_id,
        window_start=coerce_utc(start),
        window_end=coerce_utc(end),
        expected_observation_state=missingness,
        observed_row_count=observed_row_count,
        freshness_seconds=freshness.age_seconds,
        completeness_ratio=completeness_ratio,
        integrity_state=record.quality.source_integrity_quality,
        semantic_state=record.quality.semantic_quality,
        revision_state=record.source_revision_state,
        quality_status=status,
        t1_quality=record.quality,
        normalization_flags=record.quality_flags,
        lineage_refs=lineage_refs,
        reason_codes=(decision_reason,),
        quality_flags=_flags(record),
    )


# ---------------------------------------------------------------------------
# I16 — batch quality pass over an explicit synthetic T1 generation
# ---------------------------------------------------------------------------

#: Missingness states that BLOCK a row.  Derived from the vocabulary rather than
#: listed by hand, so a blocked state added later cannot silently become usable.
_BLOCKING_MISSINGNESS = frozenset(
    state
    for state in MissingnessState
    if state.name.endswith("_BLOCKED") or state.name == "UNSUPPORTED"
)

_REPLAY_READY = frozenset(
    {
        QualityDimensionState.VERIFIED,
        QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
    }
)


class BatchRow(NamedTuple):
    """One prepared batch input: the row, its expectation and its freshness.

    Kept as a tuple (not a model) because it is a CALL signature: the batch pass
    consumes already-assessed evidence and must not re-derive an expectation it was
    not given.
    """

    record: T1BaseEnvelope
    expectation: ObservationExpectation
    freshness: FreshnessAssessment


#: Operator admission of a real (non-synthetic) generation for strict quality
#: claims.  EMPTY: engineering cannot admit a generation the operator has not
#: verified, so no batch pass in this build can authorize real observations.
ADMITTED_GENERATION_DIGESTS: frozenset[str] = frozenset()


class BatchAuthority(str, Enum):
    """Who, if anyone, authorized this pass to speak about real observations."""

    SYNTHETIC_TEST = "SYNTHETIC_TEST"
    OPERATOR_ADMITTED = "OPERATOR_ADMITTED"


class BatchGenerationBinding(NamedTuple):
    """Proof that a batch pass targets THIS verified generation (B6 R1/R2).

    A caller-supplied ``generation_id`` string cannot be proof: it agrees with
    itself no matter which rows were handed over.  The binding carries the
    content digest and the exact record membership of a generation object the
    writer already verified, plus whether that generation is synthetic.  Only
    :func:`bind_verified_generation` sets ``verified_by_writer``.
    """

    generation_id: str
    content_digest: str
    record_ids: tuple[str, ...]
    synthetic: bool
    verified_by_writer: bool

    @property
    def authorizes_real_observations(self) -> bool:
        """Real authority needs a verified, non-synthetic, operator-admitted row."""
        return (
            self.verified_by_writer
            and not self.synthetic
            and self.content_digest in ADMITTED_GENERATION_DIGESTS
        )


def bind_verified_generation(
    verified_generation: object, *, synthetic: bool = True
) -> BatchGenerationBinding:
    """Build a binding from a generation the writer already verified.

    The state is read from the generation object itself; a binding cannot be
    minted from an identifier, and an unverified generation never binds.
    """
    state = str(getattr(verified_generation, "state", ""))
    if "VERIFIED" not in state:
        raise ValueError(
            f"generation is not verified (state {state or 'unknown'}); a quality "
            "pass cannot be bound to a generation the writer did not verify"
        )
    rows = getattr(verified_generation, "records", None)
    if rows is None:
        rows = getattr(getattr(verified_generation, "record", None), "records", ())
    record_ids = tuple(
        str(getattr(row, "t1_record_id", "")) for row in rows or ()
    )
    if not record_ids:
        raise ValueError("a verified generation with no members cannot bind a batch")
    generation_id = getattr(
        verified_generation,
        "generation_id",
        getattr(getattr(verified_generation, "record", None), "generation_id", None),
    )
    content_digest = getattr(
        verified_generation,
        "content_digest",
        getattr(getattr(verified_generation, "record", None), "content_digest", None),
    )
    if not generation_id or not content_digest:
        raise ValueError(
            "the verified generation does not expose its id and content digest; "
            "an identifier alone is not a binding"
        )
    return BatchGenerationBinding(
        generation_id=str(generation_id),
        content_digest=str(content_digest),
        record_ids=record_ids,
        synthetic=synthetic,
        verified_by_writer=True,
    )


def run_batch_quality_pass(
    rows: Sequence[BatchRow],
    *,
    scope: DecisionScope,
    versions: DecisionVersions,
    binding: BatchGenerationBinding,
    authority: BatchAuthority = BatchAuthority.SYNTHETIC_TEST,
) -> BatchQualityPass:
    """Run the quality pass across one VERIFIED T1 generation.

    The generation is identified by its verified digest and record membership,
    not by a caller's string: ``versions.t1_generation`` must equal the bound
    generation and every row must be one of its members, or the pass refuses
    (B6 R1).  There is no caller-supplied admission boolean (B6 R2): rows are
    admitted only when the binding came from a verified generation, and real
    observation authority additionally needs a non-synthetic, operator-admitted
    digest, which this build does not contain.

    A row that cannot be replayed under the strict historical law is
    ``data_blocked`` -- ineligible is not a quiet exclusion.
    """
    if not binding.verified_by_writer:
        # A binding that did not come from a verified generation is exactly the
        # caller-declared admission this repair removes.  Every row is blocked.
        binding_verified = False
    else:
        binding_verified = True
        if versions.t1_generation != binding.generation_id:
            raise ValueError(
                f"the pass is bound to generation {binding.generation_id!r} "
                f"(digest {binding.content_digest[:12]}…) but the decision "
                f"context names {versions.t1_generation!r}; an identifier that "
                "merely equals itself is not a generation binding"
            )
        foreign = [
            row.record.t1_record_id
            for row in rows
            if row.record.t1_record_id not in binding.record_ids
        ]
        if foreign:
            raise ValueError(
                f"rows {foreign} are not members of generation "
                f"{binding.generation_id!r}; a batch pass cannot assess rows the "
                "bound generation does not contain"
            )
        if authority is BatchAuthority.OPERATOR_ADMITTED and (
            binding.synthetic
            or binding.content_digest not in ADMITTED_GENERATION_DIGESTS
        ):
            raise ValueError(
                "no operator-admitted generation digest matches this binding; "
                "a synthetic or unadmitted generation cannot be consumed as a "
                "real historical quality pass"
            )

    assessments: list[BatchRowAssessment] = []
    for row in rows:
        snapshot: ObservationHealthSnapshot = assess_observation_health(
            row.record,
            expectation=row.expectation,
            freshness=row.freshness,
            scope=scope,
            versions=versions,
        )
        missingness = snapshot.expected_observation_state
        reasons: list[DecisionReason] = list(snapshot.reason_codes)
        # The accepted Bloc 5 vocabulary spells a complete lineage
        # LINEAGE_COMPLETE; a partial or absent one cannot carry a strict claim.
        lineage_text = str(getattr(row.record, "lineage_state", "")).upper()
        lineage_verified = (
            "LINEAGE_COMPLETE" in lineage_text or "VERIFIED" in lineage_text
        ) and not any(
            marker in lineage_text for marker in ("PARTIAL", "NONE", "UNKNOWN")
        )
        if not lineage_verified:
            reasons.append(DecisionReason.LINEAGE_NOT_VERIFIED)
        replay_eligible = (
            binding_verified
            and missingness not in _BLOCKING_MISSINGNESS
            and lineage_verified
            and row.record.normalization_status
            in (NormalizationStatus.NORMALIZED, NormalizationStatus.PARTIALLY_NORMALIZED)
            and row.record.quality.replay_quality in _REPLAY_READY
            and row.freshness.state
            in (FreshnessState.FRESH, FreshnessState.LATE_WITHIN_TOLERANCE)
            and row.record.source_revision_state is not RevisionState.SOURCE_MUTATION
        )
        blocked = (
            not binding_verified
            or missingness in _BLOCKING_MISSINGNESS
            or not lineage_verified
            or not replay_eligible
        )
        if not binding_verified and DecisionReason.T1_GENERATION_UNVERIFIED not in reasons:
            reasons.append(DecisionReason.T1_GENERATION_UNVERIFIED)
        if not replay_eligible and DecisionReason.REPLAY_NOT_ELIGIBLE not in reasons:
            reasons.append(DecisionReason.REPLAY_NOT_ELIGIBLE)
        assessments.append(
            BatchRowAssessment(
                t1_record_id=row.record.t1_record_id,
                provider_id=row.record.provider,
                venue_id=row.record.venue,
                native_instrument=row.record.native_instrument,
                missingness=missingness,
                quality_status=snapshot.quality_status,
                data_blocked=blocked,
                replay_eligible=replay_eligible,
                reasons=tuple(dict.fromkeys(reasons)),
            )
        )

    blocked_count = sum(1 for row in assessments if row.data_blocked)
    return BatchQualityPass(
        scope=scope,
        versions=versions,
        generation_id=binding.generation_id,
        synthetic_generation=binding.synthetic,
        real_observation_authority=binding.authorizes_real_observations,
        row_count=len(assessments),
        assessments=tuple(assessments),
        blocked_row_count=blocked_count,
        replay_eligible_count=sum(
            1 for row in assessments if row.replay_eligible
        ),
        data_blocked=blocked_count > 0,
        reason_codes=(
            DecisionReason.T1_GENERATION_VERIFIED,
        )
        if binding_verified
        else (DecisionReason.T1_GENERATION_UNVERIFIED,),
    )
