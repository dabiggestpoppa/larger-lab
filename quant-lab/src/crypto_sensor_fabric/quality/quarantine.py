"""SENSOR-B6-I10 — scoped, reversible quarantine and impossible-value controls.

``bloc_06/05`` §13/§14 and F21 freeze the two properties this module implements:

* **quarantine is scoped.**  A Kraken open-interest parser error quarantines
  ``KRAKEN_FUTURES x OPEN_INTEREST``, not Kraken funding and not Kraken
  liquidations.  The scope is part of the record, and a query that names a feed or
  instrument is only hit by a record at least as narrow as itself;
* **quarantine is reversible and evidenced.**  Releasing requires evidence refs, so
  a silent release cannot readmit unverified data, and a released record stops
  matching immediately while remaining in the registry as history.

Impossible-value checks flag evidence; they never "repair" it (§14).  The helper
:func:`impossible_value_diagnostics` therefore returns diagnostics for a caller to
attach, not a corrected value.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime
from decimal import Decimal

from ..contracts.base import coerce_utc
from ..contracts.enums import SensorFamily
from .enums import (
    DecisionReason,
    MissingnessState,
    QuarantineCause,
)
from .models import QuarantineRecord, SourceCandidate

__all__ = [
    "QuarantineRegistry",
    "apply_quarantine",
    "impossible_value_diagnostics",
]


class QuarantineRegistry:
    """An in-memory registry of scoped quarantine records.

    Deliberately not a pydantic model: this is mutable operational state (records
    are added and released), while every RECORD it holds is a frozen value.  No
    file, database or clock is touched — timestamps are supplied by the caller.
    """

    def __init__(self, *, policy_version: str) -> None:
        if not policy_version.strip():
            raise ValueError("a quarantine registry requires a policy version")
        self.policy_version = policy_version
        self._records: list[QuarantineRecord] = []

    # -- state -----------------------------------------------------------
    def records(self) -> tuple[QuarantineRecord, ...]:
        return tuple(self._records)

    def active(self) -> tuple[QuarantineRecord, ...]:
        return tuple(record for record in self._records if record.active)

    def add(self, record: QuarantineRecord) -> QuarantineRecord:
        """Register a quarantine, refusing a second ACTIVE record for one scope."""
        if record.policy_version != self.policy_version:
            raise ValueError(
                f"record policy_version={record.policy_version!r} does not match "
                f"the registry's {self.policy_version!r}"
            )
        if any(existing.quarantine_id == record.quarantine_id for existing in self._records):
            raise ValueError(
                f"quarantine_id {record.quarantine_id!r} already exists: a "
                "quarantine record is an immutable identity"
            )
        if record.active:
            for existing in self.active():
                if (
                    existing.provider_id == record.provider_id
                    and existing.sensor_family is record.sensor_family
                    and existing.feed_id == record.feed_id
                    and existing.instrument_id == record.instrument_id
                    and existing.venue_id == record.venue_id
                ):
                    raise ValueError(
                        "an identical scope is already quarantined by "
                        f"{existing.quarantine_id!r}"
                    )
        self._records.append(record)
        return record

    def release(
        self,
        quarantine_id: str,
        *,
        released_at: datetime,
        evidence_refs: tuple[str, ...],
    ) -> QuarantineRecord:
        """Release a quarantine with the evidence that justified readmission."""
        if not evidence_refs:
            raise ValueError(
                "releasing a quarantine requires evidence refs: a silent release "
                "would readmit unverified evidence (F21)"
            )
        for index, record in enumerate(self._records):
            if record.quarantine_id != quarantine_id:
                continue
            if not record.active:
                raise ValueError(f"{quarantine_id!r} is already released")
            released = record.model_copy(
                update={
                    "released_at": coerce_utc(released_at),
                    "release_evidence_refs": evidence_refs,
                }
            )
            self._records[index] = released
            return released
        raise KeyError(f"no quarantine record {quarantine_id!r}")

    # -- queries ---------------------------------------------------------
    def match(
        self,
        *,
        provider_id: str,
        sensor_family: SensorFamily,
        as_of: datetime | None = None,
        feed_id: str | None = None,
        instrument_id: str | None = None,
    ) -> QuarantineRecord | None:
        """The first ACTIVE record covering this scope, or ``None``.

        A record scoped to a feed or instrument does not quarantine the whole
        family, so an unscoped query (``feed_id=None``) is only matched by an
        unscoped record.  This is the conservative direction: quarantine is narrow
        by default.
        """
        moment = coerce_utc(as_of) if as_of is not None else None
        for record in self.active():
            if record.provider_id != provider_id:
                continue
            if record.sensor_family is not sensor_family:
                continue
            if record.feed_id is not None and record.feed_id != feed_id:
                continue
            if record.instrument_id is not None and record.instrument_id != instrument_id:
                continue
            if moment is not None and coerce_utc(record.created_at) > moment:
                continue
            return record
        return None

    def is_quarantined(
        self,
        *,
        provider_id: str,
        sensor_family: SensorFamily,
        as_of: datetime | None = None,
        feed_id: str | None = None,
        instrument_id: str | None = None,
    ) -> bool:
        return (
            self.match(
                provider_id=provider_id,
                sensor_family=sensor_family,
                as_of=as_of,
                feed_id=feed_id,
                instrument_id=instrument_id,
            )
            is not None
        )


def apply_quarantine(
    candidates: Sequence[SourceCandidate],
    *,
    registry: QuarantineRegistry,
    sensor_family: SensorFamily,
    as_of: datetime | None = None,
) -> tuple[SourceCandidate, ...]:
    """Mark candidates the registry quarantines, leaving everything else intact.

    Only the matching ``provider x family`` (or narrower) scope is marked, so one
    quarantined family cannot silently remove a provider's other sensors.
    """
    updated: list[SourceCandidate] = []
    for candidate in candidates:
        quarantined = registry.is_quarantined(
            provider_id=candidate.provider_id,
            sensor_family=sensor_family,
            as_of=as_of,
        )
        updated.append(
            candidate.model_copy(update={"quarantined": candidate.quarantined or quarantined})
        )
    return tuple(updated)


def impossible_value_diagnostics(
    *,
    value: Decimal,
    native_unit: str | None = None,
    previous_value: Decimal | None = None,
    maximum_jump_multiple: float = 20.0,
    lower_bound: Decimal | None = Decimal(0),
) -> tuple[DecisionReason, ...]:
    """Diagnostics for structurally impossible values (§14).

    Returns reasons only.  A repair would erase the evidence that something is
    wrong, which is exactly what the book forbids: the value is flagged, and the
    quarantine decision is the caller's.
    """
    diagnostics: list[DecisionReason] = []
    if lower_bound is not None and value < lower_bound:
        diagnostics.append(DecisionReason.IMPOSSIBLE_VALUE)
    if native_unit is not None and not native_unit.strip():
        diagnostics.append(DecisionReason.UNIT_MISMATCH)
    if previous_value is not None and previous_value != 0:
        jump = abs(value - previous_value) / abs(previous_value)
        if jump > Decimal(str(maximum_jump_multiple)):
            diagnostics.append(DecisionReason.IMPOSSIBLE_VALUE)
    return tuple(dict.fromkeys(diagnostics))


def quarantine_cause_for_missingness(
    state: MissingnessState,
) -> QuarantineCause | None:
    """The quarantine cause implied by a blocked missingness state, if any."""
    if state is MissingnessState.INTEGRITY_BLOCKED:
        return QuarantineCause.INTEGRITY_FAILURE
    if state is MissingnessState.SEMANTIC_BLOCKED:
        return QuarantineCause.SEMANTIC_DRIFT
    if state is MissingnessState.REVISION_BLOCKED:
        return QuarantineCause.REVISION_CONFLICT
    return None


def quarantine_causes() -> Iterable[QuarantineCause]:
    """Every frozen cause, exposed as data for audit tooling."""
    return tuple(QuarantineCause)
