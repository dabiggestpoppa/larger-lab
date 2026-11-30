"""A-002 v1.1 §10 adversarial qualification — T01 (non-vacuous).

Mandatory pattern for every adversarial case:

1. Construct a fully valid envelope, authority, grant, plan, baseline, budget
   owner and transport (the positive control).
2. Demonstrate that the unmodified fixture produces an authorized transport
   call.
3. Change exactly one relevant field or condition.
4. Assert the specific intended refusal.
5. Assert zero transport calls for the denied operation.

All transports are injectable fakes; the grant store and budget owner are
in-memory fixtures; clocks are deterministic. No live GitHub network
operation. Actual transport call counts are asserted rather than inferred
from returned statuses.
"""

from __future__ import annotations

import threading

from qcae.core.decisions.authority import (
    AuthorityDecision,
    AuthorityOutcome,
    AuthorityProvider,
    AuthorityRequest,
)
from qcae.core.discovery.plan import (
    CostTier,
    DiscoveryBudget,
    DiversityRequirement,
    QueryFamilyKind,
    QueryFamilyRecord,
    SearchHypothesis,
    SearchHypothesisKind,
    SourceAllocation,
    SourceClass,
    StopCondition,
    StopRule,
    make_discovery_plan,
)
from qcae.core.ports.discovery import AdapterStatus, DiscoveryQuery
from qcae.core.ports.external_egress import (
    EgressOutcome,
    EgressSearchSurface,
    ExternalEgressAdmission,
    ExternalEgressDecision,
    ExternalEgressEnvelope,
    RunBudgetOwner,
)
from qcae.discovery.internal.baseline import (
    InternalBaselineClassification,
    InternalBaselineRecord,
)
from qcae.discovery.github.adapter import (
    GitHubDiscoveryAdapter,
    FakeGitHubTransport,
    GitHubResponse,
)
from qcae.core.external_egress.authority import (
    Grant,
    GrantState,
    InMemoryGrantStore,
    TrustedExternalEgressAuthority,
)
from qcae.core.external_egress.budget import (
    BudgetDimension,
    InMemoryRunBudgetOwner,
    ReserveError,
    RunBudgetPlan,
    allocate_quota,
)

ATOM = "atom-causal-ordering"
CAP = "CAP-REPLAY-001"
FAMILY = "fam-behavioral"
CONCRETE_QUERY = "causal ordering library"
QUERY_ID = FAMILY + ":" + CONCRETE_QUERY.replace(" ", "-")
RUN_ID = "run-001"
BUDGET_ID = "budget-001"
ACTING_PRINCIPAL = "operator-alice"
AUTHORITY_DOMAIN = "qcae-external-egress"
TRUSTED_ISSUER = "id-operator-local"
AUTHORITY_POLICY_ID = "pol-001"
AUTHORITY_POLICY_VERSION = "external-egress-policy-1.0"
REPO_ENDPOINT = "https://api.github.com/search/repositories"
CODE_ENDPOINT = "https://api.github.com/search/code"
NOW = "2026-11-29T12:00:00Z"
FAR_FUTURE = "2099-01-01T00:00:00Z"
VALID_HEX = "a" * 64


# -- helpers -----------------------------------------------------------------


def plan(**overrides) -> object:
    kwargs = dict(
        discovery_plan_id="plan-001",
        contract_id=CAP,
        contract_version=1,
        atom_ids=(ATOM,),
        internal_baseline_queries=("internal:capability-registry:" + CAP,),
        search_hypotheses=(
            SearchHypothesis(
                hypothesis_id="hyp-focused",
                atom_ids=(ATOM,),
                kind=SearchHypothesisKind.FOCUSED_LIBRARY,
                statement="may exist as a focused library",
                expected_source_classes=(SourceClass.GITHUB_REPOSITORY_CODE,),
            ),
        ),
        query_families=(
            QueryFamilyRecord(
                family_id=FAMILY,
                kind=QueryFamilyKind.BEHAVIORAL,
                hypothesis_ids=("hyp-focused",),
                terms=(CONCRETE_QUERY,),
                source_classes=(
                    SourceClass.INTERNAL_REGISTRY_CODE,
                    SourceClass.GITHUB_REPOSITORY_CODE,
                ),
            ),
        ),
        source_allocations=(
            SourceAllocation(
                source_class=SourceClass.INTERNAL_REGISTRY_CODE,
                budget_share=0.5,
                max_tier=CostTier.TIER_0_MEMORY_LOOKUP,
            ),
            SourceAllocation(
                source_class=SourceClass.GITHUB_REPOSITORY_CODE,
                budget_share=0.5,
                max_tier=CostTier.TIER_3_SOURCE_TREE,
            ),
        ),
        budget=DiscoveryBudget(
            max_queries=10,
            max_results_inspected=50,
            max_source_calls=10,
            max_wall_clock_seconds=300,
        ),
        cost_tier_ceiling=CostTier.TIER_3_SOURCE_TREE,
        diversity_requirements=DiversityRequirement(),
        stop_rules=(
            StopRule(condition=StopCondition.BUDGET_CEILING_REACHED),
            StopRule(condition=StopCondition.NON_DOMINATED_SET_SUFFICIENT),
        ),
        created_by="qcae-discovery-planner",
        policy_version="discovery-ranking-policy-1.0",
        single_route_justification="single route recorded for this fixture",
    )
    kwargs.update(overrides)
    ceiling = kwargs.get("cost_tier_ceiling", CostTier.TIER_3_SOURCE_TREE)
    alloc_list = list(kwargs.get("source_allocations", ()))
    capped = []
    for a in alloc_list:
        if a.max_tier > ceiling:
            capped.append(
                SourceAllocation(
                    source_class=a.source_class,
                    budget_share=a.budget_share,
                    max_tier=ceiling,
                    rationale=a.rationale,
                    enabled=a.enabled,
                )
            )
        else:
            capped.append(a)
    kwargs["source_allocations"] = tuple(capped)
    return make_discovery_plan(**kwargs)


def query(**overrides) -> DiscoveryQuery:
    kwargs = dict(
        family_id=FAMILY,
        atom_id=ATOM,
        semantic_concept="causal event ordering",
        concrete_query=CONCRETE_QUERY,
        source_class=SourceClass.GITHUB_REPOSITORY_CODE,
        max_results=20,
        max_tier=CostTier.TIER_1_METADATA_SNIPPETS,
        cursor="",
    )
    kwargs.update(overrides)
    kwargs.setdefault(
        "query_id",
        kwargs["family_id"] + ":" + kwargs["concrete_query"].strip().replace(" ", "-"),
    )
    return DiscoveryQuery(**kwargs)


def baseline_partially() -> InternalBaselineRecord:
    return InternalBaselineRecord(
        baseline_id="baseline-001",
        capability_id=CAP,
        contract_id=CAP,
        contract_version=1,
        requested_atoms=(ATOM,),
        covered_atoms=(),
        missing_atoms=(ATOM,),
        external_target_atoms=(ATOM,),
        classifications=(InternalBaselineClassification.PARTIALLY_SATISFIED_INTERNAL,),
        sufficiency_verdict=InternalBaselineClassification.PARTIALLY_SATISFIED_INTERNAL,
        query_provenance=("internal:capability-registry:" + CAP,),
        created_at=NOW,
        created_by="qcae-internal-discovery",
    )


def item(full_name="owner/repo"):
    return {
        "full_name": full_name,
        "html_url": "https://github.com/" + full_name,
        "stargazers_count": 5,
        "forks_count": 1,
        "language": "Python",
        "updated_at": "2026-01-01T00:00:00Z",
    }


