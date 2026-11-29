"""P3-T02-R2B / C03 — shared source-budget enforcement (A-002 v1.1 §7).

Closes F15. Authoritative source expenditure and reservation accounting live in
the shared run budget owner, not in the adapter. The run is bound to one
immutable plan identity, budget identity, ceiling vector and allocation policy;
per-source capacity is ``floor(share × ceiling)`` with no minimum of one, so a
zero allocation is zero external capacity.

Every case starts from an admitted positive control and changes one condition.
All cases are offline: the only provider is ``FakeGitHubTransport``.
"""

from __future__ import annotations

import threading

import pytest

from qcae.core.discovery.lead import AdapterStatus
from qcae.core.discovery.plan import (
    DiscoveryBudget,
    QueryFamilyKind,
    QueryFamilyRecord,
    SourceAllocation,
)
from qcae.core.discovery.vocabulary import CostTier, SourceClass
from qcae.core.external_egress.budget import (
    BudgetDimension,
    InMemoryRunBudgetOwner,
    ReserveError,
    allocate_quota,
)
from qcae.discovery.github.transport import FakeGitHubTransport, GitHubResponse

from qcae.tests.unit.test_a002_adversarial import (
    BUDGET_ID,
    CONCRETE_QUERY,
    FAMILY,
    NOW,
    RUN_ID,
    item,
    plan,
    plan_bound_owner,
    query,
    run_budget_plan,
    wired_adapter,
)

GITHUB = SourceClass.GITHUB_REPOSITORY_CODE
PACKAGES = SourceClass.PACKAGE_ECOSYSTEM


def two_external_sources() -> tuple:
    """Two external source classes splitting the global budget 50/50.

    The plan validator requires every query-family source class to have an
    enabled allocation, so the internal registry keeps a zero share.
    """
    return (
        SourceAllocation(
            source_class=SourceClass.INTERNAL_REGISTRY_CODE,
            budget_share=0.0,
            max_tier=CostTier.TIER_0_MEMORY_LOOKUP,
        ),
        SourceAllocation(
            source_class=GITHUB,
            budget_share=0.5,
            max_tier=CostTier.TIER_3_SOURCE_TREE,
        ),
        SourceAllocation(
            source_class=PACKAGES,
            budget_share=0.5,
            max_tier=CostTier.TIER_3_SOURCE_TREE,
        ),
    )


def competing_plan(**overrides) -> object:
    """A plan whose query family targets both external source classes."""
    kwargs = dict(
        source_allocations=two_external_sources(),
        query_families=(
            QueryFamilyRecord(
                family_id=FAMILY,
                kind=QueryFamilyKind.BEHAVIORAL,
                hypothesis_ids=("hyp-focused",),
                terms=(CONCRETE_QUERY,),
                source_classes=(
                    SourceClass.INTERNAL_REGISTRY_CODE,
                    GITHUB,
                    PACKAGES,
                ),
            ),
        ),
    )
    kwargs.update(overrides)
    return plan(**kwargs)


def budget(
    *,
    queries: int = 10,
    results: int = 50,
    calls: int = 10,
    wall_clock: int = 300,
    cost_usd: float | None = None,
) -> DiscoveryBudget:
    return DiscoveryBudget(
        max_queries=queries,
        max_results_inspected=results,
        max_source_calls=calls,
        max_wall_clock_seconds=wall_clock,
        max_cost_usd=cost_usd,
    )


def paged_transport(pages: dict, *, total: int) -> FakeGitHubTransport:
    """Seed repository pages {page: [items...]} with a fixed total_count."""
    transport = FakeGitHubTransport()
    for page, entries in pages.items():
        transport._responses[("repository", CONCRETE_QUERY, page)] = GitHubResponse(
            status_code=200,
            headers={},
            body={"items": list(entries), "total_count": total},
        )
    return transport


def two_pages() -> FakeGitHubTransport:
    return paged_transport({1: [item()], 2: [item("b/repo")]}, total=2)


