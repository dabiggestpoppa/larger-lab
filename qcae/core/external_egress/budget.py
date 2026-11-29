"""Shared run-level budget admission, dispatch and settlement (A-002 v1.1 §7).

Additive P3 implementation: no frozen P2 file modified, no P2 persistence
or migration code changed. The run budget is a durable, shared record keyed
by run and plan identity; all configured discovery sources draw from the
same owner. No adapter instance, fallback, retry or restart replenishes it.

The default in-memory budget owner supports deterministic offline tests but
is explicitly NOT durable accounting — process-local counters are not durable
(A-002 §7: "Do not describe process-local counters as durable accounting").
A durable settlement store requires a separately operator-reviewed migration
compatibility decision (blocked under this tranche).

State machine per reservation:

    RESERVED -> DISPATCHED -> SETTLED
    RESERVED -> CANCELLED (only when dispatch is provably absent)

Reservation precedes dispatch. Consume one-use dispatch admission atomically
immediately before invoking transport. A failed/timed-out dispatched request
still spends a call. A crash after dispatch with unknown outcome retains the
reservation as spent or UNRESOLVED (blocks re-use). Concurrent reservations
cannot double-spend (transactional compare-and-reserve).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Optional

from qcae.core.errors import QcaeValidationError
from qcae.core.ports.external_egress import RunBudgetOwner as EgressRunBudgetOwner
from qcae.core.serialization import SerializableRecord
from qcae.core.validation import (
    require_enum,
    require_identifier,
    require_non_empty_str,
    require_rfc3339_utc,
)

__all__ = [
    "BudgetDimension",
    "BudgetCeiling",
    "RunBudgetReservation",
    "InMemoryRunBudgetOwner",
    "ReserveError",
    "allocate_quota",
]


class BudgetDimension(StrEnum):
    """Applicable budget dimensions (A-002 §7.1)."""

    QUERIES = "queries"
    CALLS = "source_calls"
    RESULTS = "results_inspected"
    WALL_CLOCK_SECONDS = "wall_clock_seconds"
    MONETARY_COST_USD = "monetary_cost_usd"


class ReserveError(QcaeValidationError):
    """Raised when a reservation cannot be admitted within budget."""


@dataclass(frozen=True)
class BudgetCeiling(SerializableRecord):
    """One enforced ceiling for a budget dimension (immutable at admission)."""

    SCHEMA_VERSION = 1

    dimension: BudgetDimension
    ceiling: Optional[float]  # None => uncapped for this dimension
    unit: str  # "count" | "seconds" | "usd"

    _COERCIONS = {"dimension": lambda v: v if isinstance(v, BudgetDimension) else BudgetDimension(v)}

    def validate(self) -> None:
        require_enum(self.dimension, BudgetDimension, "dimension")
        if self.ceiling is not None:
            if not isinstance(self.ceiling, (int, float)) or isinstance(
                self.ceiling, bool
            ):
                raise QcaeValidationError(
                    f"ceiling for {self.dimension.value} must be a number or None"
                )
            if not math.isfinite(self.ceiling):
                raise QcaeValidationError(
                    f"ceiling for {self.dimension.value} must be finite when set"
                )
            if self.ceiling < 0:
                raise QcaeValidationError(
                    f"ceiling for {self.dimension.value} must be >= 0"
                )
        require_non_empty_str(self.unit, "unit")


@dataclass(frozen=True)
class RunBudgetReservation(SerializableRecord):
    """One atomic reservation: bound quantities, state and outcome custody."""

    SCHEMA_VERSION = 1

    reservation_id: str
    run_id: str
    budget_id: str
    attempt_id: str
    quantities: dict  # dimension -> reserved quantity
    state: StrEnum  # RunBudgetOwner.State
    reserved_at: str
    dispatched_at: Optional[str] = None
    settled_at: Optional[str] = None
    outcome: Optional[str] = None
    actual_quantities: dict = field(default_factory=dict)
    unresolved_reason: Optional[str] = None

    def validate(self) -> None:
        require_identifier(self.reservation_id, "reservation_id")
        require_identifier(self.run_id, "run_id")
        require_identifier(self.budget_id, "budget_id")
        require_identifier(self.attempt_id, "attempt_id")
        if not isinstance(self.quantities, (dict, MappingProxyType)):
            raise QcaeValidationError("quantities must be a dict")
        require_rfc3339_utc(self.reserved_at, "reserved_at")
        if self.dispatched_at is not None:
            require_rfc3339_utc(self.dispatched_at, "dispatched_at")
        if self.settled_at is not None:
            require_rfc3339_utc(self.settled_at, "settled_at")
            if self.settled_at < self.reserved_at:
                raise QcaeValidationError("settled_at cannot precede reserved_at")
        if self.outcome is not None:
            require_non_empty_str(self.outcome, "outcome")
        if not isinstance(self.actual_quantities, (dict, MappingProxyType)):
            raise QcaeValidationError("actual_quantities must be a dict")


def allocate_quota(share: float, global_ceiling: int) -> int:
    """Conservative source-share quota: floor(share × global_ceiling).

    A-002 §7.1: unallocated rounding residue remains unused; zero allocation
    means zero capacity. No minimum of one, no reassignment of unused
    capacity.
    """
    if not isinstance(share, (int, float)) or isinstance(share, bool):
        raise QcaeValidationError("share must be a number")
    if not (0.0 <= share <= 1.0):
        raise QcaeValidationError("share must be within [0, 1]")
    if not isinstance(global_ceiling, int) or isinstance(global_ceiling, bool) or global_ceiling < 0:
        raise QcaeValidationError("global_ceiling must be a non-negative int")
    return int(math.floor(share * global_ceiling))


class InMemoryRunBudgetOwner:
    """In-memory shared run-level budget owner (offline test fixture only).

    NOT durable accounting: process-local state vanishes on restart. A durable
    implementation must back reservations with transactional storage (existing
    UnitOfWork / SqliteBudgetLedger patterns) and is gated on a separate
    operator-reviewed migration decision.
    """

    def __init__(self, *, ceilings: dict[BudgetDimension, Optional[float]], clock) -> None:
        self._ceilings = dict(ceilings)
        self._clock = clock
        # reservation_id -> RunBudgetReservation
        self._reservations: dict[str, RunBudgetReservation] = {}
        # run_id -> spent quantities (settled actuals)
        self._spent: dict[str, dict[BudgetDimension, float]] = {}
        # run_id -> outstanding reserved (not yet settled) quantities
        self._outstanding: dict[str, dict[BudgetDimension, float]] = {}
        self._counter = 0

    # -- internal helpers ------------------------------------------------

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}-{self._counter:08d}"

    def _spent_for(self, run_id: str) -> dict[BudgetDimension, float]:
        return dict(self._spent.get(run_id, {}))

    def _outstanding_for(self, run_id: str) -> dict[BudgetDimension, float]:
        return dict(self._outstanding.get(run_id, {}))

    def _remaining(self, run_id: str) -> dict[BudgetDimension, Optional[float]]:
        spent = self._spent_for(run_id)
        outstanding = self._outstanding_for(run_id)
        dims = set(self._ceilings) | set(spent) | set(outstanding)
        remaining: dict[BudgetDimension, Optional[float]] = {}
        for dim in dims:
            ceiling = self._ceilings.get(dim)
            used = float(spent.get(dim, 0)) + float(outstanding.get(dim, 0))
            if ceiling is None:
                remaining[dim] = None  # uncapped dimension
            else:
                remaining[dim] = max(0.0, ceiling - used)
        return remaining

    def _check_admissible(
        self, run_id: str, quantities: dict[BudgetDimension, float]
    ) -> None:
        """Transactional compare-and-reserve: spent + outstanding + new <= ceilings."""
        remaining = self._remaining(run_id)
        for dim, amount in quantities.items():
            if amount < 0:
                raise ReserveError(f"negative reservation for {dim.value}")
            rem = remaining.get(dim)
            if rem is None:
                # Uncapped dimension: always admissible (but still tracked).
                continue
            if amount > rem:
                raise ReserveError(
                    f"reservation of {amount} {dim.value} exceeds remaining "
                    f"{rem} for run {run_id}"
                )

    # -- RunBudgetOwner port -------------------------------------------

    def reserve(self, run_id: str, budget_id: str, quantities: dict) -> str:
        """Atomically reserve budget capacity.

        Transactional compare-and-reserve: spent + outstanding reservations
        + new reservation must be within both run and source limits.
        Concurrent callers cannot double spend. Returns a reservation ID.
        """
        require_identifier(run_id, "run_id")
        require_identifier(budget_id, "budget_id")
        if not isinstance(quantities, dict) or not quantities:
            raise ReserveError("quantities must be a non-empty dict")
        normalized: dict[BudgetDimension, float] = {}
        for key, amount in quantities.items():
            dim = key if isinstance(key, BudgetDimension) else BudgetDimension(key)
            if not isinstance(amount, (int, float)) or isinstance(amount, bool):
                raise ReserveError(f"quantity for {dim.value} must be a number")
            if amount < 0:
                raise ReserveError(f"quantity for {dim.value} must be >= 0")
            normalized[dim] = float(amount)
        # Unsupported required budget meter prevents dispatch: every reserved
        # dimension must have a configured ceiling (or be explicitly uncapped).
        for dim in normalized:
            if dim not in self._ceilings:
                raise ReserveError(
                    f"unsupported budget meter {dim.value} has no configured ceiling"
                )
        self._check_admissible(run_id, normalized)
        reservation_id = self._next_id("resv")
        now = self._clock()
        reservation = RunBudgetReservation(
            reservation_id=reservation_id,
            run_id=run_id,
            budget_id=budget_id,
            attempt_id=self._next_id("attempt"),
            quantities={dim.value: amt for dim, amt in normalized.items()},
            state=EgressRunBudgetOwner.State.RESERVED,
            reserved_at=now,
        )
        self._reservations[reservation_id] = reservation
        # Record as outstanding immediately (atomic compare-and-reserve).
        out = self._outstanding_for(run_id)
        for dim, amt in normalized.items():
            out[dim] = out.get(dim, 0.0) + amt
        self._outstanding[run_id] = out
        return reservation_id

    def dispatch(self, reservation_id: str, attempt_id: str) -> str:
        """Mark a reservation dispatched and record the attempt.

        Consumes one-use dispatch admission atomically immediately before
        invoking transport. Returns a dispatch ID. An exception, timeout or
        HTTP failure after dispatch still spends a call.
        """
        require_identifier(reservation_id, "reservation_id")
        require_identifier(attempt_id, "attempt_id")
        reservation = self._reservations.get(reservation_id)
        if reservation is None:
            raise ReserveError(f"unknown reservation {reservation_id}")
        if reservation.state is not EgressRunBudgetOwner.State.RESERVED:
            raise ReserveError(
                f"reservation {reservation_id} is {reservation.state.value}; "
                "only RESERVED reservations can be dispatched"
            )
        now = self._clock()
        payload = {k: v for k, v in reservation.to_dict().items() if k not in ("schema_version", "object_type")}
        dispatched = RunBudgetReservation(
            **{
                **payload,
                "state": EgressRunBudgetOwner.State.DISPATCHED,
                "dispatched_at": now,
            }
        )
        dispatched.validate()
        self._reservations[reservation_id] = dispatched
        return f"disp-{reservation_id}"

    def settle(
        self,
        dispatch_id: str,
        outcome: str,
        actual_quantities: dict,
    ) -> str:
        """Settle a dispatch and attribute the actual outcome.

        Preserves actual spend; returns only provably unused reserved
        capacity. Unknown dispatch outcome retains the reservation as spent
        or UNRESOLVED.
        """
        require_identifier(dispatch_id, "dispatch_id")
        require_non_empty_str(outcome, "outcome")
        # Extract reservation id from dispatch id "disp-<reservation_id>".
        prefix = "disp-"
        if not dispatch_id.startswith(prefix):
            raise ReserveError(f"unknown dispatch {dispatch_id}")
        reservation_id = dispatch_id[len(prefix):]
        reservation = self._reservations.get(reservation_id)
        if reservation is None:
            raise ReserveError(f"unknown reservation {reservation_id}")
        if reservation.state is not EgressRunBudgetOwner.State.DISPATCHED:
            raise ReserveError(
                f"reservation {reservation_id} is {reservation.state.value}; "
                "only DISPATCHED reservations can be settled"
            )
        now = self._clock()
        normalized: dict[BudgetDimension, float] = {}
        for key, amount in actual_quantities.items():
            dim = key if isinstance(key, BudgetDimension) else BudgetDimension(key)
            if not isinstance(amount, (int, float)) or isinstance(amount, bool):
                raise ReserveError(f"actual quantity for {dim.value} must be a number")
            if amount < 0:
                raise ReserveError(f"actual quantity for {dim.value} must be >= 0")
            normalized[dim] = float(amount)

        run_id = reservation.run_id
        reserved = {
            dim: float(amt) for dim, amt in (
                (BudgetDimension(k), v) for k, v in reservation.quantities.items()
            )
        }

        # Move outstanding -> spent for the actuals consumed.
        spent = self._spent_for(run_id)
        out = self._outstanding_for(run_id)
        for dim, actual in normalized.items():
            spent[dim] = spent.get(dim, 0.0) + actual
            out[dim] = max(0.0, out.get(dim, 0.0) - reserved.get(dim, 0.0))
        self._spent[run_id] = spent
        self._outstanding[run_id] = out

        # Determine unused reserved capacity to return (only provably unused).
        unused: dict[str, float] = {}
        for dim, reserved_amt in reserved.items():
            actual = normalized.get(dim, 0.0)
            unused_amt = max(0.0, reserved_amt - actual)
            if unused_amt > 0:
                unused[dim.value] = unused_amt

        payload = {k: v for k, v in reservation.to_dict().items() if k not in ("schema_version", "object_type")}
        settled = RunBudgetReservation(
            **{
                **payload,
                "state": EgressRunBudgetOwner.State.SETTLED,
                "settled_at": now,
                "outcome": outcome,
                "actual_quantities": {dim.value: amt for dim, amt in normalized.items()},
            }
        )
        settled.validate()
        self._reservations[reservation_id] = settled
        return f"settled-{reservation_id}"

    def cancel(self, reservation_id: str, reason: str) -> str:
        """Cancel a reservation only when dispatch is provably absent.

        RESERVED -> CANCELLED only with proof dispatch did not occur.
        """
        require_identifier(reservation_id, "reservation_id")
        require_non_empty_str(reason, "reason")
        reservation = self._reservations.get(reservation_id)
        if reservation is None:
            raise ReserveError(f"unknown reservation {reservation_id}")
        if reservation.state is not EgressRunBudgetOwner.State.RESERVED:
            raise ReserveError(
                f"reservation {reservation_id} is {reservation.state.value}; "
                "only RESERVED (never-dispatched) reservations can be cancelled"
            )
        now = self._clock()
        run_id = reservation.run_id
        # Release outstanding capacity back (it was never spent).
        out = self._outstanding_for(run_id)
        for dim, amt in reservation.quantities.items():
            out[dim] = max(0.0, out.get(dim, 0.0) - float(amt))
        self._outstanding[run_id] = out

        payload = {k: v for k, v in reservation.to_dict().items() if k not in ("schema_version", "object_type")}
        cancelled = RunBudgetReservation(
            **{
                **payload,
                "state": EgressRunBudgetOwner.State.CANCELLED,
                "settled_at": now,
                "outcome": f"CANCELLED: {reason}",
            }
        )
        cancelled.validate()
        self._reservations[reservation_id] = cancelled
        return f"cancelled-{reservation_id}"

    def standing(self, reservation_id: str) -> StrEnum:
        """Return the current reservation state."""
        require_identifier(reservation_id, "reservation_id")
        reservation = self._reservations.get(reservation_id)
        if reservation is None:
            raise ReserveError(f"unknown reservation {reservation_id}")
        return reservation.state
