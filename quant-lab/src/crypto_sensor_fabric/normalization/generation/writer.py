"""SENSOR-B5-I18 - T1 generation writer with atomic, additive publication.

Publication is one link.  The rows of a generation land in the accepted
content-addressed blob store (``LocalBlobStore``: staging, staged verification,
no-clobber publish, parent fsync, reuse by digest); the generation RECORD is one
file published with ``publish_no_replace``.  Until that single link exists,
nothing about the generation is visible -- there is no "partially published"
generation to defend against, because the visibility point IS the commit.
Therefore:

* **Atomic.**  A failed or interrupted publication leaves payloads and no
  record; canonical queries see nothing (``bloc_05/05`` section 16).
* **Deterministic.**  The record bytes exclude build time, so the same inputs
  produce byte-identical files and the same ``content_digest``.
* **Additive.**  A corrected generation is a NEW generation naming the one it
  corrects.  Publishing the same id with different content is refused; the same
  id with identical content is an idempotent re-publication.
* **Verifiable.**  ``verify`` recomputes every partition digest from stored
  bytes and re-derives the record's own digest; a claim is never taken from a
  filename.

**Not here.**  No operator custody source, no provider authority, no replay
binding: the writer records ``source_revision_mode`` from the descriptor it is
given and cannot establish what the deferred contracts own.

No network.  The only wall clock is an injected ``clock`` whose value is written
to the publication RECEIPT, never into the record.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable, Iterable, Sequence

from ...contracts.enums import SensorFamily
from ...storage import AtomicPublishTargetExists, LocalBlobStore, StorageEncoding
from ...storage.atomic import publish_no_replace
from ..enums import (
    AvailabilityBasis,
    NormalizationQualityFlag,
    QualityDimensionState,
    _FLAG_ORDER,
)
from ..lineage import GenerationDescriptor, generation_fingerprint
from ..models import T1BaseEnvelope
from .models import (
    GenerationIntegrity,
    GenerationIntegrityReport,
    GenerationRefusal,
    PublicationReceipt,
    T1GenerationRecord,
    T1PartitionManifest,
)

__all__ = [
    "GENERATION_DIRECTORY",
    "GenerationIntegrityError",
    "GenerationPublicationError",
    "PartitionPayload",
    "PublishedGenerationReader",
    "StagedGeneration",
    "T1GenerationWriter",
    "canonical_partition_bytes",
    "generation_record_bytes",
    "partition_boundary_of",
    "stage_generation",
]

#: Directory (under the writer's root) that holds published generation records.
GENERATION_DIRECTORY = "generations"

#: Generation ids become FILE NAMES, so they are validated, never escaped or
#: truncated: a name that needed escaping would be a name chosen by data.
_GENERATION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")

#: Source media type of a partition payload (canonical JSON lines).
_PARTITION_MEDIA_TYPE = "application/x-ndjson"

#: Index version of the partition row encoding.  A reader that does not know
#: this cannot pretend to parse the rows.
PARTITION_ENCODING_VERSION = "b5-i18-rows-1"


class GenerationPublicationError(RuntimeError):
    """A staging or publication step refused.  Carries the typed refusal."""

    def __init__(self, refusal: GenerationRefusal, detail: str) -> None:
        self.refusal = refusal
        self.detail = detail
        super().__init__(f"{refusal.value}: {detail}")


class GenerationIntegrityError(RuntimeError):
    """A published generation did not measure up to its own record."""

    def __init__(self, report: GenerationIntegrityReport) -> None:
        self.report = report
        super().__init__(
            f"generation {report.generation_id!r} is {report.state.value}: "
            f"{list(report.failures)}"
        )


@dataclass(frozen=True)
class PartitionPayload:
    """One partition's manifest and its exact stored bytes."""

    manifest: T1PartitionManifest
    payload: bytes


@dataclass(frozen=True)
class StagedGeneration:
    """A fully built, not-yet-published generation."""

    record: T1GenerationRecord
    payloads: tuple[PartitionPayload, ...]


# ---------------------------------------------------------------------------
# Encoding
# ---------------------------------------------------------------------------


def partition_boundary_of(record: T1BaseEnvelope) -> str:
    """The month boundary of the record's EVENT time (UTC, ``YYYY-MM``)."""
    event_at = record.time.source_event_at
    assert event_at is not None  # guaranteed by stage_generation's guard
    return f"{event_at.year:04d}-{event_at.month:02d}"


