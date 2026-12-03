"""SENSOR-B6-I04 — observation health oracle (scenario G included).

Observation health is the only level that may call one row usable.  These tests
pin the mapping from a canonical T1 row onto the frozen missingness taxonomy,
including the two failures that must never be a gap: a measured zero (an
observation) and a typed T1 block (not an absence of data).
"""

from __future__ import annotations

import pytest
from crypto_sensor_fabric.contracts.enums import QualityFlag, SensorFamily
from crypto_sensor_fabric.normalization.enums import (
    MissingnessReason,
    NormalizationQualityFlag,
    NormalizationStatus,
    QualityDimensionState,
)
from crypto_sensor_fabric.quality.enums import (
    EmptySemantics,
    FreshnessState,
    HealthStatus,
    MissingnessState,
)
from crypto_sensor_fabric.quality.freshness import FreshnessPolicy, assess_freshness
from crypto_sensor_fabric.quality.models import ObservationExpectation
from crypto_sensor_fabric.quality.observation_health import (
    assess_observation_health,
    measured_zero_evidence,
)
from crypto_sensor_fabric.storage.enums import RevisionState


def _expectation(build, **overrides: object) -> ObservationExpectation:
    payload: dict[str, object] = {
        "provider_id": "KRAKEN_FUTURES",
        "feed_id": "kraken_futures_liquidations",
        "sensor_family": SensorFamily.MECHANICAL_LIQUIDATION,
        "instrument_id": "BTCUSD",
        "expected_cadence_seconds": 300,
        "allowed_lateness_seconds": 30,
        "empty_semantics": EmptySemantics.MEASURED_ZERO_SUPPORTED,
        "policy_version": "qp-1",
    }
    payload.update(overrides)
    return ObservationExpectation(**payload)  # type: ignore[arg-type]


def _freshness(build, expectation, *, as_of_seconds: int):
    return assess_freshness(
        expectation=expectation,
        observed_at=build.ts(5),
        as_of=build.ts_seconds(as_of_seconds),
        policy=FreshnessPolicy(policy_version="fp-1"),
    )


def _assess(build, record, *, expectation=None, as_of_seconds: int = 300, **kwargs):
    expectation = expectation or _expectation(build)
    return assess_observation_health(
        record,
        expectation=expectation,
        freshness=_freshness(build, expectation, as_of_seconds=as_of_seconds),
        scope=build.scope(instruments=(record.native_instrument,)),
        versions=build.versions(),
        **kwargs,
    )


def test_a_fresh_row_is_observed_and_healthy(build) -> None:
    snapshot = _assess(build, build.t1_envelope())
    assert snapshot.expected_observation_state is MissingnessState.OBSERVED
    assert snapshot.quality_status is HealthStatus.HEALTHY
    assert snapshot.venue_id == "KRAKEN_FUTURES"


def test_a_zero_native_value_is_a_valid_zero(build) -> None:
    record = build.t1_envelope(native_value="0")
    assert measured_zero_evidence(record, _expectation(build)) is True
    snapshot = _assess(build, record)
    assert snapshot.expected_observation_state is MissingnessState.VALID_ZERO
    assert snapshot.observed_row_count == 1


def test_a_zero_without_declared_semantics_is_not_a_valid_zero(build) -> None:
    record = build.t1_envelope(native_value="0")
    expectation = _expectation(build, empty_semantics=EmptySemantics.NO_EMPTY_SIGNAL)
    assert measured_zero_evidence(record, expectation) is False
    snapshot = _assess(build, record, expectation=expectation)
    assert snapshot.expected_observation_state is MissingnessState.OBSERVED


def test_a_stale_row_is_late_but_still_an_observation(build) -> None:
    snapshot = _assess(build, build.t1_envelope(), as_of_seconds=1500)
    assert snapshot.expected_observation_state is MissingnessState.LATE
    assert snapshot.quality_status is HealthStatus.STALE
    assert snapshot.observed_row_count == 1


def test_a_blocked_semantic_row_is_semantically_blocked_not_a_gap(build) -> None:
    record = build.t1_envelope(
        status=NormalizationStatus.BLOCKED_SEMANTICS,
        missingness=MissingnessReason.SEMANTICS_BLOCKED,
        contract=None,
        native_value="100",
        quality_overrides={
            "identity_quality": QualityDimensionState.PARTIAL,
            "semantic_quality": QualityDimensionState.BLOCKED,
        },
    )
    snapshot = _assess(build, record)
    assert snapshot.expected_observation_state is MissingnessState.SEMANTIC_BLOCKED
    assert snapshot.quality_status is HealthStatus.SEMANTIC_REVIEW_REQUIRED


def test_a_quarantined_observation_is_an_integrity_failure(build) -> None:
    snapshot = _assess(build, build.t1_envelope(), quarantine_active=True)
    assert snapshot.expected_observation_state is MissingnessState.INTEGRITY_BLOCKED
    assert snapshot.quality_status is HealthStatus.INTEGRITY_FAILURE