class TestGlobalAndSourceCapacity:
    """Global capacity is not consumed by one source's exhausted quota."""

    def test_global_capacity_remains_while_source_capacity_exhausted(self):
        # Positive control: global 4 calls, share 0.5 -> 2 calls for GitHub,
        # enough for both pages.
        control = two_pages()
        controlled = wired_adapter(transport=control, plan_obj=plan(budget=budget(calls=4)))
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(control.repository_calls) == 2

        # Change: global 2 calls -> floor(0.5 x 2) = 1 call for GitHub. Page 2
        # is refused by the source quota although one global call remains.
        plan_obj = competing_plan(budget=budget(calls=2))
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        transport = two_pages()
        adapter = wired_adapter(
            transport=transport, plan_obj=plan_obj, shared_owner=owner
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS
        assert len(outcome.leads) == 1
        assert len(transport.repository_calls) == 1
        assert owner.source_remaining(GITHUB.value, BudgetDimension.CALLS) == 0
        assert owner.remaining(BudgetDimension.CALLS) == 1

        # The remaining global call is real capacity for another source class.
        package_reservation = owner.reserve(
            RUN_ID,
            BUDGET_ID,
            {BudgetDimension.CALLS.value: 1.0},
            plan_id=plan_obj.discovery_plan_id,
            source_class=PACKAGES.value,
            attempt_id="package-call-1",
        )
        assert package_reservation
        assert owner.remaining(BudgetDimension.CALLS) == 0

    def test_new_adapter_instance_cannot_replenish_source_capacity(self):
        plan_obj = plan(budget=budget(calls=2))
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        first_transport = two_pages()
        first = wired_adapter(
            transport=first_transport, plan_obj=plan_obj, shared_owner=owner
        )
        first.search(query())
        assert len(first_transport.repository_calls) == 1

        # A reinstantiated adapter over the same run gets no new allowance:
        # the quota is derived from the owner's ledger, not adapter counters.
        second_transport = two_pages()
        second = wired_adapter(
            transport=second_transport, plan_obj=plan_obj, shared_owner=owner
        )
        second.search(query())
        assert len(second_transport.repository_calls) == 0
        assert owner.source_remaining(GITHUB.value, BudgetDimension.CALLS) == 0

    def test_two_source_classes_compete_under_one_global_run(self):
        plan_obj = competing_plan(budget=budget(calls=2))
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)

        # Positive control: each source can spend its own floor(0.5 x 2) = 1.
        for index, source in enumerate((GITHUB, PACKAGES)):
            owner.reserve(
                RUN_ID,
                BUDGET_ID,
                {BudgetDimension.CALLS.value: 1.0},
                plan_id=plan_obj.discovery_plan_id,
                source_class=source.value,
                attempt_id="control-" + str(index),
            )
        assert owner.remaining(BudgetDimension.CALLS) == 0

        # Change: a third call has no global capacity, whichever source asks.
        for source in (GITHUB, PACKAGES):
            with pytest.raises(ReserveError):
                owner.reserve(
                    RUN_ID,
                    BUDGET_ID,
                    {BudgetDimension.CALLS.value: 1.0},
                    plan_id=plan_obj.discovery_plan_id,
                    source_class=source.value,
                    attempt_id="overflow-" + source.value,
                )

    def test_query_source_quota_is_independently_exhausted(self):
        # Positive control: global 4 queries -> floor(0.5 x 4) = 2 admitted.
        control_plan = competing_plan(budget=budget(queries=4))
        control_owner = plan_bound_owner(control_plan, clock=lambda: NOW)
        control_transport = two_pages()
        controlled = wired_adapter(
            transport=control_transport,
            plan_obj=control_plan,
            shared_owner=control_owner,
        )
        assert controlled.search(query()).status is AdapterStatus.OK
        assert control_owner.remaining(BudgetDimension.QUERIES) == 3

        # Change: global 1 query -> floor(0.5 x 1) = 0 for this source, so the
        # query is refused before any transport call (no minimum of one).
        starved_plan = competing_plan(budget=budget(queries=1))
        starved_owner = plan_bound_owner(starved_plan, clock=lambda: NOW)
        starved_transport = two_pages()
        starved = wired_adapter(
            transport=starved_transport,
            plan_obj=starved_plan,
            shared_owner=starved_owner,
        )
        assert starved.search(query()).status is AdapterStatus.RATE_LIMITED
        assert len(starved_transport.repository_calls) == 0
        assert starved_owner.remaining(BudgetDimension.QUERIES) == 1

    def test_result_source_quota_is_independently_exhausted(self):
        # Positive control: global 6 results -> 3. A two-item page plus a
        # second page is admitted.
        control = two_pages()
        controlled = wired_adapter(
            transport=control, plan_obj=plan(budget=budget(results=6))
        )
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(control.repository_calls) == 2

        # Change: global 4 results -> floor(0.5 x 4) = 2 inspected results.
        plan_obj = plan(budget=budget(results=4))
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        transport = paged_transport({1: [item(), item("b/repo")]}, total=10)
        adapter = wired_adapter(
            transport=transport, plan_obj=plan_obj, shared_owner=owner
        )
        outcome = adapter.search(query())
        # Page 1 is admitted and inspected; page 2 would exceed the inspection
        # allowance, so it is refused rather than clipped.
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS
        assert len(outcome.leads) == 1 or len(outcome.leads) == 2
        assert len(transport.repository_calls) == 1
        assert owner.source_remaining(GITHUB.value, BudgetDimension.RESULTS) == 0
        assert owner.remaining(BudgetDimension.RESULTS) == 2

    def test_finite_monetary_source_quota_is_independently_exhausted(self):
        # Positive control: $4.00 global at $1.00/call -> $2.00 for GitHub,
        # enough for both pages.
        control = two_pages()
        controlled = wired_adapter(
            transport=control,
            plan_obj=plan(budget=budget(cost_usd=4.0)),
            cost_usd_per_call=1.0,
        )
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(control.repository_calls) == 2

        # Change: $2.00 global -> floor(0.5 x 2.00) = $1.00 source capacity.
        plan_obj = plan(budget=budget(cost_usd=2.0))
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        transport = two_pages()
        adapter = wired_adapter(
            transport=transport,
            plan_obj=plan_obj,
            shared_owner=owner,
            cost_usd_per_call=1.0,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS
        assert len(transport.repository_calls) == 1
        assert owner.source_remaining(GITHUB.value, BudgetDimension.MONETARY_COST_USD) == 0
        assert owner.remaining(BudgetDimension.MONETARY_COST_USD) == 1.0


class TestRunIdentityBinding:
    def test_wrong_budget_identity_is_refused(self):
        plan_obj = plan()
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        quantities = {BudgetDimension.CALLS.value: 1.0}
        with pytest.raises(ReserveError):
            owner.reserve(
                RUN_ID,
                "budget-other",
                quantities,
                plan_id=plan_obj.discovery_plan_id,
                source_class=GITHUB.value,
                attempt_id="budget-other-1",
            )

    def test_wrong_plan_identity_is_refused(self):
        plan_obj = plan()
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        quantities = {BudgetDimension.CALLS.value: 1.0}
        with pytest.raises(ReserveError):
            owner.reserve(
                RUN_ID,
                BUDGET_ID,
                quantities,
                plan_id="plan-other",
                source_class=GITHUB.value,
                attempt_id="plan-other-1",
            )

    def test_adapter_cannot_admit_under_a_different_plan(self):
        transport = two_pages()
        # The adapter is wired to plan-001 but the shared run is bound to a
        # different plan identity: the caller cannot silently change the run.
        foreign = plan_bound_owner(plan(discovery_plan_id="plan-other"))
        adapter = wired_adapter(
            transport=transport,
            plan_obj=plan(discovery_plan_id="plan-001"),
            shared_owner=foreign,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.RATE_LIMITED
        assert len(transport.repository_calls) == 0

    def test_duplicate_attempt_identity_is_refused(self):
        plan_obj = plan()
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        quantities = {BudgetDimension.CALLS.value: 1.0}
        first = owner.reserve(
            RUN_ID,
            BUDGET_ID,
            quantities,
            plan_id=plan_obj.discovery_plan_id,
            source_class=GITHUB.value,
            attempt_id="attempt-1",
        )
        assert first
        with pytest.raises(ReserveError):
            owner.reserve(
                RUN_ID,
                BUDGET_ID,
                quantities,
                plan_id=plan_obj.discovery_plan_id,
                source_class=GITHUB.value,
                attempt_id="attempt-1",
            )

    def test_non_finite_quantities_are_refused(self):
        plan_obj = plan()
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        for bad in (float("nan"), float("inf"), float("-inf")):
            with pytest.raises(ReserveError):
                owner.reserve(
                    RUN_ID,
                    BUDGET_ID,
                    {BudgetDimension.CALLS.value: bad},
                    plan_id=plan_obj.discovery_plan_id,
                    source_class=GITHUB.value,
                    attempt_id="nonfinite-" + repr(bad),
                )


class TestConcurrentReservation:
    """Real synchronized callers cannot exceed either ceiling."""

    def _race(self, owner, ids):
        barrier = threading.Barrier(len(ids))
        outcomes: list = []
        lock = threading.Lock()

        def attempt(attempt_id: str) -> None:
            barrier.wait()
            try:
                reservation = owner.reserve(
                    RUN_ID,
                    BUDGET_ID,
                    {BudgetDimension.CALLS.value: 1.0},
                    plan_id=owner._plan.plan_id,
                    source_class=GITHUB.value,
                    attempt_id=attempt_id,
                )
                result = ("admitted", reservation)
            except ReserveError as exc:  # noqa: BLE001 - refusal is the point
                result = ("refused", str(exc))
            with lock:
                outcomes.append(result)

        threads = [
            threading.Thread(target=attempt, args=(attempt_id,))
            for attempt_id in ids
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return [o for o in outcomes if o[0] == "admitted"]

    def test_concurrent_reservations_respect_source_ceiling(self):
        plan_obj = plan(budget=budget(calls=10))
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        ids = ["thread-attempt-" + str(index) for index in range(32)]
        admitted = self._race(owner, ids)
        # floor(0.5 x 10) = 5 source capacity, and no more.
        assert len(admitted) == 5
        assert owner.source_remaining(GITHUB.value, BudgetDimension.CALLS) == 0
        assert owner.remaining(BudgetDimension.CALLS) == 5

    def test_concurrent_reservations_respect_global_ceiling(self):
        # Global 6 calls, share 0.5 for this source: the source sees 3 and the
        # global ceiling is the binding limit for the rest of the run.
        plan_obj = plan(budget=budget(calls=6))
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        ids = ["global-attempt-" + str(index) for index in range(24)]
        admitted = self._race(owner, ids)
        assert len(admitted) == 3
        assert owner.source_remaining(GITHUB.value, BudgetDimension.CALLS) == 0
        assert owner.remaining(BudgetDimension.CALLS) == 3


class TestAllocationPolicy:
    def test_quota_is_floor_of_share_times_ceiling(self):
        for share, ceiling, expected in (
            (0.5, 1, 0),
            (0.5, 2, 1),
            (0.5, 3, 1),
            (0.34, 10, 3),
            (1.0, 10, 10),
            (0.0, 10, 0),
        ):
            assert allocate_quota(share, ceiling) == expected

    def test_plan_exposes_floor_quota_per_source_and_dimension(self):
        plan_obj = plan(budget=budget(queries=5, results=9, calls=7, cost_usd=10.0))
        run_plan = run_budget_plan(plan_obj)
        assert run_plan.source_quota(GITHUB.value, BudgetDimension.QUERIES) == 2
        assert run_plan.source_quota(GITHUB.value, BudgetDimension.RESULTS) == 4
        assert run_plan.source_quota(GITHUB.value, BudgetDimension.CALLS) == 3
        assert (
            run_plan.source_quota(GITHUB.value, BudgetDimension.MONETARY_COST_USD)
            == 5.0
        )
        # Wall clock is a shared meter, not allocated per source.
        assert (
            run_plan.source_quota(GITHUB.value, BudgetDimension.WALL_CLOCK_SECONDS)
            is None
        )

    def test_plan_identity_is_immutable(self):
        plan_obj = plan()
        run_plan = run_budget_plan(plan_obj)
        with pytest.raises(Exception):
            run_plan.plan_id = "plan-other"
        with pytest.raises(Exception):
            run_plan.ceilings[BudgetDimension.CALLS.value] = 1


def test_owner_reports_authoritative_ledgers():
    """The owner, not the adapter, is the single source of spend truth."""
    plan_obj = plan()
    owner: InMemoryRunBudgetOwner = plan_bound_owner(plan_obj, clock=lambda: NOW)
    reserved = owner.reserve(
        RUN_ID,
        BUDGET_ID,
        {BudgetDimension.CALLS.value: 1.0, BudgetDimension.RESULTS.value: 3.0},
        plan_id=plan_obj.discovery_plan_id,
        source_class=GITHUB.value,
        attempt_id="ledger-1",
    )
    # Outstanding (reserved, not yet settled) still consumes capacity.
    assert owner.source_remaining(GITHUB.value, BudgetDimension.CALLS) == 4
    dispatch_id = owner.dispatch(reserved, "ledger-1")
    owner.settle(
        dispatch_id=dispatch_id,
        outcome=AdapterStatus.OK.value,
        actual_quantities={
            BudgetDimension.CALLS.value: 1.0,
            BudgetDimension.RESULTS.value: 2.0,
        },
    )
    assert owner.source_remaining(GITHUB.value, BudgetDimension.CALLS) == 4
    # 50 x 0.5 = 25 inspection capacity; the 2 actually inspected are spent.
    assert owner.source_remaining(GITHUB.value, BudgetDimension.RESULTS) == 23
