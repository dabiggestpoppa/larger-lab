"""SENSOR-B5-I16 (completion) - verified evidence resolution over Bloc 4.

Wave 1 proved the chain could be NAMED.  These tests prove it is RESOLVED: every
projection, acquisition, blob, digest, source revision, provider/venue/
instrument agreement and version identity is walked against real Bloc 4 storage
objects, and every refusal names the link that broke.

Each test maps to a frozen clause of ``bloc_05/05`` sections 2-4, ``bloc_05/06``
section 1 G6, and the Wave 2 mission section 4 control list.

Offline, deterministic, provider-import free.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from crypto_sensor_fabric.normalization.enums import (
    LineageState,
    NormalizationQualityFlag,
    NormalizationStatus,
)
from crypto_sensor_fabric.normalization.lineage import (
    LINEAGE_GATE_CLOSED,
    EvidenceState,
    LineageGateBlocker,
    LineageRefusal,
    LineageResolutionRefused,
    assemble_lineage,
    assert_generation_immutable,
    compute_record_identity,
    compute_t1_record_id,
    generation_fingerprint,
    lineage_completeness,
    lineage_gate_disposition,
    require_assembled_record,
    require_verified_lineage,
    resolve_lineage,
    structural_lineage_verdict,
    validate_evidence_digest,
)
from crypto_sensor_fabric.storage import (
    CoverageState,
    RevisionState,
    sha256_bytes,
)

_AT = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)


def _ids(*verdicts) -> set[str]:
    return {verdict.t1_record_id for verdict in verdicts if verdict.t1_record_id}


# ---------------------------------------------------------------------------
# Two states: structural presence is not verified resolution
# ---------------------------------------------------------------------------


def test_a_structural_verdict_is_not_a_verified_verdict(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(point)
    structural = structural_lineage_verdict(record, generation=wave2.generation())
    assert structural.structural_state is LineageState.LINEAGE_COMPLETE
    assert structural.evidence_state is EvidenceState.STRUCTURAL_ONLY
    assert structural.verified is False
    assert structural.t1_record_id is None
    assert structural.verified_blob_hashes == ()


def test_resolution_upgrades_the_same_record_to_verified(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(point)
    verdict = resolve_lineage(
        record, generation=wave2.generation(), source=wave2.chain.source()
    )
    assert verdict.evidence_state is EvidenceState.VERIFIED
    assert verdict.verified is True
    assert verdict.verified_blob_hashes == (point.blob_sha256,)


def test_a_structurally_broken_record_is_refused_before_resolution(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(point)
    lineage = record.lineage.model_copy(update={"acquisition_refs": ()})
    broken = record.model_copy(update={"lineage": lineage})
    verdict = structural_lineage_verdict(broken, generation=wave2.generation())
    assert verdict.evidence_state is EvidenceState.REFUSED
    assert verdict.refusal is LineageRefusal.STRUCTURALLY_INCOMPLETE
    assert lineage_completeness(broken) is LineageState.LINEAGE_BROKEN


# ---------------------------------------------------------------------------
# 05 section 4 - deterministic identity through the assembly path
# ---------------------------------------------------------------------------


def test_identical_inputs_produce_identical_identities(wave2) -> None:
    point = wave2.chain.add()
    first, first_verdict = assemble_lineage(
        wave2.envelope(point),
        generation=wave2.generation(),
        source=wave2.chain.source(),
    )
    second, second_verdict = assemble_lineage(
        wave2.envelope(point),
        generation=wave2.generation(),
        source=wave2.chain.source(),
    )
    assert first is not None and second is not None
    assert first.t1_record_id == second.t1_record_id
    assert first_verdict.t1_record_id == second_verdict.t1_record_id


def test_identity_is_stable_across_storage_location(wave2) -> None:
    """Same evidence bytes, different root: one identity (no host, no path)."""
    point = wave2.chain.add()
    second_chain = wave2.new_chain("other-store")
    second_point = second_chain.add()
    assert second_point.blob_sha256 == point.blob_sha256
    first, _ = assemble_lineage(
        wave2.envelope(point),
        generation=wave2.generation(),
        source=wave2.chain.source(),
    )
    second, _ = assemble_lineage(
        wave2.envelope(second_point),
        generation=wave2.generation(),
        source=second_chain.source(),
    )
    assert first is not None and second is not None
    assert first.t1_record_id == second.t1_record_id


def test_a_provider_change_does_not_collapse_the_identity(wave2) -> None:
    first_point = wave2.chain.add()
    second_point = wave2.chain.add(
        acquisition_ref="acq-2",
        projection_ref="proj-2",
        provider="COINALYZE",
    )
    first, _ = assemble_lineage(
        wave2.envelope(first_point),
        generation=wave2.generation(),
        source=wave2.chain.source(),
    )
    second, _ = assemble_lineage(
        wave2.envelope(
            second_point,
            provider="COINALYZE",
            contract_instance_id="CANON:BTCUSDT:PERP:LINEAR:1",
        ),
        generation=wave2.generation(),
        source=wave2.chain.source(),
    )
    assert first is not None and second is not None
    assert first.t1_record_id != second.t1_record_id


def test_a_venue_change_does_not_collapse_the_identity(wave2) -> None:
    first_point = wave2.chain.add()
    second_point = wave2.chain.add(
        acquisition_ref="acq-2", projection_ref="proj-2", venue="BYBIT"
    )
    first = compute_t1_record_id(
        compute_record_identity(wave2.envelope(first_point), generation_id="gen-1")
    )
    second = compute_t1_record_id(
        compute_record_identity(
            wave2.envelope(second_point, venue="BYBIT"), generation_id="gen-1"
        )
    )
    assert first != second


def test_native_identity_and_sequence_stay_distinguishable(wave2) -> None:
    point = wave2.chain.add()
    base = compute_t1_record_id(
        compute_record_identity(wave2.envelope(point), generation_id="gen-1")
    )
    other_event = compute_t1_record_id(
        compute_record_identity(
            wave2.envelope(point, native_event_id="POS-2"), generation_id="gen-1"
        )
    )
    other_sequence = compute_t1_record_id(
        compute_record_identity(
            wave2.envelope(point, native_sequence_id="8"), generation_id="gen-1"
        )
    )
    assert len({base, other_event, other_sequence}) == 3


def test_a_new_revision_is_a_new_identity(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(point)
    revised = record.model_copy(update={"source_revision_id": "rev-2"})
    first = compute_t1_record_id(compute_record_identity(record, generation_id="gen-1"))
    second = compute_t1_record_id(
        compute_record_identity(revised, generation_id="gen-1")
    )
    assert first != second


def test_a_new_generation_is_a_new_identity(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(point)
    first = compute_t1_record_id(compute_record_identity(record, generation_id="gen-1"))
    second = compute_t1_record_id(compute_record_identity(record, generation_id="gen-2"))
    assert first != second


def test_a_record_without_a_native_identity_is_refused(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(point).model_copy(update={"native_event_id": None})
    with pytest.raises(LineageResolutionRefused, match="NATIVE_IDENTITY_MISSING"):
        compute_record_identity(record, generation_id="gen-1")


def test_assembly_mints_no_identity_for_a_refused_chain(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(point)
    wave2.chain.blobs.pop(point.blob_sha256)
    stamped, verdict = assemble_lineage(
        record, generation=wave2.generation(), source=wave2.chain.source()
    )
    assert stamped is None
    assert verdict.t1_record_id is None
    assert verdict.refusal is LineageRefusal.BLOB_UNRESOLVED


def test_a_required_assembly_raises_instead_of_publishing(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(point)
    wave2.chain.blobs.pop(point.blob_sha256)
    with pytest.raises(LineageResolutionRefused, match="BLOB_UNRESOLVED"):
        require_assembled_record(
            record, generation=wave2.generation(), source=wave2.chain.source()
        )


# ---------------------------------------------------------------------------
# Refusals: specific codes, one per broken link
# ---------------------------------------------------------------------------


def _resolve(wave2, record, *, generation=None, source=None):
    return resolve_lineage(
        record,
        generation=generation or wave2.generation(),
        source=source or wave2.chain.source(),
    )


def test_an_unresolved_projection_refuses(wave2) -> None:
    point = wave2.chain.add()
    wave2.chain.projections.pop(point.projection_ref)
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.refusal is LineageRefusal.RAW_PROJECTION_UNRESOLVED


def test_an_unresolved_acquisition_refuses(wave2) -> None:
    point = wave2.chain.add()
    wave2.chain.acquisitions.pop(point.acquisition_ref)
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.refusal is LineageRefusal.ACQUISITION_UNRESOLVED


def test_a_projection_citing_an_uncited_acquisition_refuses(wave2) -> None:
    point = wave2.chain.add()
    wave2.chain.acquire(
        acquisition_ref="acq-hidden",
        blob_sha256=point.blob_sha256,
        revision_id="rev-1",
    )
    wave2.chain.project(
        projection_ref=point.projection_ref,
        acquisition_refs=(point.acquisition_ref, "acq-hidden"),
        blob_hashes=(point.blob_sha256,),
    )
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.refusal is LineageRefusal.PROJECTION_ACQUISITION_MISMATCH


def test_a_projection_citing_an_uncited_blob_refuses(wave2) -> None:
    point = wave2.chain.add()
    other = wave2.chain.put(b'{"other":1}')
    wave2.chain.project(
        projection_ref=point.projection_ref,
        acquisition_refs=(point.acquisition_ref,),
        blob_hashes=(point.blob_sha256, other),
    )
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.refusal is LineageRefusal.PROJECTION_BLOB_MISMATCH


def test_an_acquisition_pointing_at_an_uncited_blob_refuses(wave2) -> None:
    point = wave2.chain.add()
    other = wave2.chain.put(b'{"other":1}')
    wave2.chain.acquire(
        acquisition_ref=point.acquisition_ref,
        blob_sha256=other,
        revision_id="rev-1",
    )
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.refusal is LineageRefusal.ACQUISITION_BLOB_MISMATCH


def test_an_explicitly_failed_acquisition_is_not_usable_evidence(wave2) -> None:
    point = wave2.chain.add()
    wave2.chain.acquire(
        acquisition_ref=point.acquisition_ref,
        blob_sha256=point.blob_sha256,
        revision_id="rev-1",
        failure_ref="HTTP_429",
    )
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.refusal is LineageRefusal.ACQUISITION_NOT_USABLE


def test_a_missing_blob_metadata_row_refuses(wave2) -> None:
    point = wave2.chain.add()
    wave2.chain.blobs.pop(point.blob_sha256)
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.refusal is LineageRefusal.BLOB_UNRESOLVED


def test_tampered_source_bytes_refuse_on_the_recomputed_digest(wave2) -> None:
    point = wave2.chain.add(payload=b'{"native":1}')
    target = next(
        path
        for path in wave2.chain.store.root.rglob("*")
        if path.is_file() and point.blob_sha256 in path.name
    )
    target.write_bytes(b'{"native":9999}')
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.refusal is LineageRefusal.EVIDENCE_CONTENT_MISMATCH
    assert verdict.evidence_state is EvidenceState.REFUSED


def test_a_malformed_digest_is_refused_by_the_digest_law() -> None:
    assert validate_evidence_digest("a" * 64) == "a" * 64
    for bad in ("A" * 64, "a" * 63, "a" * 65, "g" * 64, ""):
        with pytest.raises(ValueError):
            validate_evidence_digest(bad)


def test_a_provider_disagreement_between_record_and_acquisition_refuses(wave2) -> None:
    point = wave2.chain.add()
    wave2.chain.project(
        projection_ref=point.projection_ref,
        acquisition_refs=(point.acquisition_ref,),
        blob_hashes=(point.blob_sha256,),
        provider="COINALYZE",
    )
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.refusal is LineageRefusal.PROVIDER_MISMATCH


def test_a_venue_disagreement_refuses(wave2) -> None:
    point = wave2.chain.add()
    wave2.chain.project(
        projection_ref=point.projection_ref,
        acquisition_refs=(point.acquisition_ref,),
        blob_hashes=(point.blob_sha256,),
        venue="BYBIT",
    )
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.refusal is LineageRefusal.VENUE_MISMATCH


def test_an_instrument_disagreement_refuses(wave2) -> None:
    point = wave2.chain.add()
    wave2.chain.project(
        projection_ref=point.projection_ref,
        acquisition_refs=(point.acquisition_ref,),
        blob_hashes=(point.blob_sha256,),
        instrument="ETHUSDT",
    )
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.refusal is LineageRefusal.INSTRUMENT_MISMATCH


def test_a_sensor_family_disagreement_refuses(wave2) -> None:
    point = wave2.chain.add()
    wave2.chain.project(
        projection_ref=point.projection_ref,
        acquisition_refs=(point.acquisition_ref,),
        blob_hashes=(point.blob_sha256,),
        family=wave2.SensorFamily.MECHANICAL_OPEN_INTEREST,
    )
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.refusal is LineageRefusal.SENSOR_FAMILY_MISMATCH


def test_a_source_that_cannot_name_a_revision_refuses(wave2) -> None:
    point = wave2.chain.add()
    verdict = _resolve(wave2, wave2.envelope(point), source=wave2.chain.blind_source())
    assert verdict.refusal is LineageRefusal.SOURCE_REVISION_UNRESOLVED


def test_a_revision_disagreement_refuses(wave2) -> None:
    point = wave2.chain.add()
    wave2.chain.acquire(
        acquisition_ref=point.acquisition_ref,
        blob_sha256=point.blob_sha256,
        revision_id="rev-9",
    )
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.refusal is LineageRefusal.SOURCE_REVISION_MISMATCH


def test_two_payloads_under_one_revision_are_contradictory_evidence(wave2) -> None:
    """One revision is one byte stream; a changed payload is a NEW revision."""
    point = wave2.chain.add(payload=b'{"native":1}')
    changed = wave2.chain.put(b'{"native":2}')
    wave2.chain.acquire(
        acquisition_ref="acq-rest",
        blob_sha256=point.blob_sha256,
        revision_id="rev-1",
    )
    wave2.chain.acquire(
        acquisition_ref="acq-archive",
        blob_sha256=changed,
        revision_id="rev-1",
    )
    wave2.chain.project(
        projection_ref=point.projection_ref,
        acquisition_refs=("acq-rest", "acq-archive"),
        blob_hashes=(point.blob_sha256, changed),
    )
    lineage = wave2.envelope(point).lineage.model_copy(
        update={
            "acquisition_refs": ("acq-rest", "acq-archive"),
            "evidence_blob_hashes": (point.blob_sha256, changed),
        }
    )
    verdict = _resolve(wave2, wave2.envelope(point, lineage=lineage))
    assert verdict.refusal is LineageRefusal.CONTRADICTORY_EVIDENCE


def test_two_acquisitions_of_one_payload_are_not_contradictory(wave2) -> None:
    """REST + archive of the SAME bytes is stronger evidence, not a conflict."""
    point = wave2.chain.add()
    wave2.chain.acquire(
        acquisition_ref="acq-archive",
        blob_sha256=point.blob_sha256,
        revision_id="rev-1",
    )
    wave2.chain.project(
        projection_ref=point.projection_ref,
        acquisition_refs=("acq-1", "acq-archive"),
        blob_hashes=(point.blob_sha256,),
    )
    lineage = wave2.envelope(point).lineage.model_copy(
        update={"acquisition_refs": ("acq-1", "acq-archive")}
    )
    verdict = _resolve(wave2, wave2.envelope(point, lineage=lineage))
    assert verdict.verified is True


# ---------------------------------------------------------------------------
# Generation and version identity
# ---------------------------------------------------------------------------


def test_a_different_generation_refuses(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(point)
    verdict = _resolve(wave2, record, generation=wave2.generation(generation_id="gen-2"))
    assert verdict.refusal is LineageRefusal.GENERATION_MISMATCH


def test_a_code_version_that_is_not_the_generation_commit_refuses(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(point)
    lineage = record.lineage.model_copy(update={"code_version": "deadbeef"})
    verdict = _resolve(wave2, record.model_copy(update={"lineage": lineage}))
    assert verdict.refusal is LineageRefusal.CODE_VERSION_MISMATCH


def test_a_config_version_that_is_not_the_assembly_config_refuses(wave2) -> None:
    point = wave2.chain.add()
    verdict = resolve_lineage(
        wave2.envelope(point),
        generation=wave2.generation(),
        source=wave2.chain.source(),
        expected_config_version="cfg-2",
    )
    assert verdict.refusal is LineageRefusal.CONFIG_VERSION_MISMATCH


def test_a_registry_version_that_contradicts_the_generation_refuses(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(point)
    versions = record.versions.model_copy(update={"semantic_registry_version": "sem-reg-v2"})
    verdict = _resolve(wave2, record.model_copy(update={"versions": versions}))
    assert verdict.refusal is LineageRefusal.REGISTRY_VERSION_MISMATCH


def test_a_methodology_version_that_contradicts_the_generation_refuses(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(point)
    versions = record.versions.model_copy(
        update={"methodology_registry_version": "meth-reg-v9"}
    )
    verdict = _resolve(wave2, record.model_copy(update={"versions": versions}))
    assert verdict.refusal is LineageRefusal.METHODOLOGY_VERSION_MISMATCH


def test_a_canonical_row_must_carry_its_registry_versions(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(point)
    versions = record.versions.model_copy(update={"contract_terms_version": None})
    verdict = _resolve(wave2, record.model_copy(update={"versions": versions}))
    assert verdict.refusal is LineageRefusal.REGISTRY_VERSION_MISMATCH


def test_a_native_only_row_needs_no_registry_versions(wave2) -> None:
    point = wave2.chain.add()
    record = wave2.envelope(
        point,
        normalization_status=NormalizationStatus.NATIVE_ONLY,
        versions=wave2.envelope(point).versions.model_copy(
            update={
                "identity_registry_version": None,
                "contract_terms_version": None,
                "semantic_registry_version": None,
                "methodology_registry_version": None,
                "time_semantics_version": None,
            }
        ),
    )
    assert _resolve(wave2, record).verified is True


# ---------------------------------------------------------------------------
# Generation immutability
# ---------------------------------------------------------------------------


def test_the_generation_fingerprint_is_stable_and_build_time_independent(
    wave2,
) -> None:
    first = wave2.generation()
    second = wave2.generation(created_at="2027-01-01T00:00:00Z")
    assert generation_fingerprint(first) == generation_fingerprint(second)
    assert_generation_immutable(first, second)


def test_a_verified_verdict_pins_the_generation_fingerprint(wave2) -> None:
    point = wave2.chain.add()
    verdict = _resolve(wave2, wave2.envelope(point))
    assert verdict.generation_fingerprint == generation_fingerprint(wave2.generation())


def test_a_generation_cannot_change_its_methodology_after_publication(wave2) -> None:
    from crypto_sensor_fabric.normalization.lineage import (
        GenerationImmutableViolation,
    )

    with pytest.raises(GenerationImmutableViolation):
        assert_generation_immutable(
            wave2.generation(), wave2.generation(methodology_registry_version="meth-v9")
        )


# ---------------------------------------------------------------------------
# Gate disposition: I16 never closes LINEAGE_GATE
# ---------------------------------------------------------------------------


def test_the_gate_is_not_closed_over_a_partial_family_set(wave2) -> None:
    point = wave2.chain.add()
    verdict = _resolve(wave2, wave2.envelope(point))
    disposition = lineage_gate_disposition(
        covered_families=[wave2.SensorFamily.MECHANICAL_POSITIONING],
        verifications=[verdict],
        duplicate_engine_present=True,
        approved_provider_evidence=True,
    )
    assert disposition.closed is False
    assert disposition.state == "NOT_CLOSED"
    assert LineageGateBlocker.MISSING_SENSOR_FAMILIES in disposition.blockers
    assert disposition.verified_records == 1


def test_the_gate_stays_open_without_approved_provider_evidence(wave2) -> None:
    point = wave2.chain.add()
    verdict = _resolve(wave2, wave2.envelope(point))
    disposition = lineage_gate_disposition(
        covered_families=[member for member in wave2.SensorFamily],
        verifications=[verdict],
        duplicate_engine_present=True,
    )
    assert disposition.closed is False
    assert LineageGateBlocker.NO_APPROVED_PROVIDER_EVIDENCE in disposition.blockers


def test_the_gate_counts_unresolved_and_refused_records(wave2) -> None:
    first = wave2.chain.add()
    second = wave2.chain.add(acquisition_ref="acq-2", projection_ref="proj-2")
    good = _resolve(wave2, wave2.envelope(first))
    structural = structural_lineage_verdict(
        wave2.envelope(second), generation=wave2.generation()
    )
    wave2.chain.blobs.pop(first.blob_sha256)
    refused = _resolve(wave2, wave2.envelope(first))
    disposition = lineage_gate_disposition(
        covered_families=[member for member in wave2.SensorFamily],
        verifications=[good, structural, refused],
        duplicate_engine_present=True,
        approved_provider_evidence=True,
    )
    assert disposition.verified_records == 1
    assert disposition.structural_only_records == 1
    assert disposition.refused_records == 1
    assert LineageGateBlocker.UNVERIFIED_RECORDS in disposition.blockers
    assert disposition.closed is False


def test_the_gate_cannot_close_before_the_revision_engine_exists(wave2) -> None:
    disposition = lineage_gate_disposition(
        covered_families=[member for member in wave2.SensorFamily],
        verifications=[],
        duplicate_engine_present=False,
        approved_provider_evidence=True,
    )
    assert LineageGateBlocker.DUPLICATE_REVISION_ENGINE_ABSENT in disposition.blockers
    assert LineageGateBlocker.NO_RECORDS in disposition.blockers
    assert disposition.closed is False


def test_the_lineage_gate_constants_still_say_open() -> None:
    assert LINEAGE_GATE_CLOSED is False


def test_the_replay_binding_stays_deferred() -> None:
    from crypto_sensor_fabric.normalization.consumer import policy

    assert policy.REPLAY_RECORD_BINDING_ESTABLISHED is False


def test_no_id_is_derived_from_a_normalized_value(wave2) -> None:
    """05 section 4: a corrected value cannot collide with the original row."""
    point = wave2.chain.add()
    first = compute_t1_record_id(
        compute_record_identity(wave2.envelope(point), generation_id="gen-1")
    )
    corrected = wave2.envelope(point).model_copy(
        update={
            "native_values": (
                wave2.envelope(point).native_values[0].model_copy(
                    update={"native_value": wave2.envelope(point).native_values[0].native_value + 1}
                ),
            )
        }
    )
    second = compute_t1_record_id(
        compute_record_identity(corrected, generation_id="gen-1")
    )
    assert first == second, "the identity key must ignore the value entirely"


def test_a_quality_flag_never_enters_the_identity(wave2) -> None:
    point = wave2.chain.add()
    base = compute_t1_record_id(
        compute_record_identity(wave2.envelope(point), generation_id="gen-1")
    )
    flagged = wave2.envelope(
        point,
        quality_flags=(
            NormalizationQualityFlag.DUPLICATE_CONFIRMED,
            NormalizationQualityFlag.LINEAGE_COMPLETE,
        ),
    )
    assert (
        compute_t1_record_id(compute_record_identity(flagged, generation_id="gen-1"))
        == base
    )


# ---------------------------------------------------------------------------
# Coverage state provenance survives the walk
# ---------------------------------------------------------------------------


def test_verification_echoes_the_chain_it_walked(wave2) -> None:
    point = wave2.chain.add()
    verdict = require_verified_lineage(
        wave2.envelope(point, source_coverage_state=CoverageState.PARTIAL),
        generation=wave2.generation(),
        source=wave2.chain.source(),
    )
    assert verdict.raw_projection_refs == (point.projection_ref,)
    assert verdict.acquisition_refs == (point.acquisition_ref,)
    assert verdict.evidence_blob_hashes == (point.blob_sha256,)
    assert verdict.source_revision_id == point.revision_id
    assert verdict.code_version == "c0de0001"
    assert verdict.config_version == "cfg-1"


def test_a_revision_state_does_not_change_the_evidence_verdict(wave2) -> None:
    point = wave2.chain.add()
    for state in (RevisionState.STABLE, RevisionState.SOURCE_MUTATION):
        verdict = _resolve(wave2, wave2.envelope(point, source_revision_state=state))
        assert verdict.verified is True


def test_the_stored_bytes_are_the_bytes_that_were_hashed(wave2) -> None:
    payload = b'{"native":42}'
    point = wave2.chain.add(payload=payload)
    assert point.blob_sha256 == sha256_bytes(payload).hex_digest
    assert _resolve(wave2, wave2.envelope(point)).verified is True


def test_a_second_root_directory_does_not_change_a_digest(wave2) -> None:
    payload = b'{"native":7}'
    first = wave2.chain.put(payload)
    second = wave2.new_chain("another").put(payload)
    assert first == second


def test_ids_are_identical_regardless_of_verification_order(wave2) -> None:
    first = wave2.chain.add()
    second = wave2.chain.add(acquisition_ref="acq-2", projection_ref="proj-2")
    forward = _resolve(wave2, wave2.envelope(first))
    later = _resolve(wave2, wave2.envelope(second))
    backward = _resolve(wave2, wave2.envelope(second))
    retried = _resolve(wave2, wave2.envelope(first))
    stamped_forward, _ = assemble_lineage(
        wave2.envelope(first),
        generation=wave2.generation(),
        source=wave2.chain.source(),
    )
    stamped_backward, _ = assemble_lineage(
        wave2.envelope(first),
        generation=wave2.generation(),
        source=wave2.chain.source(),
    )
    assert forward.verified_blob_hashes == retried.verified_blob_hashes
    assert later.generation_fingerprint == backward.generation_fingerprint
    assert stamped_forward is not None and stamped_backward is not None
    assert stamped_forward.t1_record_id == stamped_backward.t1_record_id