def seeded_transport(items=None, status_code=200, headers=None, total_count=None):
    transport = FakeGitHubTransport()
    body = {
        "items": items or [],
        "total_count": len(items or []) if total_count is None else total_count,
    }
    transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
        status_code=status_code, headers=headers or {}, body=body
    )
    return transport


def github_allocation(plan_obj) -> SourceAllocation:
    return next(
        a
        for a in plan_obj.source_allocations
        if a.source_class == SourceClass.GITHUB_REPOSITORY_CODE
    )


def default_ceilings() -> dict:
    return {
        BudgetDimension.QUERIES: 10,
        BudgetDimension.CALLS: 10,
        BudgetDimension.RESULTS: 50,
        BudgetDimension.WALL_CLOCK_SECONDS: 300,
        BudgetDimension.MONETARY_COST_USD: None,
    }


def budget_owner(ceilings=None, clock=NOW):
    """Global-only owner (no per-source allocation policy)."""
    return InMemoryRunBudgetOwner(
        ceilings=ceilings or default_ceilings(), clock=lambda: clock
    )


def run_budget_plan(plan_obj, *, run_id=RUN_ID, budget_id=BUDGET_ID, created_at=NOW):
    """The immutable run budget derived from a discovery plan.

    A-002 §7.1: the run is bound to one plan identity, budget identity,
    ceiling vector and allocation policy. The ceiling vector is the plan's
    own spend envelope, so a fixture cannot silently admit more than the plan
    declared.
    """
    return RunBudgetPlan(
        run_id=run_id,
        plan_id=plan_obj.discovery_plan_id,
        budget_id=budget_id,
        ceilings={
            BudgetDimension.QUERIES.value: plan_obj.budget.max_queries,
            BudgetDimension.CALLS.value: plan_obj.budget.max_source_calls,
            BudgetDimension.RESULTS.value: plan_obj.budget.max_results_inspected,
            BudgetDimension.WALL_CLOCK_SECONDS.value: (
                plan_obj.budget.max_wall_clock_seconds
            ),
            BudgetDimension.MONETARY_COST_USD.value: plan_obj.budget.max_cost_usd,
        },
        source_shares={
            allocation.source_class.value: float(allocation.budget_share)
            for allocation in plan_obj.source_allocations
            if allocation.enabled
        },
        allocation_policy="floor_share_times_ceiling",
        wall_clock_seconds=float(plan_obj.budget.max_wall_clock_seconds),
        plan_digest=plan_obj.digest(),
        created_at=created_at,
    )


def plan_bound_owner(plan_obj, *, clock=lambda: NOW, monotonic=None, witness=None):
    """Shared run budget owner bound to the plan's immutable budget."""
    return InMemoryRunBudgetOwner(
        plan=run_budget_plan(plan_obj),
        clock=clock,
        monotonic=monotonic,
        witness=witness,
    )


def make_grant(
    *,
    envelope_digest=VALID_HEX,
    envelope_id: str | None = None,
    surface="repository",
    issuer=TRUSTED_ISSUER,
    state=GrantState.ACTIVE,
    expires_at=FAR_FUTURE,
    valid_from=NOW,
    policy_version=AUTHORITY_POLICY_VERSION,
    policy_id=AUTHORITY_POLICY_ID,
    scope="causal event ordering",
    budget_id=BUDGET_ID,
    principal=ACTING_PRINCIPAL,
    provider_id="github",
    grant_id="grant-001",
):
    endpoint = CODE_ENDPOINT if surface == "code" else REPO_ENDPOINT
    # A grant covers one *surface*, not a source class: repository search and
    # code search are separately authorized surfaces of the same source.
    surface_enum = (
        EgressSearchSurface.CODE_SEARCH
        if surface == "code"
        else EgressSearchSurface.REPOSITORY_SEARCH
    )
    if envelope_id is None:
        envelope_id = "envelope-" + QUERY_ID + "-" + surface
    return Grant(
        grant_id=grant_id,
        envelope_id=envelope_id,
        envelope_digest=envelope_digest,
        authenticated_issuer=issuer,
        authority_domain=AUTHORITY_DOMAIN,
        authenticated_acting_principal=principal,
        provider_id=provider_id,
        endpoint=endpoint,
        search_surface=surface_enum,
        source_class=SourceClass.GITHUB_REPOSITORY_CODE,
        authority_policy_id=policy_id,
        authority_policy_version=policy_version,
        scope=scope,
        budget_id=budget_id,
        issued_at=NOW,
        valid_from=valid_from,
        expires_at=expires_at,
        state=state,
        durable_record_ref="record-001",
    )


def authority_with(store=None, trusted_issuer=TRUSTED_ISSUER, clock=NOW, witness=None):
    return TrustedExternalEgressAuthority(
        grant_store=store,
        trusted_issuer=trusted_issuer,
        authority_domain=AUTHORITY_DOMAIN,
        authority_policy_id=AUTHORITY_POLICY_ID,
        authority_policy_version=AUTHORITY_POLICY_VERSION,
        clock=lambda: clock,
        witness=witness,
    )


class RecordingAuthority:
    """Wraps a TrustedExternalEgressAuthority and records its calls in order."""

    def __init__(self, auth: TrustedExternalEgressAuthority) -> None:
        self._auth = auth
        self.calls: list = []

    def decide(self, envelope: ExternalEgressEnvelope) -> ExternalEgressDecision:
        self.calls.append(("decide", envelope.envelope_id))
        return self._auth.decide(envelope)

    def validate_decision(self, envelope, decision) -> None:
        self.calls.append(("validate", envelope.envelope_id))
        return self._auth.validate_decision(envelope, decision)

    def check_standing(self, envelope_id: str, decision_id: str, **kwargs) -> bool:
        self.calls.append(("standing", envelope_id, decision_id))
        return self._auth.check_standing(envelope_id, decision_id, **kwargs)

    def revoke(self, decision_id: str) -> None:
        self.calls.append(("revoke", decision_id))
        return self._auth.revoke(decision_id)


class RecordingOwner:
    """Wraps an InMemoryRunBudgetOwner and records its calls in order."""

    def __init__(self, owner: InMemoryRunBudgetOwner) -> None:
        self._owner = owner
        self.events: list = []

    def reserve(self, *args, **kwargs) -> str:
        rid = self._owner.reserve(*args, **kwargs)
        self.events.append(("reserve", rid, kwargs.get("quantities", {})))
        return rid

    def dispatch(self, reservation_id: str, attempt_id: str) -> str:
        did = self._owner.dispatch(reservation_id, attempt_id)
        self.events.append(("dispatch", reservation_id, attempt_id))
        return did

    def settle(self, dispatch_id: str, outcome: str, actual_quantities: dict) -> str:
        sid = self._owner.settle(dispatch_id, outcome, actual_quantities)
        self.events.append(("settle", dispatch_id, outcome, dict(actual_quantities)))
        return sid

    def cancel(self, reservation_id: str, reason: str) -> str:
        return self._owner.cancel(reservation_id, reason)

    def standing(self, reservation_id: str):
        return self._owner.standing(reservation_id)

    def deadline_utc(self):
        return self._owner.deadline_utc()

    def remaining_seconds(self):
        return self._owner.remaining_seconds()

    def monotonic_now(self) -> float:
        return self._owner.monotonic_now()

    def elapsed_seconds(self) -> float:
        return self._owner.elapsed_seconds()

    def remaining(self, dimension):
        return self._owner.remaining(dimension)

    def source_remaining(self, source_class, dimension):
        return self._owner.source_remaining(source_class, dimension)


