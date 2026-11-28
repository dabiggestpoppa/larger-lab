"""SENSOR-B5-I17 - duplicate grouping, revision history and knowledge time.

Three laws decide this engine, and each is a place where the obvious
implementation is the wrong one:

**Similarity is not identity.**  Grouping happens inside one economic identity
key that includes provider AND venue (``bloc_05/05`` section 8).  Two venues
reporting similar values never meet, an aggregator's reading about one venue is
not that venue's own row, and no ``timestamp + symbol + value`` heuristic exists
here to be abused later.

**A collapse removes nothing.**  ``collapse`` decides that ONE canonical row may
represent an economic event; every member stays in the group with its own
lineage, and only hard provider identity may authorize it.  A soft fingerprint
flags candidates and changes no data (section 6).

**A revision is an append.**  Revisions are ordered by knowledge time, joined by
:class:`T1RevisionChain` links that keep their predecessor, and a changed
payload under one revision is a CONFLICT that is reported rather than resolved
(section 9).  An unchanged economic value under a new revision is still a
revision -- value equality is never used to collapse revisions.

**What this is not.**  No replay-evidence binding.  A revision chain says what
changed and when it became known; it does not bind a record to a replay
contract, and ``consumer.policy.REPLAY_RECORD_BINDING_ESTABLISHED`` stays
``False``.  Nothing here opens an approval manifest or claims provider
authority.

No network, no wall clock, no filesystem, no id generation.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from enum import Enum
from typing import Iterable

from pydantic import ConfigDict, field_validator, model_validator

from ...contracts.base import coerce_utc
from ..enums import NormalizationQualityFlag, _FLAG_ORDER
from ..lineage import compute_record_identity, compute_t1_record_id
from ..models import NormalizationModelBase, OpaqueIdentifier, T1BaseEnvelope
from .enums import (
    AcquisitionPath,
    DedupeStrength,
    DuplicateClass,
    DuplicateRefusal,
    ObservationConflict,
    RevisionReason,
)
from .models import (
    DuplicateGroup,
    DuplicateGrouping,
    RecordRegistration,
    RevisionSlice,
    T1RevisionChain,
)

__all__ = [
    "DUPLICATE_ENGINE_VERSION",
    "RecordIdentityConflict",
    "RevisionHistoryViolation",
    "RevisionSelection",
    "RevisionSelectionEntry",
    "RevisionSelectionState",
    "assert_published_history_append_only",
    "economic_value_digest",
    "group_duplicates",
    "registration_for",
    "select_as_known_then",
]

#: Version of the classification contract.  A change to WHAT is classified is a
#: new version, never a silent reinterpretation of a published grouping.
DUPLICATE_ENGINE_VERSION = "b5-i17-duplicates-1"

#: Deterministic witness preference when several acquisitions of one event
#: collapse: the live stream saw it first, then REST, then the archives.  This
#: is a CHOICE OF CANONICAL ROW, not a claim about which is more true.
_PATH_RANK = {
    AcquisitionPath.LIVE_STREAM: 0,
    AcquisitionPath.REST_HISTORY: 1,
    AcquisitionPath.DAILY_ARCHIVE: 2,
    AcquisitionPath.MONTHLY_ARCHIVE: 3,
    AcquisitionPath.UNKNOWN: 4,
}


class RecordIdentityConflict(ValueError):
    """Raised when one record id is registered twice with different coordinates."""


class RevisionHistoryViolation(ValueError):
    """Raised when published revision history would be rewritten."""


def economic_value_digest(record: T1BaseEnvelope) -> str:
    """Digest of the ECONOMIC observation only (05 sections 7-9).

    The time envelope and the native values are in; lineage references, quality
    flags, status and the record id are out.  Two acquisitions of one event
    therefore share a digest even though their lineages differ, while a changed
    price or quantity never collides with the original.
    """
    payload = {
        "sensor_family": record.sensor_family.value,
        "provider": record.provider,
        "venue": record.venue,
        "native_instrument": record.native_instrument,
        "contract_instance_id": record.contract_instance_id,
        "native_event_id": record.native_event_id,
        "native_sequence_id": record.native_sequence_id,
        "time": record.time.model_dump(mode="json"),
        "native_values": [
            quantity.model_dump(mode="json") for quantity in record.native_values
        ],
    }
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def registration_for(
    record: T1BaseEnvelope,
    *,
    dedupe_strength: DedupeStrength,
    acquisition_path: AcquisitionPath = AcquisitionPath.UNKNOWN,
    first_known_at: datetime | None = None,
    revision_reason: RevisionReason = RevisionReason.UNKNOWN,
) -> RecordRegistration:
    """Build a registration from the record itself (production interface).

    Identity coordinates are READ from the T1 envelope, so a caller cannot
    register a record under a key that differs from the one its evidence carries.
    """
    identity = compute_record_identity(
        record, generation_id=record.normalization_generation
    )
    return RecordRegistration(
        record_id=record.t1_record_id or compute_t1_record_id(identity),
        sensor_family=record.sensor_family,
        provider=record.provider,
        venue=record.venue,
        native_instrument=record.native_instrument,
        contract_instance_id=record.contract_instance_id,
        native_identity_id=identity.native_identity_id,
        native_sequence_id=identity.native_sequence_id,
        source_revision_id=record.source_revision_id,
        dedupe_strength=dedupe_strength,
        acquisition_path=acquisition_path,
        economic_value_digest=economic_value_digest(record),
        first_known_at=first_known_at,
        revision_reason=revision_reason,
    )


def group_duplicates(
    registrations: Iterable[RecordRegistration],
    *,
    published: DuplicateGrouping | None = None,
) -> DuplicateGrouping:
    """Classify every economic identity.  Deterministic over input order.

    ``published``, when supplied, is an already-published grouping whose history
    must survive unchanged: a difference is refused rather than merged.
    """
    items = sorted(
        registrations,
        key=lambda item: (item.record_id, _PATH_RANK[item.acquisition_path]),
    )
    _assert_consistent_re_execution(items)
    buckets: dict[str, list[RecordRegistration]] = {}
    for item in items:
        buckets.setdefault(item.economic_identity_key(), []).append(item)

    groups: list[DuplicateGroup] = []
    chains: list[T1RevisionChain] = []
    for key in sorted(buckets):
        group = _classify_group(key, buckets[key])
        groups.append(group)
        chains.extend(_chains_for(group, buckets[key]))

    grouping = DuplicateGrouping(groups=tuple(groups), revision_chains=tuple(chains))
    if published is not None:
        assert_published_history_append_only(published, grouping)
    return grouping


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------


def _flags(*members: NormalizationQualityFlag) -> tuple[NormalizationQualityFlag, ...]:
    return tuple(sorted(set(members), key=_FLAG_ORDER.__getitem__))


def _assert_consistent_re_execution(items: list[RecordRegistration]) -> None:
    """The SAME record id may be registered again; its coordinates may not move.

    A repeated execution, a re-observed acquisition or a second channel for one
    row are all legal and are classified.  One id carrying two different
    payloads, revisions or identities is not: that is a schema contradiction, and
    resolving it would be exactly the silent overwrite ``bloc_05/05`` section 9
    forbids.
    """
    compared = (
        "sensor_family",
        "provider",
        "venue",
        "native_instrument",
        "contract_instance_id",
        "native_identity_id",
        "native_sequence_id",
        "source_revision_id",
        "dedupe_strength",
        "economic_value_digest",
        "first_known_at",
        "revision_reason",
    )
    first_seen: dict[str, RecordRegistration] = {}
    for item in items:
        original = first_seen.setdefault(item.record_id, item)
        if original is item:
            continue
        for name in compared:
            if getattr(original, name) != getattr(item, name):
                raise RecordIdentityConflict(
                    f"record {item.record_id!r} is registered with conflicting "
                    f"{name}: one id is one row, and a changed payload is a new "
                    "revision, not an edited record"
                )


def _slice_for(revision: str | None, members: list[RecordRegistration]) -> RevisionSlice:
    """Classify the members that share one source revision.

    Repeated registrations of one record id collapse into one witness with the
    union of its acquisition paths; the paths are what distinguish an archive
    re-observation from a live capture of the same row.
    """
    witnesses: dict[str, set[AcquisitionPath]] = {}
    for item in members:
        witnesses.setdefault(item.record_id, set()).add(item.acquisition_path)
    paths = {path for seen in witnesses.values() for path in seen}
    ordered = sorted(
        members,
        key=lambda item: (_PATH_RANK[item.acquisition_path], item.record_id),
    )
    ordered_ids = tuple(
        dict.fromkeys(item.record_id for item in ordered)
    )
    digests = {item.economic_value_digest for item in ordered}
    knowledge_times = [item.first_known_at for item in ordered if item.first_known_at]
    first_known_at = min(knowledge_times) if knowledge_times else None

    if revision is None:
        if len(ordered_ids) == 1:
            return RevisionSlice(
                revision_id=None,
                record_ids=ordered_ids,
                canonical_record_id=ordered_ids[0],
                duplicate_class=DuplicateClass.NOT_DUPLICATE,
                conflict=ObservationConflict.IDENTICAL_VALUE,
                first_known_at=first_known_at,
                revision_reason=ordered[0].revision_reason,
            )
        # Several rows with no revision at all: nothing proves they are one
        # revision, so nothing may be collapsed into one.
        return RevisionSlice(
            revision_id=None,
            record_ids=ordered_ids,
            canonical_record_id=None,
            duplicate_class=DuplicateClass.POSSIBLE_DUPLICATE,
            conflict=ObservationConflict.NOT_COMPARABLE,
            first_known_at=first_known_at,
            revision_reason=ordered[0].revision_reason,
        )
    if len(digests) > 1:
        # Two payloads, one revision: report the conflict, choose nothing.
        return RevisionSlice(
            revision_id=revision,
            record_ids=ordered_ids,
            canonical_record_id=None,
            duplicate_class=DuplicateClass.POSSIBLE_DUPLICATE,
            conflict=ObservationConflict.CONTRADICTORY_VALUE,
            first_known_at=first_known_at,
            revision_reason=ordered[0].revision_reason,
        )
    if len(ordered_ids) == 1 and len(paths) == 1:
        # One row, one channel: nothing was proven redundant.
        return RevisionSlice(
            revision_id=revision,
            record_ids=ordered_ids,
            canonical_record_id=ordered_ids[0],
            duplicate_class=DuplicateClass.NOT_DUPLICATE,
            conflict=ObservationConflict.IDENTICAL_VALUE,
            first_known_at=first_known_at,
            revision_reason=ordered[0].revision_reason,
        )
    if paths == {AcquisitionPath.UNKNOWN}:
        duplicate_class = DuplicateClass.NO_SAFE_DEDUPE_KEY
    elif len(paths) == 1:
        duplicate_class = DuplicateClass.EXACT_SOURCE_DUPLICATE
    elif any(path.is_live for path in paths) and any(path.is_archive for path in paths):
        duplicate_class = DuplicateClass.LIVE_ARCHIVE_DUPLICATE
    elif any(path.is_archive for path in paths) and any(
        path is AcquisitionPath.REST_HISTORY for path in paths
    ):
        duplicate_class = DuplicateClass.REST_ARCHIVE_DUPLICATE
    else:
        duplicate_class = (
            DuplicateClass.SAME_PROVIDER_SAME_EVENT_DIFFERENT_ACQUISITION
        )
    if duplicate_class is DuplicateClass.NO_SAFE_DEDUPE_KEY:
        return RevisionSlice(
            revision_id=revision,
            record_ids=ordered_ids,
            canonical_record_id=None,
            duplicate_class=duplicate_class,
            conflict=ObservationConflict.NOT_COMPARABLE,
            first_known_at=first_known_at,
            revision_reason=ordered[0].revision_reason,
        )
    return RevisionSlice(
        revision_id=revision,
        record_ids=ordered_ids,
        canonical_record_id=ordered_ids[0],
        duplicate_class=duplicate_class,
        conflict=ObservationConflict.IDENTICAL_VALUE,
        first_known_at=first_known_at,
        revision_reason=ordered[0].revision_reason,
    )


def _slices_by_revision(
    members: list[RecordRegistration], *, ordered_by_time: bool
) -> list[RevisionSlice]:
    buckets: dict[str | None, list[RecordRegistration]] = {}
    for item in members:
        buckets.setdefault(item.source_revision_id, []).append(item)
    slices = [_slice_for(revision, group) for revision, group in buckets.items()]
    if ordered_by_time and all(
        slice_.first_known_at is not None for slice_ in slices
    ):
        return sorted(
            slices,
            key=lambda slice_: (slice_.first_known_at, slice_.revision_id or ""),
        )
    return sorted(slices, key=lambda slice_: slice_.revision_id or "")


def _base_group(
    key: str,
    first: RecordRegistration,
    *,
    duplicate_class: DuplicateClass,
    conflict: ObservationConflict,
    slices: list[RevisionSlice],
    flags: tuple[NormalizationQualityFlag, ...] = (),
    refusal: DuplicateRefusal | None = None,
    collapse: bool = False,
    canonical: str | None = None,
) -> DuplicateGroup:
    return DuplicateGroup(
        group_key=key,
        sensor_family=first.sensor_family,
        provider=first.provider,
        venue=first.venue,
        native_instrument=first.native_instrument,
        contract_instance_id=first.contract_instance_id,
        duplicate_class=duplicate_class,
        conflict=conflict,
        collapse=collapse,
        revision_slices=tuple(slices),
        member_record_ids=tuple(
            sorted(
                record_id
                for slice_ in slices
                for record_id in slice_.record_ids
            )
        ),
        canonical_record_id=canonical,
        flags=flags,
        refusal=refusal,
    )


def _classify_group(key: str, members: list[RecordRegistration]) -> DuplicateGroup:
    first = members[0]
    strengths = {item.dedupe_strength for item in members}

    # 1. No key at all, or only a heuristic one: flag, never remove.
    if DedupeStrength.NO_SAFE_DEDUPE in strengths:
        slices = _slices_by_revision(members, ordered_by_time=False)
        return _base_group(
            key,
            first,
            duplicate_class=DuplicateClass.NO_SAFE_DEDUPE_KEY,
            conflict=ObservationConflict.NOT_COMPARABLE,
            slices=[
                slice_.model_copy(
                    update={
                        "duplicate_class": DuplicateClass.NO_SAFE_DEDUPE_KEY,
                        "conflict": ObservationConflict.NOT_COMPARABLE,
                        "canonical_record_id": None,
                    }
                )
                for slice_ in slices
            ],
            flags=_flags(NormalizationQualityFlag.NO_SAFE_DEDUPE_KEY),
            refusal=DuplicateRefusal.NO_SAFE_DEDUPE_KEY,
        )
    if DedupeStrength.SOFT_FINGERPRINT in strengths:
        slices = _slices_by_revision(members, ordered_by_time=False)
        return _base_group(
            key,
            first,
            duplicate_class=DuplicateClass.POSSIBLE_DUPLICATE,
            conflict=ObservationConflict.NOT_COMPARABLE,
            slices=[
                slice_.model_copy(
                    update={
                        "duplicate_class": DuplicateClass.POSSIBLE_DUPLICATE,
                        "conflict": ObservationConflict.NOT_COMPARABLE,
                        "canonical_record_id": None,
                    }
                )
                for slice_ in slices
            ],
            flags=_flags(NormalizationQualityFlag.DUPLICATE_CANDIDATE),
            refusal=DuplicateRefusal.SOFT_FINGERPRINT_ONLY,
        )

    # 2. Hard identity, but the revision it belongs to is unstated.
    if len(members) > 1 and any(
        item.source_revision_id is None for item in members
    ):
        slices = _slices_by_revision(members, ordered_by_time=False)
        return _base_group(
            key,
            first,
            duplicate_class=DuplicateClass.POSSIBLE_DUPLICATE,
            conflict=ObservationConflict.NOT_COMPARABLE,
            slices=[
                slice_.model_copy(
                    update={
                        "duplicate_class": DuplicateClass.POSSIBLE_DUPLICATE,
                        "conflict": ObservationConflict.NOT_COMPARABLE,
                        "canonical_record_id": None,
                    }
                )
                for slice_ in slices
            ],
            flags=_flags(
                NormalizationQualityFlag.PIT_REVISION_UNCERTAIN,
                NormalizationQualityFlag.DUPLICATE_CANDIDATE,
            ),
            refusal=DuplicateRefusal.MISSING_REVISION_INFORMATION,
        )

    revisions = {item.source_revision_id for item in members}

    # 3. One revision: classify the acquisitions, then decide the collapse.
    if len(revisions) == 1:
        slice_ = _slice_for(next(iter(revisions)), members)
        if slice_.conflict is ObservationConflict.CONTRADICTORY_VALUE:
            return _base_group(
                key,
                first,
                duplicate_class=DuplicateClass.POSSIBLE_DUPLICATE,
                conflict=ObservationConflict.CONTRADICTORY_VALUE,
                slices=[slice_],
                flags=_flags(
                    NormalizationQualityFlag.SOURCE_DISAGREEMENT,
                    NormalizationQualityFlag.DUPLICATE_CANDIDATE,
                ),
                refusal=DuplicateRefusal.CONTRADICTORY_VALUES_SAME_REVISION,
            )
        collapses = (
            slice_.duplicate_class is not DuplicateClass.NOT_DUPLICATE
            and slice_.canonical_record_id is not None
        )
        return _base_group(
            key,
            first,
            duplicate_class=slice_.duplicate_class,
            conflict=slice_.conflict,
            slices=[slice_],
            flags=(
                _flags(NormalizationQualityFlag.DUPLICATE_CONFIRMED)
                if collapses
                else ()
            ),
            collapse=collapses,
            canonical=slice_.canonical_record_id,
        )

    # 4. Several revisions: order by knowledge time or refuse to order.
    if any(item.first_known_at is None for item in members):
        slices = _slices_by_revision(members, ordered_by_time=False)
        return _base_group(
            key,
            first,
            duplicate_class=DuplicateClass.POSSIBLE_DUPLICATE,
            conflict=ObservationConflict.NOT_COMPARABLE,
            slices=[
                slice_.model_copy(
                    update={
                        "duplicate_class": DuplicateClass.POSSIBLE_DUPLICATE,
                        "canonical_record_id": None,
                    }
                )
                for slice_ in slices
            ],
            flags=_flags(NormalizationQualityFlag.PIT_REVISION_UNCERTAIN),
            refusal=DuplicateRefusal.KNOWLEDGE_TIME_MISSING,
        )

    slices = _slices_by_revision(members, ordered_by_time=True)
    digests = {item.economic_value_digest for item in members}
    conflict = (
        ObservationConflict.IDENTICAL_VALUE
        if len(digests) == 1
        else ObservationConflict.UPDATED_VALUE
    )
    every_slice_canonical = all(
        slice_.canonical_record_id is not None for slice_ in slices
    )
    flags = {NormalizationQualityFlag.REVISION_PRESENT}
    if not every_slice_canonical:
        flags.add(NormalizationQualityFlag.SOURCE_DISAGREEMENT)
    if every_slice_canonical and any(
        len(slice_.record_ids) > 1 for slice_ in slices
    ):
        flags.add(NormalizationQualityFlag.DUPLICATE_CONFIRMED)
    return _base_group(
        key,
        first,
        duplicate_class=DuplicateClass.REVISION,
        conflict=conflict,
        slices=slices,
        flags=_flags(*flags),
        refusal=(
            None
            if every_slice_canonical
            else DuplicateRefusal.CONTRADICTORY_VALUES_SAME_REVISION
        ),
        collapse=every_slice_canonical,
        canonical=(
            slices[-1].canonical_record_id if every_slice_canonical else None
        ),
    )


def _chains_for(
    group: DuplicateGroup, members: list[RecordRegistration]
) -> list[T1RevisionChain]:
    """One link per consecutive revision pair.  No link, no revision history."""
    if group.duplicate_class is not DuplicateClass.REVISION or not group.collapse:
        return []
    by_revision: dict[str | None, RecordRegistration] = {}
    for item in members:
        by_revision.setdefault(item.source_revision_id, item)
    chains: list[T1RevisionChain] = []
    for ordinal in range(1, len(group.revision_slices)):
        previous = group.revision_slices[ordinal - 1]
        current = group.revision_slices[ordinal]
        assert previous.canonical_record_id is not None  # guaranteed by collapse
        assert current.canonical_record_id is not None
        assert current.first_known_at is not None
        registration = by_revision[current.revision_id]
        chains.append(
            T1RevisionChain(
                original_t1_record_id=previous.canonical_record_id,
                revised_t1_record_id=current.canonical_record_id,
                revision_reason=registration.revision_reason,
                first_known_at=current.first_known_at,
                source_revision_ref=current.revision_id or "",
                original_source_revision_ref=previous.revision_id or "",
                revision_ordinal=ordinal + 1,
                group_key=group.group_key,
            )
        )
    return chains


# ---------------------------------------------------------------------------
# Append-only published history
# ---------------------------------------------------------------------------


def assert_published_history_append_only(
    published: DuplicateGrouping, observed: DuplicateGrouping
) -> None:
    """Refuse any rewrite of published revision history (05 sections 1 and 9).

    Additions are legal -- a new revision, a new group, a new chain link.  What
    is illegal is a published record disappearing from its group, a published
    slice losing a member, a chain link changing, or a published canonical row
    being replaced within the same revision.  A correction is a NEW revision,
    never an edited history.
    """
    observed_groups = {group.group_key: group for group in observed.groups}
    for group in published.groups:
        current = observed_groups.get(group.group_key)
        if current is None:
            raise RevisionHistoryViolation(
                f"published group {group.group_key!r} disappeared from the "
                "observed grouping: published history is append-only"
            )
        missing = set(group.member_record_ids) - set(current.member_record_ids)
        if missing:
            raise RevisionHistoryViolation(
                f"published group {group.group_key!r} lost member(s) "
                f"{sorted(missing)}: a member may be added, never removed"
            )
        for index, slice_ in enumerate(group.revision_slices):
            if index >= len(current.revision_slices):
                raise RevisionHistoryViolation(
                    f"published revision {slice_.revision_id!r} of "
                    f"{group.group_key!r} disappeared"
                )
            observed_slice = current.revision_slices[index]
            if observed_slice.revision_id != slice_.revision_id:
                raise RevisionHistoryViolation(
                    f"published revision order of {group.group_key!r} changed at "
                    f"index {index}: {slice_.revision_id!r} -> "
                    f"{observed_slice.revision_id!r}"
                )
            lost = set(slice_.record_ids) - set(observed_slice.record_ids)
            if lost:
                raise RevisionHistoryViolation(
                    f"published revision {slice_.revision_id!r} lost member(s) "
                    f"{sorted(lost)}"
                )
            if (
                slice_.canonical_record_id is not None
                and observed_slice.canonical_record_id
                != slice_.canonical_record_id
                and observed_slice.revision_id == slice_.revision_id
                and set(observed_slice.record_ids) == set(slice_.record_ids)
            ):
                raise RevisionHistoryViolation(
                    f"published revision {slice_.revision_id!r} changed its "
                    "canonical member without a new revision"
                )

    observed_chains = {
        (chain.group_key, chain.revision_ordinal): chain
        for chain in observed.revision_chains
    }
    for chain in published.revision_chains:
        observed_chain = observed_chains.get((chain.group_key, chain.revision_ordinal))
        if observed_chain is None:
            raise RevisionHistoryViolation(
                f"published revision link {chain.revision_ordinal} of "
                f"{chain.group_key!r} disappeared"
            )
        if observed_chain != chain:
            raise RevisionHistoryViolation(
                f"published revision link {chain.revision_ordinal} of "
                f"{chain.group_key!r} changed: a chain link is immutable once "
                "published"
            )


# ---------------------------------------------------------------------------
# AS_KNOWN_THEN
# ---------------------------------------------------------------------------


class RevisionSelectionState(str, Enum):
    """What a cutoff could and could not see (05 sections 9 and 18)."""

    SELECTED = "SELECTED"
    #: The identity exists but no revision was known at the cutoff.
    NOT_YET_KNOWN = "NOT_YET_KNOWN"
    #: Several rows are visible and no rule selects exactly one.
    AMBIGUOUS = "AMBIGUOUS"
    #: Knowledge time is missing, so no cutoff claim is possible at all.
    UNORDERABLE = "UNORDERABLE"

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.value


class RevisionSelectionEntry(NormalizationModelBase):
    """One identity's visible revision at one cutoff, with what stayed hidden."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    group_key: OpaqueIdentifier
    state: RevisionSelectionState
    selected_record_id: OpaqueIdentifier | None = None
    selected_revision_id: OpaqueIdentifier | None = None
    visible_revision_ids: tuple[OpaqueIdentifier, ...] = ()
    deferred_revision_ids: tuple[OpaqueIdentifier, ...] = ()
    candidate_record_ids: tuple[OpaqueIdentifier, ...] = ()

    @model_validator(mode="after")
    def _selection_laws(self) -> RevisionSelectionEntry:
        if self.state is RevisionSelectionState.SELECTED:
            if self.selected_record_id is None:
                raise ValueError("a SELECTED entry must name its record")
        elif self.selected_record_id is not None:
            raise ValueError(
                f"state={self.state.value} must not name a selected record"
            )
        overlapping = set(self.visible_revision_ids) & set(
            self.deferred_revision_ids
        )
        if overlapping:
            raise ValueError(
                f"revision(s) {sorted(overlapping)} are both visible and deferred"
            )
        return self


