"""P3-T02-R2B / C02 — one immutable run deadline (A-002 §7.1 / B03/B04).

Closes F14. The run deadline is established once, at run admission, on the
shared run budget owner from an injected monotonic clock and an injected UTC
clock. Every adapter, query, surface, retry, page and reinstantiated adapter
observes that same deadline. The guarded transport call receives a local-wait
bound equal to the remaining run time, and a transport that cannot bound its
own local wait is refused before dispatch.

Local deadline enforcement stops *our* waiting. It makes no claim that a remote
provider stops processing an abandoned request.

Every case starts from an admitted positive control and changes one condition.
"""

from __future__ import annotations

import pytest

from qcae.core.discovery.lead import AdapterStatus
from qcae.core.discovery.plan import CostTier, DiscoveryBudget
from qcae.core.external_egress.authority import InMemoryGrantStore
from qcae.core.external_egress.budget import (
    BudgetDimension,
    InMemoryRunBudgetOwner,
)
from qcae.discovery.github.adapter import GitHubDiscoveryAdapter, GitHubResponse
from qcae.discovery.github.transport import GitHubTransport

from qcae.tests.unit.test_a002_adversarial import (
    ACTING_PRINCIPAL,
    BUDGET_ID,
    NOW,
    RUN_ID,
    FakeAuthorityProvider,
    RecordingOwner,
    baseline_partially,
    github_allocation,
    item,
    make_grant,
    plan,
    query,
)

WALL_CLOCK_SECONDS = 300
SLOW_TRANSPORT_CAP = 10


class RunClock:
    """Injected deterministic clocks: monotonic seconds plus a UTC instant."""

    def __init__(self, utc: str = NOW) -> None:
        self.monotonic = 0.0
        self.utc = utc

    def monotonic_now(self) -> float:
        return self.monotonic

    def utc_now(self) -> str:
        return self.utc


class ClockTransport(GitHubTransport):
    """Transport that advances the run's monotonic clock during a call."""

    supports_bounded_wait = True

    def __init__(self, clock, *, advance=0.0, pages=None, raises=None) -> None:
        self.clock = clock
        self.advance = advance
        self.pages = dict(pages or {})
        self.raises = raises
        self.calls: list = []
        self.timeouts: list = []

    def _advance(self) -> None:
        self.clock.monotonic += self.advance

    def repository_search(self, *, q, per_page, page, timeout_seconds=None):
        self.calls.append(("repository", page))
        self.timeouts.append(timeout_seconds)
        self._advance()
        if self.raises is not None:
            raise self.raises
        return self.pages.get(
            ("repository", page),
            GitHubResponse(200, {}, {"items": [], "total_count": 0}),
        )

    def code_search(self, *, q, per_page, page, timeout_seconds=None):
        self.calls.append(("code", page))
        self.timeouts.append(timeout_seconds)
        self._advance()
        if self.raises is not None:
            raise self.raises
        return self.pages.get(
            ("code", page),
            GitHubResponse(200, {}, {"items": [], "total_count": 0}),
        )

    @property
    def repository_calls(self):
        return [c for c in self.calls if c[0] == "repository"]

    @property
    def code_calls(self):
        return [c for c in self.calls if c[0] == "code"]


class UnboundedTransport(ClockTransport):
    supports_bounded_wait = False


def run_owner(clock: RunClock, *, wall_clock_seconds=WALL_CLOCK_SECONDS):
    return InMemoryRunBudgetOwner(
        ceilings={
            BudgetDimension.QUERIES: 10,
            BudgetDimension.CALLS: 10,
            BudgetDimension.RESULTS: 50,
            BudgetDimension.WALL_CLOCK_SECONDS: wall_clock_seconds,
            BudgetDimension.MONETARY_COST_USD: None,
        },
        clock=clock.utc_now,
        monotonic=clock.monotonic_now,
        wall_clock_seconds=wall_clock_seconds,
    )


def build_adapter(*, transport, owner, clock, plan_obj=None, query_=None, recording=False):
    """Wire an adapter whose grants are provisioned for the exact envelopes."""
    plan_obj = plan_obj or plan()
    query_ = query_ or query()
    probe_owner = owner
    probe = GitHubDiscoveryAdapter(
        transport=transport,
        authority_provider=FakeAuthorityProvider(),
        baseline=baseline_partially(),
        plan=plan_obj,
        clock=clock.utc_now,
        budget_owner=probe_owner,
        acting_principal=ACTING_PRINCIPAL,
        run_id=RUN_ID,
        budget_id=BUDGET_ID,
    )
    alloc = github_allocation(plan_obj)
    store = InMemoryGrantStore()
    for surface in ("repository", "code"):
        envelope = probe._build_envelope(
            query_, plan_obj, alloc, plan_obj.budget, surface=surface
        )
        store.save(
            make_grant(
                envelope_digest=envelope.digest(),
                envelope_id=envelope.envelope_id,
                surface=surface,
                grant_id="grant-" + surface,
            )
        )
    from qcae.core.external_egress.authority import (
        TrustedExternalEgressAuthority,
    )

    authority = TrustedExternalEgressAuthority(
        grant_store=store,
        trusted_issuer="id-operator-local",
        authority_domain="qcae-external-egress",
        authority_policy_id="pol-001",
        authority_policy_version="external-egress-policy-1.0",
        clock=clock.utc_now,
    )
    return GitHubDiscoveryAdapter(
        transport=transport,
        authority_provider=FakeAuthorityProvider(),
        baseline=baseline_partially(),
        plan=plan_obj,
        clock=clock.utc_now,
        egress_authority=authority,
        budget_owner=owner,
        run_id=RUN_ID,
        budget_id=BUDGET_ID,
        acting_principal=ACTING_PRINCIPAL,
    )


