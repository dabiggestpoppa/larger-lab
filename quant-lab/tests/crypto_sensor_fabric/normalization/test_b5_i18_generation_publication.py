"""SENSOR-B5-I18 - generation writer, manifests and atomic publication.

Every test maps to a frozen clause of ``bloc_05/05`` sections 13, 16, 17 and 22,
or to one of the Wave 2 mission section 6 required publication tests.  The rows
are produced by the REAL assembly path (``assemble_lineage``) over the REAL blob
store, so a generation here contains exactly what production would publish.

Offline, deterministic, provider-import free.
"""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from crypto_sensor_fabric.normalization.enums import NormalizationQualityFlag
from crypto_sensor_fabric.normalization.generation import (
    GENERATION_RECORD_SCHEMA_VERSION,
    GenerationIntegrity,
    GenerationIntegrityError,
    GenerationPublicationError,
    GenerationRefusal,
    T1GenerationRecord,
    T1GenerationWriter,
    canonical_partition_bytes,
    content_digest_of,
    generation_record_bytes,
    stage_generation,
)
from crypto_sensor_fabric.normalization.lineage import assemble_lineage

_AT = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)
_APRIL = datetime(2026, 4, 2, 9, 0, tzinfo=timezone.utc)


def _assembled(wave2, *, point=None, chain_kwargs=None, **overrides):
    """One row through the production assembly path: verified + stamped."""
    point = point or wave2.chain.add(**(chain_kwargs or {}))
    record = wave2.envelope(point, **overrides)
    stamped, verdict = assemble_lineage(
        record, generation=wave2.generation(), source=wave2.chain.source()
    )
    assert stamped is not None, verdict.refusal
    return stamped


def _manifests(*ids: str):
    return [SimpleNamespace(partition_manifest_id=identifier) for identifier in ids]


def _writer(wave2, name: str = "t1-root") -> T1GenerationWriter:
    return T1GenerationWriter(wave2.chain.store.root.parent / name)


def _published(wave2, *records, writer=None, generation=None, corrections_of=None):
    writer = writer or _writer(wave2)
    staged = stage_generation(
        descriptor=generation or wave2.generation(),
        records=list(records),
        corrections_of=corrections_of,
    )
    receipt = writer.publish(
        staged, input_manifests=_manifests("manifest-1")
    )
    return writer, staged, receipt


# ---------------------------------------------------------------------------
# 05 section 22 - deterministic reproduction
# ---------------------------------------------------------------------------


def test_two_stagings_of_the_same_rows_are_byte_identical(wave2) -> None:
    row = _assembled(wave2)
    first = stage_generation(descriptor=wave2.generation(), records=[row])
    second = stage_generation(descriptor=wave2.generation(), records=[row])
    assert generation_record_bytes(first.record) == generation_record_bytes(
        second.record
    )
    assert first.record.content_digest == second.record.content_digest


def test_row_order_does_not_change_the_partition_bytes(wave2) -> None:
    first_row = _assembled(wave2)
    second_row = _assembled(
        wave2,
        chain_kwargs={"acquisition_ref": "acq-2", "projection_ref": "proj-2"},
        native_event_id="POS-2",
    )
    forward = canonical_partition_bytes([first_row, second_row])
    backward = canonical_partition_bytes([second_row, first_row])
    assert forward == backward


def test_build_time_is_not_in_the_published_record(wave2) -> None:
    row = _assembled(wave2)
    staged = stage_generation(descriptor=wave2.generation(), records=[row])
    payload = json.loads(staged.record.model_dump_json())
    assert "published_at" not in payload
    assert payload["descriptor"]["created_at"] is None
    assert staged.record.schema_version == GENERATION_RECORD_SCHEMA_VERSION


# ---------------------------------------------------------------------------
# 05 section 16 - atomic publication
# ---------------------------------------------------------------------------


