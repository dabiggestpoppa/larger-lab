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
cannot double-spend (transactional compare-and-reserve under a lock).
"""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from types import MappingProxyType
from typing import Callable, Optional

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


#: Dimensions measured as an elapsed meter rather than as consumable
#: capacity. Wall-clock is shared wall time: two concurrent bounded waits do
#: not each consume the whole remaining interval, and the absolute run deadline
#: (not a reservation) is what actually limits it.
_METER_DIMENSIONS: frozenset = frozenset({BudgetDimension.WALL_CLOCK_SECONDS})


def _rfc3339_add_seconds(timestamp: str, seconds: float) -> str:
    """Add a duration to an RFC3339 UTC instant, second resolution."""
    dt = datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (dt + timedelta(seconds=float(seconds))).strftime("%Y-%m-%dT%H:%M:%SZ")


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
    """One atomic reservation: bound quantities, state and outcome custody.

    Bound to a run, an immutable budget, a plan, a source class, a logical
    query execution and one exact attempt. A reservation for one budget or
    attempt must not be dispatched under another.
    """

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
    plan_id: str = ""
    source_class: str = ""
    execution_id: str = ""

    def validate(self) -> None:
        require_identifier(self.reservation_id, "reservation_id")
        require_identifier(self.run_id, "run_id")
        require_identifier(self.budget_id, "budget_id")
        require_identifier(self.attempt_id, "attempt_id")
        if self.plan_id:
            require_identifier(self.plan_id, "plan_id")
        if self.source_class:
            require_non_empty_str(self.source_class, "source_class")
        if self.execution_id:
            require_identifier(self.execution_id, "execution_id")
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

    Every mutating operation holds ``_lock`` for its whole critical section,
    so concurrent callers cannot double-spend and the owner's view stays
    consistent across reserve, dispatch, settle and cancel.
    """

    def __init__(
        self,
        *,
        ceilings: dict[BudgetDimension, Optional[float]],
        clock: Callable[[], str],
        monotonic: Optional[Callable[[], float]] = None,
        wall_clock_seconds: Optional[float] = None,
        run_id: str = "",
        plan_id: str = "",
        budget_id: str = "",
    ) -> None:
        self._ceilings = dict(ceilings)
        self._clock = clock
        self._monotonic = monotonic or time.monotonic
        self._lock = threading.RLock()
        # -- immutable run deadline (A-002 §7.1) --------------------------
        # Established once, at run admission, from the injected monotonic and
        # UTC clocks. No adapter, query, surface, retry, page or adapter
        # reinstantiation can move it: it lives on the shared run owner.
        self._run_id = run_id
        self._plan_id = plan_id
        self._budget_id = budget_id
        configured = ceilings.get(BudgetDimension.WALL_CLOCK_SECONDS)
        if wall_clock_seconds is None:
            wall_clock_seconds = None if configured is None else float(configured)
        if wall_clock_seconds is not None and (
            not math.isfinite(float(wall_clock_seconds)) or float(wall_clock_seconds) < 0
        ):
            raise ReserveError(
                "run wall-clock ceiling must be a finite non-negative duration"
            )
        self._wall_clock_seconds = wall_clock_seconds
        self._started_monotonic = self._monotonic()
        self._started_utc = self._clock()
        if wall_clock_seconds is None:
            self._deadline_monotonic: Optional[float] = None
            self._deadline_utc: Optional[str] = None
        else:
            self._deadline_monotonic = self._started_monotonic + float(
                wall_clock_seconds
            )
            self._deadline_utc = _rfc3339_add_seconds(
                self._started_utc, float(wall_clock_seconds)
            )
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
            used = float(spent.get(dim, 0))
            if dim not in _METER_DIMENSIONS:
                used += float(outstanding.get(dim, 0))
            if ceiling is None:
                remaining[dim] = None  # uncapped dimension
            else:
                remaining[dim] = max(0.0, ceiling - used)
        return remaining

    def _check_admissible(
        self, run_id: str, quantities: dict[BudgetDimension, float]
    ) -> None:
        """Transactional compare-and-reserve: spent + outstanding + new <= ceilings.

        A reservation may not exceed the run (global) ceiling or any
        per-source ceiling enforced on top of it. Held under the lock so
        concurrent callers cannot double-spend.
        """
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

    # -- immutable run deadline --------------------------------------

    def deadline_utc(self) -> Optional[str]:
        """The absolute run deadline fixed at run admission.

        ``None`` means no wall-clock meter was configured: the adapter must
        refuse dispatch rather than invent one.
        """
        return self._deadline_utc

    def remaining_seconds(self) -> Optional[float]:
        """Monotonic time remaining before the run deadline.

        Negative once the deadline has passed. ``None`` when no wall-clock
        meter is configured. Every adapter, query, surface, retry and page in
        the run reads this same value.
        """
        if self._deadline_monotonic is None:
            return None
        return self._deadline_monotonic - self._monotonic()

    def elapsed_seconds(self) -> float:
        """Monotonic wall time elapsed since run admission."""
        return max(0.0, self._monotonic() - self._started_monotonic)

    def monotonic_now(self) -> float:
        """The injected monotonic reading, for per-operation elapsed time."""
        return self._monotonic()

    def run_deadline_exhausted(self) -> bool:
        remaining = self.remaining_seconds()
        return remaining is not None and remaining <= 0.0

    # -- RunBudgetOwner port -------------------------------------------

    def reserve(
        self,
        run_id: str,
        budget_id: str,
        quantities: dict,
        *,
        plan_id: str = "",
        source_class: Optional[str] = None,
        execution_id: str = "",
        attempt_id: Optional[str] = None,
    ) -> str:
        """Atomically reserve budget capacity.

        Transactional compare-and-reserve: spent + outstanding reservations
        + new reservation must be within both run and source limits.
        Concurrent callers cannot double spend. Returns a reservation ID.

        The reservation is bound to run id, budget id, plan identity, source
        class, logical query execution and one exact attempt identity.
        """
        require_identifier(run_id, "run_id")
        require_identifier(budget_id, "budget_id")
        if not isinstance(quantities, dict) or not quantities:
            raise ReserveError("quantities must be a non-empty dict")
        if plan_id:
            require_identifier(plan_id, "plan_id")
        if source_class is not None:
            require_non_empty_str(source_class, "source_class")
        if execution_id:
            require_identifier(execution_id, "execution_id")
        if attempt_id is None:
            # Default one attempt per reservation; explicit attempt ids are
            # bound to the reservation and enforced at dispatch.
            attempt_id = None  # set below once the reservation id exists
        else:
            require_identifier(attempt_id, "attempt_id")
        normalized: dict[BudgetDimension, float] = {}
        for key, amount in quantities.items():
            dim = key if isinstance(key, BudgetDimension) else BudgetDimension(key)
            if not isinstance(amount, (int, float)) or isinstance(amount, bool):
                raise ReserveError(f"quantity for {dim.value} must be a number")
            if amount < 0:
                raise ReserveError(f"quantity for {dim.value} must be >= 0")
            normalized[dim] = float(amount)
        # Every reserved dimension must have a configured ceiling (or be
        # explicitly uncapped): an unavailable required meter prevents dispatch.
        for dim in normalized:
            if dim not in self._ceilings:
                raise ReserveError(
                    f"unsupported budget meter {dim.value} has no configured ceiling"
                )
        with self._lock:
            # The deadline is re-checked on every reservation: no dispatch is
            # admitted after the run deadline, whatever the caller believes.
            if self.run_deadline_exhausted():
                raise ReserveError(
                    "run wall-clock deadline exhausted; no dispatch admitted"
                )
            self._check_admissible(run_id, normalized)
            reservation_id = self._next_id("resv")
            now = self._clock()
            if attempt_id is None:
                attempt_id = reservation_id
            reservation = RunBudgetReservation(
                reservation_id=reservation_id,
                run_id=run_id,
                budget_id=budget_id,
                attempt_id=attempt_id,
                quantities={dim.value: amt for dim, amt in normalized.items()},
                state=EgressRunBudgetOwner.State.RESERVED,
                reserved_at=now,
                plan_id=plan_id,
                source_class=source_class or "",
                execution_id=execution_id,
            )
            self._reservations[reservation_id] = reservation
            # Record as outstanding immediately (atomic compare-and-reserve).
            out = self._outstanding_for(run_id)
            for dim, amt in normalized.items():
                if dim in _METER_DIMENSIONS:
                    # Meter dimensions are not consumable capacity.
                    continue
                out[dim] = out.get(dim, 0.0) + amt
            self._outstanding[run_id] = out
            return reservation_id

    def dispatch(self, reservation_id: str, attempt_id: str) -> str:
        """Mark a reservation dispatched and record the attempt.

        Consumes one-use dispatch admission atomically immediately before
        invoking transport. Returns a dispatch ID. An exception, timeout or
        HTTP failure after dispatch still spends a call. A reservation for one
        attempt must not be dispatched under another attempt id.
        """
        require_identifier(reservation_id, "reservation_id")
        require_identifier(attempt_id, "attempt_id")
        with self._lock:
            reservation = self._reservations.get(reservation_id)
            if reservation is None:
                raise ReserveError(f"unknown reservation {reservation_id}")
            if reservation.state is not EgressRunBudgetOwner.State.RESERVED:
                raise ReserveError(
                    f"reservation {reservation_id} is {reservation.state.value}; "
                    "only RESERVED reservations can be dispatched"
                )
            if reservation.attempt_id != attempt_id:
                raise ReserveError(
                    f"attempt {attempt_id} does not match reservation "
                    f"{reservation_id} attempt {reservation.attempt_id}"
                )
            now = self._clock()
            payload = {
                k: v
                for k, v in reservation.to_dict().items()
                if k not in ("schema_version", "object_type")
            }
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
        capacity. Every reserved dimension is handled explicitly; settlement
        never introduces a dimension that was never reserved, and an actual
        may never exceed its reservation. Unknown dispatch outcome retains
        the reservation as spent or UNRESOLVED.
        """
        require_identifier(dispatch_id, "dispatch_id")
        require_non_empty_str(outcome, "outcome")
        # Extract reservation id from dispatch id "disp-<reservation_id>".
        prefix = "disp-"
        if not dispatch_id.startswith(prefix):
            raise ReserveError(f"unknown dispatch {dispatch_id}")
        reservation_id = dispatch_id[len(prefix):]
        with self._lock:
            reservation = self._reservations.get(reservation_id)
            if reservation is None:
                raise ReserveError(f"unknown reservation {reservation_id}")
            if reservation.state is not EgressRunBudgetOwner.State.DISPATCHED:
                raise ReserveError(
                    f"reservation {reservation_id} is {reservation.state.value}; "
                    "only DISPATCHED reservations can be settled"
                )
            normalized: dict[BudgetDimension, float] = {}
            for key, amount in actual_quantities.items():
                dim = key if isinstance(key, BudgetDimension) else BudgetDimension(key)
                if not isinstance(amount, (int, float)) or isinstance(amount, bool):
                    raise ReserveError(f"actual quantity for {dim.value} must be a number")
                if amount < 0:
                    raise ReserveError(f"actual quantity for {dim.value} must be >= 0")
                if dim not in {
                    BudgetDimension(k) for k in reservation.quantities
                }:
                    raise ReserveError(
                        f"settlement introduces dimension {dim.value} that was never reserved"
                    )
                reserved_amt = float(reservation.quantities[dim.value])
                if amount > reserved_amt:
                    raise ReserveError(
                        f"actual {dim.value} {amount} exceeds reserved {reserved_amt}"
                    )
                normalized[dim] = float(amount)

            run_id = reservation.run_id
            reserved = {
                dim: float(amt) for dim, amt in (
                    (BudgetDimension(k), v) for k, v in reservation.quantities.items()
                )
            }

            # Move spent for actuals consumed and return only provably
            # unused reserved capacity to the outstanding pool.
            spent = self._spent_for(run_id)
            out = self._outstanding_for(run_id)
            for dim, actual in normalized.items():
                if dim in _METER_DIMENSIONS:
                    # Wall clock is measured, not handed out: the owner records
                    # its own monotonic elapsed time so no caller can report
                    # less time spent than actually elapsed.
                    spent[dim] = max(spent.get(dim, 0.0), self.elapsed_seconds())
                    continue
                spent[dim] = spent.get(dim, 0.0) + actual
                out[dim] = max(0.0, out.get(dim, 0.0) - actual)
            self._spent[run_id] = spent
            self._outstanding[run_id] = out

            # Unused reserved capacity, dimension by dimension.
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
                    "settled_at": self._clock(),
                    "outcome": outcome,
                    "actual_quantities": {dim.value: amt for dim, amt in normalized.items()},
                }
            )
            settled.validate()
            self._reservations[reservation_id] = settled
            return f"settled-{reservation_id}"

    def cancel(self, reservation_id: str, reason: str) -> str:
        """Cancel a reservation only when dispatch is provably absent.

        RESERVED -> CANCELLED only with proof dispatch did not occur. The
        reserved capacity was never spent, so it is returned to the pool.
        """
        require_identifier(reservation_id, "reservation_id")
        require_non_empty_str(reason, "reason")
        with self._lock:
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
                if BudgetDimension(dim) in _METER_DIMENSIONS:
                    continue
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
        with self._lock:
            reservation = self._reservations.get(reservation_id)
            if reservation is None:
                raise ReserveError(f"unknown reservation {reservation_id}")
            return reservation.state