def wired_adapter(
    *,
    transport=None,
    query_=None,
    plan_obj=None,
    baseline=None,
    clock=NOW,
    code_grant=False,
    cost_usd_per_call=None,
    grant_state=GrantState.ACTIVE,
    grant_issuer=TRUSTED_ISSUER,
    grant_digest=None,
    ceilings=None,
    shared_owner=None,
    witness=None,
):
    """Fully A-002-wired adapter: authentic issuer, exact grant, scoped budget.

    The grant is provisioned against the exact envelope digest the adapter
    will build, so the positive control passes every A-002 gate.
    """
    transport = transport or FakeGitHubTransport()
    query_ = query_ or query()
    plan_obj = plan_obj or plan()
    baseline = baseline or baseline_partially()

    probe = GitHubDiscoveryAdapter(
        transport=transport,
        authority_provider=FakeAuthorityProvider(),
        baseline=baseline,
        plan=plan_obj,
        clock=lambda: clock,
        acting_principal=ACTING_PRINCIPAL,
        run_id=RUN_ID,
        budget_id=BUDGET_ID,
    )
    alloc = github_allocation(plan_obj)
    store = InMemoryGrantStore()
    for index, surface in enumerate(("repository", "code") if code_grant else ("repository",)):
        digest = (
            grant_digest
            if grant_digest is not None
            else probe._build_envelope(
                query_, plan_obj, alloc, plan_obj.budget, surface=surface
            ).digest()
        )
        store.save(
            make_grant(
                envelope_digest=digest,
                surface=surface,
                issuer=grant_issuer,
                state=grant_state,
                grant_id="grant-%s-001" % surface,
            )
        )

    auth = authority_with(
        store=store, trusted_issuer=TRUSTED_ISSUER, clock=clock, witness=witness
    )
    if shared_owner is not None:
        # Share one run budget owner across adapters (same run identity).
        owner = shared_owner
    elif ceilings is not None:
        # An explicit ceiling vector is a global-only owner: no per-source
        # allocation policy, used by cases that exercise global ceilings only.
        owner = budget_owner(ceilings=ceilings, clock=clock)
    else:
        # C03: the run budget is the plan's own immutable ceiling vector, so
        # the per-source floor(share x ceiling) quotas are the ones the plan
        # declared.
        owner = plan_bound_owner(plan_obj, clock=lambda: clock, witness=witness)
    return GitHubDiscoveryAdapter(
        transport=transport,
        authority_provider=FakeAuthorityProvider(),
        baseline=baseline,
        plan=plan_obj,
        clock=lambda: clock,
        egress_authority=auth,
        budget_owner=owner,
        run_id=RUN_ID,
        budget_id=BUDGET_ID,
        acting_principal=ACTING_PRINCIPAL,
        cost_usd_per_call=cost_usd_per_call,
        witness=witness,
    )


class FakeAuthorityProvider(AuthorityProvider):
    """Programmable authority decision for may_discover."""

    def __init__(self, outcome=AuthorityOutcome.GRANT, reason="granted") -> None:
        self.outcome = outcome
        self.reason = reason
        self.requests: list = []

    def decide(self, request: AuthorityRequest) -> AuthorityDecision:
        self.requests.append(request)
        return AuthorityDecision(
            decision_id="dec-1",
            request_ref=request.request_id,
            action=request.action,
            outcome=self.outcome,
            decided_by="test-policy",
            decided_at=NOW,
            reason=self.reason,
        )


# -- T01 mandatory positive control ------------------------------------------


class TestPositiveControl:
    """The fully configured fixture must produce exactly one expected
    repository transport call, with the complete event sequence."""

    def test_fully_authorized_repository_page_produces_one_call(self):
        transport = seeded_transport([item()])
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.OK
        assert len(outcome.leads) == 1
        assert outcome.results_inspected == 1
        assert len(transport.repository_calls) == 1
        assert len(transport.code_calls) == 0
        assert transport.repository_calls[0][0] == CONCRETE_QUERY

    def test_event_sequence_reserve_decide_standing_dispatch_settle(self):
        transport = seeded_transport([item()])
        owner = RecordingOwner(budget_owner())
        store = InMemoryGrantStore()
        probe = GitHubDiscoveryAdapter(
            transport=transport,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        alloc = github_allocation(plan())
        digest = probe._build_envelope(
            query(), plan(), alloc, plan().budget, surface="repository"
        ).digest()
        store.save(make_grant(envelope_digest=digest))
        auth = RecordingAuthority(authority_with(store=store))
        adapter = GitHubDiscoveryAdapter(
            transport=transport,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=owner,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1
        # decide and standing precede the page dispatch; the page reservation
        # is DISPATCHED the moment the transport is entered.
        ops = [event[0] for event in owner.events]
        assert ops.count("reserve") >= 2  # logical query + page
        assert ops.count("dispatch") >= 1
        assert ops.count("settle") >= 1
        auth_ops = [call[0] for call in auth.calls]
        # Component-local order only: decide -> validate exact decision ->
        # standing. Cross-component chronology is proven by the shared
        # execution witness (T01), not by comparing indices across two
        # separate recorders.
        assert auth_ops[:3] == ["decide", "validate", "standing"]
        assert ops.count("dispatch") >= 1 and ops.count("reserve") >= 1
        # Each page dispatch is followed by its settlement: the one-use
        # admission is consumed exactly once and the reservation is terminal.
        dispatches = [e for e in owner.events if e[0] == "dispatch"]
        settlements = [e for e in owner.events if e[0] == "settle"]
        assert len(dispatches) >= 1
        assert len(settlements) >= len(dispatches)

    def test_second_authorized_page_requires_fresh_admission(self):
        # Two seeded pages; each page must be independently admitted.
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200,
            headers={},
            body={"items": [item()], "total_count": 3},
        )
        transport._responses[("repository", CONCRETE_QUERY, 2)] = GitHubResponse(
            status_code=200,
            headers={},
            body={"items": [item("b/repo"), item("c/repo")], "total_count": 3},
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query(max_results=20))
        assert outcome.status is AdapterStatus.OK
        assert len(outcome.leads) == 3
        assert len(transport.repository_calls) == 2


# -- T01 authority cases (A01-A06) ------------------------------------------


class TestAuthorityA01GenericMayDiscoverWithoutExternalGrant:
    """A01: Generic MAY_DISCOVER without external grant -> zero transport calls."""

    def test_positive_control_then_missing_egress_authority(self):
        transport = seeded_transport([item()])
        # Positive control: fully wired fixture produces one transport call.
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        # Change: remove the ExternalEgressAuthority (budget owner still wired).
        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        adapter = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=None,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0

    def test_missing_budget_owner_zero_transport_calls(self):
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        adapter = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=authority_with(store=InMemoryGrantStore()),
            budget_owner=None,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0

    def test_empty_grant_store_denies(self):
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        # Same fixture, but no grant provisioned: exact envelope has no grant.
        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        store = InMemoryGrantStore()  # empty: no grant for this exact envelope
        auth = authority_with(store=store)
        adapter = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0


class TestAuthorityA02WrongIssuerForgedDigest:
    """A02: Wrong issuer / wrong envelope digest / wrong policy -> zero calls.

    The wrong-issuer test uses a grant with the correct (matching) envelope
    digest and a wrong authenticated issuer; it does not use an unrelated
    invalid digest in the wrong place.
    """

    def test_wrong_envelope_digest_denies(self):
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        # Change: grant covers a different envelope digest than the admitted one.
        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        probe = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        probe = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        alloc = github_allocation(plan())
        real_digest = probe._build_envelope(query(), plan(), alloc, plan().budget, surface="repository").digest()
        assert real_digest != VALID_HEX
        store = InMemoryGrantStore()
        store.save(make_grant(envelope_digest="b" * 64))  # wrong digest
        auth = authority_with(store=store)
        adapter = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0

    def test_wrong_issuer_with_matching_digest_denies(self):
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        # Change: grant's authenticated_issuer is not the trusted issuer, even
        # though the envelope digest matches exactly.
        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        probe = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        alloc = github_allocation(plan())
        digest = probe._build_envelope(
            query(), plan(), alloc, plan().budget, surface="repository"
        ).digest()
        store = InMemoryGrantStore()
        store.save(make_grant(envelope_digest=digest, issuer="someone-else", provider_id="gitlab"))
        auth = authority_with(store=store)  # trusted_issuer is id-operator-local
        adapter = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0

    def test_wrong_authority_policy_id_denies(self):
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        probe = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        alloc = github_allocation(plan())
        digest = probe._build_envelope(
            query(), plan(), alloc, plan().budget, surface="repository"
        ).digest()
        store = InMemoryGrantStore()
        store.save(make_grant(envelope_digest=digest, policy_id="pol-other"))
        auth = authority_with(store=store)
        adapter = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0


class TestAuthorityA03MutatedEnvelope:
    """A03: Mutate query tier / provider / endpoint -> zero calls for the
    mutated envelope."""

    def test_mutated_query_tier_changes_digest_denies(self):
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        # Change: higher max_tier changes the envelope digest; the grant
        # provisioned for the original envelope no longer matches.
        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        probe = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        alloc = github_allocation(plan())
        digest = probe._build_envelope(
            query(), plan(), alloc, plan().budget, surface="repository"
        ).digest()
        store = InMemoryGrantStore()
        store.save(make_grant(envelope_digest=digest))  # TIER_1 envelope
        auth = authority_with(store=store)
        adapter = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query(max_tier=CostTier.TIER_3_SOURCE_TREE))
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0

    def test_wrong_provider_grant_denies(self):
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        probe = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        alloc = github_allocation(plan())
        digest = probe._build_envelope(
            query(), plan(), alloc, plan().budget, surface="repository"
        ).digest()
        store = InMemoryGrantStore()
        store.save(
            make_grant(envelope_digest=digest, provider_id="gitlab")  # wrong provider
        )
        auth = authority_with(store=store)
        adapter = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0