def test_nothing_is_visible_before_publication(wave2) -> None:
    row = _assembled(wave2)
    writer = _writer(wave2)
    staged = stage_generation(descriptor=wave2.generation(), records=[row])
    assert writer.exists(wave2.generation().generation_id) is False
    assert writer.verify(wave2.generation().generation_id).state is (
        GenerationIntegrity.FILE_MISSING
    )
    assert writer.list_generations() == ()
    assert staged.record.row_count == 1


def test_a_failed_publication_publishes_nothing(wave2) -> None:
    row = _assembled(wave2)

    def exploding_publisher(*args, **kwargs):
        raise OSError("simulated link failure")

    writer = T1GenerationWriter(
        wave2.chain.store.root.parent / "broken-root",
        publisher=exploding_publisher,
    )
    staged = stage_generation(descriptor=wave2.generation(), records=[row])
    with pytest.raises(OSError):
        writer.publish(staged, input_manifests=_manifests("manifest-1"))
    assert writer.exists(wave2.generation().generation_id) is False
    assert writer.verify(wave2.generation().generation_id).state is (
        GenerationIntegrity.FILE_MISSING
    )
    assert writer.list_generations() == ()


def test_republishing_identical_content_is_idempotent(wave2) -> None:
    row = _assembled(wave2)
    writer, staged, first = _published(wave2, row, writer=_writer(wave2))
    assert first.committed_new is True
    second = writer.publish(staged, input_manifests=_manifests("manifest-1"))
    assert second.committed_new is False
    assert second.content_digest == first.content_digest
    assert writer.list_generations() == (wave2.generation().generation_id,)


def test_concurrent_publication_has_one_winner_and_no_torn_record(wave2) -> None:
    row = _assembled(wave2)
    writer = _writer(wave2)
    staged = stage_generation(descriptor=wave2.generation(), records=[row])

    def publish() -> bool:
        receipt = writer.publish(staged, input_manifests=_manifests("manifest-1"))
        return receipt.committed_new

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: publish(), range(4)))
    assert results.count(True) == 1
    assert writer.require_verified(wave2.generation().generation_id).row_count == 1


def test_a_different_payload_under_a_published_id_is_refused(wave2) -> None:
    first_row = _assembled(wave2)
    writer, _, _ = _published(wave2, first_row, writer=_writer(wave2))
    other = _assembled(
        wave2,
        chain_kwargs={"acquisition_ref": "acq-2", "projection_ref": "proj-2"},
        native_event_id="POS-2",
    )
    staged = stage_generation(descriptor=wave2.generation(), records=[other])
    with pytest.raises(GenerationPublicationError) as excinfo:
        writer.publish(staged, input_manifests=_manifests("manifest-1"))
    assert excinfo.value.refusal is GenerationRefusal.GENERATION_IDENTITY_CONFLICT


# ---------------------------------------------------------------------------
# Integrity is measured, never asserted
# ---------------------------------------------------------------------------


def test_a_healthy_generation_verifies(wave2) -> None:
    row = _assembled(wave2)
    writer, staged, receipt = _published(wave2, row, writer=_writer(wave2))
    report = writer.verify(receipt.generation_id)
    assert report.state is GenerationIntegrity.VERIFIED
    assert report.checked_partitions == 1
    assert report.content_digest == staged.record.content_digest


def test_corrupted_partition_bytes_fail_verification(wave2) -> None:
    row = _assembled(wave2)
    writer, staged, receipt = _published(wave2, row, writer=_writer(wave2))
    checksum = staged.record.partitions[0].checksum
    target = next(
        path
        for path in writer.store.root.rglob("*")
        if path.is_file() and checksum in path.name
    )
    target.write_bytes(b'{"tampered":true}\n')
    report = writer.verify(receipt.generation_id)
    assert report.state is GenerationIntegrity.PARTITION_DIGEST_MISMATCH
    with pytest.raises(GenerationIntegrityError):
        writer.require_verified(receipt.generation_id)


