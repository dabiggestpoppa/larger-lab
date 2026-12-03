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

import hashlib
import json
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
from ..normalization.generation import GenerationIntegrity, T1GenerationRecord
from ..normalization.models import T1BaseEnvelope, T1Quality
from ..storage import StorageEncoding
from ..storage.enums import RevisionState
from .enums import (
    MISSINGNESS_FROM_T1_CAUSE,
    DecisionReason,
    EmptySemantics,
    FreshnessState,
    HardGateState,
    HealthStatus,
    MissingnessState,
)
from .scoring import hard_gate_outcome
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
    "strict_replay_gate_outcomes",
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


#: The health status a FAILED hard gate reports, per axis.  Integrity and
#: semantic failures keep their own vocabulary member because they are different
#: diagnoses; a failed replay, time or identity gate reports ``DATA_BLOCKED``,
#: the frozen status for "evidence insufficient or invalid for the requested
#: use" (``bloc_06/01`` §6, §13; ``bloc_06/04`` §6).  None of the three is
#: ``DEGRADED``: a row that cannot be placed in its window or resolved to its
#: instrument is not merely degraded, and reporting it as such is the defect
#: this mapping exists to remove (B6 I16-06b/health).
_FAILED_AXIS_HEALTH: dict[str, HealthStatus] = {
    "source_integrity_quality": HealthStatus.INTEGRITY_FAILURE,
    "semantic_quality": HealthStatus.SEMANTIC_REVIEW_REQUIRED,
    "time_quality": HealthStatus.DATA_BLOCKED,
    "identity_quality": HealthStatus.DATA_BLOCKED,
    "replay_quality": HealthStatus.DATA_BLOCKED,
}

#: Precedence among failed axes.  Integrity outranks everything (``bloc_06/07``
#: F13: a hard failure cannot be averaged away or hidden), a semantic failure
#: outranks a placement failure because an incompatible meaning is a stronger
#: statement than an unplaceable window, and the three placement axes share one
#: diagnosis so their relative order carries no meaning.
_FAILED_AXIS_PRECEDENCE: tuple[str, ...] = (
    "source_integrity_quality",
    "semantic_quality",
    "time_quality",
    "identity_quality",
    "replay_quality",
)


