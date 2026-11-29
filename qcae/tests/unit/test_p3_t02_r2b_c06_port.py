"""P3-T02-R2B / C06 — provider-neutral port consistency (A-002 §4.1).

Closes F18. The abstract ``RunBudgetOwner`` port now declares the normative
identity contract the adapter actually uses — plan identity, budget identity,
source class, execution identity, attempt identity and typed dimension
quantities — so the port cannot drift from its callers.

Conformance is demonstrated with an independent implementation of the port
(not ``InMemoryRunBudgetOwner``) driven through the real adapter: the adapter
must work against any conforming owner, and the port must accept the exact
arguments the adapter passes.
"""

from __future__ import annotations

import inspect
import threading
from typing import Optional

from qcae.core.discovery.lead import AdapterStatus
from qcae.core.discovery.plan import DiscoveryBudget
from qcae.core.external_egress.budget import (
    BudgetDimension,
    InMemoryRunBudgetOwner,
    ReserveError,
)
from qcae.core.ports.external_egress import RunBudgetOwner

from qcae.tests.unit.test_a002_adversarial import (
    ACTING_PRINCIPAL,
    BUDGET_ID,
    NOW,
    RUN_ID,
    item,
    plan,
    query,
    seeded_transport,
    wired_adapter,
)


class StrictBudgetOwner(RunBudgetOwner):
    """Independent conforming owner: a closed ledger, no shared implementation.

    Deliberately does not subclass or delegate to ``InMemoryRunBudgetOwner``.
    It enforces the same normative contract with its own accounting so the
    port is qualified by behaviour rather than by one implementation.
    """

    def __init__(self, *, plan_obj, now: str = NOW, monotonic=None) -> None:
        self._plan_id = plan_obj.discovery_plan_id
        self._budget_id = BUDGET_ID
        self._shares = {
            allocation.source_class.value: float(allocation.budget_share)
            for allocation in plan_obj.source_allocations
            if allocation.enabled
        }
        self._ceilings = {
            BudgetDimension.QUERIES.value: float(plan_obj.budget.max_queries),
            BudgetDimension.CALLS.value: float(plan_obj.budget.max_source_calls),
            BudgetDimension.RESULTS.value: float(
                plan_obj.budget.max_results_inspected
            ),
        }
        self._monotonic = monotonic or (lambda: 0.0)
        self._deadline = float(plan_obj.budget.max_wall_clock_seconds)
        self._now = now
        self._lock = threading.Lock()
        self._seq = 0
        self._reservations: dict = {}
        self._attempts: set = set()
        self._spent: dict = {}
        self._source_spent: dict = {}
        self._outstanding: dict = {}
        self._source_outstanding: dict = {}

    # -- port ------------------------------------------------------------

    def deadline_utc(self) -> Optional[str]:
        from datetime import datetime, timedelta, timezone

        start = datetime.strptime(self._now, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc
        )
        return (start + timedelta(seconds=self._deadline)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )

    def remaining_seconds(self) -> Optional[float]:
        return self._deadline - self._monotonic()

    def reserve(
        self,
        run_id: str,
        budget_id: str,
        quantities: dict,
        *,
        plan_id: Optional[str] = None,
        source_class: Optional[str] = None,
        execution_id: Optional[str] = None,
        attempt_id: Optional[str] = None,
    ) -> str:
        if run_id != RUN_ID:
            raise ReserveError("unknown run " + str(run_id))
        if budget_id != self._budget_id:
            raise ReserveError("budget identity mismatch")
        if plan_id is not None and plan_id != self._plan_id:
            raise ReserveError("plan identity mismatch")
        for name, amount in quantities.items():
            if amount != amount or amount in (float("inf"), float("-inf")):
                raise ReserveError("non-finite quantity " + str(name))
            if amount < 0:
                raise ReserveError("negative quantity " + str(name))
        with self._lock:
            key = (run_id, attempt_id) if attempt_id else None
            if key is not None:
                if key in self._attempts:
                    raise ReserveError("duplicate attempt " + str(attempt_id))
                self._attempts.add(key)
            source = source_class or ""
            for name, amount in quantities.items():
                if name not in self._ceilings:
                    continue
                ceiling = self._ceilings[name]
                used = self._spent.get((run_id, name), 0.0) + self._outstanding.get(
                    (run_id, name), 0.0
                )
                if used + amount > ceiling:
                    raise ReserveError("run ceiling exceeded for " + name)
                share = self._shares.get(source, 0.0)
                quota = float(int(share * ceiling))
                source_used = self._source_spent.get(
                    (run_id, source, name), 0.0
                ) + self._source_outstanding.get((run_id, source, name), 0.0)
                if source_used + amount > quota:
                    raise ReserveError("source quota exceeded for " + name)
            self._seq += 1
            reservation_id = "strict-%08d" % self._seq
            self._reservations[reservation_id] = {
                "state": RunBudgetOwner.State.RESERVED,
                "quantities": dict(quantities),
                "source": source_class or "",
                "dispatch_id": "",
                "attempt_id": attempt_id or reservation_id,
            }
            for name, amount in quantities.items():
                self._outstanding[(run_id, name)] = (
                    self._outstanding.get((run_id, name), 0.0) + amount
                )
                key_source = (run_id, source_class or "", name)
                self._source_outstanding[key_source] = (
                    self._source_outstanding.get(key_source, 0.0) + amount
                )
            return reservation_id

    def dispatch(self, reservation_id: str, attempt_id: str) -> str:
        with self._lock:
            record = self._reservations[reservation_id]
            if record["state"] is not RunBudgetOwner.State.RESERVED:
                raise ReserveError("reservation is not RESERVED")
            record["state"] = RunBudgetOwner.State.DISPATCHED
            record["dispatch_id"] = "disp-" + reservation_id
            return record["dispatch_id"]

    def settle(self, dispatch_id: str, outcome: str, actual_quantities: dict) -> str:
        with self._lock:
            for reservation_id, record in self._reservations.items():
                if record["dispatch_id"] == dispatch_id:
                    break
            else:
                raise ReserveError("unknown dispatch " + str(dispatch_id))
            run_id = RUN_ID
            for name, amount in record["quantities"].items():
                self._outstanding[(run_id, name)] = (
                    self._outstanding.get((run_id, name), 0.0) - amount
                )
                key_source = (run_id, record["source"], name)
                self._source_outstanding[key_source] = (
                    self._source_outstanding.get(key_source, 0.0) - amount
                )
            for name, amount in actual_quantities.items():
                self._spent[(run_id, name)] = (
                    self._spent.get((run_id, name), 0.0) + amount
                )
                key_source = (run_id, record["source"], name)
                self._source_spent[key_source] = (
                    self._source_spent.get(key_source, 0.0) + amount
                )
            record["state"] = RunBudgetOwner.State.SETTLED
            return record["state"].value

    def cancel(self, reservation_id: str, reason: str = "") -> str:
        with self._lock:
            record = self._reservations[reservation_id]
            if record["state"] is not RunBudgetOwner.State.RESERVED:
                raise ReserveError("only a RESERVED reservation can be cancelled")
            for name, amount in record["quantities"].items():
                self._outstanding[(RUN_ID, name)] = (
                    self._outstanding.get((RUN_ID, name), 0.0) - amount
                )
                key_source = (RUN_ID, record["source"], name)
                self._source_outstanding[key_source] = (
                    self._source_outstanding.get(key_source, 0.0) - amount
                )
            record["state"] = RunBudgetOwner.State.CANCELLED
            return record["state"].value

    def standing(self, reservation_id: str):
        return self._reservations[reservation_id]["state"]

    def remaining(self, dimension):
        name = dimension.value if hasattr(dimension, "value") else str(dimension)
        if name not in self._ceilings:
            return None
        used = self._spent.get((RUN_ID, name), 0.0) + self._outstanding.get(
            (RUN_ID, name), 0.0
        )
        return max(0.0, self._ceilings[name] - used)

    def source_remaining(self, source_class, dimension):
        name = dimension.value if hasattr(dimension, "value") else str(dimension)
        if name not in self._ceilings:
            return None
        ceiling = self._ceilings[name]
        quota = float(int(self._shares.get(source_class, 0.0) * ceiling))
        used = self._source_spent.get(
            (RUN_ID, source_class, name), 0.0
        ) + self._source_outstanding.get((RUN_ID, source_class, name), 0.0)
        return max(0.0, quota - used)