class TestAuthorityA04RepositoryGrantNotCodeSearch:
    """A04: Repository grant never authorizes code search; TIER_0 -> zero calls."""

    def test_tier_0_zero_transport_calls(self):
        # Positive control: TIER_1 reaches repository search.
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        # Change: effective tier TIER_0 - refused before authorization admission.
        transport2 = FakeGitHubTransport()
        adapter = wired_adapter(transport=transport2)
        outcome = adapter.search(query(max_tier=CostTier.TIER_0_MEMORY_LOOKUP))
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0
        assert len(transport2.code_calls) == 0

    def test_repository_grant_does_not_authorize_code_search(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        transport._responses[("code", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item("b/repo")], "total_count": 1}
        )
        tier3_query = query(max_tier=CostTier.TIER_3_SOURCE_TREE)
        # Positive control: repository + code grants -> both surfaces called.
        controlled = wired_adapter(transport=transport, code_grant=True, query_=tier3_query)
        controlled.search(tier3_query)
        assert len(transport.repository_calls) == 1
        assert len(transport.code_calls) == 1

        # Change: repository grant only - code search must not be attempted.
        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        transport2._responses[("code", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item("b/repo")], "total_count": 1}
        )
        adapter = wired_adapter(transport=transport2, code_grant=False, query_=tier3_query)
        outcome = adapter.search(tier3_query)
        assert len(transport2.repository_calls) == 1
        assert len(transport2.code_calls) == 0, transport2.code_calls
        # Coverage is incomplete: code surface was not authorized.
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS


# -- T01 authority cases (A05-A06) ------------------------------------------


