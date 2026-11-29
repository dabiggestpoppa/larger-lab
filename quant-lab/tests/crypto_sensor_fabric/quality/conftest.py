"""Shared builders for the Bloc 6 quality test tree.

Every fixture is synthetic, offline and deterministic: fixed timestamps, fixed
identifiers, no network, no wall clock, no credential.  This is pytest
infrastructure, not a test module — the frozen commit ladder names the test
files, and they all need the same scope/version/time builders.

The builders are exposed through the ``build`` fixture rather than imported by
module name, so the test tree does not depend on how pytest resolves rootdir.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from crypto_sensor_fabric.contracts.enums import SensorFamily
from crypto_sensor_fabric.normalization.enums import QualityDimensionState
from crypto_sensor_fabric.normalization.models import T1Quality
from crypto_sensor_fabric.probes.enums import Granularity
from crypto_sensor_fabric.quality.enums import HistoricalLive, UniverseTier, UseCase
from crypto_sensor_fabric.quality.models import (
    ContinuationPermissions,
    CoverageSummary,
    DecisionScope,
    DecisionVersions,
)
from crypto_sensor_fabric.storage.enums import CoverageState

#: Fixed synthetic epoch: no test may depend on the wall clock.
EPOCH = datetime(2026, 1, 1, tzinfo=timezone.utc)


class Builders:
    """Deterministic constructors for the Bloc 6 test tree."""

    epoch = EPOCH

    # -- time ------------------------------------------------------------
    def ts(self, minutes: int = 0) -> datetime:
        """A deterministic UTC timestamp offset from :data:`EPOCH`."""
        return EPOCH + timedelta(minutes=minutes)

    def ts_seconds(self, seconds: int) -> datetime:
        return EPOCH + timedelta(seconds=seconds)

    # -- scope and versions ---------------------------------------------
    def scope(
        self,
        *,
        sensor_family: SensorFamily = SensorFamily.MECHANICAL_LIQUIDATION,
        instruments: tuple[str, ...] = ("BTCUSDT",),
        universe: UniverseTier = UniverseTier.U0,
        granularity: Granularity = Granularity.G5M,
        historical_or_live: HistoricalLive = HistoricalLive.HISTORICAL,
        use_case: UseCase = UseCase.STRICT_HISTORICAL_REPLAY,
    ) -> DecisionScope:
        return DecisionScope(
            sensor_family=sensor_family,
            instrument_scope=instruments,
            universe_scope=universe,
            granularity=granularity,
            historical_or_live=historical_or_live,
            use_case=use_case,
        )

    def versions(
        self,
        *,
        policy: str = "qp-1",
        graph: str = "dg-1",
        comparability: str = "cr-1",
        generation: str = "gen-synth-1",
        quorum: str = "q-1",
        reconciliation: str | None = "rec-1",
    ) -> DecisionVersions:
        return DecisionVersions(
            quality_policy_version=policy,
            dependency_graph_version=graph,
            comparability_registry_version=comparability,
            t1_generation=generation,
            quorum_policy_id=quorum,
            reconciliation_version=reconciliation,
        )

    # -- quality ---------------------------------------------------------
    def t1_quality(
        self, state: QualityDimensionState = QualityDimensionState.VERIFIED
    ) -> T1Quality:
        return T1Quality(
            **{name: state for name in T1Quality.model_fields}
        )

    # -- coverage and permissions ---------------------------------------
    def coverage(self, **overrides: object) -> CoverageSummary:
        payload: dict[str, object] = {
            "time_coverage": 1.0,
            "instrument_coverage": 1.0,
            "venue_coverage": 1.0,
            "sensor_field_coverage": 1.0,
            "granularity_coverage": 1.0,
            "state": CoverageState.COMPLETE_SOURCE_BOUNDARY,
        }
        payload.update(overrides)
        return CoverageSummary(**payload)  # type: ignore[arg-type]

    def permissions(self, **overrides: object) -> ContinuationPermissions:
        return ContinuationPermissions(**overrides)  # type: ignore[arg-type]


@pytest.fixture
def build() -> Builders:
    return Builders()


@pytest.fixture
def epoch() -> datetime:
    return EPOCH
