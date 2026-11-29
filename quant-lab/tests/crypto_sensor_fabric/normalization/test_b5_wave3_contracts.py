"""Wave 3 candidate contracts: replay binding, custody source, golden replay.

These tests exercise MECHANISMS, not authority.  Every positive that would need
an operator act is asserted to stay unadmitted: the replay binding reports
``CANDIDATE_IMPLEMENTED_NOT_ADMITTED`` and the custody-source checker reports
``INTEGRATION_REQUIRED``.  A test that turned either into a grant would be
inventing the approval the mission forbids.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from crypto_sensor_fabric.contracts.enums import SemanticEquivalence, SensorFamily
from crypto_sensor_fabric.normalization.consumer.custody_authority import (
    SUPPORTED_RECORD_KINDS,
)
from crypto_sensor_fabric.normalization.consumer.custody_source_authority import (
    ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS,
    CustodySourceAuthorityRecord,
    CustodySourceAuthorityRecordSet,
    CustodySourceAuthorityRefusal,
    authorize_custody_source,
)
from crypto_sensor_fabric.normalization.consumer.models import (
    CustodyAuthorityBasis,
)
from crypto_sensor_fabric.normalization.consumer.replay_binding import (
    OPERATOR_ADMITTED_BINDING_VERSIONS,
    ProducerProvenance,
    ReplayBindingRefusal,
    ReplayBindingState,
    ReplayEvidenceRecordBinding,
    VerifiedArtifactEvidence,
    bind_replay_evidence,
)
from crypto_sensor_fabric.normalization.enums import (
    AvailabilityBasis,
    LineageState,
    NormalizationQualityFlag,
    NormalizationStatus,
    QualityDimensionState,
    TimestampPrecision,
)
from crypto_sensor_fabric.normalization.generation import T1GenerationWriter
from crypto_sensor_fabric.normalization.lineage import assemble_lineage
from crypto_sensor_fabric.normalization.models import (
    ObservationTimeEnvelope,
    T1Quality,
)
from crypto_sensor_fabric.normalization.query import QueryRevisionMode, T1Query
from crypto_sensor_fabric.normalization.query.golden_replay import (
    GoldenReplayError,
    run_golden_replay,
)
from crypto_sensor_fabric.normalization.sensors import (
    PositioningMetricType,
    T1PositioningRecord,
)
from crypto_sensor_fabric.storage import CoverageState

_AT = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)
_CUTOFF = datetime(2026, 3, 1, 13, 0, tzinfo=timezone.utc)
_DIGEST = "a" * 64

_POSITIONING = dict(
    positioning_metric_type=PositioningMetricType.ACCOUNT_LONG_SHORT_RATIO,
    numerator_definition="LONG_ACCOUNTS",
    denominator_definition="SHORT_ACCOUNTS",
    population_scope="ALL_ACCOUNTS",
    population_size=None,
    value_native=Decimal("1.1"),
    value_unit="RATIO",
    provider_metric_name=None,
    provider_methodology_ref=None,
    canonical_metric_family=None,
    semantic_equivalence=SemanticEquivalence.NORMALIZABLE_COMPARABLE,
)


_CHAIN = hashlib.sha256(_DIGEST.encode("utf-8")).hexdigest()


def _record(
    *,
    tag: str = "r1",
    provider: str = "BINANCE_USDM",
    revision: str = "rev-1",
) -> SimpleNamespace:
    return SimpleNamespace(
        t1_record_id=f"t1:{tag}",
        provider=provider,
        sensor_family=SensorFamily.MECHANICAL_TRADE,
        source_revision_id=revision,
        code_version="code-1",
        config_version="cfg-1",
        raw_projection_refs=("artifact-1",),
        acquisition_refs=("acq-1",),
        evidence_blob_hashes=(_DIGEST,),
        time=SimpleNamespace(market_available_at=_AT),
    )


def _artifacts(
    *, digest: str = _DIGEST, record_id: str = "t1:r1", revision: str = "rev-1"
) -> VerifiedArtifactEvidence:
    return VerifiedArtifactEvidence(
        record_id=record_id,
        source_revision_id=revision,
        producer_id="code-1",
        producer_version="cfg-1",
        evidence_chain_digest=_CHAIN,
        artifact_digests={"artifact-1": digest},
    )


def _binding(**overrides) -> ReplayEvidenceRecordBinding:
    values = dict(
        record_id="t1:r1",
        provider="BINANCE_USDM",
        record_kind="TRADE",
        artifact_id="artifact-1",
        artifact_evidence_digest=_DIGEST,
        source_revision_id="rev-1",
        knowledge_cutoff=_CUTOFF,
        evidence_available_at=_AT,
        producer=ProducerProvenance(
            producer_id="code-1",
            producer_version="cfg-1",
            evidence_chain_digest=_CHAIN,
        ),
    )
    values.update(overrides)
    return ReplayEvidenceRecordBinding(**values)


# ---------------------------------------------------------------------------
# A - REPLAY_EVIDENCE_RECORD_BINDING_V1
# ---------------------------------------------------------------------------


def test_a_binding_that_matches_every_axis_has_no_failures() -> None:
    verdict = bind_replay_evidence(
        _binding(),
        record=_record(),
        artifacts=_artifacts(),
        expected_cutoff=_CUTOFF,
    )
    assert verdict.failures == ()


def test_a_binding_is_never_admitted_without_the_operator() -> None:
    verdict = bind_replay_evidence(
        _binding(),
        record=_record(),
        artifacts=_artifacts(),
        expected_cutoff=_CUTOFF,
    )
    assert OPERATOR_ADMITTED_BINDING_VERSIONS == frozenset()
    assert verdict.state is ReplayBindingState.CANDIDATE_IMPLEMENTED_NOT_ADMITTED
    assert verdict.bound is False


def test_a_row_copied_from_another_record_refuses() -> None:
    verdict = bind_replay_evidence(
        _binding(record_id="t1:other"),
        record=_record(),
        artifacts=_artifacts(),
        expected_cutoff=_CUTOFF,
    )
    assert ReplayBindingRefusal.RECORD_ID_MISMATCH in verdict.failures


def test_the_same_record_under_another_provider_refuses() -> None:
    verdict = bind_replay_evidence(
        _binding(provider="OKX"),
        record=_record(),
        artifacts=_artifacts(),
        expected_cutoff=_CUTOFF,
    )
    assert ReplayBindingRefusal.PROVIDER_MISMATCH in verdict.failures


def test_the_same_artifact_under_another_kind_refuses() -> None:
    verdict = bind_replay_evidence(
        _binding(record_kind="LIQUIDATION"),
        record=_record(),
        artifacts=_artifacts(),
        expected_cutoff=_CUTOFF,
    )
    assert ReplayBindingRefusal.RECORD_KIND_MISMATCH in verdict.failures


def test_a_row_from_another_artifact_refuses() -> None:
    verdict = bind_replay_evidence(
        _binding(artifact_id="artifact-2"),
        record=_record(),
        artifacts=_artifacts(),
        expected_cutoff=_CUTOFF,
    )
    assert ReplayBindingRefusal.ARTIFACT_ID_MISMATCH in verdict.failures


def test_a_matching_id_with_a_wrong_artifact_digest_refuses() -> None:
    verdict = bind_replay_evidence(
        _binding(),
        record=_record(),
        artifacts=_artifacts(digest="b" * 64),
        expected_cutoff=_CUTOFF,
    )
    assert ReplayBindingRefusal.ARTIFACT_DIGEST_MISMATCH in verdict.failures


def test_a_binding_missing_a_field_cannot_be_built() -> None:
    with pytest.raises(ValidationError):
        ReplayEvidenceRecordBinding(  # type: ignore[call-arg]
            record_id="t1:r1",
            record_kind="TRADE",
            artifact_id="artifact-1",
            artifact_evidence_digest=_DIGEST,
        )


def test_a_wildcard_kind_cannot_be_built() -> None:
    with pytest.raises(ValidationError, match="record_kind"):
        _binding(record_kind="ANY")


# ---------------------------------------------------------------------------
# B - OPERATOR_CUSTODY_SOURCE_AUTHORITY_RECORD_V1
# ---------------------------------------------------------------------------


def _source_record(**overrides) -> CustodySourceAuthorityRecord:
    values = dict(
        source_id="source-1",
        store_id="store-1",
        operating_entity="operator-entity",
        record_kinds=("TRADE",),
        providers=("BINANCE_USDM",),
        valid_from=_AT,
        valid_until=None,
        manifest_sha256=_DIGEST,
        issued_by="operator",
    )
    values.update(overrides)
    return CustodySourceAuthorityRecord(**values)


def _authorize(records, **overrides):
    values = dict(
        records=CustodySourceAuthorityRecordSet(records=tuple(records)),
        manifest_sha256=_DIGEST,
        source_id="source-1",
        record_kind="TRADE",
        provider="BINANCE_USDM",
        store_id="store-1",
        operating_entity="operator-entity",
        knowledge_cutoff=_CUTOFF,
        identity_sha256="c" * 64,
        expected_identity_sha256="c" * 64,
    )
    values.update(overrides)
    return authorize_custody_source(**values)


def test_b_a_complete_source_record_still_cannot_authorize() -> None:
    verdict = _authorize([_source_record()])
    assert ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS == frozenset()
    assert verdict.basis is CustodyAuthorityBasis.INTEGRATION_REQUIRED
    assert verdict.refusal is None


def test_b_an_unlisted_source_refuses() -> None:
    verdict = _authorize([_source_record()], source_id="source-2")
    assert verdict.refusal is CustodySourceAuthorityRefusal.UNLISTED_SOURCE
    assert verdict.basis is CustodyAuthorityBasis.UNAUTHORIZED


def test_b_a_kind_outside_the_grant_refuses() -> None:
    verdict = _authorize([_source_record()], record_kind="LIQUIDATION")
    assert verdict.refusal is CustodySourceAuthorityRefusal.RECORD_KIND_NOT_GRANTED
    assert verdict.basis is CustodyAuthorityBasis.UNAUTHORIZED


def test_b_a_provider_outside_the_grant_refuses() -> None:
    verdict = _authorize([_source_record()], provider="OKX")
    assert verdict.refusal is CustodySourceAuthorityRefusal.PROVIDER_NOT_GRANTED
    assert verdict.basis is CustodyAuthorityBasis.UNAUTHORIZED


def test_b_a_revoked_record_refuses() -> None:
    verdict = _authorize([_source_record(revoked=True)])
    assert verdict.refusal is CustodySourceAuthorityRefusal.REVOKED
    assert verdict.basis is CustodyAuthorityBasis.UNAUTHORIZED


def test_b_an_expired_record_refuses() -> None:
    verdict = _authorize([_source_record(valid_until=_AT)])
    assert verdict.refusal is CustodySourceAuthorityRefusal.EXPIRED
    assert verdict.basis is CustodyAuthorityBasis.UNAUTHORIZED


def test_b_a_record_under_another_root_refuses() -> None:
    verdict = _authorize([_source_record(manifest_sha256="d" * 64)])
    assert verdict.refusal is CustodySourceAuthorityRefusal.MANIFEST_ROOT_MISMATCH
    assert verdict.basis is CustodyAuthorityBasis.UNAUTHORIZED


def test_b_an_identity_digest_disagreement_refuses() -> None:
    verdict = _authorize(
        [_source_record()], identity_sha256="e" * 64
    )
    assert verdict.refusal is CustodySourceAuthorityRefusal.IDENTITY_DIGEST_MISMATCH
    assert verdict.basis is CustodyAuthorityBasis.UNAUTHORIZED


def test_b_a_source_record_with_a_wildcard_kind_cannot_be_built() -> None:
    with pytest.raises(ValidationError):
        _source_record(record_kinds=("ANY",))
    assert set(SUPPORTED_RECORD_KINDS) == {"TRADE", "LIQUIDATION"}


# ---------------------------------------------------------------------------
# D - I22 offline golden replay
# ---------------------------------------------------------------------------


def _positioning(wave2, tag: str) -> T1PositioningRecord:
    point = wave2.chain.add(
        acquisition_ref=f"acq-{tag}", projection_ref=f"proj-{tag}"
    )
    envelope = wave2.envelope(
        point,
        native_event_id=f"EV-{tag}",
        time=ObservationTimeEnvelope(
            source_event_at=_AT,
            observed_at=_AT,
            market_available_at=_AT,
            availability_basis=AvailabilityBasis.REALTIME_PUBLIC_SNAPSHOT,
            source_precision=TimestampPrecision.SECOND,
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
    )
    stamped, verdict = assemble_lineage(
        envelope, generation=wave2.generation(), source=wave2.chain.source()
    )
    assert stamped is not None, verdict.refusal
    payload = stamped.model_dump()
    payload.update(_POSITIONING)
    return T1PositioningRecord(**payload)


def _query() -> T1Query:
    return T1Query(
        generation_id="gen-1",
        sensor_family=SensorFamily.MECHANICAL_POSITIONING,
        revision_mode=QueryRevisionMode.LATEST_VERIFIED,
        knowledge_cutoff=_CUTOFF,
    )


def _factory(stamped):
    payload = stamped.model_dump()
    payload.update(_POSITIONING)
    return T1PositioningRecord(**payload)


def test_d_two_offline_replays_produce_one_digest(wave2, tmp_path) -> None:
    # A raw envelope, not an assembled row: the replay must perform the assembly.
    point = wave2.chain.add(acquisition_ref="acq-g1", projection_ref="proj-g1")
    envelope = wave2.envelope(
        point,
        native_event_id="EV-g1",
        time=ObservationTimeEnvelope(
            source_event_at=_AT,
            observed_at=_AT,
            market_available_at=_AT,
            availability_basis=AvailabilityBasis.REALTIME_PUBLIC_SNAPSHOT,
            source_precision=TimestampPrecision.SECOND,
        ),
    )
    pairs = [(envelope, wave2.chain.source())]

    left = run_golden_replay(
        descriptor=wave2.generation(),
        pairs=pairs,
        query=_query(),
        generations=T1GenerationWriter(tmp_path / "left"),
        record_factory=_factory,
        family_evidence={"*": _POSITIONING},
        input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")],
    )
    right = run_golden_replay(
        descriptor=wave2.generation(),
        pairs=pairs,
        query=_query(),
        generations=T1GenerationWriter(tmp_path / "right"),
        record_factory=_factory,
        family_evidence={"*": _POSITIONING},
        input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")],
    )
    assert left.replay_digest == right.replay_digest
    assert left.generation_digest == right.generation_digest
    assert len(left.query_row_ids) == 1
    assert left.query_row_ids == left.assembled_record_ids
    assert left.refusal_values == ()


def test_d_a_tampered_chain_cannot_produce_a_golden_result(wave2, tmp_path) -> None:
    point = wave2.chain.add(acquisition_ref="acq-bad", projection_ref="proj-bad")
    envelope = wave2.envelope(point, native_event_id="EV-bad")
    tampered = envelope.model_copy(
        update={
            "lineage": envelope.lineage.model_copy(
                update={"evidence_blob_hashes": ("f" * 64,)}
            )
        }
    )
    with pytest.raises(GoldenReplayError):
        run_golden_replay(
            descriptor=wave2.generation(),
            pairs=[(tampered, wave2.chain.source())],
            query=_query(),
            generations=T1GenerationWriter(tmp_path / "bad"),
            record_factory=_factory,
        family_evidence={"*": _POSITIONING},
        )