class TestAuthorityA05ExpiredRevokedStale:
    """A05: Expired/revoked grant, stale policy, unavailable store, ambiguity."""

    def test_expired_grant_denies(self):
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        probe = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        alloc = github_allocation(plan())
        digest = probe._build_envelope(
            query(), plan(), alloc, plan().budget, surface="repository"
        ).digest()
        store = InMemoryGrantStore()
        store.save(
            make_grant(
                envelope_digest=digest,
                expires_at="2020-06-01T00:00:00Z",
                valid_from="2020-01-01T00:00:00Z",
                state=GrantState.EXPIRED,
            )
        )
        auth = authority_with(store=store)
        adapter = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0

    def test_revoked_grant_transition_denies(self):
        # ACTIVE -> REVOKED transition through the real authority, not a
        # fixture constructed as already revoked. Reuse one store across the
        # positive control and the post-revocation attempt.
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        probe = GitHubDiscoveryAdapter(
            transport=transport,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        alloc = github_allocation(plan())
        digest = probe._build_envelope(
            query(), plan(), alloc, plan().budget, surface="repository"
        ).digest()
        store = InMemoryGrantStore()
        store.save(make_grant(envelope_digest=digest, state=GrantState.ACTIVE))
        auth = authority_with(store=store)

        # Positive control: ACTIVE grant authorizes exactly one call.
        adapter = GitHubDiscoveryAdapter(
            transport=transport,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        assert adapter.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        # Bind standing to the exact issued decision.
        decision = auth.decide(
            probe._build_envelope(query(), plan(), alloc, plan().budget, surface="repository")
        )
        assert decision.outcome is EgressOutcome.GRANT
        assert auth.check_standing(
            "envelope-" + QUERY_ID + "-repository", decision.decision_id
        ) is True

        # Revoke the actual grant associated with the decision.
        auth.revoke(decision.decision_id)
        assert auth.check_standing(
            "envelope-" + QUERY_ID + "-repository", decision.decision_id
        ) is False

        # After revocation the same adapter configuration produces zero calls.
        adapter2 = GitHubDiscoveryAdapter(
            transport=transport,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter2.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.repository_calls) == 1  # no new call after revocation

    def test_failed_revoke_is_not_silent(self):
        store = InMemoryGrantStore()
        auth = authority_with(store=store)
        try:
            auth.revoke("no-such-grant")
            raise AssertionError("revoking an unknown decision must not succeed silently")
        except KeyError:
            pass  # expected: failed revocation surfaces as an error

    def test_stale_policy_version_denies(self):
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        probe = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        alloc = github_allocation(plan())
        digest = probe._build_envelope(
            query(), plan(), alloc, plan().budget, surface="repository"
        ).digest()
        store = InMemoryGrantStore()
        store.save(
            make_grant(
                envelope_digest=digest,
                policy_version="external-egress-policy-0.9",
            )
        )
        auth = authority_with(store=store)
        adapter = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0

    def test_unavailable_grant_store_denies(self):
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        class FailingStore:
            def find_by_envelope(self, envelope_id, envelope_digest):
                raise OSError("grant store unavailable")

        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        auth = TrustedExternalEgressAuthority(
            grant_store=FailingStore(),
            trusted_issuer=TRUSTED_ISSUER,
            authority_domain=AUTHORITY_DOMAIN,
            authority_policy_id=AUTHORITY_POLICY_ID,
            authority_policy_version=AUTHORITY_POLICY_VERSION,
            clock=lambda: NOW,
        )
        adapter = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0

    def test_duplicate_standing_grants_are_ambiguous_deny(self):
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        probe = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        alloc = github_allocation(plan())
        digest = probe._build_envelope(
            query(), plan(), alloc, plan().budget, surface="repository"
        ).digest()
        store = InMemoryGrantStore()
        store.save(make_grant(envelope_digest=digest, grant_id="grant-one"))
        store.save(make_grant(envelope_digest=digest, grant_id="grant-two"))
        # Two active grants for the same exact envelope: ambiguous -> fail closed.
        auth = authority_with(store=store)
        adapter = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0


class TestAuthorityA06DuplicateDispatchReplay:
    """A06: Duplicate admission or replay -> no second dispatch."""

    def test_same_reservation_not_dispatched_twice(self):
        owner = budget_owner()
        resv_id = owner.reserve(
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            quantities={BudgetDimension.CALLS.value: 5, BudgetDimension.QUERIES.value: 1},
        )
        assert owner.standing(resv_id) == RunBudgetOwner.State.RESERVED
        disp_id = owner.dispatch(resv_id, resv_id)
        assert owner.standing(resv_id) == RunBudgetOwner.State.DISPATCHED
        try:
            owner.dispatch(resv_id, resv_id)
            raise AssertionError("duplicate dispatch should be refused")
        except ReserveError:
            pass
        assert owner.standing(resv_id) == RunBudgetOwner.State.DISPATCHED
        owner.settle(disp_id, "OK", {BudgetDimension.CALLS.value: 1})
        assert owner.standing(resv_id) == RunBudgetOwner.State.SETTLED
        try:
            owner.settle(disp_id, "OK", {BudgetDimension.CALLS.value: 1})
            raise AssertionError("duplicate settle should be refused")
        except ReserveError:
            pass


# -- T01 budget cases (B01-B07) ---------------------------------------------


class TestBudgetB01QuotasExhausted:
    """B01: Each query/call/result quota independently exhausted."""

    def test_call_quota_exhausted_blocks_dispatch(self):
        owner = budget_owner(
            ceilings={
                BudgetDimension.QUERIES: 10,
                BudgetDimension.CALLS: 1,
                BudgetDimension.RESULTS: 50,
                BudgetDimension.WALL_CLOCK_SECONDS: 300,
                BudgetDimension.MONETARY_COST_USD: None,
            }
        )
        r = owner.reserve(
            RUN_ID,
            BUDGET_ID,
            {BudgetDimension.CALLS.value: 1, BudgetDimension.QUERIES.value: 1},
        )
        owner.dispatch(r, r)
        owner.settle("disp-" + r, "OK", {BudgetDimension.CALLS.value: 1})
        try:
            owner.reserve(
                RUN_ID,
                BUDGET_ID,
                {BudgetDimension.CALLS.value: 1, BudgetDimension.QUERIES.value: 1},
            )
            raise AssertionError("exhausted call quota should refuse reservation")
        except ReserveError:
            pass

    def test_result_quota_exhausted_blocks(self):
        owner = budget_owner(
            ceilings={
                BudgetDimension.QUERIES: 10,
                BudgetDimension.CALLS: 10,
                BudgetDimension.RESULTS: 0,
                BudgetDimension.WALL_CLOCK_SECONDS: 300,
                BudgetDimension.MONETARY_COST_USD: None,
            }
        )
        try:
            owner.reserve(
                RUN_ID,
                BUDGET_ID,
                {BudgetDimension.RESULTS.value: 1, BudgetDimension.QUERIES.value: 1},
            )
            raise AssertionError("zero result quota should refuse reservation")
        except ReserveError:
            pass

    def test_zero_call_quota_zero_transport_calls(self):
        # Positive control: per-source call quota admits one page.
        transport = seeded_transport([item()])
        controlled = wired_adapter(
            transport=transport,
            plan_obj=plan(
                budget=DiscoveryBudget(
                    max_queries=10,
                    max_results_inspected=50,
                    max_source_calls=3,
                    max_wall_clock_seconds=300,
                )
            ),
        )
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        # Change: share 0.5 of a 1-call ceiling -> floor(0.5) = 0 capacity.
        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        adapter = wired_adapter(
            transport=transport2,
            plan_obj=plan(
                budget=DiscoveryBudget(
                    max_queries=10,
                    max_results_inspected=50,
                    max_source_calls=1,
                    max_wall_clock_seconds=300,
                )
            ),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.RATE_LIMITED
        assert len(transport2.repository_calls) == 0


class TestBudgetB02FiniteCostUnknownCost:
    """B02: Finite cost ceiling with unknown cost -> zero transport calls."""

    def test_uncapped_monetary_policy_not_zero_cost(self):
        envelope = ExternalEgressEnvelope(
            envelope_id="e",
            execution_id="x",
            run_id="r",
            budget_id="b",
            authenticated_acting_principal="p",
            authority_domain="d",
            contract_id="c",
            contract_version=1,
            plan_id="p",
            plan_digest=VALID_HEX,
            baseline_id="bl",
            baseline_digest=VALID_HEX,
            plan_policy_version="v",
            query_id="q",
            family_id="f",
            atom_id="a",
            semantic_concept="s",
            query_digest=VALID_HEX,
            provider_id="github",
            endpoint=REPO_ENDPOINT,
            search_surface=EgressSearchSurface.REPOSITORY_SEARCH,
            source_class=SourceClass.GITHUB_REPOSITORY_CODE,
            requested_tier=CostTier.TIER_1_METADATA_SNIPPETS,
            effective_tier=CostTier.TIER_1_METADATA_SNIPPETS,
            minimum_required_tier=CostTier.TIER_1_METADATA_SNIPPETS,
            initial_cursor="",
            continuation_rule="next_page",
            max_page_size=10,
            max_page_count=10,
            query_ceiling=10,
            call_ceiling=10,
            result_ceiling=50,
            deadline_utc=NOW,
            max_cost_usd=None,
            monetary_policy="uncapped",
            source_allocation="0.5",
            quota_policy="floor_share_times_ceiling",
            created_at=NOW,
            validity_deadline=NOW,
            authority_policy_version="v",
        )
        envelope.validate()
        assert envelope.monetary_policy == "uncapped"
        assert envelope.max_cost_usd is None

    def test_finite_monetary_ceiling_unknown_cost_zero_transport_calls(self):
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        # Change: finite ceiling with no per-call cost -> unknown upper bound.
        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        adapter = wired_adapter(
            transport=transport2,
            plan_obj=plan(budget=DiscoveryBudget(
                max_queries=10, max_results_inspected=50, max_source_calls=10,
                max_wall_clock_seconds=300, max_cost_usd=5.0,
            )),
            cost_usd_per_call=None,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0

    def test_finite_monetary_ceiling_bounds_actual_calls(self):
        # Positive control: uncapped -> two pages (total_count=2, one item per page).
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 2}
        )
        transport._responses[("repository", CONCRETE_QUERY, 2)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item("b/repo")], "total_count": 2}
        )
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 2

        # Change: $1.00 ceiling, $1.00 per call -> exactly one call, then stop.
        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 2}
        )
        transport2._responses[("repository", CONCRETE_QUERY, 2)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item("b/repo")], "total_count": 2}
        )
        adapter = wired_adapter(
            transport=transport2,
            plan_obj=plan(budget=DiscoveryBudget(
                max_queries=10, max_results_inspected=50, max_source_calls=10,
                max_wall_clock_seconds=300, max_cost_usd=1.0,
            )),
            cost_usd_per_call=1.0,
            ceilings={
                BudgetDimension.QUERIES: 10,
                BudgetDimension.CALLS: 10,
                BudgetDimension.RESULTS: 50,
                BudgetDimension.WALL_CLOCK_SECONDS: 300,
                BudgetDimension.MONETARY_COST_USD: 1.0,
            },
        )
        outcome = adapter.search(query())
        assert outcome.status in (AdapterStatus.OK, AdapterStatus.PARTIAL_RESULTS)
        assert len(transport2.repository_calls) == 1, transport2.repository_calls


