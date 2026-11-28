"""SENSOR-B5-I17 - duplicate and revision engine (bloc_05/05 sections 5-9).

The engine answers three questions and refuses to answer a fourth:

* **Are these rows one economic event?**  Only inside one economic identity key
  that contains provider AND venue, and only with hard provider identity.  A
  soft fingerprint flags a candidate; it never removes evidence.
* **How is the history ordered?**  By knowledge time, into append-only
  :class:`T1RevisionChain` links that keep their predecessor.  What was known at
  a cutoff is :func:`select_as_known_then`; a later correction is reported as
  deferred and is never selected for an earlier moment.
* **What did the two payloads do?**  Identical, updated, or contradictory.
  Contradictory is a reported conflict, never a silent winner.

The fourth question -- "bind this record to a replay contract" -- is the
deferred ``REPLAY_EVIDENCE_RECORD_BINDING_V1`` contract, and this package does
not answer it.  A revision chain is knowledge-time evidence, not a replay
binding; ``consumer.policy.REPLAY_RECORD_BINDING_ESTABLISHED`` stays ``False``
and the canonical query layer refuses strict replay while it does.

No network, no wall clock, no filesystem, no id generation, no provider import.
"""

from __future__ import annotations

from .enums import (
    AcquisitionPath,
    DedupeStrength,
    DuplicateClass,
    DuplicateRefusal,
    ObservationConflict,
    RevisionReason,
)
from .engine import (
    DUPLICATE_ENGINE_VERSION,
    RecordIdentityConflict,
    RevisionHistoryViolation,
    RevisionSelection,
    RevisionSelectionEntry,
    RevisionSelectionState,
    assert_published_history_append_only,
    economic_value_digest,
    group_duplicates,
    registration_for,
    select_as_known_then,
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
    "AcquisitionPath",
    "DedupeStrength",
    "DuplicateClass",
    "DuplicateGroup",
    "DuplicateGrouping",
    "DuplicateRefusal",
    "ObservationConflict",
    "RecordIdentityConflict",
    "RecordRegistration",
    "RevisionHistoryViolation",
    "RevisionReason",
    "RevisionSelection",
    "RevisionSelectionEntry",
    "RevisionSelectionState",
    "RevisionSlice",
    "T1RevisionChain",
    "assert_published_history_append_only",
    "economic_value_digest",
    "group_duplicates",
    "registration_for",
    "select_as_known_then",
]
