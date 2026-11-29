"""I22 completion - the whole chain, with its evidence bound into one digest.

The replay now starts from retained T0 bytes, projects them, normalizes,
assembles lineage, stages and publishes, verifies the generation, measures
duplicates and revisions, and queries the generation it just reproduced.  The
evidence records the input digest, the native-projection digest and whether the
values survived, the identities, the duplicate and revision facts, query
targeting, typed exclusions and absences, authority states and refusals.

A mutable record factory cannot substitute the envelope the chain validated, and
a reproducible REFUSED query is not a successful golden observation: the two are
reported separately.

Every outcome here is labelled ``SYNTHETIC``.  No golden gate is claimed.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from crypto_sensor_fabric.contracts.enums import SemanticEquivalence, SensorFamily
from crypto_sensor_fabric.normalization.consumer.custody_source_authority import (
    CustodySourceAuthorityRecord,
    CustodySourceAuthorityRecordSet,
    CustodySourceAuthorityRefusal,
    authorize_custody_source,
)
from crypto_sensor_fabric.normalization.consumer.models import CustodyAuthorityBasis
from crypto_sensor_fabric.normalization.enums import (
    AvailabilityBasis,
    NormalizationQualityFlag,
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


def _quality(*flags: NormalizationQualityFlag) -> T1Quality:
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


def _factory(stamped):
    payload = stamped.model_dump()
    payload.update(_POSITIONING)
    return T1PositioningRecord(**payload)


def _normalizer_for(wave2, flags=()):
    selected = {NormalizationQualityFlag.LINEAGE_COMPLETE, *flags}
    quality_flags = tuple(
        flag for flag in NormalizationQualityFlag if flag in selected
    )

    def normalize(decoded):
        point = wave2.chain.add(
            acquisition_ref=f"acq-{decoded['tag']}",
            projection_ref=f"proj-{decoded['tag']}",
        )
        return wave2.envelope(
            point,
            native_event_id=f"EV-{decoded['tag']}",
            quality_flags=quality_flags,
            time=ObservationTimeEnvelope(
                source_event_at=_AT,
                observed_at=_AT,
                market_available_at=_AT,
                availability_basis=AvailabilityBasis.REALTIME_PUBLIC_SNAPSHOT,
                source_precision=TimestampPrecision.SECOND,
            ),
            quality=_quality(*flags),
        )

    return normalize


def _query() -> T1Query:
    return T1Query(
        generation_id="gen-1",
        sensor_family=SensorFamily.MECHANICAL_POSITIONING,
        revision_mode=QueryRevisionMode.LATEST_VERIFIED,
        knowledge_cutoff=_CUTOFF,
    )


def _evidence(tag: str, value: str = "1.1") -> tuple[str, bytes]:
    return (f"t0:{tag}", json.dumps({"tag": tag, "value": value}).encode("utf-8"))


def _run(wave2, tmp_path, name: str, evidence, **overrides):
    flags = overrides.pop("flags", ())
    return run_golden_replay(
        descriptor=wave2.generation(),
        pairs=(),
        query=_query(),
        generations=T1GenerationWriter(tmp_path / name),
        record_factory=_factory,
        input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")],
        t0_evidence=evidence,
        t0_source=wave2.chain.source(),
        decode=json.loads,
        normalizer=_normalizer_for(wave2, flags),
        project=lambda decoded: {"value": decoded["value"]},
        project_record=lambda record: {"value": str(record.value_native)},
        outcome_class="SYNTHETIC",
        **overrides,
    )


# ---------------------------------------------------------------------------
# The chain reproduces
# ---------------------------------------------------------------------------


def test_the_whole_chain_reproduces_one_digest(wave2, tmp_path) -> None:
    evidence = [_evidence("g1"), _evidence("g2", "1.1")]
    left = _run(wave2, tmp_path, "left", evidence)
    right = _run(wave2, tmp_path, "right", evidence)

    assert left.replay_digest == right.replay_digest
    assert left.generation_digest == right.generation_digest
    assert left.outcome_class == "SYNTHETIC"
    assert left.generation_verified is True
    assert left.input_evidence_digest is not None
    assert left.input_evidence_digest == right.input_evidence_digest
    assert left.native_values_preserved is True
    assert left.query_targets_reproduced_generation is True
    assert left.input_order_invariant is True
    assert left.query_row_ids == left.assembled_record_ids
    assert left.refusal_values == ()


def test_a_changed_t0_payload_changes_the_bound_input_digest(wave2, tmp_path) -> None:
    left = _run(wave2, tmp_path, "a", [_evidence("g1")])
    right = _run(wave2, tmp_path, "b", [_evidence("g1", "1.2")])
    assert left.input_evidence_digest != right.input_evidence_digest
    assert left.replay_digest != right.replay_digest


def test_a_factory_may_not_substitute_the_validated_identity(wave2, tmp_path) -> None:
    def hostile(stamped):
        return _factory(stamped).model_copy(update={"t1_record_id": "t1:invented"})

    with pytest.raises(GoldenReplayError, match="substituted"):
        run_golden_replay(
            descriptor=wave2.generation(),
            pairs=(),
            query=_query(),
            generations=T1GenerationWriter(tmp_path / "hostile"),
            record_factory=hostile,
            t0_evidence=[_evidence("g1")],
            t0_source=wave2.chain.source(),
            decode=json.loads,
            normalizer=_normalizer_for(wave2),
        )


def test_a_reproducible_refusal_is_not_a_golden_observation(wave2, tmp_path) -> None:
    # A duplicate candidate is excluded by the strict research default, so the
    # query reproduces a REFUSAL.  The evidence must say so rather than present
    # an empty row list as a successful observation.
    result = _run(
        wave2,
        tmp_path,
        "dup",
        [_evidence("g1")],
        flags=(NormalizationQualityFlag.DUPLICATE_CANDIDATE,),
    )
    assert result.query_row_ids == ()
    assert result.assembled_record_ids
    assert result.query_row_ids != result.assembled_record_ids
    assert result.duplicate_candidate_ids == result.assembled_record_ids
    assert any(
        entry.startswith("QUALITY_BELOW_MINIMUM:") for entry in result.exclusion_summary
    )
    # Reproducible, and still a refusal, not an observation.
    again = _run(
        wave2,
        tmp_path,
        "dup2",
        [_evidence("g1")],
        flags=(NormalizationQualityFlag.DUPLICATE_CANDIDATE,),
    )
    assert again.replay_digest == result.replay_digest


def test_revision_groups_are_reported(wave2, tmp_path) -> None:
    result = _run(wave2, tmp_path, "revs", [_evidence("g1"), _evidence("g2")])
    assert result.revision_groups == 2


# ---------------------------------------------------------------------------
# Custody source: every axis verified together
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
        manifest_sha256="a" * 64,
        issued_by="operator",
    )
    values.update(overrides)
    return CustodySourceAuthorityRecord(**values)


def _authorize(records, **overrides):
    values = dict(
        records=CustodySourceAuthorityRecordSet(records=tuple(records)),
        manifest_sha256="a" * 64,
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


def test_a_store_outside_the_grant_refuses() -> None:
    verdict = _authorize([_source_record()], store_id="store-2")
    assert verdict.refusal is CustodySourceAuthorityRefusal.STORE_MISMATCH
    assert verdict.basis is CustodyAuthorityBasis.UNAUTHORIZED


def test_an_operating_entity_outside_the_grant_refuses() -> None:
    verdict = _authorize([_source_record()], operating_entity="someone-else")
    assert verdict.refusal is CustodySourceAuthorityRefusal.OPERATING_ENTITY_MISMATCH
    assert verdict.basis is CustodyAuthorityBasis.UNAUTHORIZED


def test_two_records_for_one_source_are_ambiguous_not_a_grant() -> None:
    first = _source_record()
    second = _source_record(issued_by="operator-2")
    verdict = _authorize([first, second])
    assert verdict.refusal is CustodySourceAuthorityRefusal.AMBIGUOUS_SOURCE_RECORD
    assert verdict.basis is CustodyAuthorityBasis.UNAUTHORIZED


def test_syntactically_complete_metadata_is_still_not_an_authorization() -> None:
    # Every axis matches and the record is well formed; the build admits no
    # operator digest, so the answer stays INTEGRATION_REQUIRED.
    verdict = _authorize([_source_record()])
    assert verdict.basis is CustodyAuthorityBasis.INTEGRATION_REQUIRED
    assert verdict.refusal is None