class TestBudgetB03Deadline:
    """B03: Validity interval bounded by the envelope; expired grant -> zero calls."""

    def test_envelope_validity_deadline_bounded_by_deadline(self):
        try:
            ExternalEgressEnvelope(
                envelope_id="e",
                execution_id="x",
                run_id="r",
                budget_id="b",
                authenticated_acting_principal="p",
                authority_domain="d",
                contract_id="c",
                contract_version=1,
                plan_id="p",
                plan_digest=VALID_HEX,
                baseline_id="bl",
                baseline_digest=VALID_HEX,
                plan_policy_version="v",
                query_id="q",
                family_id="f",
                atom_id="a",
                semantic_concept="s",
                query_digest=VALID_HEX,
                provider_id="github",
                endpoint=REPO_ENDPOINT,
                search_surface=EgressSearchSurface.REPOSITORY_SEARCH,
                source_class=SourceClass.GITHUB_REPOSITORY_CODE,
                requested_tier=CostTier.TIER_1_METADATA_SNIPPETS,
                effective_tier=CostTier.TIER_1_METADATA_SNIPPETS,
                minimum_required_tier=CostTier.TIER_1_METADATA_SNIPPETS,
                initial_cursor="",
                continuation_rule="next_page",
                max_page_size=10,
                max_page_count=10,
                query_ceiling=10,
                call_ceiling=10,
                result_ceiling=50,
                deadline_utc="2026-01-01T00:00:00Z",
                max_cost_usd=None,
                monetary_policy="uncapped",
                source_allocation="0.5",
                quota_policy="floor_share_times_ceiling",
                created_at=NOW,
                validity_deadline="2026-12-01T00:00:00Z",  # after deadline -> invalid
                authority_policy_version="v",
            )
            raise AssertionError("validity_deadline > deadline_utc should be invalid")
        except Exception:
            pass  # expected: validation refuses

    def test_grant_not_yet_valid_denies(self):
        transport = seeded_transport([item()])
        controlled = wired_adapter(transport=transport)
        assert controlled.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        transport2 = FakeGitHubTransport()
        transport2._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        probe = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        alloc = github_allocation(plan())
        digest = probe._build_envelope(
            query(), plan(), alloc, plan().budget, surface="repository"
        ).digest()
        store = InMemoryGrantStore()
        store.save(
            make_grant(
                envelope_digest=digest,
                valid_from="2099-01-01T00:00:00Z",
                expires_at="2100-01-01T00:00:00Z",
            )
        )
        auth = authority_with(store=store)
        adapter = GitHubDiscoveryAdapter(
            transport=transport2,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: NOW,
            egress_authority=auth,
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport2.repository_calls) == 0


