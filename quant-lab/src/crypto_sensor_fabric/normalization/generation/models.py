"""SENSOR-B5-I18 - T1 generation, partition manifests and publication records.

The models carry three laws that a writer alone cannot enforce:

* a **partition manifest** (``bloc_05/05`` section 17) answers coverage
  questions without scanning rows: row count, first/last event, provider set,
  contract count, quality-flag counts, replay-eligible and retrospective-only
  counts, and the partition checksum;
* a **generation record** (``bloc_05/05`` section 13) is byte-deterministic for
  one set of inputs.  Build time is deliberately NOT in it: ``published_at``
  lives in the publication RECEIPT, because a record that changed every time it
  was built could not be reproduced, and reproducibility (G8) is the whole point
  of content addressing;
* a **partition checksum** is over the exact stored payload bytes, so a row that
  changed cannot hide behind an unchanged count.

No network, no wall clock in any model, no path in any identity.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import ConfigDict, Field, field_validator, model_validator

from ...contracts.base import coerce_utc
from ...contracts.enums import SensorFamily
from ..lineage import GenerationDescriptor
from ..models import NormalizationModelBase, OpaqueIdentifier

__all__ = [
    "GENERATION_RECORD_SCHEMA_VERSION",
    "GenerationIntegrity",
    "GenerationIntegrityReport",
    "GenerationRefusal",
    "PublicationReceipt",
    "T1GenerationRecord",
    "T1PartitionManifest",
]

#: Version of the generation record schema.  A change to what a record MEANS is
#: a new schema version, never a silent reinterpretation of published bytes.
GENERATION_RECORD_SCHEMA_VERSION = "b5-i18-t1-generation-1"


class _StrEnum(str, Enum):
    """Deterministic string-valued enum base (values equal member names)."""

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.value


class GenerationRefusal(_StrEnum):
    """Why a generation may not be staged or published (fail-closed)."""

    #: No rows: an empty generation proves nothing and hides a build failure.
    NO_RECORDS = "NO_RECORDS"
    #: A row has no ``t1_record_id``: its lineage was never assembled.
    RECORD_NOT_ASSEMBLED = "RECORD_NOT_ASSEMBLED"
    #: A row belongs to a different generation than the one being written.
    RECORD_GENERATION_MISMATCH = "RECORD_GENERATION_MISMATCH"
    #: A row has no event time, so a partition boundary would be invented.
    RECORD_TIME_MISSING = "RECORD_TIME_MISSING"
    #: Two rows carry one identity: a generation is a set of distinct rows.
    DUPLICATE_RECORD_ID = "DUPLICATE_RECORD_ID"
    #: The generation id is not a safe, declared identifier.
    INVALID_GENERATION_ID = "INVALID_GENERATION_ID"
    #: ``corrections_of`` names a generation that is not published here.
    CORRECTED_GENERATION_UNRESOLVED = "CORRECTED_GENERATION_UNRESOLVED"
    #: An input evidence manifest does not resolve in the supplied catalog.
    FOREIGN_INPUT_MANIFEST = "FOREIGN_INPUT_MANIFEST"
    #: The same generation id already exists with different content.
    GENERATION_IDENTITY_CONFLICT = "GENERATION_IDENTITY_CONFLICT"
    #: The publication step failed; nothing is visible and nothing is claimed.
    PUBLICATION_FAILED = "PUBLICATION_FAILED"
    #: A row is replay-eligible and retrospective-only at once.  The two counts
    #: are mutually exclusive accounting buckets, so no manifest may count one
    #: row in both (W2-F2); the aggregate fields cannot see an overlap, so the
    #: law is enforced over the actual rows at staging.
    CONTRADICTORY_REPLAY_CLASSIFICATION = "CONTRADICTORY_REPLAY_CLASSIFICATION"


class GenerationIntegrity(_StrEnum):
    """The state of a published generation as measured on disk right now."""

    VERIFIED = "VERIFIED"
    FILE_MISSING = "FILE_MISSING"
    UNREADABLE = "UNREADABLE"
    DIGEST_MISMATCH = "DIGEST_MISMATCH"
    PARTITION_MISSING = "PARTITION_MISSING"
    PARTITION_DIGEST_MISMATCH = "PARTITION_DIGEST_MISMATCH"
    PARTITION_ROW_COUNT_MISMATCH = "PARTITION_ROW_COUNT_MISMATCH"
    #: A partition's replay/retrospective counts do not re-derive from its rows,
    #: or one row is classified into both buckets (W2-F2).
    PARTITION_ACCOUNTING_MISMATCH = "PARTITION_ACCOUNTING_MISMATCH"


class T1PartitionManifest(NormalizationModelBase):
    """One partition's coverage facts (``bloc_05/05`` section 17).

    ``quality_flag_counts`` is a mapping of flag NAME to count, and only flags
    actually present appear: an absent flag means zero occurrences, which is
    different from "not measured" only because the row set is fully known here.

    ``replay_eligible_count`` and ``retrospective_only_count`` are aggregate
    fields.  They are bounded against ``row_count`` here, but NO aggregate pair
    can witness that the two sets are disjoint: ``2`` and ``2`` inside a
    five-row partition is valid when four distinct rows carry the two labels and
    invalid when two rows carry both.  Exclusivity is therefore enforced where
    the rows actually exist -- :func:`..generation.writer.stage_generation`
    refuses a row counted into both, and ``verify`` re-derives both counts from
    the stored payload (W2-F2).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    generation_id: OpaqueIdentifier
    sensor_family: SensorFamily
    venue: OpaqueIdentifier
    partition_boundary: OpaqueIdentifier
    row_count: int = Field(ge=0)
    first_event_at: datetime
    last_event_at: datetime
    source_provider_set: tuple[OpaqueIdentifier, ...]
    contract_count: int = Field(ge=0)
    quality_flag_counts: dict[str, int] = Field(default_factory=dict)
    replay_eligible_count: int = Field(ge=0)
    retrospective_only_count: int = Field(ge=0)
    checksum: OpaqueIdentifier
    input_manifest_refs: tuple[OpaqueIdentifier, ...] = ()
    created_at: datetime | None = None

    @model_validator(mode="before")
    @classmethod
    def _coerce_timestamps(cls, data: object) -> object:
        """UTC-normalize the bounds BEFORE the frozen model is built.

        A ``mode="after"`` normalizer cannot touch a frozen field, so the
        coercion happens on the incoming data instead -- same law, one step
        earlier.
        """
        if not isinstance(data, dict):  # pragma: no cover - pydantic always passes one
            return data
        values = dict(data)
        for name in ("first_event_at", "last_event_at", "created_at"):
            value = values.get(name)
            if isinstance(value, str):
                values[name] = coerce_utc(datetime.fromisoformat(value))
            elif isinstance(value, datetime):
                values[name] = coerce_utc(value)
        return values

    @model_validator(mode="after")
    def _partition_laws(self) -> T1PartitionManifest:
        if self.last_event_at < self.first_event_at:
            raise ValueError(
                "last_event_at must be >= first_event_at "
                f"({self.last_event_at.isoformat()} < {self.first_event_at.isoformat()})"
            )
        if len(set(self.source_provider_set)) != len(self.source_provider_set):
            raise ValueError(
                "source_provider_set contains duplicates: the field is the set of "
                "DISTINCT providers the partition's rows carried, and a repeated "
                "entry would make every distinct-provider count read from it wrong"
            )
        if (
            self.replay_eligible_count + self.retrospective_only_count
            > self.row_count
        ):
            raise ValueError(
                "replay-eligible and retrospective-only counts exceed row_count; "
                "the two buckets are disjoint, so their union cannot exceed the "
                "partition (exclusivity is enforced over the rows, not here)"
            )
        return self


