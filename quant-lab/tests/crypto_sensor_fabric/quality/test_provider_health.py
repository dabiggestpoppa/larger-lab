"""SENSOR-B6-I04 — provider health oracle (scenario A's first half).

The point of these tests is F1/G1: a provider can be healthy while one of its
sensors is broken, and a provider is only DOWN when a provider-wide outage is
RECORDED.  No test performs I/O.
"""

from __future__ import annotations

import ast
import inspect

import pytest
from crypto_sensor_fabric.contracts.enums import SensorFamily
from crypto_sensor_fabric.quality import provider_health
from crypto_sensor_fabric.quality.enums import FreeOnlyState, HealthStatus
from crypto_sensor_fabric.quality.models import InfrastructureVersions
from crypto_sensor_fabric.quality.provider_health import (
    ProviderEvidenceInput,
    evaluate_provider_health,
    live_provider_health_boundary,
)


def _versions() -> InfrastructureVersions:
    return InfrastructureVersions(
        quality_policy_version="qp-1", readiness_matrix_version="rm-1"
    )


def test_one_failed_sensor_does_not_quarantine_its_provider(build) -> None:
    records = (
        build.readiness_record(sensor_family=SensorFamily.MECHANICAL_LIQUIDATION),
        build.readiness_record(
            sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST, implemented=False
        ),
    )
    snapshot = evaluate_provider_health(
        records, as_of=build.ts(0), versions=_versions()
    )
    assert snapshot.health_status is HealthStatus.PARTIAL
    assert snapshot.health_status is not HealthStatus.PROVIDER_DOWN
    assert set(snapshot.observed_sensor_families) == {
        SensorFamily.MECHANICAL_LIQUIDATION,
        SensorFamily.MECHANICAL_OPEN_INTEREST,
    }


def test_a_provider_is_only_down_when_a_wide_outage_is_recorded(build) -> None:
    records = (build.readiness_record(),)
    recorded = evaluate_provider_health(
        records,
        as_of=build.ts(0),
        versions=_versions(),
        evidence=ProviderEvidenceInput(provider_wide_outage=True),
    )
    assert recorded.health_status is HealthStatus.PROVIDER_DOWN
    assert recorded.reachability_state is HealthStatus.PROVIDER_DOWN


def test_unrun_network_smoke_is_unverified_not_healthy_and_not_down(build) -> None:
    records = (build.readiness_record(network_smoke_status="NOT_RUN"),)
    snapshot = evaluate_provider_health(
        records, as_of=build.ts(0), versions=_versions()
    )
    assert snapshot.reachability_state is HealthStatus.UNVERIFIED
    assert snapshot.health_status is HealthStatus.UNVERIFIED
    assert snapshot.health_status is not HealthStatus.PROVIDER_DOWN


def test_recorded_passing_smoke_is_reachability_evidence(build) -> None:
    records = (build.readiness_record(network_smoke_status="PASS"),)
    snapshot = evaluate_provider_health(
        records, as_of=build.ts(0), versions=_versions()
    )
    assert snapshot.reachability_state is HealthStatus.HEALTHY
    assert snapshot.health_status is HealthStatus.HEALTHY


def test_free_only_failure_blocks_access(build) -> None:
    records = (build.readiness_record(free_only_pass=False),)
    snapshot = evaluate_provider_health(
        records, as_of=build.ts(0), versions=_versions()
    )
    assert snapshot.free_only_gate_state is FreeOnlyState.FAIL
    assert snapshot.access_state is HealthStatus.ACCESS_BLOCKED
    assert snapshot.health_status is HealthStatus.ACCESS_BLOCKED


def test_unverified_access_class_fails_closed(build) -> None:
    records = (build.readiness_record(access_class="UNVERIFIED"),)
    snapshot = evaluate_provider_health(
        records, as_of=build.ts(0), versions=_versions()
    )
    assert snapshot.free_only_gate_state is FreeOnlyState.UNVERIFIED
    assert snapshot.health_status is HealthStatus.UNVERIFIED


def test_schema_drift_is_its_own_axis(build) -> None:
    records = (build.readiness_record(schema_pass=False),)
    snapshot = evaluate_provider_health(
        records, as_of=build.ts(0), versions=_versions()
    )
    assert snapshot.schema_state is HealthStatus.SCHEMA_DRIFT
    assert snapshot.health_status is HealthStatus.SCHEMA_DRIFT


def test_provider_health_needs_recorded_evidence(build) -> None:
    with pytest.raises(ValueError):
        evaluate_provider_health((), as_of=build.ts(0), versions=_versions())


def test_provider_health_refuses_mixed_providers(build) -> None:
    records = (
        build.readiness_record(),
        build.readiness_record(provider_id="GATE_FUTURES"),
    )
    with pytest.raises(ValueError):
        evaluate_provider_health(records, as_of=build.ts(0), versions=_versions())


def test_live_boundary_is_a_pure_projection_without_io(build) -> None:
    records = (
        build.readiness_record(),
        build.readiness_record(provider_id="GATE_FUTURES"),
    )
    snapshots = live_provider_health_boundary(
        records, as_of=build.ts(0), versions=_versions()
    )
    assert [snapshot.provider_id for snapshot in snapshots] == [
        "KRAKEN_FUTURES",
        "GATE_FUTURES",
    ]
    # Prove no network-capable module is imported, by inspecting the module AST
    # rather than its prose: a docstring is allowed to say "socket".
    tree = ast.parse(inspect.getsource(provider_health))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    for forbidden in ("requests", "httpx", "urllib", "socket", "aiohttp", "http"):
        assert forbidden not in imported


def test_provider_health_carries_its_readiness_version(build) -> None:
    snapshot = evaluate_provider_health(
        (build.readiness_record(),), as_of=build.ts(0), versions=_versions()
    )
    assert snapshot.versions.readiness_matrix_version == "rm-1"
    assert snapshot.versions.quality_policy_version == "qp-1"