def tier2_query():
    return query(max_tier=CostTier.TIER_2_DOCS_PACKAGE_METADATA)


def page_settles(owner) -> list:
    """Settlement events for page dispatches (they carry the call dimension)."""
    return [
        event
        for event in owner.events
        if event[0] == "settle" and BudgetDimension.CALLS.value in event[3]
    ]


def two_page_transport(clock, *, advance=0.0):
    return ClockTransport(
        clock,
        advance=advance,
        pages={
            ("repository", 1): GitHubResponse(
                200, {}, {"items": [item("a/one")], "total_count": 3}
            ),
            ("repository", 2): GitHubResponse(
                200, {}, {"items": [item("b/two"), item("c/three")], "total_count": 3}
            ),
        },
    )


# -- positive control --------------------------------------------------------


class TestPositiveControl:
    def test_deadline_fixed_at_run_admission_is_inherited_by_both_surfaces(self):
        clock = RunClock()
        owner = run_owner(clock)
        transport = two_page_transport(clock)
        adapter = build_adapter(transport=transport, owner=owner, clock=clock)
        alloc = github_allocation(adapter._plan)
        repo = adapter._build_envelope(
            tier2_query(), adapter._plan, alloc, adapter._plan.budget, surface="repository"
        )
        clock.monotonic = 120.0  # two minutes of run time pass
        code = adapter._build_envelope(
            tier2_query(), adapter._plan, alloc, adapter._plan.budget, surface="code"
        )
        assert repo.run_deadline_utc == code.run_deadline_utc == owner.deadline_utc()
        assert repo.deadline_utc == code.deadline_utc == owner.deadline_utc()

    def test_bounded_timeout_equals_remaining_run_time(self):
        clock = RunClock()
        owner = run_owner(clock)
        clock.monotonic = 10.0
        transport = two_page_transport(clock)
        adapter = build_adapter(transport=transport, owner=owner, clock=clock)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.OK
        assert len(transport.repository_calls) == 2
        # The bounded local wait is the remaining run time, not a fixed 1s.
        assert transport.timeouts[0] == pytest.approx(WALL_CLOCK_SECONDS - 10.0)

    def test_settlement_charges_measured_elapsed_not_zero(self):
        clock = RunClock()
        owner = RecordingOwner(run_owner(clock))
        transport = ClockTransport(
            clock,
            advance=0.5,
            pages={
                ("repository", 1): GitHubResponse(
                    200, {}, {"items": [item("a/one")], "total_count": 1}
                )
            },
        )
        adapter = build_adapter(
            transport=transport, owner=owner, clock=clock, recording=True
        )
        assert adapter.search(query()).status is AdapterStatus.OK
        settles = page_settles(owner)
        assert settles, owner.events
        assert settles[-1][3][BudgetDimension.WALL_CLOCK_SECONDS.value] == pytest.approx(
            0.5
        )


# -- required deadline cases -------------------------------------------------


class TestDeadlineExhaustedBeforeSearch:
    def test_zero_transport_calls_when_deadline_already_passed(self):
        clock = RunClock()
        owner = run_owner(clock)
        transport = two_page_transport(clock)
        adapter = build_adapter(transport=transport, owner=owner, clock=clock)
        # Positive control in the same fixture shape.
        clock.monotonic = 0.0
        assert adapter.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 2

        clock.monotonic = WALL_CLOCK_SECONDS + 1
        calls_before = len(transport.calls)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.calls) == calls_before


class TestDeadlineExhaustedBetweenPages:
    def test_no_second_page_after_deadline(self):
        clock = RunClock()
        owner = run_owner(clock)
        # Page 1 consumes the whole run.
        transport = two_page_transport(clock, advance=WALL_CLOCK_SECONDS)
        adapter = build_adapter(transport=transport, owner=owner, clock=clock)
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 1
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS
        assert "deadline" in outcome.completeness_note


class TestDeadlineExhaustedBeforeCodeSearch:
    def test_no_code_transport_after_deadline(self):
        clock = RunClock()
        owner = run_owner(clock)
        transport = ClockTransport(
            clock,
            advance=WALL_CLOCK_SECONDS,  # the repository page exhausts the run
            pages={
                ("repository", 1): GitHubResponse(
                    200, {}, {"items": [item("a/one")], "total_count": 1}
                )
            },
        )
        adapter = build_adapter(
            transport=transport, owner=owner, clock=clock, query_=tier2_query()
        )
        outcome = adapter.search(tier2_query())
        assert len(transport.repository_calls) == 1
        assert len(transport.code_calls) == 0, (
            "the code surface dispatched after the run deadline was exhausted"
        )
        assert outcome.status is not AdapterStatus.OK


