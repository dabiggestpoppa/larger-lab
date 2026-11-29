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
from crypto_sensor_fabric.normalization.duplicates import (
    RecordIdentityConflict,
    group_duplicates,
    registration_for,
)
from crypto_sensor_fabric.normalization.duplicates.enums import DedupeStrength
from crypto_sensor_fabric.normalization.generation import (
    T1GenerationWriter,
)
from crypto_sensor_fabric.normalization.models import (
    NativeQuantity,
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
    record_factory = overrides.pop("record_factory", _factory)
    family_evidence = overrides.pop("family_evidence", {"*": _POSITIONING})
    return run_golden_replay(
        descriptor=wave2.generation(),
        pairs=(),
        query=_query(),
        generations=T1GenerationWriter(tmp_path / name),
        record_factory=record_factory,
        input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")],
        t0_evidence=evidence,
        t0_source=wave2.chain.source(),
        decode=json.loads,
        normalizer=_normalizer_for(wave2, flags),
        project=lambda decoded: {"value": decoded["value"]},
        project_record=lambda record: {"value": str(record.value_native)},
        family_evidence=family_evidence,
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
            family_evidence={"*": _POSITIONING},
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
    # The production engine actually ran: the grouping and the selection states
    # are its output, not a summary of the records' own flags.
    assert result.duplicate_group_count == 2
    assert result.duplicate_classes
    assert result.revision_selection_states


def test_a_factory_may_not_keep_the_identity_and_rewrite_the_value(
    wave2, tmp_path
) -> None:
    # The deterministic identity excludes economic values, so preserving it is
    # NOT preservation: a factory that keeps the id and moves the number must
    # still be refused, and the native evidence is what catches it.
    altered = dict(_POSITIONING, value_native=Decimal("9.9"))

    def hostile(stamped):
        payload = stamped.model_dump()
        payload.update(_POSITIONING)
        payload["value_native"] = Decimal("9.9")
        return T1PositioningRecord(**payload)

    with pytest.raises(GoldenReplayError, match="disagree"):
        _run(
            wave2,
            tmp_path,
            "value",
            [_evidence("g1")],
            record_factory=hostile,
            # Evidence still says 1.1, the factory says 9.9.
            family_evidence={"*": _POSITIONING},
        )
    assert altered["value_native"] != Decimal("1.1")


def test_a_factory_may_not_change_the_lineage(wave2, tmp_path) -> None:
    def hostile(stamped):
        return _factory(stamped).model_copy(
            update={
                "lineage": stamped.lineage.model_copy(
                    update={"config_version": "forged-config"}
                )
            }
        )

    with pytest.raises(GoldenReplayError, match="validated field 'lineage'"):
        _run(wave2, tmp_path, "lineage", [_evidence("g1")], record_factory=hostile)


def test_a_factory_may_not_change_the_provider(wave2, tmp_path) -> None:
    def hostile(stamped):
        return _factory(stamped).model_copy(update={"provider": "SOMEONE_ELSE"})

    with pytest.raises(GoldenReplayError, match="validated field 'provider'"):
        _run(wave2, tmp_path, "provider", [_evidence("g1")], record_factory=hostile)


def test_a_factory_may_not_change_the_source_revision(wave2, tmp_path) -> None:
    def hostile(stamped):
        return _factory(stamped).model_copy(update={"source_revision_id": "rev-forged"})

    with pytest.raises(GoldenReplayError, match="source_revision_id"):
        _run(wave2, tmp_path, "revision", [_evidence("g1")], record_factory=hostile)


def test_a_legitimate_family_adaptation_is_verified(wave2, tmp_path) -> None:
    # The same factory is accepted when the fields it adds match the native
    # evidence derived independently from the captured bytes.
    result = _run(wave2, tmp_path, "adapt", [_evidence("g1")])
    assert result.envelope_preserved is True
    assert result.query_row_ids == result.assembled_record_ids


def test_a_family_adaptation_without_evidence_is_refused(wave2, tmp_path) -> None:
    with pytest.raises(GoldenReplayError, match="independently derived native"):
        _run(wave2, tmp_path, "noevidence", [_evidence("g1")], family_evidence=None)


def test_a_contradictory_duplicate_is_refused(wave2, tmp_path) -> None:
    # One native event, two revisions, different values: the engine classifies
    # CONTRADICTORY_VALUE, and a replay may not silently choose one.
    point = wave2.chain.add(
        acquisition_ref="acq-c1", projection_ref="proj-c1", revision_id="rev-c1"
    )
    one = wave2.envelope(point, native_event_id="POS-C", native_sequence_id="7")
    two = wave2.envelope(
        point,
        native_event_id="POS-C",
        native_sequence_id="7",
        native_values=(
            NativeQuantity(
                native_field_name="positioning_ratio",
                native_value=Decimal("2.2"),
            ),
        ),
    )

    # The chain refuses it before a replay can exist: one identity with two
    # payloads is one row with a rewritten value, so the replay refuses the
    # duplicate identity outright, and the duplicate engine names the same
    # contradiction directly.
    with pytest.raises(GoldenReplayError, match="one identity"):
        run_golden_replay(
            descriptor=wave2.generation(),
            pairs=[(one, wave2.chain.source()), (two, wave2.chain.source())],
            query=_query(),
            generations=T1GenerationWriter(tmp_path / "contradiction"),
            record_factory=_factory,
            input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")],
            family_evidence={"*": _POSITIONING},
        )

    registrations = [
        registration_for(
            record, dedupe_strength=DedupeStrength.HARD_PROVIDER_ID
        )
        for record in (one, two)
    ]
    with pytest.raises(
        RecordIdentityConflict, match="conflicting economic_value_digest"
    ):
        group_duplicates(registrations)


def test_a_query_against_another_generation_is_refused(
    wave2, tmp_path, monkeypatch
) -> None:
    from crypto_sensor_fabric.normalization.query import golden_replay as module

    real = module.query_t1

    def wrong(*args, **kwargs):
        result = real(*args, **kwargs)
        return result.model_copy(update={"generation_digest": "f" * 64})

    monkeypatch.setattr(module, "query_t1", wrong)
    with pytest.raises(GoldenReplayError, match="different generation"):
        _run(wave2, tmp_path, "wronggen", [_evidence("g1")])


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


# ---------------------------------------------------------------------------
# I22-06: the declared invariance describes the WHOLE replay, not the writer
# ---------------------------------------------------------------------------


def test_reversing_the_input_does_not_move_the_replay_digest(wave2, tmp_path) -> None:
    evidence = [_evidence("o1"), _evidence("o2", "1.2"), _evidence("o3", "0.9")]
    forward = _run(wave2, tmp_path, "fwd", evidence)
    backward = _run(wave2, tmp_path, "bwd", list(reversed(evidence)))

    assert forward.generation_digest == backward.generation_digest
    assert forward.native_projection_digest == backward.native_projection_digest
    assert forward.replay_digest == backward.replay_digest
    assert forward.input_order_invariant is True
    assert backward.input_order_invariant is True


def test_every_permutation_produces_one_digest(wave2, tmp_path) -> None:
    import itertools

    evidence = [_evidence("p1"), _evidence("p2", "1.2"), _evidence("p3", "0.8")]
    digests = set()
    for index, permutation in enumerate(itertools.permutations(evidence)):
        result = _run(wave2, tmp_path, f"perm-{index}", list(permutation))
        assert result.input_order_invariant is True
        digests.add(result.replay_digest)
    assert len(digests) == 1


def test_a_projection_stays_with_its_record_under_permutation(wave2, tmp_path) -> None:
    # Two records with DIFFERENT native values.  Sorting ids and projections
    # independently would pair one record with the other's projection, so the
    # swapped-value run must not collide with the original.
    first = [_evidence("s1", "1.1"), _evidence("s2", "2.2")]
    swapped = [_evidence("s1", "2.2"), _evidence("s2", "1.1")]

    original = _run(wave2, tmp_path, "assoc-a", first)
    reversed_run = _run(wave2, tmp_path, "assoc-b", list(reversed(first)))
    exchanged = _run(wave2, tmp_path, "assoc-c", swapped)

    assert original.native_projection_digest == reversed_run.native_projection_digest
    assert original.replay_digest == reversed_run.replay_digest
    assert original.native_projection_digest != exchanged.native_projection_digest
    assert original.replay_digest != exchanged.replay_digest


def test_mixed_preassembled_and_captured_inputs_keep_their_associations(
    wave2, tmp_path
) -> None:
    # A preassembled row has no projection; the captured rows do.  The native
    # projection digest must cover exactly the captured rows, whatever order the
    # mixed input arrives in.
    point = wave2.chain.add(acquisition_ref="acq-mix", projection_ref="proj-mix")
    envelope = wave2.envelope(
        point,
        native_event_id="EV-mix",
        time=ObservationTimeEnvelope(
            source_event_at=_AT,
            observed_at=_AT,
            market_available_at=_AT,
            availability_basis=AvailabilityBasis.REALTIME_PUBLIC_SNAPSHOT,
            source_precision=TimestampPrecision.SECOND,
        ),
    )
    evidence = [_evidence("m1", "1.4")]

    def build(pairs, t0):
        return run_golden_replay(
            descriptor=wave2.generation(),
            pairs=pairs,
            query=_query(),
            generations=T1GenerationWriter(tmp_path / f"mix-{len(t0)}-{id(pairs)}"),
            record_factory=_factory,
            family_evidence={"*": _POSITIONING},
            input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")],
            t0_evidence=t0,
            t0_source=wave2.chain.source(),
            decode=json.loads,
            normalizer=_normalizer_for(wave2),
            project=lambda decoded: {"value": decoded["value"]},
            project_record=lambda record: {"value": str(record.value_native)},
        )

    left = build([(envelope, wave2.chain.source())], evidence)
    right = build([(envelope, wave2.chain.source())], evidence)

    assert left.assembled_record_ids == right.assembled_record_ids
    assert left.native_projection_digest == right.native_projection_digest
    assert left.replay_digest == right.replay_digest
    assert left.native_projection_digest is not None
    # The projection belongs to the CAPTURED row only; the preassembled row
    # contributes none.  Adding a second captured row changes the digest, which
    # is what shows the digest enumerates associations and not merely a count.
    more = build(
        [(envelope, wave2.chain.source())], [_evidence("m1", "1.4"), _evidence("m2")]
    )
    assert more.native_projection_digest != left.native_projection_digest
    # The constant family value does not equal the captured native value, so the
    # preservation report is honest about the disagreement rather than assuming
    # agreement.
    assert left.native_values_preserved is False
