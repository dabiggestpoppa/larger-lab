"""SENSOR-B6-I04 — feed health oracle.

A feed is ``provider x sensor family``.  The tests pin the separation the book
requires: schema drift on one family is not schema drift on the provider, and a
completion limit is a coverage statement rather than a freshness one.
"""

from __future__ import annotations

import pytest
from crypto_sensor_fabric.contracts.enums import SensorFamily
from crypto_sensor_fabric.quality.enums import FreshnessState, HealthStatus
from crypto_sensor_fabric.quality.feed_health import (
    evaluate_feed_health,
    feed_id_for,
)
from crypto_sensor_fabric.quality.models import InfrastructureVersions
from crypto_sensor_fabric.storage.enums import CoverageState


def _versions() -> InfrastructureVersions:
    return InfrastructureVersions(
        quality_policy_version="qp-1", readiness_matrix_version="rm-1"
    )


def test_one_snapshot_per_sensor_family(build) -> None:
    records = (
        build.readiness_record(sensor_family=SensorFamily.MECHANICAL_FUNDING),
        build.readiness_record(sensor_family=SensorFamily.MECHANICAL_LIQUIDATION),
    )
    snapshots = evaluate_feed_health(records, as_of=build.ts(0), versions=_versions())
    assert [snapshot.feed_id for snapshot in snapshots] == [
        "KRAKEN_FUTURES:MECHANICAL_FUNDING",
        "KRAKEN_FUTURES:MECHANICAL_LIQUIDATION",
    ]


def test_feed_id_is_provider_plus_family(build) -> None:
    record = build.readiness_record()
    assert feed_id_for(record) == "KRAKEN_FUTURES:MECHANICAL_LIQUIDATION"


def test_schema_drift_is_scoped_to_the_family(build) -> None:
    records = (
        build.readiness_record(sensor_family=SensorFamily.MECHANICAL_LIQUIDATION),
        build.readiness_record(
            sensor_family=SensorFamily.MECHANICAL_FUNDING, schema_pass=False
        ),
    )
    snapshots = {
        snapshot.sensor_families[0]: snapshot
        for snapshot in evaluate_feed_health(
            records, as_of=build.ts(0), versions=_versions()
        )
    }
    assert snapshots[SensorFamily.MECHANICAL_LIQUIDATION].schema_state is HealthStatus.HEALTHY
    assert snapshots[SensorFamily.MECHANICAL_FUNDING].schema_state is HealthStatus.SCHEMA_DRIFT


def test_partial_completion_is_partial_coverage(build) -> None:
    records = (build.readiness_record(completion_status="COMPLETION_LIMITED"),)
    snapshot = evaluate_feed_health(
        records, as_of=build.ts(0), versions=_versions()
    )[0]
    assert snapshot.coverage_state is CoverageState.PARTIAL
    assert snapshot.health_status is HealthStatus.PARTIAL


def test_missing_history_is_history_incomplete(build) -> None:
    records = (build.readiness_record(history_scope=""),)
    snapshot = evaluate_feed_health(
        records, as_of=build.ts(0), versions=_versions()
    )[0]
    assert snapshot.coverage_state is CoverageState.HISTORY_UNAVAILABLE
    assert snapshot.health_status is HealthStatus.HISTORY_INCOMPLETE


def test_stale_freshness_is_a_feed_statement(build) -> None:
    records = (build.readiness_record(),)
    snapshot = evaluate_feed_health(
        records,
        as_of=build.ts(0),
        versions=_versions(),
        freshness_state=FreshnessState.STALE,
    )[0]
    assert snapshot.freshness_state is FreshnessState.STALE
    assert snapshot.health_status is HealthStatus.STALE


def test_access_block_dominates_feed_health(build) -> None:
    records = (build.readiness_record(free_only_pass=False),)
    snapshot = evaluate_feed_health(
        records, as_of=build.ts(0), versions=_versions()
    )[0]
    assert snapshot.health_status is HealthStatus.ACCESS_BLOCKED


def test_feed_health_refuses_mixed_providers(build) -> None:
    records = (
        build.readiness_record(),
        build.readiness_record(provider_id="GATE_FUTURES"),
    )
    with pytest.raises(ValueError):
        evaluate_feed_health(records, as_of=build.ts(0), versions=_versions())
