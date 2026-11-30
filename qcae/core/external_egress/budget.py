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
    require_hex_hash,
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
class RunBudgetPlan(SerializableRecord):
    """Immutable run budget identity, ceiling vector and allocation policy.

    A-002 §7.1: the run is bound at admission to one plan identity, budget
    identity, ceiling vector and allocation policy. A caller cannot change the
    admitted run by supplying a different id, and no adapter instance can
    re-derive a more generous one.
    """

    SCHEMA_VERSION = 1

    run_id: str
    plan_id: str
    budget_id: str
    ceilings: dict  # dimension value -> ceiling (None = uncapped)
    source_shares: dict  # source_class value -> declared share in [0, 1]
    allocation_policy: str
    wall_clock_seconds: float
    created_at: str
    plan_digest: str = ""

    def validate(self) -> None:
        require_identifier(self.run_id, "run_id")
        require_identifier(self.plan_id, "plan_id")
        require_identifier(self.budget_id, "budget_id")
        require_non_empty_str(self.allocation_policy, "allocation_policy")
        require_rfc3339_utc(self.created_at, "created_at")
        if self.plan_digest:
            require_hex_hash(self.plan_digest, "plan_digest", min_length=64)
        if not isinstance(self.ceilings, (dict, MappingProxyType)):
            raise QcaeValidationError("ceilings must be a mapping")
        for key, ceiling in self.ceilings.items():
            BudgetDimension(key)
            if ceiling is not None:
                BudgetCeiling(
                    dimension=BudgetDimension(key), ceiling=ceiling, unit="scalar"
                ).validate()
        if not isinstance(self.source_shares, (dict, MappingProxyType)):
            raise QcaeValidationError("source_shares must be a mapping")
        for key, share in self.source_shares.items():
            require_non_empty_str(key, "source_class")
            if not isinstance(share, (int, float)) or isinstance(share, bool):
                raise QcaeValidationError(
                    f"source share for {key} must be a number"
                )
            if not math.isfinite(float(share)) or not (0.0 <= float(share) <= 1.0):
                raise QcaeValidationError(
                    f"source share for {key} must be within [0, 1], got {share!r}"
                )
        if (
            not isinstance(self.wall_clock_seconds, (int, float))
            or isinstance(self.wall_clock_seconds, bool)
            or not math.isfinite(float(self.wall_clock_seconds))
            or float(self.wall_clock_seconds) < 0
        ):
            raise QcaeValidationError(
                "wall_clock_seconds must be a finite non-negative duration"
            )

    def ceiling(self, dimension: BudgetDimension) -> Optional[float]:
        return self.ceilings.get(dimension.value)

    def source_quota(self, source_class: str, dimension: BudgetDimension) -> Optional[float]:
        """Enforceable quota for one source and dimension.

        ``floor(share x global_ceiling)`` for discrete dimensions and exact
        micro-USD for money. Wall clock is a shared run deadline, not a
        per-source allocation. A source with no declared share has zero
        capacity; there is no minimum of one and no borrowing.
        """
        if dimension in _METER_DIMENSIONS:
            return None  # shared run deadline, not a per-source quota
        ceiling = self.ceiling(dimension)
        if ceiling is None:
            return None
        share = self.source_shares.get(source_class)
        if share is None:
            return 0.0
        allocated = float(share) * float(ceiling)
        if dimension is BudgetDimension.MONETARY_COST_USD:
            from decimal import ROUND_FLOOR, Decimal

            return float(
                Decimal(str(allocated)).quantize(
                    Decimal("0.000001"), rounding=ROUND_FLOOR
                )
            )
        return float(math.floor(allocated))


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


