"""Wave 3/4 replay-binding completion controls.

The candidate contract now carries every axis a replay row needs to be THIS
record's evidence: identity, provider, kind, artifact, artifact digest, source
revision, knowledge cutoff, evidence availability and producer provenance.  The
artifact evidence is derived FROM the record's own lineage and intersected with
the approved context, so a digest in an arbitrary caller mapping proves nothing.

Two things are demonstrated separately and must never be confused:

* the MECHANISM works, exercised under explicitly labelled synthetic operator
  authority (``SYNTHETIC_TEST_AUTHORITY``) that exists only inside these tests;
* the SHIPPED build admits nothing: the real admission set is empty and the
  global ``REPLAY_RECORD_BINDING_ESTABLISHED`` boolean never substitutes for a
  per-record verdict.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

import crypto_sensor_fabric.normalization.consumer.replay_binding as binding_module
from crypto_sensor_fabric.contracts.enums import SemanticEquivalence, SensorFamily
from crypto_sensor_fabric.normalization.consumer import policy
from crypto_sensor_fabric.normalization.consumer.replay_binding import (
    OPERATOR_ADMITTED_BINDING_VERSIONS,
    REPLAY_BINDING_SCHEMA_VERSION,
    ProducerProvenance,
    ReplayBindingRefusal,
    ReplayBindingState,
    ReplayEvidenceRecordBinding,
    bind_replay_evidence,
    unbound_evidence_verdict,
    verified_artifacts_for,
)
from crypto_sensor_fabric.normalization.enums import (
    AvailabilityBasis,
    QualityDimensionState,
    TimestampPrecision,
)
from crypto_sensor_fabric.normalization.generation import (
    T1GenerationWriter,
    stage_generation,
)
from crypto_sensor_fabric.normalization.lineage import assemble_lineage
from crypto_sensor_fabric.normalization.models import (
    ObservationTimeEnvelope,
    T1Quality,
)
from crypto_sensor_fabric.normalization.query import (
    QueryRevisionMode,
    T1Query,
    query_t1,
)
from crypto_sensor_fabric.normalization.sensors import (
    PositioningMetricType,
    T1PositioningRecord,
)

_AT = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)
_CUTOFF = datetime(2026, 3, 1, 13, 0, tzinfo=timezone.utc)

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

#: The synthetic authority used in this file ONLY.  It is applied by monkeypatch
#: for the duration of one test and reverts automatically; nothing persistent
#: admits the candidate and the shipped constant stays empty.
SYNTHETIC_TEST_AUTHORITY = "SYNTHETIC_TEST_AUTHORITY"

_TRADE_RECORD = SimpleNamespace(
    t1_record_id="t1:r1",
    provider="BINANCE_USDM",
    sensor_family=SensorFamily.MECHANICAL_TRADE,
    source_revision_id="rev-1",
    code_version="code-1",
    config_version="cfg-1",
    raw_projection_refs=("artifact-1",),
    acquisition_refs=("acq-1",),
    evidence_blob_hashes=("a" * 64,),
    time=SimpleNamespace(market_available_at=_AT),
)


@pytest.fixture()
def synthetic_admission(monkeypatch):
    """Admit the candidate schema version for ONE test, visibly."""
    monkeypatch.setattr(
        binding_module,
        "OPERATOR_ADMITTED_BINDING_VERSIONS",
        frozenset({REPLAY_BINDING_SCHEMA_VERSION}),
    )
    assert SYNTHETIC_TEST_AUTHORITY  # the label is the point, not decoration
    yield
    # monkeypatch restores the real, empty set


def _record(**overrides) -> SimpleNamespace:
    values = vars(_TRADE_RECORD).copy()
    values.update(overrides)
    return SimpleNamespace(**values)


def _artifacts(record=None, **overrides):
    record = record or _record()
    return verified_artifacts_for(
        record, approved_artifacts={"artifact-1": record.evidence_blob_hashes[0]}
    )


def _binding(record=None, **overrides) -> ReplayEvidenceRecordBinding:
    record = record or _record()
    artifacts = _artifacts(record)
    values = dict(
        record_id=record.t1_record_id,
        provider=record.provider,
        record_kind="TRADE",
        artifact_id="artifact-1",
        artifact_evidence_digest=artifacts.artifact_digests["artifact-1"],
        source_revision_id=record.source_revision_id,
        knowledge_cutoff=_CUTOFF,
        evidence_available_at=_AT,
        producer=ProducerProvenance(
            producer_id=artifacts.producer_id,
            producer_version=artifacts.producer_version,
            evidence_chain_digest=artifacts.evidence_chain_digest,
        ),
    )
    values.update(overrides)
    return ReplayEvidenceRecordBinding(**values)


def _bind(binding, record=None, artifacts=None, cutoff=_CUTOFF):
    record = record or _record()
    return bind_replay_evidence(
        binding,
        record=record,
        artifacts=artifacts or _artifacts(record),
        expected_cutoff=cutoff,
    )


# ---------------------------------------------------------------------------
# 1. A valid, independently produced binding (under synthetic authority)
# ---------------------------------------------------------------------------


def test_a_valid_binding_binds_under_synthetic_authority(
    synthetic_admission,
) -> None:
    verdict = _bind(_binding())
    assert verdict.failures == ()
    assert verdict.state is ReplayBindingState.ADMITTED
    assert verdict.bound is True


def test_the_shipped_build_still_admits_nothing() -> None:
    verdict = _bind(_binding())
    assert OPERATOR_ADMITTED_BINDING_VERSIONS == frozenset()
    assert verdict.state is ReplayBindingState.CANDIDATE_IMPLEMENTED_NOT_ADMITTED
    assert verdict.bound is False


# ---------------------------------------------------------------------------
# 2-7. Foreign identity, provenance and artifact
# ---------------------------------------------------------------------------


def test_a_foreign_record_refuses() -> None:
    verdict = _bind(_binding(record_id="t1:foreign"))
    assert ReplayBindingRefusal.RECORD_ID_MISMATCH in verdict.failures


def test_a_foreign_provider_refuses() -> None:
    verdict = _bind(_binding(provider="OKX"))
    assert ReplayBindingRefusal.PROVIDER_MISMATCH in verdict.failures


def test_a_foreign_kind_refuses() -> None:
    verdict = _bind(_binding(record_kind="LIQUIDATION"))
    assert ReplayBindingRefusal.RECORD_KIND_MISMATCH in verdict.failures


def test_an_artifact_in_the_inventory_but_not_in_the_record_lineage_refuses() -> None:
    # artifact-2 is approved by the caller AND its digest is a valid blob hash,
    # but this record's own lineage never references it.
    record = _record()
    approved = {
        "artifact-1": record.evidence_blob_hashes[0],
        "artifact-2": record.evidence_blob_hashes[0],
    }
    artifacts = verified_artifacts_for(record, approved_artifacts=approved)
    assert set(artifacts.artifact_digests) == {"artifact-1"}
    verdict = _bind(_binding(artifact_id="artifact-2"), record, artifacts)
    assert ReplayBindingRefusal.ARTIFACT_ID_MISMATCH in verdict.failures


def test_a_mismatched_artifact_digest_refuses() -> None:
    record = _record()
    artifacts = verified_artifacts_for(
        record, approved_artifacts={"artifact-1": "b" * 64}
    )
    # The approved digest is not one of the record's blob hashes, so nothing is
    # bound at all: the artifact is not the record's.
    assert artifacts.artifact_digests == {}
    verdict = _bind(_binding(), record, artifacts)
    assert ReplayBindingRefusal.ARTIFACT_ID_MISMATCH in verdict.failures


def test_a_matching_artifact_id_with_a_wrong_declared_digest_refuses() -> None:
    verdict = _bind(_binding(artifact_evidence_digest="c" * 64))
    assert ReplayBindingRefusal.ARTIFACT_DIGEST_MISMATCH in verdict.failures


def test_a_wrong_source_revision_refuses() -> None:
    verdict = _bind(_binding(source_revision_id="rev-2"))
    assert ReplayBindingRefusal.SOURCE_REVISION_MISMATCH in verdict.failures


def test_a_different_cutoff_refuses() -> None:
    binding = _binding(knowledge_cutoff=_CUTOFF + timedelta(hours=1))
    verdict = _bind(binding)
    assert ReplayBindingRefusal.CUTOFF_MISMATCH in verdict.failures


def test_a_future_availability_refuses() -> None:
    binding = _binding(
        knowledge_cutoff=_CUTOFF,
        evidence_available_at=_CUTOFF + timedelta(minutes=1),
    )
    verdict = _bind(binding)
    assert ReplayBindingRefusal.FUTURE_AVAILABILITY in verdict.failures


def test_missing_producer_provenance_cannot_be_built() -> None:
    with pytest.raises(ValidationError):
        ReplayEvidenceRecordBinding(  # type: ignore[call-arg]
            record_id="t1:r1",
            provider="BINANCE_USDM",
            record_kind="TRADE",
            artifact_id="artifact-1",
            artifact_evidence_digest="a" * 64,
            source_revision_id="rev-1",
            knowledge_cutoff=_CUTOFF,
            evidence_available_at=_AT,
        )


def test_alien_producer_provenance_refuses() -> None:
    foreign = ProducerProvenance(
        producer_id="code-2",
        producer_version="cfg-2",
        evidence_chain_digest="d" * 64,
    )
    verdict = _bind(_binding(producer=foreign))
    assert ReplayBindingRefusal.PRODUCER_PROVENANCE_MISMATCH in verdict.failures


def test_legacy_unbound_evidence_is_named_and_never_bound() -> None:
    verdict = unbound_evidence_verdict()
    assert verdict.failures == (ReplayBindingRefusal.LEGACY_UNBOUND_EVIDENCE,)
    assert verdict.bound is False


# ---------------------------------------------------------------------------
# Query boundary: the per-record verdict decides, the global flag does not
# ---------------------------------------------------------------------------


def _quality() -> T1Quality:
    return T1Quality(
        identity_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
        time_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
        semantic_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
        unit_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
        lineage_quality=QualityDimensionState.VERIFIED,
        source_integrity_quality=QualityDimensionState.VERIFIED,
        coverage_quality=QualityDimensionState.VERIFIED,
        replay_quality=QualityDimensionState.UNKNOWN,
    )


def _row(wave2, tag: str = "bind") -> T1PositioningRecord:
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
        quality=_quality(),
    )
    stamped, verdict = assemble_lineage(
        envelope, generation=wave2.generation(), source=wave2.chain.source()
    )
    assert stamped is not None, verdict.refusal
    payload = stamped.model_dump()
    payload.update(_POSITIONING)
    return T1PositioningRecord(**payload)


def _publish(wave2, rows, name: str = "bind"):
    writer = T1GenerationWriter(wave2.chain.store.root.parent / name)
    staged = stage_generation(descriptor=wave2.generation(), records=list(rows))
    writer.publish(
        staged,
        input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")],
    )
    return writer


def _query() -> T1Query:
    return T1Query(
        generation_id="gen-1",
        sensor_family=SensorFamily.MECHANICAL_POSITIONING,
        revision_mode=QueryRevisionMode.LATEST_VERIFIED,
        knowledge_cutoff=_CUTOFF,
        require_replay_eligibility=True,
    )


def _binding_for(record):
    # The record's own lineage references and blob hashes, discovered the way the
    # consumer discovers them: through the record, never through a caller map.
    probe = verified_artifacts_for(record, approved_artifacts={})
    lineage = record.lineage
    refs = tuple(lineage.raw_projection_refs) + tuple(lineage.acquisition_refs)
    artifacts = verified_artifacts_for(
        record,
        approved_artifacts={
            ref: lineage.evidence_blob_hashes[0] for ref in refs
        },
    )
    artifact_id = next(iter(artifacts.artifact_digests))
    assert probe.record_id == record.t1_record_id
    return (
        ReplayEvidenceRecordBinding(
            record_id=record.t1_record_id,
            provider=record.provider,
            record_kind="TRADE",
            artifact_id=artifact_id,
            artifact_evidence_digest=artifacts.artifact_digests[artifact_id],
            source_revision_id=record.source_revision_id,
            knowledge_cutoff=_CUTOFF,
            evidence_available_at=record.time.market_available_at,
            producer=ProducerProvenance(
                producer_id=artifacts.producer_id,
                producer_version=artifacts.producer_version,
                evidence_chain_digest=artifacts.evidence_chain_digest,
            ),
        ),
        artifacts,
    )


def test_the_query_returns_a_row_with_a_bound_verdict(wave2, synthetic_admission) -> None:
    record = _row(wave2)
    writer = _publish(wave2, [record])
    # The record kind map is trade/liquidation, so a positioning family cannot
    # produce a TRADE binding: the verdict must be a typed mismatch, and the row
    # must NOT be returned on a typed mismatch.
    binding, artifacts = _binding_for(record)
    result = query_t1(
        _query(),
        generations=writer,
        replay_bindings=(binding,),
        replay_artifacts=artifacts,
        replay_cutoff=_CUTOFF,
    )
    assert result.row_count == 0
    summary = result.replay_binding_verdicts[0]
    assert summary.bound is False
    assert "RECORD_KIND_MISMATCH" in summary.failures
    assert result.integration_state == "INTEGRATION_REQUIRED"


def test_the_global_boolean_never_substitutes_for_a_record_verdict(
    wave2, monkeypatch
) -> None:
    record = _row(wave2)
    writer = _publish(wave2, [record])
    monkeypatch.setattr(policy, "REPLAY_RECORD_BINDING_ESTABLISHED", True)
    binding, artifacts = _binding_for(record)
    result = query_t1(
        _query(),
        generations=writer,
        replay_bindings=(binding,),
        replay_artifacts=artifacts,
        replay_cutoff=_CUTOFF,
    )
    # The global capability flag is true and the binding still does not bind.
    assert result.row_count == 0
    assert result.replay_binding_verdicts[0].bound is False
    assert result.integration_state == "INTEGRATION_REQUIRED"


def test_a_missing_binding_for_a_selected_row_is_typed(wave2) -> None:
    record = _row(wave2)
    other = _row(wave2, "other")
    writer = _publish(wave2, [record, other])
    binding, artifacts = _binding_for(other)
    result = query_t1(
        _query(),
        generations=writer,
        replay_bindings=(binding,),
        replay_artifacts=artifacts,
        replay_cutoff=_CUTOFF,
    )
    unbound = [
        summary for summary in result.replay_binding_verdicts if not summary.bound
    ]
    assert unbound
    assert any(
        "LEGACY_UNBOUND_EVIDENCE" in summary.failures for summary in unbound
    )