def test_a_missing_partition_blob_fails_verification(wave2) -> None:
    row = _assembled(wave2)
    writer, staged, receipt = _published(wave2, row, writer=_writer(wave2))
    checksum = staged.record.partitions[0].checksum
    target = next(
        path
        for path in writer.store.root.rglob("*")
        if path.is_file() and checksum in path.name
    )
    target.unlink()
    report = writer.verify(receipt.generation_id)
    assert report.state is GenerationIntegrity.PARTITION_MISSING


def test_a_tampered_generation_record_is_refused_on_read(wave2) -> None:
    row = _assembled(wave2)
    writer, _, receipt = _published(wave2, row, writer=_writer(wave2))
    path = writer.record_path(receipt.generation_id)
    payload = json.loads(path.read_bytes())
    payload["row_count"] = 99
    path.write_bytes(json.dumps(payload, sort_keys=True).encode("utf-8"))
    with pytest.raises(GenerationIntegrityError):
        writer.read(receipt.generation_id)


# ---------------------------------------------------------------------------
# Input manifests are provenance, not decoration
# ---------------------------------------------------------------------------


def test_a_descriptor_with_an_unresolved_input_manifest_is_refused(wave2) -> None:
    row = _assembled(wave2)
    writer = _writer(wave2)
    staged = stage_generation(descriptor=wave2.generation(), records=[row])
    with pytest.raises(GenerationPublicationError) as excinfo:
        writer.publish(staged)
    assert excinfo.value.refusal is GenerationRefusal.FOREIGN_INPUT_MANIFEST


def test_the_generation_records_its_input_manifests(wave2) -> None:
    row = _assembled(wave2)
    writer, staged, receipt = _published(wave2, row, writer=_writer(wave2))
    record = writer.require_verified(receipt.generation_id)
    assert record.descriptor.input_manifest_refs == ("manifest-1",)
    assert record.partitions[0].input_manifest_refs == ("manifest-1",)


# ---------------------------------------------------------------------------
# Additive corrections
# ---------------------------------------------------------------------------


def test_a_corrected_generation_is_additive(wave2) -> None:
    row = _assembled(wave2)
    writer, _, first = _published(wave2, row, writer=_writer(wave2))
    corrected_row = row.model_copy(
        update={
            "native_values": (
                row.native_values[0].model_copy(
                    update={"native_value": row.native_values[0].native_value + 1}
                ),
            )
        }
    )
    second_generation = wave2.generation(generation_id="gen-2")
    corrected = corrected_row.model_copy(
        update={"normalization_generation": "gen-2"}
    )
    staged = stage_generation(
        descriptor=second_generation,
        records=[corrected],
        corrections_of=first.generation_id,
    )
    receipt = writer.publish(staged, input_manifests=_manifests("manifest-1"))
    assert receipt.corrections_of == first.generation_id
    assert writer.require_verified(first.generation_id).row_count == 1
    assert writer.require_verified("gen-2").row_count == 1
    assert writer.list_generations() == ("gen-1", "gen-2")


def test_a_correction_must_name_a_published_generation(wave2) -> None:
    row = _assembled(wave2)
    writer = _writer(wave2)
    staged = stage_generation(
        descriptor=wave2.generation(generation_id="gen-2"),
        records=[row.model_copy(update={"normalization_generation": "gen-2"})],
        corrections_of="gen-absent",
    )
    with pytest.raises(GenerationPublicationError) as excinfo:
        writer.publish(staged, input_manifests=_manifests("manifest-1"))
    assert excinfo.value.refusal is GenerationRefusal.CORRECTED_GENERATION_UNRESOLVED


def test_a_generation_cannot_correct_itself(wave2) -> None:
    row = _assembled(wave2)
    with pytest.raises(ValueError, match="cannot correct itself"):
        stage_generation(
            descriptor=wave2.generation(),
            records=[row],
            corrections_of=wave2.generation().generation_id,
        )


