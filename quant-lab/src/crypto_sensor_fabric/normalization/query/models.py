"""SENSOR-B5-I19 - the explicit query contract of the canonical T1 boundary.

A canonical query is only as safe as its REQUIRED arguments.  Every ambiguous
dimension is therefore mandatory and has no default that could be mistaken for a
choice (``bloc_05/05`` section 18):

* ``generation_id`` -- a query never guesses which generation it means;
* ``sensor_family`` -- a query never merges families;
* ``revision_mode`` -- and, for ``AS_KNOWN_THEN``, a ``knowledge_cutoff``;
* ``require_lineage_verified`` -- the research-safe default is ``True``;
* ``minimum_quality`` and ``coverage_requirement`` -- "no blocking flags" is the
  strict default, and "any" must be chosen.

What a query result may carry is equally explicit: rows, TYPED absences, and
refusals.  Never a zero for a missing observation, never a row from another
provider, generation or revision to fill a gap, and never a provisional value
promoted into a canonical field.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import ConfigDict, Field, field_validator, model_validator

from ...contracts.base import coerce_utc
from ...contracts.enums import SensorFamily
from ..enums import NormalizationStatus, QualityDimensionState
from ..models import NormalizationModelBase, OpaqueIdentifier, T1BaseEnvelope

__all__ = [
    "ABSENCE_REASONS",
    "EXCLUSION_REASONS",
    "CoverageRequirement",
    "QualityMinimum",
    "QueryAbsence",
    "QueryRecordExclusion",
    "QueryRefusal",
    "QueryRevisionMode",
    "T1Query",
    "T1QueryResult",
    "T1QueryRow",
]


class _StrEnum(str, Enum):
    """Deterministic string-valued enum base (values equal member names)."""

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.value


class QueryRevisionMode(_StrEnum):
    """How a query resolves several revisions of one observation.

    ``AS_KNOWN_THEN`` is point-in-time: only revisions whose market availability
    precedes the cutoff are visible, so a later correction cannot leak backward.
    ``LATEST_VERIFIED`` is the explicitly retrospective choice.  The default
    ``ERROR_ON_AMBIGUITY`` refuses rather than choosing at all.
    """

    AS_KNOWN_THEN = "AS_KNOWN_THEN"
    LATEST_VERIFIED = "LATEST_VERIFIED"
    ERROR_ON_AMBIGUITY = "ERROR_ON_AMBIGUITY"


class QualityMinimum(_StrEnum):
    """The weakest quality a returned row may carry."""

    #: Any recorded row, including native-only and flagged ones.
    ANY_RECORDED = "ANY_RECORDED"
    #: No flag a frozen gate treats as failed (the strict default).
    NO_BLOCKING_FLAGS = "NO_BLOCKING_FLAGS"
    #: Lineage, source integrity and coverage all VERIFIED.
    VERIFIED_CORE = "VERIFIED_CORE"


class CoverageRequirement(_StrEnum):
    """The coverage state a returned row must demonstrate."""

    ANY = "ANY"
    COMPLETE_SOURCE_BOUNDARY = "COMPLETE_SOURCE_BOUNDARY"
    COMPLETE_OR_EMPTY_CONFIRMED = "COMPLETE_OR_EMPTY_CONFIRMED"


class QueryRefusal(_StrEnum):
    """Why the boundary refused -- each a distinct, actionable cause."""

    #: The generation is not published under this root.
    GENERATION_NOT_PUBLISHED = "GENERATION_NOT_PUBLISHED"
    #: The generation exists but does not measure up to its own record.
    GENERATION_UNVERIFIED = "GENERATION_UNVERIFIED"
    #: The generation publishes no partition for the requested family.
    NO_PARTITION_FOR_FAMILY = "NO_PARTITION_FOR_FAMILY"
    #: A stored row could not be parsed: the generation is not queryable.
    CORRUPT_ROW = "CORRUPT_ROW"
    #: Several revisions are visible and the mode forbids choosing.
    AMBIGUOUS_REVISION = "AMBIGUOUS_REVISION"
    #: A revision decision needed availability evidence the row does not carry.
    KNOWLEDGE_TIME_MISSING = "KNOWLEDGE_TIME_MISSING"
    #: A requested field is not a field of this family's canonical record.
    UNAUTHORIZED_SEMANTIC_FIELD = "UNAUTHORIZED_SEMANTIC_FIELD"
    #: Replay eligibility was required, and the binding contract is deferred.
    REPLAY_BINDING_UNRESOLVED = "REPLAY_BINDING_UNRESOLVED"
    #: Two selected rows where one supersedes the other.
    SUPERSESSION_DOUBLE_COUNT = "SUPERSESSION_DOUBLE_COUNT"
    #: ``AS_KNOWN_THEN`` was requested without a usable cutoff.
    CUTOFF_REQUIRED = "CUTOFF_REQUIRED"


#: Absence is ALWAYS typed.  Every member answers "why is there no row", and
#: none of them may be rendered as a zero, an empty string or a null value.
ABSENCE_REASONS = (
    "SCOPE_NOT_OBSERVED",
    "TIME_BLOCKED",
    "QUALITY_BELOW_MINIMUM",
    "COVERAGE_BELOW_MINIMUM",
    "LINEAGE_NOT_VERIFIED",
    "NATIVE_ONLY_EXCLUDED",
    "STALE_OBSERVATION",
    "REPLAY_BINDING_UNRESOLVED",
    "REVISION_NOT_YET_KNOWN",
    "FIELD_BLOCKED",
)


class T1Query(NormalizationModelBase):
    """The mandatory, explicit shape of a canonical T1 query."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    generation_id: OpaqueIdentifier
    sensor_family: SensorFamily
    providers: tuple[OpaqueIdentifier, ...] = ()
    venues: tuple[OpaqueIdentifier, ...] = ()
    instruments: tuple[OpaqueIdentifier, ...] = ()
    contract_instance_id: OpaqueIdentifier | None = None
    revision_mode: QueryRevisionMode = QueryRevisionMode.ERROR_ON_AMBIGUITY
    knowledge_cutoff: datetime | None = None
    minimum_quality: QualityMinimum = QualityMinimum.NO_BLOCKING_FLAGS
    coverage_requirement: CoverageRequirement = CoverageRequirement.ANY
    require_lineage_verified: bool = True
    require_replay_eligibility: bool = False
    #: W2-O5: a NATIVE_ONLY row asserts no canonical value, so the strict
    #: research default excludes it rather than requiring every consumer to know
    #: it must opt OUT.  ``True`` is an explicit request, never an implicit one.
    include_native_only: bool = False
    requested_fields: tuple[OpaqueIdentifier, ...] = ()
    freshness_bound_seconds: int | None = Field(default=None, gt=0)

    @field_validator("knowledge_cutoff")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        return coerce_utc(value) if value is not None else None

    @model_validator(mode="after")
    def _query_laws(self) -> T1Query:
        if (
            self.revision_mode is QueryRevisionMode.AS_KNOWN_THEN
            and self.knowledge_cutoff is None
        ):
            raise ValueError(
                "revision_mode=AS_KNOWN_THEN requires knowledge_cutoff: a "
                "point-in-time query without a moment is not point-in-time"
            )
        for name in ("providers", "venues", "instruments", "requested_fields"):
            values = getattr(self, name)
            if len(set(values)) != len(values):
                raise ValueError(f"{name} contains duplicates")
        return self


