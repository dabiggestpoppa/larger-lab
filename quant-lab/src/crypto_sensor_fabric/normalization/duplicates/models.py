"""SENSOR-B5-I17 - records for duplicate grouping and revision history.

The models here are the engine's evidence, not its convenience.  Three choices
carry the frozen laws structurally:

* :class:`RecordRegistration` excludes every economic VALUE.  It carries a
  *digest* of the economic observation, so equality is decided by evidence
  rather than by a caller's word, and no normalized number becomes a grouping
  key.
* :class:`DuplicateGroup` keeps ``member_record_ids`` as the complete membership
  even when it collapses.  A collapse chooses ONE canonical row; it never
  removes a member from the record of what arrived.
* :class:`T1RevisionChain` is a link, not a replacement.  A revision has an
  ``original_t1_record_id`` that stays queryable, which is what makes
  ``AS_KNOWN_THEN`` possible at all.

No network, no wall clock, no filesystem.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, ConfigDict, Field, model_validator

from ...contracts.base import normalize_utc_datetimes
from ...contracts.enums import SensorFamily
from ..enums import NormalizationQualityFlag
from ..models import NormalizationModelBase, OpaqueIdentifier
from .enums import (
    AcquisitionPath,
    DedupeStrength,
    DuplicateClass,
    DuplicateRefusal,
    ObservationConflict,
    RevisionReason,
)

__all__ = [
    "DuplicateGroup",
    "DuplicateGrouping",
    "RecordRegistration",
    "RevisionSlice",
    "T1RevisionChain",
]

_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")


def _validate_digest(value: str) -> str:
    if not _SHA256_HEX_RE.match(value):
        raise ValueError(f"not a lowercase SHA-256 hex digest: {value!r}")
    return value


EconomicValueDigest = Annotated[str, AfterValidator(_validate_digest)]


class RecordRegistration(NormalizationModelBase):
    """One T1 record's duplicate-detection coordinates (05 sections 5-9).

    ``economic_value_digest`` is a digest of the economic observation only
    (family, provider, venue, instrument, contract, native identity, the time
    envelope and the native values).  Lineage, quality flags and the record id
    are deliberately outside it: two acquisitions of one event share a digest
    even though their lineages differ.

    ``first_known_at`` is the knowledge time the revision policy orders by.  A
    hard-identified registration without it is not ordered, and the group is
    refused rather than ordered by arrival.
    """

    record_id: OpaqueIdentifier
    sensor_family: SensorFamily
    provider: OpaqueIdentifier
    venue: OpaqueIdentifier
    native_instrument: OpaqueIdentifier
    contract_instance_id: OpaqueIdentifier | None = None
    native_identity_id: OpaqueIdentifier
    native_sequence_id: OpaqueIdentifier | None = None
    source_revision_id: OpaqueIdentifier | None = None
    dedupe_strength: DedupeStrength
    acquisition_path: AcquisitionPath = AcquisitionPath.UNKNOWN
    economic_value_digest: EconomicValueDigest
    first_known_at: datetime | None = None
    revision_reason: RevisionReason = RevisionReason.UNKNOWN

    @model_validator(mode="after")
    def _normalize_timestamps(self) -> RecordRegistration:
        return normalize_utc_datetimes(self)  # type: ignore[return-value]

    def economic_identity_key(self) -> str:
        """The ONE column set within which dedupe may even be considered.

        Provider and venue are inside the key on purpose: an aggregator's
        reading about a Binance event and a Kraken event are different
        observations, and similar values never merge them (05 section 8).
        """
        return "|".join(
            (
                self.sensor_family.value,
                self.provider,
                self.venue,
                self.native_instrument,
                self.contract_instance_id or "",
                self.native_identity_id,
                self.native_sequence_id or "",
            )
        )


class RevisionSlice(NormalizationModelBase):
    """One source revision's members and their within-revision classification.

    ``revision_id`` is Optional because an unstated revision is a real, recordable
    state -- and one that may never be collapsed.  A slice without a revision id
    therefore carries ``NO_SAFE_DEDUPE_KEY``/``POSSIBLE_DUPLICATE`` and no canonical
    member: absence is represented, not filled in with a placeholder id.
    """

    revision_id: OpaqueIdentifier | None = None
    record_ids: tuple[OpaqueIdentifier, ...] = Field(min_length=1)
    canonical_record_id: OpaqueIdentifier | None = None
    duplicate_class: DuplicateClass
    conflict: ObservationConflict
    first_known_at: datetime | None = None
    revision_reason: RevisionReason = RevisionReason.UNKNOWN

    @model_validator(mode="after")
    def _unique_members(self) -> RevisionSlice:
        if len(set(self.record_ids)) != len(self.record_ids):
            raise ValueError("record_ids contains duplicates")
        if (
            self.duplicate_class is DuplicateClass.REVISION
            and self.canonical_record_id is None
        ):
            raise ValueError("a revision slice must keep its canonical member")
        if (
            self.revision_id is None
            and self.canonical_record_id is not None
            and len(self.record_ids) > 1
        ):
            raise ValueError(
                "a slice without a source revision cannot collapse several rows: "
                "there is no revision to collapse them into"
            )
        if self.canonical_record_id is not None and (
            self.canonical_record_id not in self.record_ids
        ):
            raise ValueError("canonical_record_id is not a member of this slice")
        return self


class DuplicateGroup(NormalizationModelBase):
    """One economic identity's members, classified and never destructively cut.

    ``collapse`` means "an economic event may be represented by
    ``canonical_record_id``".  It is authorized only for hard identity with an
    agreeing payload, and even then every member stays in
    ``member_record_ids`` with its own lineage.
    """

    group_key: OpaqueIdentifier
    sensor_family: SensorFamily
    provider: OpaqueIdentifier
    venue: OpaqueIdentifier
    native_instrument: OpaqueIdentifier
    contract_instance_id: OpaqueIdentifier | None = None
    duplicate_class: DuplicateClass
    conflict: ObservationConflict
    collapse: bool
    revision_slices: tuple[RevisionSlice, ...] = Field(min_length=1)
    member_record_ids: tuple[OpaqueIdentifier, ...] = Field(min_length=1)
    canonical_record_id: OpaqueIdentifier | None = None
    flags: tuple[NormalizationQualityFlag, ...] = ()
    refusal: DuplicateRefusal | None = None

    @model_validator(mode="after")
    def _group_laws(self) -> DuplicateGroup:
        members = {
            record_id
            for slice_ in self.revision_slices
            for record_id in slice_.record_ids
        }
        if members != set(self.member_record_ids):
            raise ValueError(
                "member_record_ids must be exactly the union of the revision "
                "slices: a member can be classified, never silently dropped"
            )
        if len(set(self.member_record_ids)) != len(self.member_record_ids):
            raise ValueError("member_record_ids contains duplicates")
        if self.collapse:
            if self.canonical_record_id is None:
                raise ValueError("a collapsing group must name its canonical member")
            if self.canonical_record_id not in members:
                raise ValueError("canonical_record_id is not a member of this group")
            if self.refusal is not None:
                raise ValueError("a collapsing group cannot also carry a refusal")
            if not self._hard_identity:
                raise ValueError(
                    "only hard event identity may collapse rows (05 section 6): a "
                    "soft fingerprint flags candidates and removes nothing"
                )
        if (
            self.duplicate_class is DuplicateClass.REVISION
            and len(self.revision_slices) < 2
        ):
            raise ValueError("REVISION requires at least two source revisions")
        if (
            self.duplicate_class is not DuplicateClass.REVISION
            and len(self.revision_slices) > 1
            and self.refusal is None
        ):
            raise ValueError(
                f"{self.duplicate_class.value} describes one revision, but "
                f"{len(self.revision_slices)} are present without a refusal "
                "explaining why they could not be ordered"
            )
        if (
            not self.collapse
            and self.canonical_record_id is not None
            and len(self.member_record_ids) > 1
        ):
            raise ValueError(
                "a group with several members may name a canonical member only when "
                "it collapses: otherwise the choice of representative is unpriced"
            )
        return self

    @model_validator(mode="after")
    def _canonical_is_newest(self) -> DuplicateGroup:
        if self.duplicate_class is DuplicateClass.REVISION and self.collapse:
            newest = self.revision_slices[-1]
            if self.canonical_record_id != newest.canonical_record_id:
                raise ValueError(
                    "a revision group's canonical row must be the newest "
                    "revision's canonical member"
                )
        return self

    @property
    def _hard_identity(self) -> bool:
        return self.refusal not in (
            DuplicateRefusal.NO_SAFE_DEDUPE_KEY,
            DuplicateRefusal.SOFT_FINGERPRINT_ONLY,
        )

    @property
    def revision_ids(self) -> tuple[str | None, ...]:
        return tuple(slice_.revision_id for slice_ in self.revision_slices)


class T1RevisionChain(NormalizationModelBase):
    """One ordered link of a revision history (05 section 9).

    ``original_t1_record_id`` is retained by construction: a chain is an
    append-only record of what was known before, so a later revision never
    erases its predecessor.
    """

    original_t1_record_id: OpaqueIdentifier
    revised_t1_record_id: OpaqueIdentifier
    revision_reason: RevisionReason
    first_known_at: datetime
    source_revision_ref: OpaqueIdentifier
    original_source_revision_ref: OpaqueIdentifier
    revision_ordinal: int = Field(ge=2)
    group_key: OpaqueIdentifier

    @model_validator(mode="after")
    def _normalize_timestamps(self) -> T1RevisionChain:
        return normalize_utc_datetimes(self)  # type: ignore[return-value]

    @model_validator(mode="after")
    def _link_laws(self) -> T1RevisionChain:
        if self.original_t1_record_id == self.revised_t1_record_id:
            raise ValueError(
                "a revision link must join two different records: a revision that "
                "reuses its predecessor's identity is an overwrite"
            )
        if self.original_source_revision_ref == self.source_revision_ref:
            raise ValueError(
                "a revision link must join two different source revisions"
            )
        return self


class DuplicateGrouping(NormalizationModelBase):
    """The whole grouping result, with its chains and its aggregate refusals."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    groups: tuple[DuplicateGroup, ...]
    revision_chains: tuple[T1RevisionChain, ...] = ()

    @property
    def economic_event_count(self) -> int:
        """How many economic events the input represents, after collapses.

        A collapsing group counts once; a group that could not be collapsed
        counts once per member, because nothing was proven to be redundant.
        """
        return sum(
            1
            if group.collapse
            else max(1, len(group.member_record_ids))
            for group in self.groups
        )

    @property
    def refused_group_keys(self) -> tuple[str, ...]:
        return tuple(
            group.group_key for group in self.groups if group.refusal is not None
        )

    @property
    def refusals(self) -> tuple[DuplicateRefusal, ...]:
        seen: list[DuplicateRefusal] = []
        for group in self.groups:
            if group.refusal is not None and group.refusal not in seen:
                seen.append(group.refusal)
        return tuple(seen)

    def group_for(self, record_id: str) -> DuplicateGroup:
        for group in self.groups:
            if record_id in group.member_record_ids:
                return group
        raise KeyError(f"record {record_id!r} is not part of this grouping")
