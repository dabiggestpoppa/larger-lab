"""SENSOR-B5-I17 - frozen duplicate and revision vocabularies.

Every member set is copied from ``bloc_05/05``.  Adding a member is a plan
change requiring operator review, never a convenience.

**These are not aliases of one another.**  ``DuplicateClass`` answers "what is
this row's relationship to the others with the same identity"; ``DedupeStrength``
answers "how strong is the provider's own event identity"; ``AcquisitionPath``
answers "through which channel did these bytes arrive".  Collapsing any two of
them is how a soft fingerprint becomes a destructive delete.

No network, no wall clock, no filesystem: a classification input, a
classification out.
"""

from __future__ import annotations

from enum import Enum

__all__ = [
    "AcquisitionPath",
    "DedupeStrength",
    "DuplicateClass",
    "DuplicateRefusal",
    "ObservationConflict",
    "RevisionReason",
]


class _StrEnum(str, Enum):
    """Deterministic string-valued enum base (values equal member names)."""

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.value


class DedupeStrength(_StrEnum):
    """How strongly a provider mapping identifies ONE event (05 section 6).

    Frozen set: ``HARD_PROVIDER_ID``, ``HARD_SEQUENCE_KEY``,
    ``COMPOSITE_EXACT_KEY``, ``SOFT_FINGERPRINT``, ``NO_SAFE_DEDUPE``.

    HARD strengths may authorize an ECONOMIC collapse while preserving every
    acquisition.  ``SOFT_FINGERPRINT`` may only flag a candidate, and
    ``NO_SAFE_DEDUPE`` says there is no key at all -- not a weak key, no key.
    """

    HARD_PROVIDER_ID = "HARD_PROVIDER_ID"
    HARD_SEQUENCE_KEY = "HARD_SEQUENCE_KEY"
    COMPOSITE_EXACT_KEY = "COMPOSITE_EXACT_KEY"
    SOFT_FINGERPRINT = "SOFT_FINGERPRINT"
    NO_SAFE_DEDUPE = "NO_SAFE_DEDUPE"

    @property
    def is_hard(self) -> bool:
        """Whether this strength can PROVE same-event identity."""
        return self in _HARD_STRENGTHS


_HARD_STRENGTHS = frozenset(
    {
        DedupeStrength.HARD_PROVIDER_ID,
        DedupeStrength.HARD_SEQUENCE_KEY,
        DedupeStrength.COMPOSITE_EXACT_KEY,
    }
)


class AcquisitionPath(_StrEnum):
    """Through which channel the exact bytes arrived (05 section 7).

    The frozen document names live WebSocket, REST history, daily archive and
    monthly archive.  ``UNKNOWN`` is the fail-closed member: a path that was not
    recorded cannot be used to prove that two arrivals were the same channel,
    and it is never silently treated as a different one either.
    """

    LIVE_STREAM = "LIVE_STREAM"
    REST_HISTORY = "REST_HISTORY"
    DAILY_ARCHIVE = "DAILY_ARCHIVE"
    MONTHLY_ARCHIVE = "MONTHLY_ARCHIVE"
    UNKNOWN = "UNKNOWN"

    @property
    def is_live(self) -> bool:
        return self is AcquisitionPath.LIVE_STREAM

    @property
    def is_archive(self) -> bool:
        return self in (
            AcquisitionPath.DAILY_ARCHIVE,
            AcquisitionPath.MONTHLY_ARCHIVE,
        )


class DuplicateClass(_StrEnum):
    """The frozen duplicate taxonomy (05 section 5).

    These eight are deliberately NOT collapsed into one ``drop_duplicates()``.
    ``REVISION`` is a relation between RECORDS, not a duplicate of one: the
    original stays queryable.
    """

    EXACT_SOURCE_DUPLICATE = "EXACT_SOURCE_DUPLICATE"
    SAME_PROVIDER_SAME_EVENT_DIFFERENT_ACQUISITION = (
        "SAME_PROVIDER_SAME_EVENT_DIFFERENT_ACQUISITION"
    )
    REST_ARCHIVE_DUPLICATE = "REST_ARCHIVE_DUPLICATE"
    LIVE_ARCHIVE_DUPLICATE = "LIVE_ARCHIVE_DUPLICATE"
    REVISION = "REVISION"
    POSSIBLE_DUPLICATE = "POSSIBLE_DUPLICATE"
    NOT_DUPLICATE = "NOT_DUPLICATE"
    NO_SAFE_DEDUPE_KEY = "NO_SAFE_DEDUPE_KEY"


class ObservationConflict(_StrEnum):
    """How the economic payloads inside one identity relate (05 section 7).

    ``UPDATED_VALUE`` is the ordinary revision case; ``CONTRADICTORY_VALUE`` is
    the case the plan forbids resolving silently, in either direction.
    """

    IDENTICAL_VALUE = "IDENTICAL_VALUE"
    UPDATED_VALUE = "UPDATED_VALUE"
    CONTRADICTORY_VALUE = "CONTRADICTORY_VALUE"
    NOT_COMPARABLE = "NOT_COMPARABLE"


class RevisionReason(_StrEnum):
    """Why a revision supersedes its predecessor (05 section 9).

    ``UNKNOWN`` is a real, recorded answer.  An unstated reason is never
    upgraded into a guessed one, and it does not make the revision disappear.
    """

    PROVIDER_CORRECTION = "PROVIDER_CORRECTION"
    SOURCE_MUTATION = "SOURCE_MUTATION"
    SEMANTIC_CORRECTION = "SEMANTIC_CORRECTION"
    NORMALIZATION_REBUILD = "NORMALIZATION_REBUILD"
    UNKNOWN = "UNKNOWN"


class DuplicateRefusal(_StrEnum):
    """Why the engine declined to collapse (or to order) a group.

    Each member is a distinct evidentiary situation, so a caller can act on the
    exact one instead of a generic "ambiguous".
    """

    #: A member's mapping declares no safe dedupe key at all.
    NO_SAFE_DEDUPE_KEY = "NO_SAFE_DEDUPE_KEY"
    #: A member is only a heuristic candidate.
    SOFT_FINGERPRINT_ONLY = "SOFT_FINGERPRINT_ONLY"
    #: A hard-identified member carries no source revision id.
    MISSING_REVISION_INFORMATION = "MISSING_REVISION_INFORMATION"
    #: A hard-identified member carries no knowledge time, so revisions cannot
    #: be ordered in time and AS_KNOWN_THEN is impossible.
    KNOWLEDGE_TIME_MISSING = "KNOWLEDGE_TIME_MISSING"
    #: Two payloads claim one source revision: a conflict, never an overwrite.
    CONTRADICTORY_VALUES_SAME_REVISION = "CONTRADICTORY_VALUES_SAME_REVISION"
    #: Two members of one revision disagree about their acquisition channel.
    ACQUISITION_PATH_CONFLICT = "ACQUISITION_PATH_CONFLICT"
    #: The tenant is trying to rewrite published revision history.
    PUBLISHED_HISTORY_MUTATION = "PUBLISHED_HISTORY_MUTATION"
