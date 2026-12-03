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
from decimal import Decimal

import pytest
from crypto_sensor_fabric.contracts.enums import SensorFamily
from crypto_sensor_fabric.normalization.enums import (
    AvailabilityBasis,
    IntervalTimeConvention,
    LineageState,
    MissingnessReason,
    NormalizationQualityFlag,
    NormalizationStatus,
    QualityDimensionState,
    TimestampPrecision,
)
from crypto_sensor_fabric.normalization.models import (
    NativeQuantity,
    ObservationTimeEnvelope,
    T1BaseEnvelope,
    T1LineageRef,
    T1Quality,
    T1VersionContext,
)
from crypto_sensor_fabric.probes.enums import Granularity
from crypto_sensor_fabric.quality.enums import HistoricalLive, UniverseTier, UseCase
from crypto_sensor_fabric.quality.models import (
    ContinuationPermissions,
    CoverageSummary,
    DecisionScope,
    DecisionVersions,
)
from crypto_sensor_fabric.storage.enums import (
    CoverageState,
    RevisionState,
    SourceUnitContract,
)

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

    # -- T1 evidence -----------------------------------------------------
    def t1_envelope(
        self,
        *,
        provider: str = "KRAKEN_FUTURES",
        venue: str = "KRAKEN_FUTURES",
        instrument: str = "BTCUSD",
        family: SensorFamily = SensorFamily.MECHANICAL_LIQUIDATION,
        generation: str = "gen-synth-1",
        record_id: str = "t1r-1",
        window_start: int = 0,
        window_end: int = 5,
        granularity: Granularity = Granularity.G5M,
        status: NormalizationStatus = NormalizationStatus.NORMALIZED,
        missingness: MissingnessReason | None = None,
        revision_state: RevisionState = RevisionState.STABLE,
        coverage_state: CoverageState = CoverageState.COMPLETE_SOURCE_BOUNDARY,
        quality_state: QualityDimensionState = QualityDimensionState.VERIFIED,
        flags: tuple[NormalizationQualityFlag, ...] = (
            NormalizationQualityFlag.LINEAGE_COMPLETE,
        ),
        contract: str | None = "BTCUSD-PERP",
        native_value: str = "100",
        quality_overrides: dict[str, QualityDimensionState] | None = None,
    ) -> T1BaseEnvelope:
        """A deterministic synthetic T1 row in a synthetic generation."""
        start = self.ts(window_start)
        end = self.ts(window_end)
        return T1BaseEnvelope(
            t1_record_id=record_id,
            sensor_family=family,
            provider=provider,
            venue=venue,
            native_instrument=instrument,
            source_granularity=granularity,
            contract_instance_id=contract,
            normalization_generation=generation,
            source_revision_id=f"{record_id}-rev-1",
            source_revision_state=revision_state,
            source_coverage_state=coverage_state,
            time=ObservationTimeEnvelope(
                source_event_at=end,
                interval_start_at=start,
                interval_end_at=end,
                effective_at=end,
                published_at=end,
                market_available_at=end,
                observed_at=end,
                ingested_at=end,
                normalized_at=end,
                interval_closed=True,
                interval_time_convention=IntervalTimeConvention.LEFT_CLOSED_RIGHT_OPEN,
                availability_basis=AvailabilityBasis.PUBLIC_INTERVAL_CLOSE,
                source_precision=TimestampPrecision.SECOND,
            ),
            native_values=(
                NativeQuantity(
                    native_field_name="native_value",
                    native_value=Decimal(native_value),
                    source_unit_contract=SourceUnitContract.NO_UNIT_FIELDS,
                ),
            ),
            normalization_status=status,
            missingness_reason=missingness,
            lineage_state=LineageState.LINEAGE_COMPLETE,
            lineage=T1LineageRef(
                raw_projection_refs=(f"proj-{record_id}",),
                acquisition_refs=(f"acq-{record_id}",),
                evidence_blob_hashes=(
                    "0" * 63 + "1",
                ),
                code_version="b6-master-r1",
                config_version="cfg-1",
            ),
            quality=(
                self.t1_quality(quality_state).model_copy(
                    update=quality_overrides or {}
                )
            ),
            quality_flags=flags,
            versions=T1VersionContext(
                identity_registry_version="ir-1",
                contract_terms_version="ct-1",
                semantic_registry_version="sr-1",
                methodology_registry_version="mr-1",
                time_semantics_version="ts-1",
            ),
        )

    def readiness_record(self, **overrides: object):
        """A recorded adapter-readiness row (recorded evidence, no network)."""
        from crypto_sensor_fabric.providers.readiness import AdapterReadinessRecord

        payload: dict[str, object] = {
            "provider_id": "KRAKEN_FUTURES",
            "sensor_family": SensorFamily.MECHANICAL_LIQUIDATION,
            "role": "PRIMARY",
            "promoted": True,
            "implemented": True,
            "adapter_id": "kraken_futures",
            "adapter_version": "1.0",
            "framework_status": "COMMON_FRAMEWORK_READY",
            "adapter_status": "ADAPTER_READY",
            "access_path": "REST",
            "access_class": "FREE_AUTOMATED",
            "auth_mode": "NONE",
            "free_only_pass": True,
            "history_scope": "2019-01-01..present",
            "native_historical_mode": "PAGINATED",
            "pagination_mode": "CURSOR",
            "resume_status": "RESUME_SUPPORTED",
            "completion_status": "COMPLETION_SUPPORTED",
            "pit_readiness": "PIT_READY",
            "methodology_pin": None,
            "evidence_refs": ["EV-1"],
            "production_symbol_scope": ["BTCUSD"],
            "redundancy_class": "R2_TWO_INDEPENDENT",
            "offline_conformance_pass": True,
            "schema_pass": True,
            "network_smoke_status": "NOT_RUN",
            "semantic_class": "EXACT_EQUIVALENT",
            "limitations": "",
        }
        payload.update(overrides)
        return AdapterReadinessRecord(**payload)  # type: ignore[arg-type]

    # -- published generations (I16 content binding) ---------------------
    def generation_descriptor(
        self,
        *,
        generation_id: str = "gen-synth-1",
        input_refs: tuple[str, ...] = ("pm-synth-1",),
    ):
        """The defining descriptors of a SYNTHETIC generation."""
        from crypto_sensor_fabric.normalization.lineage import GenerationDescriptor

        return GenerationDescriptor(
            generation_id=generation_id,
            code_commit="b6-i16-closure-r5",
            identity_registry_version="ir-1",
            semantic_registry_version="sr-1",
            methodology_registry_version="mr-1",
            time_semantics_version="ts-1",
            source_revision_mode="AS_KNOWN_THEN",
            input_manifest_refs=input_refs,
        )

    def publish_generation(
        self, root, records, *, generation_id: str = "gen-synth-1"
    ):
        """Stage and publish a SYNTHETIC generation with the accepted Bloc 5 writer.

        Returns ``(writer, receipt)``.  The writer is the trusted verification
        boundary the quality pass measures against; no test builds its own proof.
        """
        from types import SimpleNamespace

        from crypto_sensor_fabric.normalization.generation import (
            T1GenerationWriter,
            stage_generation,
        )

        staged = stage_generation(
            descriptor=self.generation_descriptor(generation_id=generation_id),
            records=tuple(records),
        )
        writer = T1GenerationWriter(root)
        manifests = tuple(
            SimpleNamespace(partition_manifest_id=ref)
            for ref in staged.record.descriptor.input_manifest_refs
        )
        receipt = writer.publish(
            staged, published_at=self.ts(5), input_manifests=manifests
        )
        return writer, receipt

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