class T1QueryRow(NormalizationModelBase):
    """One returned row, with the selection facts that produced it."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    record: T1BaseEnvelope
    revision_id: OpaqueIdentifier
    market_available_at: datetime | None = None
    superseded_record_ids: tuple[OpaqueIdentifier, ...] = ()
    projection: dict[str, Any] = Field(default_factory=dict)

    @field_validator("market_available_at")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        return coerce_utc(value) if value is not None else None


class QueryAbsence(NormalizationModelBase):
    """A scope that produced no row, and the typed reason why."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: OpaqueIdentifier | None = None
    venue: OpaqueIdentifier | None = None
    native_instrument: OpaqueIdentifier | None = None
    reason: OpaqueIdentifier
    record_ids: tuple[OpaqueIdentifier, ...] = ()

    @model_validator(mode="after")
    def _reason_is_typed(self) -> QueryAbsence:
        if self.reason not in ABSENCE_REASONS:
            raise ValueError(
                f"{self.reason!r} is not a declared absence reason: absence is "
                "typed, never free text"
            )
        return self


#: Reasons a RECORD can be excluded from a result.  A superset of the scope
#: absence vocabulary, because an individual record can also be superseded by
#: the selected revision of its own identity, or ambiguous.
EXCLUSION_REASONS = ABSENCE_REASONS + (
    "SUPERSEDED_BY_SELECTED_REVISION",
    "AMBIGUOUS_REVISION",
)