# ---------------------------------------------------------------------------
# Export and restoration
# ---------------------------------------------------------------------------


def test_an_exported_bundle_restores_into_a_fresh_root(wave2) -> None:
    row = _assembled(wave2)
    writer, staged, receipt = _published(wave2, row, writer=_writer(wave2, "origin"))
    bundle = writer.export(receipt.generation_id, wave2.chain.store.root.parent / "bundle")
    restored_writer = T1GenerationWriter(wave2.chain.store.root.parent / "restored")
    restored = restored_writer.restore(bundle)
    assert restored.content_digest == receipt.content_digest
    assert restored.committed_new is True
    report = restored_writer.verify(receipt.generation_id)
    assert report.state is GenerationIntegrity.VERIFIED
    assert (
        restored_writer.read(receipt.generation_id).partitions[0].checksum
        == staged.record.partitions[0].checksum
    )


def test_restoration_refuses_a_bundle_with_a_changed_partition(wave2) -> None:
    row = _assembled(wave2)
    writer, staged, receipt = _published(wave2, row, writer=_writer(wave2, "origin"))
    bundle = writer.export(receipt.generation_id, wave2.chain.store.root.parent / "bundle2")
    partition = next((bundle / "partitions").iterdir())
    partition.write_bytes(b'{"tampered":true}\n')
    restored_writer = T1GenerationWriter(wave2.chain.store.root.parent / "restored2")
    with pytest.raises(GenerationPublicationError):
        restored_writer.restore(bundle)


# ---------------------------------------------------------------------------
# Staging refusals
# ---------------------------------------------------------------------------


def test_an_empty_generation_is_refused(wave2) -> None:
    with pytest.raises(GenerationPublicationError) as excinfo:
        stage_generation(descriptor=wave2.generation(), records=[])
    assert excinfo.value.refusal is GenerationRefusal.NO_RECORDS


def test_an_unassembled_row_is_refused(wave2) -> None:
    row = _assembled(wave2).model_copy(update={"t1_record_id": None})
    with pytest.raises(GenerationPublicationError) as excinfo:
        stage_generation(descriptor=wave2.generation(), records=[row])
    assert excinfo.value.refusal is GenerationRefusal.RECORD_NOT_ASSEMBLED


def test_a_row_from_another_generation_is_refused(wave2) -> None:
    row = _assembled(wave2)
    with pytest.raises(GenerationPublicationError) as excinfo:
        stage_generation(
            descriptor=wave2.generation(generation_id="gen-2"), records=[row]
        )
    assert excinfo.value.refusal is GenerationRefusal.RECORD_GENERATION_MISMATCH


def test_a_row_without_an_event_time_is_refused(wave2) -> None:
    row = _assembled(wave2)
    timeless = row.model_copy(
        update={"time": row.time.model_copy(update={"source_event_at": None})}
    )
    with pytest.raises(GenerationPublicationError) as excinfo:
        stage_generation(descriptor=wave2.generation(), records=[timeless])
    assert excinfo.value.refusal is GenerationRefusal.RECORD_TIME_MISSING


def test_duplicate_rows_are_refused(wave2) -> None:
    row = _assembled(wave2)
    with pytest.raises(GenerationPublicationError) as excinfo:
        stage_generation(descriptor=wave2.generation(), records=[row, row])
    assert excinfo.value.refusal is GenerationRefusal.DUPLICATE_RECORD_ID


def test_an_unsafe_generation_id_is_refused(wave2) -> None:
    row = _assembled(wave2)
    unsafe = wave2.generation().model_copy(update={"generation_id": "../escape"})
    with pytest.raises(GenerationPublicationError) as excinfo:
        stage_generation(descriptor=unsafe, records=[row])
    assert excinfo.value.refusal is GenerationRefusal.INVALID_GENERATION_ID


# ---------------------------------------------------------------------------
# 05 section 17 - partition manifest facts
# ---------------------------------------------------------------------------