def canonical_partition_bytes(records: Sequence[T1BaseEnvelope]) -> bytes:
    """Canonical JSON-lines payload: one row per line, sorted by record id.

    Deterministic by construction: the same rows in any order produce identical
    bytes, which is what makes the partition checksum reproducible.
    """
    ordered = sorted(records, key=lambda record: record.t1_record_id or "")
    return b"".join(record.canonical_json() + b"\n" for record in ordered)


def _family_record_model(family: SensorFamily) -> type:
    """The frozen record model for one family, imported lazily (no cycle)."""
    from .. import sensors

    return {
        SensorFamily.MECHANICAL_TRADE: sensors.T1TradeRecord,
        SensorFamily.MECHANICAL_LIQUIDATION: sensors.T1LiquidationRecord,
        SensorFamily.MECHANICAL_OPEN_INTEREST: sensors.T1OpenInterestRecord,
        SensorFamily.MECHANICAL_FUNDING: sensors.T1FundingRecord,
        SensorFamily.MECHANICAL_BOOK_SNAPSHOT: sensors.T1BookSnapshotRecord,
        SensorFamily.MECHANICAL_BOOK_METRIC: sensors.T1BookMetricRecord,
        SensorFamily.MECHANICAL_POSITIONING: sensors.T1PositioningRecord,
        SensorFamily.MECHANICAL_BASIS: sensors.T1BasisRecord,
    }[family]


def _partition_accounting(
    payload: bytes, family: SensorFamily
) -> tuple[int, int, bool] | None:
    """Re-derive the replay/retrospective counts from the stored rows.

    Returns ``(replay_eligible, retrospective_only, overlapped)``, or ``None``
    when the payload cannot be parsed as this family's records.  The third value
    is True if any single row is classified into both buckets -- the overlap the
    aggregate manifest fields cannot witness (W2-F2).
    """
    model = _family_record_model(family)
    replayed = 0
    retrospective = 0
    overlapped = False
    for line in payload.splitlines():
        if not line.strip():
            continue
        # A partition may legitimately hold a family record (production) or a
        # base envelope (an assembled row that carries no family fields yet).
        # Staging accepts both, so verification must measure both, or it would
        # call a row it just published unreadable.
        row = None
        for candidate in (model, T1BaseEnvelope):
            try:
                row = candidate.model_validate_json(line)
                break
            except ValueError:
                continue
        if row is None:
            return None
        is_replay = row.quality.replay_quality is QualityDimensionState.VERIFIED
        is_retrospective = (
            row.time.availability_basis
            is AvailabilityBasis.HISTORICAL_ARCHIVE_RECONSTRUCTION
        )
        overlapped = overlapped or (is_replay and is_retrospective)
        replayed += int(is_replay)
        retrospective += int(is_retrospective)
    return replayed, retrospective, overlapped


def _record_payload(record: T1GenerationRecord) -> dict[str, object]:
    payload = json.loads(record.model_dump_json())
    payload.pop("content_digest", None)
    return payload


def _canonical_json(payload: object) -> bytes:
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")


def content_digest_of(record: T1GenerationRecord) -> str:
    """SHA-256 over the record's canonical bytes, excluding its own digest."""
    return hashlib.sha256(_canonical_json(_record_payload(record))).hexdigest()


def generation_record_bytes(record: T1GenerationRecord) -> bytes:
    """The exact bytes published for a generation, with a trailing newline."""
    return _canonical_json(json.loads(record.model_dump_json())) + b"\n"


# ---------------------------------------------------------------------------
# Staging
# ---------------------------------------------------------------------------