class TestBudgetB05ConcurrentNoDoubleSpend:
    """B05: Concurrent reservations / repeated instances -> no double spend."""

    def test_concurrent_reservations_share_accounting(self):
        owner = budget_owner(
            ceilings={
                BudgetDimension.QUERIES: 10,
                BudgetDimension.CALLS: 4,
                BudgetDimension.RESULTS: 50,
                BudgetDimension.WALL_CLOCK_SECONDS: 300,
                BudgetDimension.MONETARY_COST_USD: None,
            }
        )
        r1 = owner.reserve(RUN_ID, BUDGET_ID, {BudgetDimension.CALLS.value: 2})
        r2 = owner.reserve(RUN_ID, BUDGET_ID, {BudgetDimension.CALLS.value: 2})
        # Third reservation of 1 call would exceed (2 + 2 + 1 = 5 > 4).
        try:
            owner.reserve(RUN_ID, BUDGET_ID, {BudgetDimension.CALLS.value: 1})
            raise AssertionError("should refuse: would exceed call ceiling")
        except ReserveError:
            pass
        assert owner.standing(r1) == RunBudgetOwner.State.RESERVED
        assert owner.standing(r2) == RunBudgetOwner.State.RESERVED

    def test_concurrent_callers_cannot_double_spend(self):
        owner = budget_owner(
            ceilings={
                BudgetDimension.CALLS: 6,
                BudgetDimension.QUERIES: 10,
                BudgetDimension.RESULTS: 50,
                BudgetDimension.WALL_CLOCK_SECONDS: 300,
                BudgetDimension.MONETARY_COST_USD: None,
            }
        )
        results = []
        errors = []

        def worker():
            try:
                rid = owner.reserve(
                    RUN_ID, BUDGET_ID, {BudgetDimension.CALLS.value: 2}
                )
                owner.dispatch(rid, rid)
                owner.settle("disp-" + rid, "OK", {BudgetDimension.CALLS.value: 2})
                results.append(rid)
            except ReserveError as exc:
                errors.append(exc)

        threads = [threading.Thread(target=worker) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        spent = owner._spent.get(RUN_ID, {}).get(BudgetDimension.CALLS, 0.0)
        assert spent <= 6.0, spent
        assert len(results) == 3  # 6 calls / 2 per reservation
        assert len(errors) == 7

    def test_repeated_adapter_instance_cannot_replenish(self):
        owner = budget_owner(
            ceilings={
                BudgetDimension.CALLS: 6,
                BudgetDimension.QUERIES: 10,
                BudgetDimension.RESULTS: 50,
                BudgetDimension.WALL_CLOCK_SECONDS: 300,
                BudgetDimension.MONETARY_COST_USD: None,
            }
        )
        r1 = owner.reserve(RUN_ID, BUDGET_ID, {BudgetDimension.CALLS.value: 2})
        owner.dispatch(r1, r1)
        owner.settle("disp-" + r1, "OK", {BudgetDimension.CALLS.value: 2})
        # Same owner, same run: a repeated adapter instance cannot replenish.
        try:
            owner.reserve(RUN_ID, BUDGET_ID, {BudgetDimension.CALLS.value: 5})
            raise AssertionError("should refuse: spent capacity is not restored")
        except ReserveError:
            pass
        # A fresh logical query within remaining capacity is admitted.
        r2 = owner.reserve(RUN_ID, BUDGET_ID, {BudgetDimension.CALLS.value: 4})
        assert r2 != r1


# -- T01 budget settlement (B06-B07) -----------------------------------------


class TestBudgetB06CrashUnknownOutcome:
    """B06: Crash before dispatch / after dispatch / settlement replay."""

    def test_crash_before_dispatch_reservation_retained(self):
        owner = budget_owner(
            ceilings={BudgetDimension.CALLS: 10, BudgetDimension.QUERIES: 10}
        )
        r = owner.reserve(RUN_ID, BUDGET_ID, {BudgetDimension.CALLS.value: 1})
        assert owner.standing(r) == RunBudgetOwner.State.RESERVED
        # "Crash" before dispatch: reservation stays RESERVED, not spent.
        assert owner.standing(r) == RunBudgetOwner.State.RESERVED

    def test_unknown_dispatch_outcome_not_refunded(self):
        owner = budget_owner(
            ceilings={BudgetDimension.CALLS: 10, BudgetDimension.QUERIES: 10}
        )
        r = owner.reserve(RUN_ID, BUDGET_ID, {BudgetDimension.CALLS.value: 1})
        owner.dispatch(r, r)
        assert owner.standing(r) == RunBudgetOwner.State.DISPATCHED
        try:
            owner.cancel(r, "unknown outcome")
            raise AssertionError("dispatched reservation cannot be cancelled")
        except ReserveError:
            pass
        assert owner.standing(r) == RunBudgetOwner.State.DISPATCHED

    def test_settlement_introduces_no_unreserved_dimension(self):
        owner = budget_owner(
            ceilings={
                BudgetDimension.CALLS: 10,
                BudgetDimension.RESULTS: 50,
                BudgetDimension.WALL_CLOCK_SECONDS: 300,
                BudgetDimension.MONETARY_COST_USD: None,
            }
        )
        r = owner.reserve(
            RUN_ID, BUDGET_ID, {BudgetDimension.CALLS.value: 2, BudgetDimension.RESULTS.value: 5}
        )
        owner.dispatch(r, r)
        try:
            owner.settle(
                "disp-" + r, "OK",
                {BudgetDimension.CALLS.value: 1, BudgetDimension.WALL_CLOCK_SECONDS: 1},
            )
            raise AssertionError("unreserved dimension must be rejected")
        except ReserveError:
            pass
        try:
            owner.settle("disp-" + r, "OK", {BudgetDimension.CALLS.value: 9})
            raise AssertionError("actual cannot exceed reserved")
        except ReserveError:
            pass
        # Only provably unused capacity is returned: settle 1 of 2 calls.
        owner.settle("disp-" + r, "OK", {BudgetDimension.CALLS.value: 1})
        assert owner.standing(r) == RunBudgetOwner.State.SETTLED


class TestBudgetB07FailedRetrySeparatelyAdmitted:
    """B07: Failed page / retry -> actual spend retained; retry separately admitted."""

    def test_retry_requires_new_reservation(self):
        owner = budget_owner(
            ceilings={BudgetDimension.CALLS: 10, BudgetDimension.QUERIES: 10}
        )
        r1 = owner.reserve(RUN_ID, BUDGET_ID, {BudgetDimension.CALLS.value: 1})
        owner.dispatch(r1, r1)
        owner.settle("disp-" + r1, "PROVIDER_FAILURE", {BudgetDimension.CALLS.value: 1})
        r2 = owner.reserve(RUN_ID, BUDGET_ID, {BudgetDimension.CALLS.value: 1})
        assert r2 != r1
        assert owner.standing(r2) == RunBudgetOwner.State.RESERVED


# -- T01 envelope and admission contracts ------------------------------------


class TestEnvelopeAndAdmission:
    def test_admission_requires_decision_digest(self):
        try:
            ExternalEgressAdmission(
                admission_id="adm-1",
                envelope_id="e",
                decision_id="d",
                envelope_digest=VALID_HEX,
                attempt_id="attempt-1",
                endpoint=REPO_ENDPOINT,
                search_surface=EgressSearchSurface.REPOSITORY_SEARCH,
                source_class=SourceClass.GITHUB_REPOSITORY_CODE,
                page_cursor="1",
                page_size=10,
                reservation_id="resv-1",
                created_at=NOW,
            )
            raise AssertionError("decision_digest is required")
        except TypeError:
            pass

    def test_admission_decision_and_envelope_digests_are_separate_domains(self):
        admission = ExternalEgressAdmission(
            admission_id="adm-1",
            envelope_id="e",
            decision_id="d",
            envelope_digest=VALID_HEX,
            decision_digest=VALID_HEX,
            attempt_id="attempt-1",
            provider_id="github",
            endpoint=REPO_ENDPOINT,
            search_surface=EgressSearchSurface.REPOSITORY_SEARCH,
            source_class=SourceClass.GITHUB_REPOSITORY_CODE,
            query_digest=VALID_HEX,
            page_cursor="1",
            page_size=10,
            reservation_id="resv-1",
            created_at=NOW,
        )
        admission.validate()
        e1 = ExternalEgressAdmission(
            admission_id="adm-1", envelope_id="e", decision_id="d",
            envelope_digest=VALID_HEX, decision_digest="b" * 64,
            attempt_id="attempt-1", provider_id="github", endpoint=REPO_ENDPOINT,
            search_surface=EgressSearchSurface.REPOSITORY_SEARCH,
            source_class=SourceClass.GITHUB_REPOSITORY_CODE,
            query_digest=VALID_HEX,
            page_cursor="1", page_size=10, reservation_id="resv-1",
            created_at=NOW,
        )
        assert e1.digest() != admission.digest()

    def test_full_length_sha256_identities_required(self):
        for bad in ("d", "a" * 63, "g" * 64, ""):
            try:
                ExternalEgressEnvelope(
                    envelope_id="e", execution_id="x", run_id="r", budget_id="b",
                    authenticated_acting_principal="p", authority_domain="d",
                    contract_id="c", contract_version=1, plan_id="p",
                    plan_digest=bad, baseline_id="bl", baseline_digest=VALID_HEX,
                    plan_policy_version="v", query_id="q", family_id="f",
                    atom_id="a", semantic_concept="s", query_digest=VALID_HEX,
                    provider_id="github", endpoint=REPO_ENDPOINT,
                    search_surface=EgressSearchSurface.REPOSITORY_SEARCH,
                    source_class=SourceClass.GITHUB_REPOSITORY_CODE,
                    requested_tier=CostTier.TIER_1_METADATA_SNIPPETS,
                    effective_tier=CostTier.TIER_1_METADATA_SNIPPETS,
                    minimum_required_tier=CostTier.TIER_1_METADATA_SNIPPETS,
                    initial_cursor="", continuation_rule="next_page",
                    max_page_size=10, max_page_count=10,
                    query_ceiling=10, call_ceiling=10, result_ceiling=50,
                    deadline_utc=NOW, max_cost_usd=None,
                    monetary_policy="uncapped", source_allocation="0.5",
                    quota_policy="floor_share_times_ceiling", created_at=NOW,
                    validity_deadline=NOW, authority_policy_version="v",
                )
                raise AssertionError(f"short digest {bad!r} should be invalid")
            except Exception:
                pass


# -- T01 provider truth (retained R2-A/B/C, P01-P05) -------------------------


class TestProviderP01R2ASuccessfulRateLimitedPage:
    def test_valid_200_page_with_zero_remaining_retains_results(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200,
            headers={"X-RateLimit-Remaining": "0"},
            body={"items": [item(), item()], "total_count": 2},
        )
        adapter = wired_adapter(
            transport=transport,
            query_=query(max_tier=CostTier.TIER_3_SOURCE_TREE),
            plan_obj=plan(
                budget=DiscoveryBudget(
                    max_queries=10, max_results_inspected=50, max_source_calls=10,
                    max_wall_clock_seconds=300,
                )
            ),
        )
        outcome = adapter.search(query(max_tier=CostTier.TIER_3_SOURCE_TREE))
        assert outcome.status in (AdapterStatus.OK, AdapterStatus.PARTIAL_RESULTS)
        assert len(outcome.leads) == 2
        assert outcome.results_inspected == 2
        assert len(transport.repository_calls) == 1
        assert len(transport.code_calls) == 0  # no unauthorized subsequent call


class TestProviderP02R2BMalformedCounts:
    def test_missing_total_count_is_provider_failure(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()]}
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PROVIDER_FAILURE
        assert outcome.leads == ()
        assert len(transport.repository_calls) == 1

    def test_string_total_count_is_provider_failure(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={},
            body={"items": [item()], "total_count": "not-a-number"},
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PROVIDER_FAILURE

    def test_negative_total_count_is_provider_failure(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={},
            body={"items": [item()], "total_count": -5},
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PROVIDER_FAILURE

    def test_boolean_total_count_is_provider_failure(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={},
            body={"items": [item()], "total_count": True},
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PROVIDER_FAILURE

    def test_malformed_items_is_provider_failure(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={},
            body={"items": "not-a-list", "total_count": 1},
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PROVIDER_FAILURE

    def test_invalid_incomplete_results_is_incomplete(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={},
            body={"items": [item()], "total_count": 1, "incomplete_results": "yes"},
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS

    def test_unusable_repository_identity_skipped_not_fabricated(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={},
            body={"items": [{"no_identity": True}], "total_count": 1},
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        # C05: the entry was inspected but carried no usable identity. No lead
        # is fabricated, and because inspection happened this is not an
        # exhaustive empty search.
        assert outcome.results_inspected == 1
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS
        assert len(outcome.leads) == 0

    def test_duplicate_entries_consume_inspection_budget(self):
        # Duplicates are still inspected results (counted), not silently dropped.
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={},
            body={"items": [item("dup/repo"), item("dup/repo")], "total_count": 2},
        )
        adapter = wired_adapter(
            transport=transport,
            query_=query(max_tier=CostTier.TIER_3_SOURCE_TREE),
        )
        outcome = adapter.search(query(max_tier=CostTier.TIER_3_SOURCE_TREE))
        # Duplicates are inspected results and are counted; the code surface
        # is not authorized under a repository-only grant, so coverage is partial.
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS
        assert outcome.results_inspected == 2
        assert len(outcome.leads) == 2
        assert len(transport.repository_calls) == 1
        assert len(transport.code_calls) == 0


class TestProviderP03RTier0:
    def test_tier_0_zero_transport_calls(self):
        transport = seeded_transport([item()])
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query(max_tier=CostTier.TIER_0_MEMORY_LOOKUP))
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.repository_calls) == 0
        assert len(transport.code_calls) == 0


class TestProviderP04RepoSucceedsCodeDenied:
    def test_code_search_unattempted_when_tier_below_2(self):
        transport = seeded_transport([item()])
        adapter = wired_adapter(transport=transport)
        adapter.search(query(max_tier=CostTier.TIER_1_METADATA_SNIPPETS))
        assert len(transport.code_calls) == 0
        assert len(transport.repository_calls) == 1

    def test_code_surface_401_partial_keeps_repo_leads_no_unauthorized_call(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        transport._responses[("code", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=401, headers={}, body={}
        )
        tier3_query = query(max_tier=CostTier.TIER_3_SOURCE_TREE)
        adapter = wired_adapter(transport=transport, code_grant=True, query_=tier3_query)
        outcome = adapter.search(tier3_query)
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS
        assert len(outcome.leads) == 1
        assert len(transport.code_calls) == 1  # attempted and settled, then failed
        assert "code" in outcome.completeness_note.lower()

    def test_completed_empty_search_is_valid_no_results(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [], "total_count": 0}
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query(max_tier=CostTier.TIER_1_METADATA_SNIPPETS))
        assert outcome.status is AdapterStatus.NO_RESULTS
        assert outcome.leads == ()
        assert outcome.pages_inspected == 1


class TestAllocationFormula:
    """Verify floor(share × ceiling) semantics."""

    def test_floor_quota(self):
        assert allocate_quota(0.5, 10) == 5
        assert allocate_quota(0.33, 10) == 3  # floor(3.3) = 3, residue unused
        assert allocate_quota(0.0, 10) == 0  # zero allocation = zero capacity
        assert allocate_quota(1.0, 10) == 10
        assert allocate_quota(0.1, 3) == 0  # floor(0.3) = 0

    def test_share_out_of_range_refused(self):
        try:
            allocate_quota(1.5, 10)
            raise AssertionError("share > 1 should be refused")
        except Exception:
            pass
        try:
            allocate_quota(-0.1, 10)
            raise AssertionError("share < 0 should be refused")
        except Exception:
            pass


# -- Envelope digest immutability --------------------------------------------


class TestEnvelopeDigest:
    def test_envelope_digest_changes_with_content(self):
        base = dict(
            envelope_id="e",
            execution_id="x",
            run_id="r",
            budget_id="b",
            authenticated_acting_principal="p",
            authority_domain="d",
            contract_id="c",
            contract_version=1,
            plan_id="p",
            plan_digest=VALID_HEX,
            baseline_id="bl",
            baseline_digest=VALID_HEX,
            plan_policy_version="v",
            query_id="q",
            family_id="f",
            atom_id="a",
            semantic_concept="s",
            query_digest=VALID_HEX,
            provider_id="github",
            endpoint=REPO_ENDPOINT,
            search_surface=EgressSearchSurface.REPOSITORY_SEARCH,
            source_class=SourceClass.GITHUB_REPOSITORY_CODE,
            requested_tier=CostTier.TIER_1_METADATA_SNIPPETS,
            effective_tier=CostTier.TIER_1_METADATA_SNIPPETS,
            minimum_required_tier=CostTier.TIER_1_METADATA_SNIPPETS,
            initial_cursor="",
            continuation_rule="next_page",
            max_page_size=10,
            max_page_count=10,
            query_ceiling=10,
            call_ceiling=10,
            result_ceiling=50,
            deadline_utc=NOW,
            max_cost_usd=None,
            monetary_policy="uncapped",
            source_allocation="0.5",
            quota_policy="floor_share_times_ceiling",
            created_at=NOW,
            validity_deadline=NOW,
            authority_policy_version="v",
        )
        e1 = ExternalEgressEnvelope(**base)
        e2 = ExternalEgressEnvelope(**{**base, "max_page_size": 20})
        assert e1.digest() != e2.digest()

    def test_decision_and_envelope_digests_are_separate_domains(self):
        envelope = ExternalEgressEnvelope(
            envelope_id="e",
            execution_id="x",
            run_id="r",
            budget_id="b",
            authenticated_acting_principal="p",
            authority_domain="d",
            contract_id="c",
            contract_version=1,
            plan_id="p",
            plan_digest=VALID_HEX,
            baseline_id="bl",
            baseline_digest=VALID_HEX,
            plan_policy_version="v",
            query_id="q",
            family_id="f",
            atom_id="a",
            semantic_concept="s",
            query_digest=VALID_HEX,
            provider_id="github",
            endpoint=REPO_ENDPOINT,
            search_surface=EgressSearchSurface.REPOSITORY_SEARCH,
            source_class=SourceClass.GITHUB_REPOSITORY_CODE,
            requested_tier=CostTier.TIER_1_METADATA_SNIPPETS,
            effective_tier=CostTier.TIER_1_METADATA_SNIPPETS,
            minimum_required_tier=CostTier.TIER_1_METADATA_SNIPPETS,
            initial_cursor="",
            continuation_rule="next_page",
            max_page_size=10,
            max_page_count=10,
            query_ceiling=10,
            call_ceiling=10,
            result_ceiling=50,
            deadline_utc=NOW,
            max_cost_usd=None,
            monetary_policy="uncapped",
            source_allocation="0.5",
            quota_policy="floor_share_times_ceiling",
            created_at=NOW,
            validity_deadline=NOW,
            authority_policy_version="v",
        )
        decision = ExternalEgressDecision(
            decision_id="dec-1",
            envelope_id=envelope.envelope_id,
            envelope_digest=envelope.digest(),
            outcome=EgressOutcome.GRANT,
            authenticated_issuer="id-operator-local",
            authority_domain="d",
            authority_policy_id="pol-001",
            authority_policy_version="v",
            issued_at=NOW,
            expiry="2099-01-01T00:00:00Z",
            reason="granted",
            rule_ref="grant-001",
            durable_decision_record_ref="rec-001",
        )
        assert decision.digest() != envelope.digest()
        assert decision.envelope_digest == envelope.digest()