class TestPortContract:
    def test_reserve_port_declares_the_normative_identity_contract(self):
        params = inspect.signature(RunBudgetOwner.reserve).parameters
        for required in (
            "run_id",
            "budget_id",
            "quantities",
            "plan_id",
            "source_class",
            "execution_id",
            "attempt_id",
        ):
            assert required in params, (
                "RunBudgetOwner.reserve does not declare %r" % required
            )

    def test_default_owner_matches_the_port_signature(self):
        port = set(inspect.signature(RunBudgetOwner.reserve).parameters)
        impl = set(inspect.signature(InMemoryRunBudgetOwner.reserve).parameters)
        missing = port - impl
        assert not missing, "implementation omits port parameters: %s" % sorted(missing)

    def test_independent_owner_satisfies_the_port(self):
        owner = StrictBudgetOwner(plan_obj=plan())
        assert isinstance(owner, RunBudgetOwner)
        port_methods = {
            name
            for name, value in inspect.getmembers(RunBudgetOwner)
            if getattr(value, "__isabstractmethod__", False)
        }
        missing = [
            name
            for name in port_methods
            if getattr(type(owner), name, None) is getattr(RunBudgetOwner, name, None)
        ]
        assert not missing, "independent owner does not implement: %s" % sorted(missing)


class TestAdapterAgainstIndependentOwner:
    def _adapter(self, transport, owner, *, plan_obj=None, code_grant=False):
        plan_obj = plan_obj or plan()
        probe = wired_adapter(transport=transport, plan_obj=plan_obj, query_=query())
        auth = probe._egress_authority
        from qcae.discovery.github.adapter import GitHubDiscoveryAdapter

        return GitHubDiscoveryAdapter(
            transport=transport,
            authority_provider=probe._authority_provider,
            baseline=probe._baseline,
            plan=plan_obj,
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=owner,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
            cost_usd_per_call=None,
        )

    def test_adapter_dispatches_through_a_foreign_conforming_owner(self):
        plan_obj = plan()
        owner = StrictBudgetOwner(plan_obj=plan_obj)
        transport = seeded_transport([item()])
        adapter = self._adapter(transport, owner, plan_obj=plan_obj)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1
        assert owner.standing("strict-00000002") is not None

    def test_foreign_owner_enforces_the_same_denials(self):
        plan_obj = plan(budget=DiscoveryBudget(
            max_queries=10, max_results_inspected=50, max_source_calls=1,
            max_wall_clock_seconds=300,
        ))
        owner = StrictBudgetOwner(plan_obj=plan_obj)
        transport = seeded_transport([item()])
        adapter = self._adapter(transport, owner, plan_obj=plan_obj)
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is AdapterStatus.RATE_LIMITED

    def test_port_rejects_unknown_run_and_duplicate_attempt(self):
        owner = StrictBudgetOwner(plan_obj=plan())
        quantities = {BudgetDimension.CALLS.value: 1.0}
        try:
            owner.reserve("run-other", BUDGET_ID, quantities)
        except ReserveError:
            pass
        else:
            raise AssertionError("unknown run was admitted")
        source = "GITHUB_REPOSITORY_CODE"
        owner.reserve(
            RUN_ID, BUDGET_ID, quantities, source_class=source, attempt_id="dup-1"
        )
        try:
            owner.reserve(
                RUN_ID, BUDGET_ID, quantities, source_class=source, attempt_id="dup-1"
            )
        except ReserveError:
            pass
        else:
            raise AssertionError("duplicate attempt was admitted")
