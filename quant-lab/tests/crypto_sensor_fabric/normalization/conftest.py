"""Per-directory pytest anchor for normalization tests.

Also hosts the Wave 1 (I12-I15) shared test support: a synthetic approval root and
the PIT terms/price factories the new sensor suites need.

Wave 2 (I16-I19, I21) adds the evidence-chain support used by the lineage
generation and query suites: real ``EvidenceBlob`` metadata written through a
real ``LocalBlobStore``, real ``AcquisitionRecord`` rows, projection views and
source-revision ids -- i.e. the accepted Bloc 4 objects, not stand-ins.

**Every registry built here is SYNTHETIC TEST AUTHORITY.**  It exercises the
admission MECHANISM and certifies no provider: every row carries the label twice,
and no production registry row may be derived from it.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from crypto_sensor_fabric.contracts.enums import SemanticEquivalence, SensorFamily
from crypto_sensor_fabric.normalization.lineage import GenerationDescriptor
from crypto_sensor_fabric.normalization.models import (
    NativeQuantity,
    ObservationTimeEnvelope,
    T1BaseEnvelope,
    T1LineageRef,
    T1Quality,
    T1VersionContext,
)
from crypto_sensor_fabric.storage import (
    AcquisitionRecord,
    CoverageState,
    LocalBlobStore,
    RevisionState,
    StorageEncoding,
)
from crypto_sensor_fabric.normalization.authority import load_semantic_authority
from crypto_sensor_fabric.normalization.common.methodologies import (
    NormalizationMethodology,
    NormalizationMethodologyRegistry,
)
from crypto_sensor_fabric.normalization.common.semantic_registry import (
    IntervalDataScope,
    ProviderSemanticMapping,
    ProviderSemanticRegistry,
    SemanticConfidence,
    serialize_provider_semantic_registry_yaml,
)
from crypto_sensor_fabric.normalization.enums import (
    AvailabilityBasis,
    IntervalTimeConvention,
    LineageState,
    NormalizationQualityFlag,
    NormalizationStatus,
    PayoffType,
    QualityDimensionState,
    TimestampPrecision,
)
from crypto_sensor_fabric.normalization.terms.conversion import (
    ReferencePriceEvidence,
    ReferencePriceType,
)
from crypto_sensor_fabric.normalization.terms.snapshot import ContractTermsSnapshot

#: Marker repeated on every synthetic row so a fixture cannot be mistaken for
#: documentary evidence about a venue.
SYNTH = "SYNTHETIC_TEST_AUTHORITY_NOT_PROVIDER_DOCUMENTATION"

AT = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)
CUTOFF = datetime(2026, 3, 1, 13, 0, tzinfo=timezone.utc)
DIGEST = "a" * 64


def sint_row(
    provider_field: str,
    canonical_field: str,
    *,
    family: SensorFamily,
    provider: str = "BINANCE_USDM",
    confidence: SemanticConfidence = SemanticConfidence.VERIFIED_FIRST_PARTY,
    evidence: str | None = f"{SYNTH}:evidence",
    methodology: str | None = f"{SYNTH}_METHOD_V1",
    equivalence: SemanticEquivalence = SemanticEquivalence.EXACT_EQUIVALENT,
) -> ProviderSemanticMapping:
    """One synthetic registry row: it certifies the MECHANISM, not the venue."""
    return ProviderSemanticMapping(
        provider=provider,
        provider_field=provider_field,
        canonical_sensor=family,
        canonical_field=canonical_field,
        semantic_equivalence_class=equivalence,
        native_definition=f"{SYNTH}:{provider_field}",
        transformation=f"{SYNTH}:{provider_field}->{canonical_field}",
        methodology_id=methodology,
        blocking_assumptions=(f"{SYNTH}:certifies-nothing-in-production",),
        known_limitations=(f"{SYNTH}:fixture-only-authority",),
        source_endpoint_or_archive="synthetic://test-authority",
        data_type="SNAPSHOT",
        native_unit="ENUM",
        timestamp_meaning="OBSERVED_AT",
        interval_data_scope=IntervalDataScope.INTERVAL_LOCAL,
        direction_side_convention=f"{SYNTH}:{canonical_field}",
        evidence_reference=evidence,
        semantic_confidence=confidence,
        version="1",
    )


def sint_registry(
    rows: tuple[ProviderSemanticMapping, ...],
    *,
    version: str = "SYNTHETIC_TEST_REGISTRY_V1",
) -> ProviderSemanticRegistry:
    return ProviderSemanticRegistry(schema_version=version, mappings=tuple(rows))


def sint_authority(registry: ProviderSemanticRegistry):
    """A synthetic P2a approval root covering THIS registry."""
    artifact = serialize_provider_semantic_registry_yaml(registry).encode("utf-8")
    fields: dict[str, dict[str, list[str]]] = {}
    declared: dict[str, list[str]] = {}
    methods: list[str] = []
    assumptions: list[str] = []
    rows_by_identity: dict[tuple[str, str], ProviderSemanticMapping] = {}
    for row in registry.mappings:
        ref = row.evidence_reference or ""
        fields.setdefault(row.provider, {}).setdefault(row.provider_field, []).append(ref)
        declared.setdefault(row.provider, []).append(row.provider_field)
        if row.methodology_id is not None:
            if row.methodology_id not in methods:
                methods.append(row.methodology_id)
            rows_by_identity[(row.methodology_id, row.version)] = row
        for assumption in row.blocking_assumptions:
            if assumption not in assumptions:
                assumptions.append(assumption)
    manifest = json.dumps(
        {
            "schema_version": "b5-i09p2a-1",
            "authority_id": "SYNTHETIC_TEST_TRUST_ROOT",
            "artifacts": {
                "synthetic-test-registry": {
                    "sha256": hashlib.sha256(artifact).hexdigest(),
                    "approval_id": "SYNTHETIC-TEST-APPROVAL-P2A",
                    "registry_schema_version": registry.schema_version,
                    "approved_at": "2026-11-06",
                    "valid_until": None,
                    "allowed_methodologies": methods,
                    "evidence": fields,
                    "declared_native_fields": declared,
                    "approved_transformations": {},
                    "resolved_blocking_assumptions": assumptions,
                }
            },
            "revoked_approval_ids": [],
        },
        indent=2,
        sort_keys=True,
    ).encode("utf-8")
    methodologies = NormalizationMethodologyRegistry(
        schema_version="1",
        methodologies=tuple(
            NormalizationMethodology(
                methodology_id=row.methodology_id,
                version=row.version,
                sensor_family=row.canonical_sensor,
                description=f"{SYNTH}:synthetic methodology",
                formula_or_algorithm="preserve the declared native field",
                required_inputs=("native_field",),
                output_units=("ENUM",),
                PIT_requirements="no derivation; the field is read as declared",
                known_limitations=(f"{SYNTH}:fixture-only",),
                introduced_at="e2df7109b4ae336c2ed71f1cb8b56e2b4360874e",
            )
            for row in rows_by_identity.values()
        ),
    )
    return load_semantic_authority(
        manifest_bytes=manifest,
        artifact_id="synthetic-test-registry",
        artifact_bytes=artifact,
        methodology_registry=methodologies,
    )


def terms(
    *,
    payoff: PayoffType = PayoffType.LINEAR,
    multiplier: str = "0.001",
    inverse: bool = False,
    quantity_unit: str = "BTC",
    price_unit: str = "USDT",
    quote_asset: str = "USDT",
) -> ContractTermsSnapshot:
    return ContractTermsSnapshot(
        contract_instance_id="CANON:BTCUSDT:PERP:LINEAR:1",
        economic_contract_id="ECON:BTCUSDT:PERP",
        contract_terms_version="terms-v1",
        contract_multiplier=Decimal(multiplier),
        multiplier_unit="CONTRACTS",
        price_unit=price_unit,
        quantity_unit=quantity_unit,
        payoff_type=payoff,
        inverse_flag=inverse,
        quanto_flag=False,
        quote_asset_id=quote_asset,
        settlement_asset_id=quote_asset,
        tick_size=Decimal("0.1"),
        lot_size=Decimal("0.001"),
        source_evidence_refs=(f"{SYNTH}:terms",),
    )


def price(*, value: str = "61222", kind: ReferencePriceType = ReferencePriceType.PROVIDER_INDEX) -> ReferencePriceEvidence:
    return ReferencePriceEvidence(
        reference_price=Decimal(value),
        reference_price_type=kind,
        reference_price_time=AT,
        reference_price_source=f"{SYNTH}:price",
        market_available_at=AT,
        reference_price_unit="USDT",
        reference_price_base_unit="BTC",
        source_evidence_refs=(f"{SYNTH}:price-evidence",),
    )


@pytest.fixture()
def wave1():
    """The Wave 1 test support surface, as one namespace."""
    return SimpleNamespace(
        SYNTH=SYNTH,
        AT=AT,
        CUTOFF=CUTOFF,
        DIGEST=DIGEST,
        SensorFamily=SensorFamily,
        SemanticEquivalence=SemanticEquivalence,
        SemanticConfidence=SemanticConfidence,
        row=sint_row,
        registry=sint_registry,
        authority=sint_authority,
        terms=terms,
        price=price,
        PayoffType=PayoffType,
        ReferencePriceType=ReferencePriceType,
        interval_convention=IntervalTimeConvention.LEFT_CLOSED_RIGHT_OPEN,
    )


# ---------------------------------------------------------------------------
# Wave 2 (I16-I19, I21) shared support: a REAL Bloc 4 evidence chain
# ---------------------------------------------------------------------------

#: Generation descriptor defaults.  ``code_version`` on a record is the
#: generation's ``code_commit``, which is what makes the code-version law
#: testable rather than decorative.
WAVE2_GENERATION: dict[str, object] = dict(
    generation_id="gen-1",
    code_commit="c0de0001",
    identity_registry_version="id-reg-v1",
    semantic_registry_version="sem-reg-v1",
    methodology_registry_version="meth-reg-v1",
    time_semantics_version="time-sem-v1",
    source_revision_mode="ERROR_ON_AMBIGUITY",
    input_manifest_refs=("manifest-1",),
    created_at="2026-11-28T00:00:00Z",
)


def wave2_generation(**overrides: object) -> GenerationDescriptor:
    """A generation descriptor with every wave-2 default overridable."""
    values = dict(WAVE2_GENERATION)
    values.update(overrides)
    return GenerationDescriptor(**values)  # type: ignore[arg-type]


class EvidenceChain:
    """A real T0 chain: blob bytes, metadata, acquisitions, revisions, views.

    Nothing here is a stand-in.  Bytes go through ``LocalBlobStore.put_bytes``
    (content addressing, no-clobber, staging, verification), the metadata row is
    the store's own ``EvidenceBlob``, the acquisition is the accepted
    ``AcquisitionRecord``, and the source-revision identity is registered per
    acquisition.  A test that tampers with the bytes therefore exercises the real
    digest law rather than a mocked one.
    """

    def __init__(self, root: Path) -> None:
        self.store = LocalBlobStore(root)
        self.projections: dict[str, SimpleNamespace] = {}
        self.acquisitions: dict[str, AcquisitionRecord] = {}
        self.blobs: dict[str, object] = {}
        self.revisions: dict[str, str] = {}

    # -- pieces -----------------------------------------------------------

    def put(self, payload: bytes) -> str:
        """Write bytes through the real blob store; return their digest."""
        result = self.store.put_bytes(
            payload,
            storage_encoding=StorageEncoding.NONE,
            source_media_type="application/json",
        )
        digest = result.blob.blob_sha256
        self.blobs[digest] = result.blob
        return digest

    def acquire(
        self,
        *,
        acquisition_ref: str,
        blob_sha256: str,
        provider: str = "BINANCE_USDM",
        venue: str = "BINANCE",
        family: SensorFamily = SensorFamily.MECHANICAL_POSITIONING,
        instrument: str = "BTCUSDT",
        revision_id: str = "rev-1",
        **overrides: object,
    ) -> AcquisitionRecord:
        values: dict[str, object] = dict(
            acquisition_id=acquisition_ref,
            provider_id=provider,
            venue=venue,
            sensor_family=family,
            request_fingerprint=f"req-{acquisition_ref}",
            adapter_version="adapter-1",
            requested_start=AT,
            requested_end=AT,
            native_instrument=instrument,
            request_started_at=AT,
            response_observed_at=AT,
            ingested_at=AT,
            source_locator=f"synthetic://{acquisition_ref}",
            blob_sha256=blob_sha256,
        )
        values.update(overrides)
        record = AcquisitionRecord(**values)  # type: ignore[arg-type]
        self.acquisitions[acquisition_ref] = record
        self.revisions[acquisition_ref] = revision_id
        return record

    def project(
        self,
        *,
        projection_ref: str,
        acquisition_refs: tuple[str, ...],
        blob_hashes: tuple[str, ...],
        provider: str = "BINANCE_USDM",
        venue: str = "BINANCE",
        family: SensorFamily = SensorFamily.MECHANICAL_POSITIONING,
        instrument: str = "BTCUSDT",
        **overrides: object,
    ) -> SimpleNamespace:
        values: dict[str, object] = dict(
            projection_ref=projection_ref,
            provider=provider,
            venue=venue,
            sensor_family=family,
            native_instrument=instrument,
            acquisition_refs=acquisition_refs,
            evidence_blob_hashes=blob_hashes,
            content_digest=lambda: blob_hashes[0],
        )
        values.update(overrides)
        view = SimpleNamespace(**values)
        self.projections[projection_ref] = view
        return view

    def add(
        self,
        *,
        payload: bytes = b'{"native":1}',
        acquisition_ref: str = "acq-1",
        projection_ref: str = "proj-1",
        revision_id: str = "rev-1",
        **overrides: object,
    ) -> SimpleNamespace:
        """One complete chain point: bytes, acquisition, revision and view."""
        digest = self.put(payload)
        identity = {
            key: overrides[key]
            for key in ("provider", "venue", "family", "instrument")
            if key in overrides
        }
        self.acquire(
            acquisition_ref=acquisition_ref,
            blob_sha256=digest,
            revision_id=revision_id,
            **identity,  # type: ignore[arg-type]
        )
        self.project(
            projection_ref=projection_ref,
            acquisition_refs=(acquisition_ref,),
            blob_hashes=(digest,),
            **identity,  # type: ignore[arg-type]
        )
        return SimpleNamespace(
            blob_sha256=digest,
            acquisition_ref=acquisition_ref,
            projection_ref=projection_ref,
            revision_id=revision_id,
        )

    # -- sources ----------------------------------------------------------

    def source(self) -> "EvidenceSource":
        return EvidenceSource(self)

    def blind_source(self) -> "BlindEvidenceSource":
        """A source that cannot produce a source-revision identity."""
        return BlindEvidenceSource(self)


class _ReadOnlySource:
    """The three read interfaces every evidence source must offer."""

    def __init__(self, chain: EvidenceChain) -> None:
        self._chain = chain

    def get_projection(self, projection_ref: str) -> SimpleNamespace | None:
        return self._chain.projections.get(projection_ref)

    def get_acquisition(self, acquisition_ref: str) -> AcquisitionRecord | None:
        return self._chain.acquisitions.get(acquisition_ref)

    def get_blob(self, blob_sha256: str) -> object | None:
        return self._chain.blobs.get(blob_sha256)

    def iter_blob(self, blob_sha256: str) -> object:
        """Decoded source bytes, streamed out of the real blob store."""
        with self._chain.store.open_blob(blob_sha256, StorageEncoding.NONE) as handle:
            while True:
                chunk = handle.read(64 * 1024)
                if not chunk:
                    return
                yield chunk


class BlindEvidenceSource(_ReadOnlySource):
    """No revision identity: the fail-closed case for source revisions."""


class EvidenceSource(_ReadOnlySource):
    """The complete source: the chain plus each acquisition's revision id."""

    def get_source_revision(self, acquisition_ref: str) -> str | None:
        return self._chain.revisions.get(acquisition_ref)