class T1GenerationRecord(NormalizationModelBase):
    """The published generation file (``bloc_05/05`` section 13).

    ``content_digest`` is a SHA-256 over this record's canonical bytes with the
    digest field removed, so a reader can re-derive the identity of the file it
    just read instead of trusting a filename.

    ``published_at`` is absent by design; see the module docstring.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: OpaqueIdentifier = GENERATION_RECORD_SCHEMA_VERSION
    descriptor: GenerationDescriptor
    partitions: tuple[T1PartitionManifest, ...] = Field(min_length=1)
    row_count: int = Field(ge=0)
    corrections_of: OpaqueIdentifier | None = None
    content_digest: OpaqueIdentifier

    @model_validator(mode="after")
    def _record_laws(self) -> T1GenerationRecord:
        if self.schema_version != GENERATION_RECORD_SCHEMA_VERSION:
            raise ValueError(
                f"schema_version must be {GENERATION_RECORD_SCHEMA_VERSION}; a "
                "caller-chosen schema version would let two records disagree about "
                "their own meaning"
            )
        if self.descriptor.created_at is not None:
            raise ValueError(
                "a generation record must not carry build time: it lives in the "
                "publication receipt so the record stays byte-reproducible"
            )
        generation_ids = {partition.generation_id for partition in self.partitions}
        if generation_ids != {self.descriptor.generation_id}:
            raise ValueError(
                "every partition must belong to the record's generation; got "
                f"{sorted(generation_ids)}"
            )
        total = sum(partition.row_count for partition in self.partitions)
        if total != self.row_count:
            raise ValueError(
                f"row_count {self.row_count} != sum of partition row counts {total}"
            )
        if self.corrections_of == self.descriptor.generation_id:
            raise ValueError(
                "a generation cannot correct itself: a correction is additive and "
                "names a DIFFERENT published generation"
            )
        return self

    @property
    def generation_id(self) -> str:
        return self.descriptor.generation_id


class PublicationReceipt(NormalizationModelBase):
    """What a publication attempt actually did, including its wall clock."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    generation_id: OpaqueIdentifier
    content_digest: OpaqueIdentifier
    partition_count: int = Field(ge=0)
    row_count: int = Field(ge=0)
    publication_path: OpaqueIdentifier
    published_at: datetime
    committed_new: bool
    corrections_of: OpaqueIdentifier | None = None

    @field_validator("published_at")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        return coerce_utc(value)


class GenerationIntegrityReport(NormalizationModelBase):
    """A measured statement about a published generation, not a promise."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    generation_id: OpaqueIdentifier
    state: GenerationIntegrity
    content_digest: OpaqueIdentifier | None = None
    observed_digest: OpaqueIdentifier | None = None
    checked_partitions: int = 0
    failures: tuple[OpaqueIdentifier, ...] = ()

    @property
    def verified(self) -> bool:
        return self.state is GenerationIntegrity.VERIFIED

    @model_validator(mode="after")
    def _report_laws(self) -> GenerationIntegrityReport:
        if self.verified and self.failures:
            raise ValueError("a VERIFIED report cannot carry failures")
        if not self.verified and not self.failures:
            raise ValueError(
                f"state={self.state.value} must name at least one failure"
            )
        return self