def _manifest_for(
    descriptor: GenerationDescriptor,
    family: SensorFamily,
    venue: str,
    boundary: str,
    rows: Sequence[T1BaseEnvelope],
    checksum: str,
) -> T1PartitionManifest:
    events = [row.time.source_event_at for row in rows if row.time.source_event_at]
    flag_counts: Counter[str] = Counter()
    for row in rows:
        for flag in row.quality_flags:
            flag_counts[flag.value] += 1
    ordered_counts = {
        flag.value: flag_counts[flag.value]
        for flag in sorted(NormalizationQualityFlag, key=_FLAG_ORDER.__getitem__)
        if flag_counts[flag.value]
    }
    # W2-F2: classify each row into EXACTLY one of the two buckets.  An overlap
    # cannot be seen in the aggregate counts, so it is refused here, over the
    # rows themselves, before a manifest can claim either figure.
    replay_eligible = 0
    retrospective_only = 0
    for row in rows:
        is_replay = row.quality.replay_quality is QualityDimensionState.VERIFIED
        is_retrospective = (
            row.time.availability_basis
            is AvailabilityBasis.HISTORICAL_ARCHIVE_RECONSTRUCTION
        )
        if is_replay and is_retrospective:
            raise GenerationPublicationError(
                GenerationRefusal.CONTRADICTORY_REPLAY_CLASSIFICATION,
                f"row {row.t1_record_id!r} is replay-eligible and "
                "retrospective-only at once: the two counts are disjoint "
                "accounting buckets and a row cannot be counted in both",
            )
        replay_eligible += int(is_replay)
        retrospective_only += int(is_retrospective)
    return T1PartitionManifest(
        generation_id=descriptor.generation_id,
        sensor_family=family,
        venue=venue,
        partition_boundary=boundary,
        row_count=len(rows),
        first_event_at=min(events),
        last_event_at=max(events),
        source_provider_set=tuple(sorted({row.provider for row in rows})),
        contract_count=len(
            {row.contract_instance_id for row in rows if row.contract_instance_id}
        ),
        quality_flag_counts=ordered_counts,
        replay_eligible_count=replay_eligible,
        retrospective_only_count=retrospective_only,
        checksum=checksum,
        input_manifest_refs=descriptor.input_manifest_refs,
        created_at=None,
    )


def stage_generation(
    *,
    descriptor: GenerationDescriptor,
    records: Iterable[T1BaseEnvelope],
    corrections_of: str | None = None,
) -> StagedGeneration:
    """Validate the rows and build every partition.  Nothing is written."""
    if not _GENERATION_ID_RE.match(descriptor.generation_id):
        raise GenerationPublicationError(
            GenerationRefusal.INVALID_GENERATION_ID,
            f"{descriptor.generation_id!r} is not a safe generation id",
        )
    rows = list(records)
    if not rows:
        raise GenerationPublicationError(
            GenerationRefusal.NO_RECORDS, "a generation must contain at least one row"
        )
    seen: set[str] = set()
    for index, row in enumerate(rows):
        if row.t1_record_id is None:
            raise GenerationPublicationError(
                GenerationRefusal.RECORD_NOT_ASSEMBLED,
                f"row {index} has no t1_record_id: only an assembled lineage "
                "produces a row that may enter a generation",
            )
        if row.normalization_generation != descriptor.generation_id:
            raise GenerationPublicationError(
                GenerationRefusal.RECORD_GENERATION_MISMATCH,
                f"row {row.t1_record_id!r} belongs to generation "
                f"{row.normalization_generation!r}, not "
                f"{descriptor.generation_id!r}",
            )
        if row.time.source_event_at is None:
            raise GenerationPublicationError(
                GenerationRefusal.RECORD_TIME_MISSING,
                f"row {row.t1_record_id!r} has no event time, so its partition "
                "boundary would be invented",
            )
        if row.t1_record_id in seen:
            raise GenerationPublicationError(
                GenerationRefusal.DUPLICATE_RECORD_ID,
                f"row {row.t1_record_id!r} appears twice: a generation is a set of "
                "distinct rows",
            )
        seen.add(row.t1_record_id)

    buckets: dict[tuple[SensorFamily, str, str], list[T1BaseEnvelope]] = {}
    for row in rows:
        key = (row.sensor_family, row.venue, partition_boundary_of(row))
        buckets.setdefault(key, []).append(row)

    payloads: list[PartitionPayload] = []
    for key in sorted(buckets, key=lambda item: (item[0].value, item[1], item[2])):
        family, venue, boundary = key
        members = buckets[key]
        payload = canonical_partition_bytes(members)
        checksum = hashlib.sha256(payload).hexdigest()
        payloads.append(
            PartitionPayload(
                manifest=_manifest_for(
                    descriptor, family, venue, boundary, members, checksum
                ),
                payload=payload,
            )
        )

    draft = T1GenerationRecord(
        descriptor=descriptor.model_copy(update={"created_at": None}),
        partitions=tuple(item.manifest for item in payloads),
        row_count=len(rows),
        corrections_of=corrections_of,
        content_digest="0" * 64,
    )
    record = draft.model_copy(update={"content_digest": content_digest_of(draft)})
    return StagedGeneration(record=record, payloads=tuple(payloads))


# ---------------------------------------------------------------------------
# Reading a published generation
# ---------------------------------------------------------------------------