def test_a_native_only_row_is_degraded_and_labelled(build) -> None:
    record = build.t1_envelope(
        status=NormalizationStatus.NATIVE_ONLY,
        contract=None,
        quality_overrides={"identity_quality": QualityDimensionState.PARTIAL},
        flags=(
            NormalizationQualityFlag.UNIT_NATIVE_ONLY,
            NormalizationQualityFlag.LINEAGE_COMPLETE,
        ),
    )
    snapshot = _assess(build, record)
    assert snapshot.expected_observation_state is MissingnessState.OBSERVED
    assert snapshot.quality_status is HealthStatus.DEGRADED
    assert QualityFlag.UNIT_NATIVE_ONLY in snapshot.quality_flags


def test_a_source_mutation_is_a_revision_conflict(build) -> None:
    record = build.t1_envelope(revision_state=RevisionState.SOURCE_MUTATION)
    snapshot = _assess(build, record)
    assert snapshot.quality_status is HealthStatus.REVISION_CONFLICT


def test_t1_quality_dimensions_are_carried_verbatim(build) -> None:
    record = build.t1_envelope(quality_state=QualityDimensionState.ACCEPTABLE_WITH_FLAGS)
    snapshot = _assess(build, record)
    assert (
        snapshot.t1_quality.identity_quality
        is QualityDimensionState.ACCEPTABLE_WITH_FLAGS
    )
    assert snapshot.t1_quality == record.quality


def test_a_scope_from_another_family_is_refused(build) -> None:
    record = build.t1_envelope()
    with pytest.raises(ValueError):
        assess_observation_health(
            record,
            expectation=_expectation(build),
            freshness=_freshness(build, _expectation(build), as_of_seconds=300),
            scope=build.scope(sensor_family=SensorFamily.MECHANICAL_FUNDING),
            versions=build.versions(),
        )


def test_lineage_refs_travel_with_the_snapshot(build) -> None:
    record = build.t1_envelope(record_id="t1r-42")
    snapshot = _assess(build, record)
    assert "proj-t1r-42" in snapshot.lineage_refs
    assert snapshot.t1_record_id == "t1r-42"


# ---------------------------------------------------------------------------
# SENSOR-B6-FINAL-HEALTH-CLOSURE-B7-PREPARATION-R1 -- I16-06b/health
#
# The descriptive health surface must carry the corrected gate policy: every one
# of the five hard-gate axes is an input, and a non-passing axis changes the
# reported status instead of leaving the row looking healthy or merely degraded.
# ---------------------------------------------------------------------------

#: The status a FAILED hard gate reports.  The three diagnoses stay distinct.
_HEALTH_FAILURE_STATUS = {
    "source_integrity_quality": HealthStatus.INTEGRITY_FAILURE,
    "semantic_quality": HealthStatus.SEMANTIC_REVIEW_REQUIRED,
    "time_quality": HealthStatus.DATA_BLOCKED,
    "identity_quality": HealthStatus.DATA_BLOCKED,
    "replay_quality": HealthStatus.DATA_BLOCKED,
}

_HEALTH_AXES = tuple(_HEALTH_FAILURE_STATUS)

#: The status the other declared states must reach, on every axis.
_HEALTH_NON_FAILURE_STATUS = {
    QualityDimensionState.VERIFIED: HealthStatus.HEALTHY,
    QualityDimensionState.ACCEPTABLE_WITH_FLAGS: HealthStatus.DEGRADED,
    QualityDimensionState.PARTIAL: HealthStatus.PARTIAL,
    QualityDimensionState.UNKNOWN: HealthStatus.UNVERIFIED,
}

_FAILED_STATES = (
    QualityDimensionState.BLOCKED,
    QualityDimensionState.QUARANTINED,
)


def _expected_health(axis: str, state: QualityDimensionState) -> HealthStatus:
    if state in _FAILED_STATES:
        return _HEALTH_FAILURE_STATUS[axis]
    return _HEALTH_NON_FAILURE_STATUS[state]


@pytest.mark.parametrize("state", list(QualityDimensionState))
@pytest.mark.parametrize("axis", _HEALTH_AXES)
def test_every_hard_axis_state_reaches_the_descriptive_health(
    build, axis: str, state: QualityDimensionState
) -> None:
    """The 30-cell matrix, on the surface a consumer reads.

    ``HEALTHY`` is reachable only when every declared axis is ``VERIFIED``; a
    non-passing axis changes the answer, and it never changes it upward.
    """
    record = build.t1_envelope(quality_overrides={axis: state})
    snapshot = _assess(build, record)
    assert snapshot.quality_status is _expected_health(axis, state), (axis, state)