def test_partitions_split_by_venue_and_month(wave2) -> None:
    binance = _assembled(wave2)
    bybit = _assembled(
        wave2,
        chain_kwargs={
            "acquisition_ref": "acq-bybit",
            "projection_ref": "proj-bybit",
            "venue": "BYBIT",
        },
        venue="BYBIT",
        native_event_id="POS-2",
    )
    april = binance.model_copy(
        update={"time": binance.time.model_copy(update={"source_event_at": _APRIL})}
    ).model_copy(update={"t1_record_id": "t1:april-row"})
    writer, staged, receipt = _published(
        wave2, binance, bybit, april, writer=_writer(wave2)
    )
    record = writer.require_verified(receipt.generation_id)
    assert record.row_count == 3
    assert len(record.partitions) == 3
    boundaries = {
        (partition.venue, partition.partition_boundary)
        for partition in record.partitions
    }
    assert ("BINANCE", "2026-03") in boundaries
    assert ("BYBIT", "2026-03") in boundaries
    assert ("BINANCE", "2026-04") in boundaries
    assert staged.record.row_count == sum(
        partition.row_count for partition in record.partitions
    )


def test_the_partition_manifest_reports_coverage_facts(wave2) -> None:
    row = _assembled(wave2)
    writer, _, receipt = _published(wave2, row, writer=_writer(wave2))
    partition = writer.require_verified(receipt.generation_id).partitions[0]
    assert partition.row_count == 1
    assert partition.source_provider_set == ("BINANCE_USDM",)
    assert partition.contract_count == 1
    assert partition.first_event_at == partition.last_event_at == _AT
    assert partition.quality_flag_counts == {
        NormalizationQualityFlag.LINEAGE_COMPLETE.value: 1
    }
    assert partition.replay_eligible_count == 0
    assert partition.retrospective_only_count == 0
    assert partition.checksum == hashlib.sha256(
        canonical_partition_bytes([row])
    ).hexdigest()


def test_retrospective_only_rows_are_counted_apart(wave2) -> None:
    from crypto_sensor_fabric.normalization.enums import AvailabilityBasis

    row = _assembled(wave2)
    time = row.time.model_copy(
        update={"availability_basis": AvailabilityBasis.HISTORICAL_ARCHIVE_RECONSTRUCTION}
    )
    archived = row.model_copy(update={"time": time})
    writer, _, receipt = _published(wave2, archived, writer=_writer(wave2))
    partition = writer.require_verified(receipt.generation_id).partitions[0]
    assert partition.retrospective_only_count == 1
    assert partition.replay_eligible_count == 0


# ---------------------------------------------------------------------------
# Record schema laws
# ---------------------------------------------------------------------------


def test_a_record_with_build_time_is_refused(wave2) -> None:
    row = _assembled(wave2)
    staged = stage_generation(descriptor=wave2.generation(), records=[row])
    with pytest.raises(ValueError, match="build time"):
        T1GenerationRecord(
            descriptor=staged.record.descriptor.model_copy(
                update={"created_at": "2026-11-28T00:00:00Z"}
            ),
            partitions=staged.record.partitions,
            row_count=staged.record.row_count,
            content_digest=staged.record.content_digest,
        )


def test_a_record_with_a_wrong_row_count_is_refused(wave2) -> None:
    row = _assembled(wave2)
    staged = stage_generation(descriptor=wave2.generation(), records=[row])
    with pytest.raises(ValueError, match="row_count"):
        T1GenerationRecord(
            descriptor=staged.record.descriptor,
            partitions=staged.record.partitions,
            row_count=staged.record.row_count + 1,
            content_digest=staged.record.content_digest,
        )


def test_the_content_digest_re_derives_from_the_record(wave2) -> None:
    row = _assembled(wave2)
    staged = stage_generation(descriptor=wave2.generation(), records=[row])
    assert content_digest_of(staged.record) == staged.record.content_digest
    assert staged.record.content_digest != "0" * 64