def _exact_money(value: float) -> float:
    """Normalize a monetary quantity to exact micro-USD units.

    A-002 §7.1: monetary capacity is reserved in exact units when a finite
    ceiling applies. A value that is not exactly representable at 1e-6 USD is
    refused rather than silently rounded, and non-finite values are refused
    outright.
    """
    from decimal import Decimal, InvalidOperation

    try:
        decimal_value = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ReserveError(f"monetary quantity {value!r} is not a decimal number")
    if not decimal_value.is_finite():
        raise ReserveError(
            f"monetary quantity {value!r} must be finite; NaN and infinity are refused"
        )
    quantum = Decimal("0.000001")
    quantized = decimal_value.quantize(quantum)
    if quantized != decimal_value:
        raise ReserveError(
            f"monetary quantity {value!r} is not exact at 1e-6 USD; exact monetary "
            "units are required"
        )
    return float(quantized)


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
        ceilings: Optional[dict[BudgetDimension, Optional[float]]] = None,
        clock: Callable[[], str],
        monotonic: Optional[Callable[[], float]] = None,
        wall_clock_seconds: Optional[float] = None,
        run_id: str = "",
        plan_id: str = "",
        budget_id: str = "",
        plan: Optional[RunBudgetPlan] = None,
        witness=None,
    ) -> None:
        # Optional shared execution witness (T01). The owner records its own
        # reserve/dispatch/settle events into the same recorder the authority,
        # admission boundary and transport use, so chronology across
        # components is observed rather than reconstructed.
        self._witness = witness
        if plan is not None:
            plan.validate()
            if ceilings is not None:
                raise ReserveError(
                    "pass either an immutable RunBudgetPlan or ceilings, not both"
                )
            ceilings = {
                BudgetDimension(key): value for key, value in plan.ceilings.items()
            }
            run_id = plan.run_id
            plan_id = plan.plan_id
            budget_id = plan.budget_id
            wall_clock_seconds = plan.wall_clock_seconds
            self._source_shares = dict(plan.source_shares)
            self._allocation_policy = plan.allocation_policy
        else:
            ceilings = dict(ceilings or {})
            # A legacy/global-only owner has no declared source shares: it
            # enforces the global ceiling vector but has no per-source
            # allocation policy to enforce. Adapters are wired with a plan.
            self._source_shares = {}
            self._allocation_policy = "global_only"
        self._plan = plan
        self._plan_digest = plan.plan_digest if plan is not None else ""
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
        # (run_id, source_class) -> settled / outstanding quantities. Source
        # accounting is authoritative here, not in an adapter instance, so a
        # new adapter in the same run cannot replenish it.
        self._source_spent: dict[tuple, dict[BudgetDimension, float]] = {}
        self._source_outstanding: dict[tuple, dict[BudgetDimension, float]] = {}
        # (run_id, attempt_id) values already reserved: a replay cannot create
        # an independent dispatch reservation.
        self._attempts: set = set()
        self._counter = 0

    # -- internal helpers ------------------------------------------------

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}-{self._counter:08d}"

    def _spent_for(self, run_id: str) -> dict[BudgetDimension, float]:
        return dict(self._spent.get(run_id, {}))

    def _outstanding_for(self, run_id: str) -> dict[BudgetDimension, float]:
        return dict(self._outstanding.get(run_id, {}))

    def _source_used(
        self, run_id: str, source_class: str, dimension: BudgetDimension
    ) -> float:
        key = (run_id, source_class)
        settled = float(self._source_spent.get(key, {}).get(dimension, 0.0))
        if dimension in _METER_DIMENSIONS:
            return settled
        return settled + float(
            self._source_outstanding.get(key, {}).get(dimension, 0.0)
        )

    def source_remaining(
        self, source_class: str, dimension: BudgetDimension
    ) -> Optional[float]:
        """Authoritative remaining capacity for one source and dimension.

        ``None`` means uncapped (or a shared meter with no per-source quota).
        Callers read capacity; they never hold their own counter.
        """
        with self._lock:
            dim = (
                dimension
                if isinstance(dimension, BudgetDimension)
                else BudgetDimension(dimension)
            )
            quota = self._quota_for(source_class, dim)
            if quota is None:
                return None
            used = self._source_used(self._run_id, source_class, dim)
            return max(0.0, quota - used)

    def remaining(
        self, dimension: BudgetDimension
    ) -> Optional[float]:
        """Global remaining capacity for one dimension (``None`` = uncapped)."""
        with self._lock:
            dim = (
                dimension
                if isinstance(dimension, BudgetDimension)
                else BudgetDimension(dimension)
            )
            return self._remaining(self._run_id).get(dim)

    def _quota_for(
        self, source_class: str, dimension: BudgetDimension
    ) -> Optional[float]:
        if not self._source_shares:
            # Global-only owner: no per-source allocation policy to enforce.
            return None
        if self._plan is not None:
            return self._plan.source_quota(source_class, dimension)
        ceiling = self._ceilings.get(dimension)
        if ceiling is None or dimension in _METER_DIMENSIONS:
            return None
        share = self._source_shares.get(source_class)
        if share is None:
            return 0.0
        return float(math.floor(float(share) * float(ceiling)))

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

    # -- bound plan / budget configuration exposed for plan-compatibility --
    # checks. The adapter verifies that the shared owner it dispatches
    # through is bound to the authorized plan's actual constraints and is
    # not more generous than the authorized envelope.

    def bound_plan_id(self) -> str:
        """The plan identity the owner is bound to ("" if global-only)."""
        return self._plan_id

    def bound_plan_digest(self) -> str:
        """The full plan digest the owner is bound to ("" if global-only)."""
        return self._plan_digest

    def bound_budget_id(self) -> str:
        """The budget identity the owner is bound to ("" if global-only)."""
        return self._budget_id

    def effective_ceiling(self, dimension: BudgetDimension) -> Optional[float]:
        """The owner's configured ceiling for one dimension (None = uncapped)."""
        return self._ceilings.get(dimension)

    def effective_source_shares(self) -> dict:
        """The owner's declared per-source shares (empty for global-only)."""
        return dict(self._source_shares)

    def effective_allocation_policy(self) -> str:
        """The owner's source-quota allocation policy."""
        return self._allocation_policy

    def effective_wall_clock_seconds(self) -> Optional[float]:
        """The owner's immutable run wall-clock ceiling (None = no meter)."""
        return self._wall_clock_seconds

    def has_source_allocation_policy(self) -> bool:
        """True only if the owner declares per-source allocation shares.

        A global-only owner enforces the global ceiling vector but has no
        per-source allocation policy, so it cannot qualify for external
        adapter execution, which requires source-scoped capacity.
        """
        return bool(self._source_shares)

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
        # The admitted run cannot be changed by a caller-selected id. A
        # plan-bound owner refuses any other identity; a global-only owner
        # binds to its first caller and thereafter refuses mismatches, so a
        # different id can never silently select a different run.
        if self._run_id and run_id != self._run_id:
            raise ReserveError(
                f"run {run_id} is not the admitted run {self._run_id}"
            )
        if self._budget_id and budget_id != self._budget_id:
            raise ReserveError(
                f"budget {budget_id} is not the admitted budget {self._budget_id}"
            )
        if self._plan_id and not plan_id:
            raise ReserveError(
                "this run is bound to plan " + self._plan_id + "; plan_id is required"
            )
        if self._plan_id and plan_id != self._plan_id:
            raise ReserveError(
                f"plan {plan_id} is not the admitted plan {self._plan_id}"
            )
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
            if not math.isfinite(float(amount)):
                raise ReserveError(
                    f"quantity for {dim.value} must be finite; NaN and infinity "
                    "are refused"
                )
            if amount < 0:
                raise ReserveError(f"quantity for {dim.value} must be >= 0")
            if dim is BudgetDimension.MONETARY_COST_USD:
                amount = _exact_money(amount)
            normalized[dim] = float(amount)
        if self._source_shares and not source_class:
            raise ReserveError(
                "a plan-bound run requires the source_class the reservation is "
                "charged against"
            )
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
            # Per-source quota in addition to the global ceiling, enforced
            # from the owner's own ledger: no adapter-local counter can
            # replenish it.
            if self._source_shares and source_class:
                for dim, amount in normalized.items():
                    quota = self._quota_for(source_class, dim)
                    if quota is None:
                        continue
                    used = self._source_used(run_id, source_class, dim)
                    if used + amount > quota + 1e-9:
                        raise ReserveError(
                            f"reservation of {amount} {dim.value} exceeds the "
                            f"remaining source quota {max(0.0, quota - used)} for "
                            f"{source_class}"
                        )
            self._check_admissible(run_id, normalized)
            # Bind the run on first use for a global-only owner, so a later
            # caller cannot silently select a different run.
            if not self._run_id:
                self._run_id = run_id
            if not self._budget_id:
                self._budget_id = budget_id
            if not self._plan_id and plan_id:
                self._plan_id = plan_id
            reservation_id = self._next_id("resv")
            now = self._clock()
            if attempt_id is None:
                attempt_id = reservation_id
            if attempt_id is not None:
                attempt_key = (run_id, attempt_id)
                if attempt_key in self._attempts:
                    raise ReserveError(
                        f"attempt {attempt_id} already holds a reservation in run "
                        f"{run_id}; a replay cannot create another dispatch "
                        "reservation"
                    )
                self._attempts.add(attempt_key)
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
            if source_class:
                source_key = (run_id, source_class)
                source_out = self._source_outstanding.setdefault(source_key, {})
                for dim, amt in normalized.items():
                    if dim in _METER_DIMENSIONS:
                        continue
                    source_out[dim] = source_out.get(dim, 0.0) + amt
            from qcae.core.external_egress.witness import record as _record

            _record(
                self._witness,
                "budget",
                "page_reserved",
                run_id=run_id,
                plan_id=plan_id,
                budget_id=budget_id,
                source_class=source_class or "",
                execution_id=execution_id or "",
                reservation_id=reservation_id,
                attempt_id=attempt_id,
                quantities={k.value: v for k, v in normalized.items()},
            )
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
            from qcae.core.external_egress.witness import record as _record

            _record(
                self._witness,
                "budget",
                "reservation_dispatched",
                reservation_id=reservation_id,
                attempt_id=attempt_id,
                dispatch_id=f"disp-{reservation_id}",
            )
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
                if not math.isfinite(float(amount)):
                    raise ReserveError(
                        f"actual quantity for {dim.value} must be finite; NaN and "
                        "infinity are refused"
                    )
                if amount < 0:
                    raise ReserveError(f"actual quantity for {dim.value} must be >= 0")
                if dim in (
                    BudgetDimension.QUERIES,
                    BudgetDimension.CALLS,
                    BudgetDimension.RESULTS,
                ) and float(amount) != float(int(float(amount))):
                    raise ReserveError(
                        f"actual quantity for {dim.value} must be integral; discrete "
                        "dimensions do not accept fractional amounts"
                    )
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

            # Charge the actual and release the *whole* reservation from the
            # outstanding pool: only the actual is spent, and every unused unit
            # is returned. Charging the actual while releasing only the actual
            # would leak the remainder as permanently outstanding capacity.
            spent = self._spent_for(run_id)
            out = self._outstanding_for(run_id)
            for dim, reserved_amt in reserved.items():
                actual = normalized.get(dim, 0.0)
                if dim in _METER_DIMENSIONS:
                    # Wall clock is measured, not handed out: the owner records
                    # its own monotonic elapsed time so no caller can report
                    # less time spent than actually elapsed.
                    spent[dim] = max(spent.get(dim, 0.0), self.elapsed_seconds())
                    continue
                spent[dim] = spent.get(dim, 0.0) + actual
                out[dim] = max(0.0, out.get(dim, 0.0) - reserved_amt)
            self._spent[run_id] = spent
            self._outstanding[run_id] = out
            # The same closure applies to the authoritative per-source ledger.
            if reservation.source_class:
                source_key = (run_id, reservation.source_class)
                source_spent = dict(self._source_spent.get(source_key, {}))
                source_out = dict(self._source_outstanding.get(source_key, {}))
                for dim, reserved_amt in reserved.items():
                    actual = normalized.get(dim, 0.0)
                    if dim in _METER_DIMENSIONS:
                        source_spent[dim] = max(
                            source_spent.get(dim, 0.0), self.elapsed_seconds()
                        )
                        continue
                    source_spent[dim] = source_spent.get(dim, 0.0) + actual
                    source_out[dim] = max(
                        0.0, source_out.get(dim, 0.0) - reserved_amt
                    )
                self._source_spent[source_key] = source_spent
                self._source_outstanding[source_key] = source_out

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
            from qcae.core.external_egress.witness import record as _record

            _record(
                self._witness,
                "budget",
                "reservation_settled",
                reservation_id=reservation_id,
                dispatch_id=dispatch_id,
                outcome=outcome,
                actual_quantities={
                    dim.value: amt for dim, amt in normalized.items()
                },
            )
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
            if reservation.source_class:
                source_key = (run_id, reservation.source_class)
                source_out = dict(self._source_outstanding.get(source_key, {}))
                for dim, amt in reservation.quantities.items():
                    if BudgetDimension(dim) in _METER_DIMENSIONS:
                        continue
                    source_out[dim] = max(0.0, source_out.get(dim, 0.0) - float(amt))
                self._source_outstanding[source_key] = source_out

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