def test_healthy_flagged_partial_and_unknown_remain_distinguishable(build) -> None:
    """Four different answers, four different statuses: no generic collapse."""
    healthy = _assess(build, build.t1_envelope()).quality_status
    flagged = _assess(
        build,
        build.t1_envelope(
            quality_overrides={
                "identity_quality": QualityDimensionState.ACCEPTABLE_WITH_FLAGS
            }
        ),
    ).quality_status
    partial = _assess(
        build,
        build.t1_envelope(
            quality_overrides={"time_quality": QualityDimensionState.PARTIAL}
        ),
    ).quality_status
    unknown = _assess(
        build,
        build.t1_envelope(
            quality_overrides={"replay_quality": QualityDimensionState.UNKNOWN}
        ),
    ).quality_status
    assert healthy is HealthStatus.HEALTHY
    assert flagged is HealthStatus.DEGRADED
    assert partial is HealthStatus.PARTIAL
    assert unknown is HealthStatus.UNVERIFIED
    assert len({healthy, flagged, partial, unknown}) == 4


def test_the_three_failure_diagnoses_stay_distinct(build) -> None:
    """Integrity, semantic and placement failures are not one blocked status."""
    integrity = _assess(
        build,
        build.t1_envelope(
            quality_overrides={
                "source_integrity_quality": QualityDimensionState.QUARANTINED
            }
        ),
    ).quality_status
    semantic = _assess(
        build,
        build.t1_envelope(
            quality_overrides={"semantic_quality": QualityDimensionState.BLOCKED}
        ),
    ).quality_status
    placement = _assess(
        build,
        build.t1_envelope(
            quality_overrides={"identity_quality": QualityDimensionState.BLOCKED}
        ),
    ).quality_status
    assert integrity is HealthStatus.INTEGRITY_FAILURE
    assert semantic is HealthStatus.SEMANTIC_REVIEW_REQUIRED
    assert placement is HealthStatus.DATA_BLOCKED
    assert len({integrity, semantic, placement}) == 3


def test_integrity_precedence_survives_a_semantic_and_a_placement_failure(build) -> None:
    """F13: a hard integrity failure is never hidden by the other axes."""
    record = build.t1_envelope(
        quality_overrides={
            "source_integrity_quality": QualityDimensionState.BLOCKED,
            "semantic_quality": QualityDimensionState.BLOCKED,
            "time_quality": QualityDimensionState.QUARANTINED,
            "identity_quality": QualityDimensionState.QUARANTINED,
            "replay_quality": QualityDimensionState.QUARANTINED,
        }
    )
    assert _assess(build, record).quality_status is HealthStatus.INTEGRITY_FAILURE


def test_semantic_precedence_survives_a_placement_failure(build) -> None:
    record = build.t1_envelope(
        quality_overrides={
            "semantic_quality": QualityDimensionState.QUARANTINED,
            "time_quality": QualityDimensionState.BLOCKED,
        }
    )
    assert (
        _assess(build, record).quality_status
        is HealthStatus.SEMANTIC_REVIEW_REQUIRED
    )


def test_an_explicit_quarantine_outranks_every_declared_axis(build) -> None:
    record = build.t1_envelope(
        quality_overrides={
            "semantic_quality": QualityDimensionState.BLOCKED,
            "time_quality": QualityDimensionState.BLOCKED,
        }
    )
    snapshot = _assess(build, record, quarantine_active=True)
    assert snapshot.quality_status is HealthStatus.INTEGRITY_FAILURE


def test_a_blocked_axis_is_not_masked_by_a_normalization_degradation(build) -> None:
    """A native-only row is DEGRADED; a failed gate on it still dominates."""
    record = build.t1_envelope(
        status=NormalizationStatus.NATIVE_ONLY,
        contract=None,
        quality_overrides={"identity_quality": QualityDimensionState.BLOCKED},
    )
    assert _assess(build, record).quality_status is HealthStatus.DATA_BLOCKED


def test_a_non_passing_row_keeps_every_descriptive_detail(build) -> None:
    """Strict use is refused; the descriptive row is still fully described."""
    record = build.t1_envelope(
        quality_overrides={"time_quality": QualityDimensionState.QUARANTINED}
    )
    snapshot = _assess(build, record)
    assert snapshot.quality_status is HealthStatus.DATA_BLOCKED
    assert snapshot.t1_record_id == record.t1_record_id
    assert snapshot.t1_quality.time_quality is QualityDimensionState.QUARANTINED
    assert snapshot.t1_quality.semantic_quality is QualityDimensionState.VERIFIED
    assert snapshot.expected_observation_state is not None
    assert snapshot.reason_codes


def test_health_reads_no_provider_or_availability_state() -> None:
    """Provider trouble cannot retroactively invalidate a historical row.

    Structural, not asserted: the descriptor has no provider, capture or
    availability parameter, so current availability is not expressible here.
    """
    import inspect

    from crypto_sensor_fabric.quality.observation_health import (
        health_of_dimension_states,
    )

    parameters = set(inspect.signature(health_of_dimension_states).parameters)
    assert parameters == {
        "quality",
        "revision",
        "freshness",
        "status",
        "quarantined",
    }