class PublishedGenerationReader:
    """Read-only view of the generation records under one root."""

    def __init__(self, root: str | os.PathLike[str]) -> None:
        self.root = Path(root)

    @property
    def generations_dir(self) -> Path:
        return self.root / GENERATION_DIRECTORY

    def record_path(self, generation_id: str) -> Path:
        if not _GENERATION_ID_RE.match(generation_id):
            raise GenerationPublicationError(
                GenerationRefusal.INVALID_GENERATION_ID,
                f"{generation_id!r} is not a safe generation id",
            )
        return self.generations_dir / f"t1gen_{generation_id}.json"

    def exists(self, generation_id: str) -> bool:
        return self.record_path(generation_id).is_file()

    def list_generations(self) -> tuple[str, ...]:
        if not self.generations_dir.is_dir():
            return ()
        names = []
        for path in sorted(self.generations_dir.glob("t1gen_*.json")):
            names.append(path.name[len("t1gen_") : -len(".json")])
        return tuple(names)

    def read(self, generation_id: str) -> T1GenerationRecord:
        path = self.record_path(generation_id)
        if not path.is_file():
            raise FileNotFoundError(f"generation {generation_id!r} is not published")
        try:
            record = T1GenerationRecord.model_validate_json(path.read_bytes())
        except ValueError as exc:
            # Unparseable or self-contradictory bytes are an integrity failure,
            # not a caller error: the file on disk is the thing that is wrong.
            raise GenerationIntegrityError(
                GenerationIntegrityReport(
                    generation_id=generation_id,
                    state=GenerationIntegrity.UNREADABLE,
                    failures=(str(exc),),
                )
            ) from None
        if record.generation_id != generation_id:
            raise GenerationIntegrityError(
                GenerationIntegrityReport(
                    generation_id=generation_id,
                    state=GenerationIntegrity.DIGEST_MISMATCH,
                    failures=(
                        f"record names generation {record.generation_id!r}",
                    ),
                )
            )
        expected = content_digest_of(record)
        if expected != record.content_digest:
            raise GenerationIntegrityError(
                GenerationIntegrityReport(
                    generation_id=generation_id,
                    state=GenerationIntegrity.DIGEST_MISMATCH,
                    content_digest=record.content_digest,
                    observed_digest=expected,
                    failures=(
                        "the record's own content_digest does not re-derive from "
                        "its bytes",
                    ),
                )
            )
        return record


# ---------------------------------------------------------------------------
# Writer
# ---------------------------------------------------------------------------


def _default_clock() -> datetime:
    return datetime.now(UTC)