def health_of_dimension_states(
    *,
    quality: T1Quality,
    revision: RevisionState,
    freshness: FreshnessState,
    status: NormalizationStatus,
    quarantined: bool = False,
) -> HealthStatus:
    """The observation-level health status, in frozen severity order.

    The declared quality is an INPUT, whole: all five hard-gate dimensions are
    read, and their PASS / NOT_EVALUATED / FAIL classification is the SAME
    exhaustive one the eligibility boundary consumes
    (:func:`strict_replay_gate_outcomes`, itself ``scoring.hard_gate_outcome``).
    A dimension can therefore never fail the gate and still leave this surface
    reporting ``HEALTHY``, and no axis can be forgotten: the whole ``T1Quality``
    is required, so an omitted axis is not expressible (B6 I16-06b/health).

    Order matters, and it is a severity order rather than a summary:

    1. an explicit quarantine or a failed integrity gate is ``INTEGRITY_FAILURE``;
    2. a source mutation is ``REVISION_CONFLICT``;
    3. an incompatible or blocked meaning is ``SEMANTIC_REVIEW_REQUIRED``;
    4. an unplaceable row (failed replay, time or identity gate) is
       ``DATA_BLOCKED``;
    5. an unevaluated axis (``UNKNOWN``) is ``UNVERIFIED``;
    6. freshness, then normalization status, then a partially measured axis
       (``PARTIAL``), then a flagged axis (``ACCEPTABLE_WITH_FLAGS``).

    Two consequences are deliberate.  ``PARTIAL`` and ``UNVERIFIED`` are
    different answers and stay different: partially measured is not the same as
    never evaluated.  And the three failure diagnoses stay distinct, so a
    consumer reading this surface learns WHICH kind of failure occurred instead
    of receiving one generic blocked status.

    This is a DESCRIPTIVE surface: it never decides strict research use (that is
    ``replay_eligible``) and it reads no provider, capture or availability
    state, so current provider trouble cannot retroactively invalidate a
    historical row.
    """
    if quarantined:
        return HealthStatus.INTEGRITY_FAILURE
    outcomes = strict_replay_gate_outcomes(quality)
    for axis in _FAILED_AXIS_PRECEDENCE:
        if outcomes[axis] is HardGateState.FAIL:
            return _FAILED_AXIS_HEALTH[axis]
    if revision is RevisionState.SOURCE_MUTATION:
        return HealthStatus.REVISION_CONFLICT
    declared = (
        quality.source_integrity_quality,
        quality.time_quality,
        quality.identity_quality,
        quality.semantic_quality,
        quality.replay_quality,
    )
    if any(state is QualityDimensionState.UNKNOWN for state in declared):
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
    if any(state is QualityDimensionState.PARTIAL for state in declared):
        return HealthStatus.PARTIAL
    if any(
        state is QualityDimensionState.ACCEPTABLE_WITH_FLAGS for state in declared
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
        quality=record.quality,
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

#: The five declared quality dimensions that are HARD GATES for a strict
#: historical replay row.  Each is classified by
#: :func:`crypto_sensor_fabric.quality.scoring.hard_gate_outcome` -- the SAME
#: exhaustive classifier the quality status uses -- so the eligibility boundary
#: cannot hold a second, more permissive reading of the same declared state
#: (B6 I16-06b).
_STRICT_REPLAY_GATE_AXES: tuple[str, ...] = (
    "source_integrity_quality",
    "time_quality",
    "identity_quality",
    "semantic_quality",
    "replay_quality",
)

#: The reason that names WHICH hard gate made a row ineligible.  A blanket
#: ``REPLAY_NOT_ELIGIBLE`` alone would not say what failed.
_GATE_FAILURE_REASON: dict[str, DecisionReason] = {
    "source_integrity_quality": DecisionReason.INTEGRITY_FAILED,
    "time_quality": DecisionReason.TIME_ALIGNMENT_FAILED,
    "identity_quality": DecisionReason.IDENTITY_UNRESOLVED,
    "semantic_quality": DecisionReason.SEMANTIC_INCOMPATIBLE,
    "replay_quality": DecisionReason.REPLAY_NOT_ELIGIBLE,
}

#: Normalization statuses that may carry a strict historical claim.
_REPLAY_READY_STATUSES = frozenset(
    {
        NormalizationStatus.NORMALIZED,
        NormalizationStatus.PARTIALLY_NORMALIZED,
    }
)

#: Freshness readings a strict historical claim may rest on.
_REPLAY_READY_FRESHNESS = frozenset(
    {
        FreshnessState.FRESH,
        FreshnessState.LATE_WITHIN_TOLERANCE,
    }
)


def strict_replay_gate_outcomes(quality: T1Quality) -> dict[str, HardGateState]:
    """The hard-gate outcome of every axis a strict historical replay must pass.

    Read from the shared classifier, never re-decided here: ``VERIFIED`` and
    ``ACCEPTABLE_WITH_FLAGS`` pass, ``UNKNOWN`` and ``PARTIAL`` are
    not-evaluated, and ``BLOCKED``, ``QUARANTINED`` or any state added later
    FAIL.  An unevaluated axis is not a pass (B6 I16-06b).
    """
    return {
        axis: hard_gate_outcome(getattr(quality, axis))
        for axis in _STRICT_REPLAY_GATE_AXES
    }


class BatchRow(NamedTuple):
    """One prepared batch input: the row, its expectation and its freshness.

    Kept as a tuple (not a model) because it is a CALL signature: the batch pass
    consumes already-assessed evidence and must not re-derive an expectation it
    was not given.

    ``quarantined`` is an explicit observation-level quarantine declared by the
    caller.  It can only WITHHOLD strict use -- it never grants anything -- and it
    is applied through the same ``quarantine_active`` integrity failure that
    :func:`assess_observation_health` already owns.
    """

    record: T1BaseEnvelope
    expectation: ObservationExpectation
    freshness: FreshnessAssessment
    quarantined: bool = False


#: Operator admission of a real (non-synthetic) generation for strict quality
#: claims, keyed by the content digest MEASURED from the generation's stored
#: bytes.  EMPTY: engineering cannot admit a generation the operator has not
#: verified, so no batch pass in this build can authorize real observations.
ADMITTED_GENERATION_DIGESTS: frozenset[str] = frozenset()


class BatchAuthority(str, Enum):
    """Who, if anyone, authorized this pass to speak about real observations."""

    SYNTHETIC_TEST = "SYNTHETIC_TEST"
    OPERATOR_ADMITTED = "OPERATOR_ADMITTED"


def _member_content_digests(
    generations: object, record: T1GenerationRecord
) -> dict[str, str]:
    """The stored content digest of every member of a verified generation.

    Membership is CONTENT, not an identifier: the digest is taken over the exact
    bytes the generation stores for the row, so a caller who reuses a member's
    ``t1_record_id`` while changing a native value, an economic field, a quality
    dimension, a revision or its lineage cannot inherit that member's
    verification (B6 I16-03e).

    The bytes are read through the accepted Bloc 5 writer's own blob store; no
    second content format is invented here.
    """
    store = getattr(generations, "store", None)
    if store is None:
        raise ValueError(
            "this generation reader exposes no blob store, so member content "
            "cannot be measured; a record id alone is not a content binding"
        )
    digests: dict[str, str] = {}
    for partition in record.partitions:
        with store.open_blob(partition.checksum, StorageEncoding.NONE) as handle:
            payload = handle.read()
        for line in payload.splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError as exc:  # pragma: no cover - verify() rejects these first
                raise ValueError(
                    f"partition {partition.checksum[:12]}… carries a row that is "
                    f"not readable JSON: {exc}"
                ) from None
            record_id = row.get("t1_record_id") if isinstance(row, dict) else None
            if not isinstance(record_id, str) or not record_id:
                raise ValueError(
                    f"partition {partition.checksum[:12]}… carries a row with no "
                    "t1_record_id; membership cannot be established"
                )
            digests[record_id] = hashlib.sha256(line).hexdigest()
    return digests


def run_batch_quality_pass(
    rows: Sequence[BatchRow],
    *,
    scope: DecisionScope,
    versions: DecisionVersions,
    generations: T1GenerationWriter,
    generation_id: str,
    authority: BatchAuthority = BatchAuthority.SYNTHETIC_TEST,
) -> BatchQualityPass:
    """Run the quality pass across one VERIFIED, PUBLISHED T1 generation.

    The generation is not named by a caller's claim: ``generations`` is the
    accepted Bloc 5 writer and the pass MEASURES the generation against its own
    stored bytes (:meth:`T1GenerationWriter.verify`, then the partition payloads
    themselves) before any row is assessed (B6 I16-04b).  There is no binding
    object to forge, no ``verified_by_writer`` boolean and no verification-state
    string: a caller-built proof is not a proof.

    Membership is content-bound (B6 I16-03e): every row must match the exact bytes
    the generation stores, so reusing a member's record id while altering a
    native value, an economic field, a quality dimension, a revision or its
    lineage is refused rather than inheriting the original verification.

    A row is ``replay_eligible`` only when EVERY applicable hard gate passes under
    the shared exhaustive classifier, its lineage and normalization status are
    complete, its freshness is usable and its source did not mutate.  A failed
    gate (``BLOCKED`` / ``QUARANTINED``) and an unevaluated gate (``UNKNOWN`` /
    ``PARTIAL``) both prevent strict eligibility, and each names itself in the
    row's reasons (B6 I16-06b).  An ineligible row is ``data_blocked`` -- the pass
    reports a wall, never a quiet exclusion -- while its descriptive health
    (``quality_status``, ``missingness``) is preserved beside it.

    Real observation authority additionally needs a non-synthetic,
    operator-admitted content digest, and :data:`ADMITTED_GENERATION_DIGESTS` is
    empty: every pass in this build is synthetic and says so.
    """
    report = generations.verify(generation_id)
    generation_verified = report.state is GenerationIntegrity.VERIFIED
    content_digest = report.content_digest or ""

    if generation_verified:
        if versions.t1_generation != generation_id:
            raise ValueError(
                f"the pass is bound to generation {generation_id!r} (digest "
                f"{content_digest[:12]}…) but the decision context names "
                f"{versions.t1_generation!r}; an identifier that merely equals "
                "itself is not a generation binding"
            )
        # read() re-derives the record's own digest from its bytes and raises
        # GenerationIntegrityError if the file no longer measures up.
        record = generations.read(generation_id)
        member_digests = _member_content_digests(generations, record)
        foreign = [
            row.record.t1_record_id
            for row in rows
            if row.record.t1_record_id not in member_digests
        ]
        if foreign:
            raise ValueError(
                f"rows {foreign} are not members of generation "
                f"{generation_id!r}; a batch pass cannot assess rows the "
                "verified generation does not contain"
            )
        for row in rows:
            observed = hashlib.sha256(row.record.canonical_json()).hexdigest()
            if observed != member_digests[row.record.t1_record_id]:
                raise ValueError(
                    f"row {row.record.t1_record_id!r} carries the record id of a "
                    f"member of generation {generation_id!r} but its content is "
                    "not that member's verified content: a record id does not "
                    "establish economic content integrity"
                )

    # The only thing that may make a pass speak about real observations is an
    # operator-admitted digest measured from stored bytes.  No caller flag can
    # substitute for it, and the set is empty in this build.
    admitted = generation_verified and content_digest in ADMITTED_GENERATION_DIGESTS
    if authority is BatchAuthority.OPERATOR_ADMITTED and not admitted:
        raise ValueError(
            "no operator-admitted generation digest matches this measured "
            "generation; a synthetic or unadmitted generation cannot be consumed "
            "as a real historical quality pass"
        )

    assessments: list[BatchRowAssessment] = []
    for row in rows:
        snapshot: ObservationHealthSnapshot = assess_observation_health(
            row.record,
            expectation=row.expectation,
            freshness=row.freshness,
            scope=scope,
            versions=versions,
            quarantine_active=row.quarantined,
        )
        missingness = snapshot.expected_observation_state
        reasons: list[DecisionReason] = list(snapshot.reason_codes)

        gate_outcomes = strict_replay_gate_outcomes(row.record.quality)
        failed_gates = [
            axis
            for axis in _STRICT_REPLAY_GATE_AXES
            if gate_outcomes[axis] is HardGateState.FAIL
        ]
        unevaluated_gates = [
            axis
            for axis in _STRICT_REPLAY_GATE_AXES
            if gate_outcomes[axis] is HardGateState.NOT_EVALUATED
        ]
        if row.quarantined:
            # An explicit observation quarantine is an integrity failure even
            # while every declared dimension reads VERIFIED.
            failed_gates.append("source_integrity_quality")
        for axis in failed_gates:
            reasons.append(_GATE_FAILURE_REASON[axis])
        if unevaluated_gates:
            reasons.append(DecisionReason.HARD_GATE_NOT_EVALUATED)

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
            generation_verified
            and not failed_gates
            and not unevaluated_gates
            and missingness not in _BLOCKING_MISSINGNESS
            and lineage_verified
            and row.record.normalization_status in _REPLAY_READY_STATUSES
            and row.freshness.state in _REPLAY_READY_FRESHNESS
            and row.record.source_revision_state is not RevisionState.SOURCE_MUTATION
        )
        if not generation_verified:
            reasons.append(DecisionReason.T1_GENERATION_UNVERIFIED)
        if not replay_eligible:
            reasons.append(DecisionReason.REPLAY_NOT_ELIGIBLE)
        assessments.append(
            BatchRowAssessment(
                t1_record_id=row.record.t1_record_id,
                provider_id=row.record.provider,
                venue_id=row.record.venue,
                native_instrument=row.record.native_instrument,
                missingness=missingness,
                quality_status=snapshot.quality_status,
                data_blocked=not replay_eligible,
                replay_eligible=replay_eligible,
                reasons=tuple(dict.fromkeys(reasons)),
            )
        )

    blocked_count = sum(1 for row in assessments if row.data_blocked)
    return BatchQualityPass(
        scope=scope,
        versions=versions,
        generation_id=generation_id,
        synthetic_generation=not admitted,
        real_observation_authority=admitted,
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
        if generation_verified
        else (DecisionReason.T1_GENERATION_UNVERIFIED,),
    )