class RevisionSelection(NormalizationModelBase):
    """Every identity's AS_KNOWN_THEN answer at one cutoff."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    cutoff: datetime
    entries: tuple[RevisionSelectionEntry, ...]

    @field_validator("cutoff")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        return coerce_utc(value)

    @property
    def deferred_revision_ids(self) -> tuple[str, ...]:
        return tuple(
            revision
            for entry in self.entries
            for revision in entry.deferred_revision_ids
        )

    def entry_for(self, group_key: str) -> RevisionSelectionEntry:
        for entry in self.entries:
            if entry.group_key == group_key:
                return entry
        raise KeyError(f"no selection for group {group_key!r}")


def select_as_known_then(
    grouping: DuplicateGrouping, *, cutoff: datetime
) -> RevisionSelection:
    """Resolve each identity to the revision known AT the cutoff (05 section 9).

    Revisions whose knowledge time is after the cutoff are reported as
    ``deferred`` and are never selected: a later correction cannot enter an
    earlier replay, which is the leakage this function exists to prevent.
    """
    if cutoff.tzinfo is None or cutoff.utcoffset() is None:
        raise ValueError(
            "cutoff must be timezone-aware: a naive cutoff has no defensible "
            "relationship to a UTC knowledge time"
        )
    moment = coerce_utc(cutoff)
    entries: list[RevisionSelectionEntry] = []
    for group in grouping.groups:
        entries.append(_select_group(group, moment))
    return RevisionSelection(cutoff=moment, entries=tuple(entries))


def _select_group(
    group: DuplicateGroup, cutoff: datetime
) -> RevisionSelectionEntry:
    slices = group.revision_slices
    if any(slice_.first_known_at is None for slice_ in slices):
        return RevisionSelectionEntry(
            group_key=group.group_key,
            state=RevisionSelectionState.UNORDERABLE,
            candidate_record_ids=group.member_record_ids,
        )
    visible = [
        slice_ for slice_ in slices if slice_.first_known_at <= cutoff  # type: ignore[operator]
    ]
    deferred = [
        slice_ for slice_ in slices if slice_.first_known_at > cutoff  # type: ignore[operator]
    ]
    visible_ids = tuple(
        slice_.revision_id for slice_ in visible if slice_.revision_id is not None
    )
    deferred_ids = tuple(
        slice_.revision_id for slice_ in deferred if slice_.revision_id is not None
    )
    if not visible:
        return RevisionSelectionEntry(
            group_key=group.group_key,
            state=RevisionSelectionState.NOT_YET_KNOWN,
            visible_revision_ids=visible_ids,
            deferred_revision_ids=deferred_ids,
        )
    newest = visible[-1]
    if newest.canonical_record_id is not None and group.collapse:
        return RevisionSelectionEntry(
            group_key=group.group_key,
            state=RevisionSelectionState.SELECTED,
            selected_record_id=newest.canonical_record_id,
            selected_revision_id=newest.revision_id,
            visible_revision_ids=visible_ids,
            deferred_revision_ids=deferred_ids,
        )
    if len(newest.record_ids) == 1 and group.duplicate_class is not DuplicateClass.REVISION:
        return RevisionSelectionEntry(
            group_key=group.group_key,
            state=RevisionSelectionState.SELECTED,
            selected_record_id=newest.record_ids[0],
            selected_revision_id=newest.revision_id,
            visible_revision_ids=visible_ids,
            deferred_revision_ids=deferred_ids,
        )
    return RevisionSelectionEntry(
        group_key=group.group_key,
        state=RevisionSelectionState.AMBIGUOUS,
        visible_revision_ids=visible_ids,
        deferred_revision_ids=deferred_ids,
        candidate_record_ids=newest.record_ids,
    )