def wave2_envelope(point: SimpleNamespace, **overrides: object) -> T1BaseEnvelope:
    """A canonical T1 envelope wired to one chain point and its generation."""
    generation = overrides.pop("generation", None) or wave2_generation()
    values: dict[str, object] = dict(
        sensor_family=SensorFamily.MECHANICAL_POSITIONING,
        provider="BINANCE_USDM",
        venue="BINANCE",
        native_instrument="BTCUSDT",
        contract_instance_id="CANON:BTCUSDT:PERP:LINEAR:1",
        native_event_id="POS-1",
        native_sequence_id="7",
        normalization_generation=generation.generation_id,
        source_revision_id=point.revision_id,
        source_revision_state=RevisionState.STABLE,
        source_coverage_state=CoverageState.COMPLETE_SOURCE_BOUNDARY,
        time=ObservationTimeEnvelope(
            source_event_at=AT,
            observed_at=AT,
            market_available_at=AT,
            availability_basis=AvailabilityBasis.REALTIME_PUBLIC_SNAPSHOT,
            source_precision=TimestampPrecision.SECOND,
        ),
        native_values=(
            NativeQuantity(
                native_field_name="positioning_ratio",
                native_value=Decimal("1.1"),
            ),
        ),
        normalization_status=NormalizationStatus.NORMALIZED,
        lineage_state=LineageState.LINEAGE_COMPLETE,
        lineage=T1LineageRef(
            raw_projection_refs=(point.projection_ref,),
            acquisition_refs=(point.acquisition_ref,),
            evidence_blob_hashes=(point.blob_sha256,),
            code_version=generation.code_commit,
            config_version="cfg-1",
        ),
        quality=T1Quality(
            identity_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
            time_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
            semantic_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
            unit_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
            lineage_quality=QualityDimensionState.VERIFIED,
            source_integrity_quality=QualityDimensionState.VERIFIED,
            coverage_quality=QualityDimensionState.VERIFIED,
            replay_quality=QualityDimensionState.UNKNOWN,
        ),
        quality_flags=(NormalizationQualityFlag.LINEAGE_COMPLETE,),
        versions=T1VersionContext(
            identity_registry_version=generation.identity_registry_version,
            contract_terms_version="terms-v1",
            semantic_registry_version=generation.semantic_registry_version,
            methodology_registry_version=generation.methodology_registry_version,
            time_semantics_version=generation.time_semantics_version,
        ),
    )
    values.update(overrides)
    return T1BaseEnvelope(**values)  # type: ignore[arg-type]


@pytest.fixture()
def wave2(tmp_path: Path) -> SimpleNamespace:
    """The Wave 2 support surface, as one namespace (real storage under tmp)."""
    def new_chain(name: str) -> EvidenceChain:
        return EvidenceChain(tmp_path / name)

    chain = new_chain("t0-evidence")
    return SimpleNamespace(
        chain=chain,
        new_chain=new_chain,
        envelope=wave2_envelope,
        generation=wave2_generation,
        AT=AT,
        CUTOFF=CUTOFF,
        SensorFamily=SensorFamily,
        NormalizationStatus=NormalizationStatus,
        RevisionState=RevisionState,
        LineageState=LineageState,
        coverage=CoverageState,
    )