class T1GenerationWriter(PublishedGenerationReader):
    """Stages, publishes and verifies T1 generations under one root."""

    def __init__(
        self,
        root: str | os.PathLike[str],
        *,
        blob_store: LocalBlobStore | None = None,
        clock: Callable[[], datetime] | None = None,
        publisher: Callable[..., None] | None = None,
    ) -> None:
        super().__init__(root)
        self.store = blob_store or LocalBlobStore(self.root / "t1-blobs")
        self._clock = clock or _default_clock
        self._publisher = publisher or publish_no_replace

    # -- publication ------------------------------------------------------

    def publish(
        self,
        staged: StagedGeneration,
        *,
        published_at: datetime | None = None,
        input_manifests: Iterable[object] = (),
    ) -> PublicationReceipt:
        """Commit one staged generation.  Idempotent for identical content.

        ``input_manifests`` are the resolved T0 evidence manifests the caller
        actually holds.  The generation records their ids, and a descriptor that
        cites a manifest the caller cannot produce is refused: an input reference
        nobody can resolve is not provenance.
        """
        resolved = {
            getattr(item, "partition_manifest_id", None) for item in input_manifests
        }
        missing = [
            ref
            for ref in staged.record.descriptor.input_manifest_refs
            if ref not in resolved
        ]
        if missing:
            raise GenerationPublicationError(
                GenerationRefusal.FOREIGN_INPUT_MANIFEST,
                f"input manifest(s) {missing} do not resolve in the supplied "
                "evidence catalog",
            )
        if staged.record.corrections_of is not None and not self.exists(
            staged.record.corrections_of
        ):
            raise GenerationPublicationError(
                GenerationRefusal.CORRECTED_GENERATION_UNRESOLVED,
                f"corrections_of={staged.record.corrections_of!r} is not a "
                "published generation: a correction is additive and names a "
                "generation that exists",
            )
        for item in staged.payloads:
            result = self.store.put_bytes(
                item.payload,
                storage_encoding=StorageEncoding.NONE,
                source_media_type=_PARTITION_MEDIA_TYPE,
            )
            if result.blob.blob_sha256 != item.manifest.checksum:
                raise GenerationPublicationError(
                    GenerationRefusal.PUBLICATION_FAILED,
                    f"stored partition digest {result.blob.blob_sha256!r} != "
                    f"manifest checksum {item.manifest.checksum!r}",
                )

        final = self.record_path(staged.record.generation_id)
        content = generation_record_bytes(staged.record)
        committed_new = self._commit(content, final)
        if not committed_new:
            existing = final.read_bytes()
            if existing != content:
                raise GenerationPublicationError(
                    GenerationRefusal.GENERATION_IDENTITY_CONFLICT,
                    f"generation {staged.record.generation_id!r} is already "
                    "published with different content: a correction is a new "
                    "generation, never an edited one",
                )
        # Read back and re-derive: a publication is not claimed, it is measured.
        reader = PublishedGenerationReader(self.root)
        record = reader.read(staged.record.generation_id)
        if record.content_digest != staged.record.content_digest:
            raise GenerationPublicationError(
                GenerationRefusal.PUBLICATION_FAILED,
                "the published record does not re-derive to the staged digest",
            )
        return PublicationReceipt(
            generation_id=record.generation_id,
            content_digest=record.content_digest,
            partition_count=len(record.partitions),
            row_count=record.row_count,
            publication_path=str(final),
            published_at=published_at or self._clock(),
            committed_new=committed_new,
            corrections_of=record.corrections_of,
        )

    def _commit(self, content: bytes, final: Path) -> bool:
        """Write to staging, then publish with no-clobber.  One atomic link."""
        staging_dir = self.root / "generation-staging"
        staging_dir.mkdir(parents=True, exist_ok=True)
        staged_path = staging_dir / f"{uuid.uuid4().hex}.partial"
        final.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(staged_path, "wb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            self._publisher(staged_path, final, containment_root=self.root)
        except AtomicPublishTargetExists:
            return False
        finally:
            if staged_path.exists():
                staged_path.unlink()
        return True

    # -- verification -----------------------------------------------------

    def verify(self, generation_id: str) -> GenerationIntegrityReport:
        """Measure the published generation against its own record."""
        try:
            record = self.read(generation_id)
        except FileNotFoundError:
            return GenerationIntegrityReport(
                generation_id=generation_id,
                state=GenerationIntegrity.FILE_MISSING,
                failures=("no published generation record",),
            )
        except GenerationIntegrityError as exc:
            return exc.report

        failures: list[str] = []
        checked = 0
        for partition in record.partitions:
            checked += 1
            if not self.store.blob_exists(
                partition.checksum, StorageEncoding.NONE
            ):
                failures.append(
                    f"partition {partition.partition_boundary}/"
                    f"{partition.sensor_family.value} blob missing"
                )
                continue
            with self.store.open_blob(
                partition.checksum, StorageEncoding.NONE
            ) as handle:
                payload = handle.read()
            digest = hashlib.sha256(payload)
            rows = payload.count(b"\n")
            if digest.hexdigest() != partition.checksum:
                failures.append(
                    f"partition {partition.partition_boundary}/"
                    f"{partition.sensor_family.value} digest mismatch"
                )
                continue
            if rows != partition.row_count:
                failures.append(
                    f"partition {partition.partition_boundary}/"
                    f"{partition.sensor_family.value} row count {rows} != "
                    f"manifest {partition.row_count}"
                )
                continue
            # W2-F2: the replay/retrospective accounting is re-derived from the
            # stored rows.  A manifest is a claim; this is the measurement.
            accounting = _partition_accounting(payload, partition.sensor_family)
            if accounting is None:
                failures.append(
                    f"partition {partition.partition_boundary}/"
                    f"{partition.sensor_family.value} rows do not parse, so its "
                    "accounting cannot be re-derived"
                )
                continue
            replayed, retrospective, overlapped = accounting
            if overlapped:
                failures.append(
                    f"partition {partition.partition_boundary}/"
                    f"{partition.sensor_family.value} counts a row as both "
                    "replay-eligible and retrospective-only"
                )
                continue
            if (
                replayed != partition.replay_eligible_count
                or retrospective != partition.retrospective_only_count
            ):
                failures.append(
                    f"partition {partition.partition_boundary}/"
                    f"{partition.sensor_family.value} accounting mismatch: rows "
                    f"give replay={replayed} retrospective={retrospective}, "
                    f"manifest states replay={partition.replay_eligible_count} "
                    f"retrospective={partition.retrospective_only_count}"
                )
        if failures:
            if any("missing" in failure for failure in failures):
                state = GenerationIntegrity.PARTITION_MISSING
            elif any(
                "accounting" in failure or "both replay-eligible" in failure
                for failure in failures
            ):
                state = GenerationIntegrity.PARTITION_ACCOUNTING_MISMATCH
            elif any("do not parse" in failure for failure in failures):
                state = GenerationIntegrity.UNREADABLE
            else:
                state = GenerationIntegrity.PARTITION_DIGEST_MISMATCH
            return GenerationIntegrityReport(
                generation_id=generation_id,
                state=state,
                content_digest=record.content_digest,
                observed_digest=content_digest_of(record),
                checked_partitions=checked,
                failures=tuple(failures),
            )
        return GenerationIntegrityReport(
            generation_id=generation_id,
            state=GenerationIntegrity.VERIFIED,
            content_digest=record.content_digest,
            observed_digest=content_digest_of(record),
            checked_partitions=checked,
        )

    def require_verified(self, generation_id: str) -> T1GenerationRecord:
        """:meth:`verify`, but anything other than VERIFIED raises."""
        report = self.verify(generation_id)
        if not report.verified:
            raise GenerationIntegrityError(report)
        return self.read(generation_id)

    # -- export and restoration -------------------------------------------

    def export(self, generation_id: str, destination: str | os.PathLike[str]) -> Path:
        """Copy one generation into a self-contained, verifiable bundle."""
        record = self.require_verified(generation_id)
        target = Path(destination)
        partitions_dir = target / "partitions"
        partitions_dir.mkdir(parents=True, exist_ok=True)
        for partition in record.partitions:
            payload = b""
            with self.store.open_blob(partition.checksum, StorageEncoding.NONE) as handle:
                payload = handle.read()
            (partitions_dir / f"{partition.checksum}.jsonl").write_bytes(payload)
        bundle = target / "generation.json"
        bundle.write_bytes(generation_record_bytes(record))
        return target

    def restore(self, bundle: str | os.PathLike[str]) -> PublicationReceipt:
        """Re-publish an exported bundle into THIS root, verifying as it goes."""
        source = Path(bundle)
        raw = (source / "generation.json").read_bytes()
        record = T1GenerationRecord.model_validate_json(raw)
        if content_digest_of(record) != record.content_digest:
            raise GenerationPublicationError(
                GenerationRefusal.PUBLICATION_FAILED,
                "the bundle's record does not re-derive from its own bytes",
            )
        for partition in record.partitions:
            payload = (source / "partitions" / f"{partition.checksum}.jsonl").read_bytes()
            if hashlib.sha256(payload).hexdigest() != partition.checksum:
                raise GenerationPublicationError(
                    GenerationRefusal.PUBLICATION_FAILED,
                    f"bundle partition {partition.checksum!r} does not match its "
                    "checksum",
                )
            result = self.store.put_bytes(
                payload,
                storage_encoding=StorageEncoding.NONE,
                source_media_type=_PARTITION_MEDIA_TYPE,
            )
            if result.blob.blob_sha256 != partition.checksum:
                raise GenerationPublicationError(
                    GenerationRefusal.PUBLICATION_FAILED,
                    "restored partition digest changed",
                )
        final = self.record_path(record.generation_id)
        committed_new = self._commit(raw, final)
        if not committed_new and final.read_bytes() != raw:
            raise GenerationPublicationError(
                GenerationRefusal.GENERATION_IDENTITY_CONFLICT,
                "restoration found a different generation under the same id",
            )
        return PublicationReceipt(
            generation_id=record.generation_id,
            content_digest=record.content_digest,
            partition_count=len(record.partitions),
            row_count=record.row_count,
            publication_path=str(final),
            published_at=self._clock(),
            committed_new=committed_new,
            corrections_of=record.corrections_of,
        )


def generation_fingerprint_of(record: T1GenerationRecord) -> str:
    """The descriptor fingerprint a published generation was built under."""
    return generation_fingerprint(record.descriptor)


__all__ += [
    "PARTITION_ENCODING_VERSION",
    "content_digest_of",
    "generation_fingerprint_of",
]