class QueryRecordExclusion(NormalizationModelBase):
    """One excluded RECORD, named in the scope it was observed in.

    A record exclusion is NOT an absence.  The scope produced rows; this record
    in it did not become a selected observation, and this says why with the
    record's own identifier instead of borrowing another scope's or an
    aggregate's.

    ``audit_only`` marks the entry as diagnostic: a consumer may not present it
    as a row, and it never substitutes for an observation.  ``contains_future_records``
    is derived from the reason, so a point-in-time reader can tell a withheld
    later revision from a record that was merely of insufficient quality.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: OpaqueIdentifier | None = None
    venue: OpaqueIdentifier | None = None
    native_instrument: OpaqueIdentifier | None = None
    reason: OpaqueIdentifier
    record_ids: tuple[OpaqueIdentifier, ...] = ()
    record_count: int = Field(default=0, ge=0)
    audit_only: bool = True

    @property
    def contains_future_records(self) -> bool:
        return self.reason == "REVISION_NOT_YET_KNOWN"

    @model_validator(mode="after")
    def _law(self) -> QueryRecordExclusion:
        if self.reason not in EXCLUSION_REASONS:
            raise ValueError(
                f"{self.reason!r} is not a declared exclusion reason: an "
                "exclusion is typed, never free text"
            )
        if self.record_count and self.record_count < len(self.record_ids):
            raise ValueError(
                "record_count cannot be smaller than the identifiers reported"
            )
        return self


class ReplayBindingSummary(NormalizationModelBase):
    """One row's per-record replay-binding verdict, as the boundary measured it.

    The global ``REPLAY_RECORD_BINDING_ESTABLISHED`` boolean describes whether
    the contract is integrated at all; it is never evidence that THIS row's
    evidence belongs to it.  This summary is that evidence, per record.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    record_id: OpaqueIdentifier
    state: OpaqueIdentifier
    bound: bool
    failures: tuple[OpaqueIdentifier, ...] = ()


class T1QueryResult(NormalizationModelBase):
    """Rows, typed absences, record exclusions, refusals and contract state."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    generation_id: OpaqueIdentifier
    generation_digest: OpaqueIdentifier | None = None
    sensor_family: SensorFamily
    revision_mode: QueryRevisionMode
    knowledge_cutoff: datetime | None = None
    rows: tuple[T1QueryRow, ...] = ()
    absences: tuple[QueryAbsence, ...] = ()
    #: Records that were IN an observed scope but did not become rows.  Kept
    #: apart from ``absences``: an observed scope is never reported absent.
    record_exclusions: tuple[QueryRecordExclusion, ...] = ()
    #: Per-record replay-binding verdicts, when bindings were supplied.
    replay_binding_verdicts: tuple[ReplayBindingSummary, ...] = ()
    refusals: tuple[QueryRefusal, ...] = ()
    partitions_examined: int = 0
    rows_examined: int = 0
    #: Rows that existed but were NOT visible at the cutoff.  Reported so a
    #: point-in-time reader can see what was withheld instead of inferring it.
    deferred_record_ids: tuple[OpaqueIdentifier, ...] = ()
    #: ``INTEGRATION_REQUIRED`` when the query touched the deferred replay
    #: binding; ``None`` when it did not.
    integration_state: OpaqueIdentifier | None = None
    #: The generation's own source-revision mode, echoed rather than assumed.
    source_revision_mode: OpaqueIdentifier | None = None

    @property
    def refused(self) -> bool:
        return bool(self.refusals)

    @property
    def row_count(self) -> int:
        return len(self.rows)

    def record_ids(self) -> tuple[str, ...]:
        return tuple(
            row.record.t1_record_id for row in self.rows if row.record.t1_record_id
        )

    def absence_for(
        self, *, provider: str | None = None, venue: str | None = None
    ) -> QueryAbsence:
        for absence in self.absences:
            if absence.provider == provider and absence.venue == venue:
                return absence
        raise KeyError(f"no absence recorded for {provider!r}/{venue!r}")

    def exclusion_for(
        self,
        *,
        reason: str,
        provider: str | None = None,
        venue: str | None = None,
        native_instrument: str | None = None,
    ) -> QueryRecordExclusion:
        for exclusion in self.record_exclusions:
            if (
                exclusion.reason == reason
                and exclusion.provider == provider
                and exclusion.venue == venue
                and (
                    native_instrument is None
                    or exclusion.native_instrument == native_instrument
                )
            ):
                return exclusion
        raise KeyError(
            f"no {reason} exclusion recorded for "
            f"{provider!r}/{venue!r}/{native_instrument!r}"
        )

    def exclusion_reasons(self) -> tuple[str, ...]:
        return tuple(sorted({entry.reason for entry in self.record_exclusions}))

    def exclusions_in(
        self, *, provider: str, venue: str
    ) -> tuple[QueryRecordExclusion, ...]:
        return tuple(
            entry
            for entry in self.record_exclusions
            if entry.provider == provider and entry.venue == venue
        )


#: Statuses whose rows are canonical-ish (used when filtering native-only).
CANONICAL_STATUSES = (
    NormalizationStatus.NORMALIZED,
    NormalizationStatus.PARTIALLY_NORMALIZED,
)

#: Quality dimension states a ``VERIFIED_CORE`` query demands.
VERIFIED_STATES = (QualityDimensionState.VERIFIED,)