class TestClockAdvancesDuringRequest:
    def test_attempted_call_is_spent_and_later_pages_stop(self):
        clock = RunClock()
        owner = RecordingOwner(run_owner(clock))
        transport = two_page_transport(clock, advance=WALL_CLOCK_SECONDS + 5)
        adapter = build_adapter(
            transport=transport, owner=owner, clock=clock, recording=True
        )
        outcome = adapter.search(query())
        # The admitted request was attempted: exactly one spent call.
        assert len(transport.repository_calls) == 1
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS
        settles = page_settles(owner)
        assert settles, owner.events
        assert settles[-1][3][BudgetDimension.CALLS.value] == 1.0


class TestReinstantiationDoesNotExtendDeadline:
    def test_second_adapter_instance_sees_the_same_exhausted_deadline(self):
        clock = RunClock()
        owner = run_owner(clock)
        first_transport = two_page_transport(clock, advance=WALL_CLOCK_SECONDS)
        first = build_adapter(transport=first_transport, owner=owner, clock=clock)
        assert first.search(query()).status is AdapterStatus.PARTIAL_RESULTS
        assert len(first_transport.repository_calls) == 1
        assert owner.remaining_seconds() <= 0

        second_transport = two_page_transport(clock)
        second = build_adapter(transport=second_transport, owner=owner, clock=clock)
        outcome = second.search(query())
        assert len(second_transport.calls) == 0, (
            "a new adapter instance obtained a fresh run deadline"
        )
        assert outcome.status is AdapterStatus.NOT_CONFIGURED


class TestUnboundedTransportRefused:
    def test_zero_calls_when_transport_cannot_bound_its_wait(self):
        clock = RunClock()
        owner = run_owner(clock)
        unbounded = UnboundedTransport(clock)
        adapter = build_adapter(transport=unbounded, owner=owner, clock=clock)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(unbounded.calls) == 0
        assert "bound" in outcome.message


class TestAdmittedRequestTimesOut:
    def test_timeout_keeps_the_attempt_spent_and_stops_the_surface(self):
        clock = RunClock()
        owner = RecordingOwner(run_owner(clock))
        transport = ClockTransport(
            clock,
            advance=1.0,
            raises=TimeoutError("local deadline reached"),
        )
        adapter = build_adapter(
            transport=transport, owner=owner, clock=clock, recording=True
        )
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 1
        assert outcome.status is AdapterStatus.PROVIDER_FAILURE
        settles = page_settles(owner)
        assert settles, owner.events
        assert settles[-1][3][BudgetDimension.CALLS.value] == 1.0


class TestSubsequentTransportDeniedAfterDeadline:
    def test_new_search_after_deadline_makes_no_call(self):
        clock = RunClock()
        owner = run_owner(clock)
        transport = two_page_transport(clock, advance=WALL_CLOCK_SECONDS + 1)
        adapter = build_adapter(transport=transport, owner=owner, clock=clock)
        adapter.search(query())
        calls_after_first = len(transport.calls)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.calls) == calls_after_first


# -- owner-level deadline contract ------------------------------------------


class TestOwnerDeadlineContract:
    def test_reserve_refuses_after_the_deadline(self):
        clock = RunClock()
        owner = run_owner(clock, wall_clock_seconds=10)
        clock.monotonic = 11.0
        from qcae.core.external_egress.budget import ReserveError

        with pytest.raises(ReserveError):
            owner.reserve(
                RUN_ID,
                BUDGET_ID,
                {BudgetDimension.CALLS.value: 1.0},
                plan_id="plan-001",
                source_class="GITHUB_REPOSITORY_CODE",
            )

    def test_unavailable_deadline_meter_is_reported(self):
        owner = InMemoryRunBudgetOwner(
            ceilings={
                BudgetDimension.CALLS: 10,
                BudgetDimension.MONETARY_COST_USD: None,
            },
            clock=lambda: NOW,
            monotonic=lambda: 0.0,
        )
        assert owner.deadline_utc() is None
        assert owner.remaining_seconds() is None

    def test_deadline_is_not_moved_by_later_clock_reads(self):
        clock = RunClock()
        owner = run_owner(clock)
        first = owner.deadline_utc()
        clock.utc = "2027-01-01T00:00:00Z"
        clock.monotonic = 5.0
        assert owner.deadline_utc() == first
        assert owner.remaining_seconds() == pytest.approx(WALL_CLOCK_SECONDS - 5.0)


def _unused_budget_guard():
    return DiscoveryBudget(
        max_queries=10,
        max_results_inspected=50,
        max_source_calls=SLOW_TRANSPORT_CAP,
        max_wall_clock_seconds=WALL_CLOCK_SECONDS,
    )
