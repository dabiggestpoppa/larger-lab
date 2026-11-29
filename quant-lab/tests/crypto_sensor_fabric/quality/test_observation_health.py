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
