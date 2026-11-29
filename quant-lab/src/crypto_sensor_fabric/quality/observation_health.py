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


def run_batch_quality_pass(rows: Sequence[BatchRow], *, scope: DecisionScope,
                           versions: DecisionVersions, generation_id: str,
                           admitted: bool = True,
                           synthetic_generation: bool = True) -> BatchQualityPass:
    """Run the quality pass across a whole T1 generation.

    An unadmitted generation, or a row whose replay eligibility cannot be
    established, produces ``data_blocked`` for that row.  The pass is therefore a
    wall wherever evidence is not usable — never a green run over unknown data,
    and never a claim of a real historical quality pass while the generation is
    synthetic.
    """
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
        blocked = (not admitted) or missingness in _BLOCKING_MISSINGNESS
        if not admitted:
            reasons.append(DecisionReason.T1_GENERATION_UNVERIFIED)
        replay_eligible = (
            admitted
            and not blocked
            and row.record.normalization_status
            in (NormalizationStatus.NORMALIZED, NormalizationStatus.PARTIALLY_NORMALIZED)
            and row.record.quality.replay_quality in _REPLAY_READY
            and row.freshness.state
            in (FreshnessState.FRESH, FreshnessState.LATE_WITHIN_TOLERANCE)
            and row.record.source_revision_state is not RevisionState.SOURCE_MUTATION
        )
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
        generation_id=generation_id,
        synthetic_generation=synthetic_generation,
        row_count=len(assessments),
        assessments=tuple(assessments),
        blocked_row_count=blocked_count,
        replay_eligible_count=sum(
            1 for row in assessments if row.replay_eligible
        ),
        data_blocked=blocked_count > 0,
        reason_codes=(
            DecisionReason.T1_GENERATION_UNVERIFIED,
        )
        if not admitted
        else (DecisionReason.T1_GENERATION_VERIFIED,),
    )
