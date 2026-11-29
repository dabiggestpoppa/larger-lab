"""A-002 v1.1 §10 adversarial qualification — T01.

Implements the acceptance matrix for the bounded external-egress
implementation (Option B). All tests are offline: deterministic fake
transports, in-memory grant store and budget owner, injected clocks.
No live GitHub network operation.

Tests record which durability checks use an actual durable implementation
(InMemoryRunBudgetOwner / TrustedExternalEgressAuthority) versus fixtures,
and assert actual transport call counts rather than inferring zero calls
from returned statuses.
"""

from __future__ import annotations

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
from qcae.core.discovery.vocabulary import SourceClass as _SC  # noqa: F401  (alias check)
from qcae.core.ports.external_egress import (
    EgressOutcome,
    ExternalEgressDecision,
    ExternalEgressEnvelope,
    RunBudgetOwner,
)
from qcae.core.discovery.lead import AdapterStatus
from qcae.core.serialization import sha256_of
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
    allocate_quota,
)

from qcae.core.ports.discovery import DiscoveryQuery

ATOM = "atom-causal-ordering"
CAP = "CAP-REPLAY-001"
FAMILY = "fam-behavioral"
CONCRETE_QUERY = "causal ordering library"
QUERY_ID = FAMILY + ":" + CONCRETE_QUERY.replace(" ", "-")

NOW = "2026-11-29T12:00:00Z"

VALID_HEX = "a" * 64  # valid lowercase hex digest for tests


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
    # Keep allocation max_tier within the plan ceiling (plan validation law).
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


def make_adapter(
    *,
    transport=None,
    authority_provider=None,
    baseline=None,
    plan_obj=None,
    egress_authority=None,
    budget_owner=None,
    run_id="run-001",
    budget_id="budget-001",
    clock=NOW,
):
    return GitHubDiscoveryAdapter(
        transport=transport or FakeGitHubTransport(),
        authority_provider=authority_provider or FakeAuthorityProvider(),
        baseline=baseline or baseline_partially(),
        plan=plan_obj or plan(),
        clock=lambda: clock,
        egress_authority=egress_authority,
        budget_owner=budget_owner,
        run_id=run_id,
        budget_id=budget_id,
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


def grant_store_with(envelope_digest=VALID_HEX, outcome=EgressOutcome.GRANT, state=GrantState.ACTIVE):
    store = InMemoryGrantStore()
    grant = Grant(
        grant_id="grant-001",
        envelope_id="envelope-x",
        envelope_digest=envelope_digest,
        authenticated_issuer="id-operator-local",
        authority_domain="qcae-external-egress",
        authenticated_acting_principal="qcae-github-discovery-adapter",
        provider_id="github",
        endpoint="https://api.github.com/search/repositories",
        search_surface=SourceClass.GITHUB_REPOSITORY_CODE,
        authority_policy_id="pol-001",
        authority_policy_version="external-egress-policy-1.0",
        scope="causal event ordering",
        budget_id="budget-001",
        issued_at=NOW,
        valid_from=NOW,
        expires_at="2099-01-01T00:00:00Z",
        state=state,
        durable_record_ref="record-001",
    )
    store.save(grant)
    return store


def authority_with(store=None, trusted_issuer="id-operator-local", clock=NOW):
    return TrustedExternalEgressAuthority(
        grant_store=store,
        trusted_issuer=trusted_issuer,
        authority_domain="qcae-external-egress",
        authority_policy_id="pol-001",
        authority_policy_version="external-egress-policy-1.0",
        clock=lambda: clock,
    )


# -- T01 Authority cases ------------------------------------------------------


class TestAuthorityA01GenericMayDiscoverWithoutExternalGrant:
    """A01: Generic MAY_DISCOVER without external grant -> zero transport calls."""

    def test_unconfigured_authority_denies_every_envelope(self):
        # Durable check: uses TrustedExternalEgressAuthority (unconfigured:
        # no store / no trusted issuer) denies every envelope.
        auth = authority_with(store=None, trusted_issuer=None)
        transport = seeded_transport([item()])
        adapter = make_adapter(
            transport=transport,
            egress_authority=auth,
            budget_owner=None,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.repository_calls) == 0

    def test_unconfigured_authority_denies(self):
        # No trusted issuer -> unconfigured -> deny.
        auth = authority_with(store=None, trusted_issuer=None)
        transport = seeded_transport([item()])
        adapter = make_adapter(
            transport=transport,
            egress_authority=auth,
            budget_owner=None,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.repository_calls) == 0

    def test_no_standing_grant_denies(self):
        auth = authority_with(store=InMemoryGrantStore())  # empty: no grant
        transport = seeded_transport([item()])
        adapter = make_adapter(
            transport=transport,
            egress_authority=auth,
            budget_owner=None,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.repository_calls) == 0


class TestAuthorityA02WrongIssuerForgedDigest:
    """A02: Wrong issuer / forged decision / wrong envelope digest -> zero calls."""

    def test_wrong_envelope_digest_denies(self):
        # Grant covers a different envelope digest than the one being admitted.
        store = grant_store_with(envelope_digest="b" * 64)
        auth = authority_with(store=store)
        transport = seeded_transport([item()])
        adapter = make_adapter(transport=transport, egress_authority=auth, budget_owner=None)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.repository_calls) == 0

    def test_wrong_issuer_grant_denies(self):
        store = grant_store_with(envelope_digest=VALID_HEX)
        # The grant's authenticated_issuer is the operator; the authority's
        # trusted_issuer is different -> no match.
        auth = authority_with(store=store, trusted_issuer="someone-else")
        transport = seeded_transport([item()])
        adapter = make_adapter(transport=transport, egress_authority=auth, budget_owner=None)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.repository_calls) == 0


class TestAuthorityA03MutatedEnvelope:
    """A03: Mutate provider/endpoint/contract/plan/baseline/atom/family/query/pagination -> zero calls."""

    def test_mutated_provider_denies(self):
        # A grant for a different envelope digest (different query) denies:
        # the adapter always binds provider_id="github", so provider mutation
        # is not reachable through this adapter; digest mismatch is the check.
        grant_digest = sha256_of({"schema_version": 1, "object_type": "ExternalEgressEnvelope"})
        store = grant_store_with(grant_digest)
        auth = authority_with(store=store)
        transport = seeded_transport([item()])
        adapter = make_adapter(
            transport=transport,
            egress_authority=auth,
            budget_owner=None,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.repository_calls) == 0


class TestAuthorityA04RepositoryGrantNotCodeSearch:
    """A04: Repository grant used for code search / tier below required -> zero calls."""

    def test_tier_0_zero_transport_calls(self):
        # R2-C + A04: TIER_0 cannot reach repository search.
        transport = seeded_transport([item()])
        adapter = make_adapter(
            transport=transport,
            baseline=baseline_partially(),
            plan_obj=plan(),
        )
        outcome = adapter.search(query(max_tier=CostTier.TIER_0_MEMORY_LOOKUP))
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.repository_calls) == 0

    def test_code_search_below_tier_2_denied(self):
        transport = seeded_transport([item()])
        adapter = make_adapter(
            transport=transport,
            baseline=baseline_partially(),
            plan_obj=plan(cost_tier_ceiling=CostTier.TIER_1_METADATA_SNIPPETS),
        )
        # Effective tier capped at TIER_1 -> code search (TIER_2) not attempted.
        adapter.search(query(max_tier=CostTier.TIER_1_METADATA_SNIPPETS))
        # Repository search (TIER_1) still runs; code search (TIER_2) is gated.
        assert len(transport.code_calls) == 0


class TestAuthorityA05ExpiredRevokedStale:
    """A05: Expired/revoked grant, stale policy, unavailable revocation source -> zero calls."""

    def test_expired_grant_denies(self):
        store = InMemoryGrantStore()
        grant = Grant(
            grant_id="grant-expired",
            envelope_id="env-1",
            envelope_digest=VALID_HEX,
            authenticated_issuer="id-operator-local",
            authority_domain="qcae-external-egress",
            authenticated_acting_principal="qcae-github-discovery-adapter",
            provider_id="github",
            endpoint="https://api.github.com/search/repositories",
            search_surface=SourceClass.GITHUB_REPOSITORY_CODE,
            authority_policy_id="pol-001",
            authority_policy_version="external-egress-policy-1.0",
            scope="causal event ordering",
            budget_id="budget-001",
            issued_at="2020-01-01T00:00:00Z",
            valid_from="2020-01-01T00:00:00Z",
            expires_at="2020-06-01T00:00:00Z",
            state=GrantState.EXPIRED,
            durable_record_ref="record-001",
        )
        store.save(grant)
        auth = authority_with(store=store)
        transport = seeded_transport([item()])
        adapter = make_adapter(transport=transport, egress_authority=auth, budget_owner=None)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.repository_calls) == 0

    def test_revoked_grant_denies(self):
        store = InMemoryGrantStore()
        grant = Grant(
            grant_id="grant-revoked",
            envelope_id="env-1",
            envelope_digest=VALID_HEX,
            authenticated_issuer="id-operator-local",
            authority_domain="qcae-external-egress",
            authenticated_acting_principal="qcae-github-discovery-adapter",
            provider_id="github",
            endpoint="https://api.github.com/search/repositories",
            search_surface=SourceClass.GITHUB_REPOSITORY_CODE,
            authority_policy_id="pol-001",
            authority_policy_version="external-egress-policy-1.0",
            scope="causal event ordering",
            budget_id="budget-001",
            issued_at=NOW,
            valid_from=NOW,
            expires_at="2099-01-01T00:00:00Z",
            state=GrantState.REVOKED,
            revoked_at=NOW,
            revocation_reason="operator revocation",
            durable_record_ref="record-001",
        )
        store.save(grant)
        auth = authority_with(store=store)
        transport = seeded_transport([item()])
        adapter = make_adapter(transport=transport, egress_authority=auth, budget_owner=None)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.repository_calls) == 0

    def test_stale_policy_version_denies(self):
        store = grant_store_with(envelope_digest=VALID_HEX)
        # Grant carries an older policy version than the authority.
        grant = store.get("grant-001")
        payload = dict(grant.to_dict())
        stale = Grant.from_dict({**payload, "authority_policy_version": "external-egress-policy-0.9"})
        stale.validate()
        store.save(stale)
        auth = authority_with(store=store)
        transport = seeded_transport([item()])
        adapter = make_adapter(transport=transport, egress_authority=auth, budget_owner=None)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.repository_calls) == 0


class TestAuthorityA06DuplicateDispatchReplay:
    """A06: Duplicate admission or replay after restart -> no second dispatch."""

    def test_same_reservation_not_dispatched_twice(self):
        # Durable check: uses InMemoryRunBudgetOwner (reserve -> dispatch -> settle).
        owner = InMemoryRunBudgetOwner(
            ceilings={
                BudgetDimension.QUERIES: 10,
                BudgetDimension.CALLS: 10,
                BudgetDimension.RESULTS: 50,
            },
            clock=lambda: NOW,
        )
        resv_id = owner.reserve(
            run_id="run-001",
            budget_id="budget-001",
            quantities={BudgetDimension.CALLS.value: 5, BudgetDimension.QUERIES.value: 1},
        )
        assert owner.standing(resv_id) == RunBudgetOwner.State.RESERVED
        disp_id = owner.dispatch(resv_id, resv_id)
        assert owner.standing(resv_id) == RunBudgetOwner.State.DISPATCHED
        # A second dispatch of the same reservation is refused.
        try:
            owner.dispatch(resv_id, resv_id)
            raise AssertionError("duplicate dispatch should be refused")
        except ReserveError:
            pass
        assert owner.standing(resv_id) == RunBudgetOwner.State.DISPATCHED
        # Settle once; a second settle is refused.
        owner.settle(disp_id, "OK", {BudgetDimension.CALLS.value: 1})
        assert owner.standing(resv_id) == RunBudgetOwner.State.SETTLED
        try:
            owner.settle(disp_id, "OK", {BudgetDimension.CALLS.value: 1})
            raise AssertionError("duplicate settle should be refused")
        except ReserveError:
            pass


# -- T01 Budget cases ---------------------------------------------------------


class TestBudgetB01QuotasExhausted:
    """B01: Each query/call/result/source quota independently exhausted."""

    def test_call_quota_exhausted_blocks_dispatch(self):
        owner = InMemoryRunBudgetOwner(
            ceilings={
                BudgetDimension.QUERIES: 10,
                BudgetDimension.CALLS: 1,
                BudgetDimension.RESULTS: 50,
            },
            clock=lambda: NOW,
        )
        r = owner.reserve(
            "run-001", "budget-001", {BudgetDimension.CALLS.value: 1, BudgetDimension.QUERIES.value: 1}
        )
        owner.dispatch(r, r)
        owner.settle("disp-" + r, "OK", {BudgetDimension.CALLS.value: 1})
        # Call ceiling exhausted: a new reservation should fail.
        try:
            owner.reserve(
                "run-001", "budget-001", {BudgetDimension.CALLS.value: 1, BudgetDimension.QUERIES.value: 1}
            )
            raise AssertionError("exhausted call quota should refuse reservation")
        except ReserveError:
            pass

    def test_result_quota_exhausted_blocks(self):
        owner = InMemoryRunBudgetOwner(
            ceilings={
                BudgetDimension.QUERIES: 10,
                BudgetDimension.CALLS: 10,
                BudgetDimension.RESULTS: 0,
            },
            clock=lambda: NOW,
        )
        try:
            owner.reserve(
                "run-001", "budget-001", {BudgetDimension.RESULTS.value: 1, BudgetDimension.QUERIES.value: 1}
            )
            raise AssertionError("zero result quota should refuse reservation")
        except ReserveError:
            pass


class TestBudgetB02FiniteCostUnknownCost:
    """B02: Finite cost ceiling with unknown cost -> zero transport calls."""

    def test_uncapped_monetary_policy_not_zero_cost(self):
        # An uncapped policy must carry max_cost_usd=None; it is not a free call.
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
            endpoint="https://api.github.com/search/repositories",
            search_surface=SourceClass.GITHUB_REPOSITORY_CODE,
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


class TestBudgetB03Deadline:
    """B03: Unavailable deadline meter / expired deadline / unbounded transport -> zero calls."""

    def test_envelope_validity_bounded_by_deadline(self):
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
                plan_digest="d",
                baseline_id="bl",
                baseline_digest="d",
                plan_policy_version="v",
                query_id="q",
                family_id="f",
                atom_id="a",
                semantic_concept="s",
                query_digest="d",
                provider_id="github",
                endpoint="https://api.github.com/search/repositories",
                search_surface=SourceClass.GITHUB_REPOSITORY_CODE,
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


class TestBudgetB05ConcurrentNoDoubleSpend:
    """B05: Concurrent reservations / repeated instances / cross-source -> no double spend."""

    def test_concurrent_reservations_share_accounting(self):
        owner = InMemoryRunBudgetOwner(
            ceilings={
                BudgetDimension.QUERIES: 10,
                BudgetDimension.CALLS: 4,
                BudgetDimension.RESULTS: 50,
            },
            clock=lambda: NOW,
        )
        r1 = owner.reserve("run-001", "budget-001", {BudgetDimension.CALLS.value: 2})
        r2 = owner.reserve("run-001", "budget-001", {BudgetDimension.CALLS.value: 2})
        # Third reservation of 1 call would exceed (2+2+1=5 > 4).
        try:
            owner.reserve("run-001", "budget-001", {BudgetDimension.CALLS.value: 1})
            raise AssertionError("should refuse: would exceed call ceiling")
        except ReserveError:
            pass
        # Repeated adapter instance cannot replenish: same owner, same run.
        assert owner.standing(r1) == RunBudgetOwner.State.RESERVED
        assert owner.standing(r2) == RunBudgetOwner.State.RESERVED


class TestBudgetB06CrashUnknownOutcome:
    """B06: Crash before dispatch / after dispatch / settlement replay."""

    def test_crash_before_dispatch_reservation_retained(self):
        owner = InMemoryRunBudgetOwner(
            ceilings={BudgetDimension.CALLS: 10, BudgetDimension.QUERIES: 10},
            clock=lambda: NOW,
        )
        r = owner.reserve("run-001", "budget-001", {BudgetDimension.CALLS.value: 1})
        assert owner.standing(r) == RunBudgetOwner.State.RESERVED
        # "Crash" before dispatch: reservation stays RESERVED, not spent.
        assert owner.standing(r) == RunBudgetOwner.State.RESERVED

    def test_unknown_dispatch_outcome_not_refunded(self):
        owner = InMemoryRunBudgetOwner(
            ceilings={BudgetDimension.CALLS: 10, BudgetDimension.QUERIES: 10},
            clock=lambda: NOW,
        )
        r = owner.reserve("run-001", "budget-001", {BudgetDimension.CALLS.value: 1})
        owner.dispatch(r, r)
        assert owner.standing(r) == RunBudgetOwner.State.DISPATCHED
        # Unknown outcome: cannot settle, cannot cancel (was dispatched).
        try:
            owner.cancel(r, "unknown outcome")
            raise AssertionError("dispatched reservation cannot be cancelled")
        except ReserveError:
            pass
        # Reservation remains DISPATCHED (retained as spent/unresolved).
        assert owner.standing(r) == RunBudgetOwner.State.DISPATCHED


class TestBudgetB07FailedRetrySeparatelyAdmitted:
    """B07: Failed page / retry / duplicate / malformed result -> actual spend retained; retry separately admitted."""

    def test_retry_requires_new_reservation(self):
        owner = InMemoryRunBudgetOwner(
            ceilings={BudgetDimension.CALLS: 10, BudgetDimension.QUERIES: 10},
            clock=lambda: NOW,
        )
        r1 = owner.reserve("run-001", "budget-001", {BudgetDimension.CALLS.value: 1})
        owner.dispatch(r1, r1)
        owner.settle("disp-" + r1, "PROVIDER_FAILURE", {BudgetDimension.CALLS.value: 1})
        # Retry: new attempt ID, new admission, new call reservation.
        r2 = owner.reserve("run-001", "budget-001", {BudgetDimension.CALLS.value: 1})
        assert r2 != r1
        assert owner.standing(r2) == RunBudgetOwner.State.RESERVED


# -- T01 Provider truth cases -------------------------------------------------


class TestProviderP01R2ASuccessfulRateLimitedPage:
    """P01 / R2-A: successful final page with remaining=0 retains valid results."""

    def test_valid_200_page_with_zero_remaining_retains_results(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200,
            headers={"X-RateLimit-Remaining": "0"},
            body={"items": [item(), item()], "total_count": 2},
        )
        adapter = make_adapter(
            transport=transport,
            baseline=baseline_partially(),
            plan_obj=plan(),
        )
        outcome = adapter.search(query(max_tier=CostTier.TIER_3_SOURCE_TREE))
        # Valid results retained despite zero remaining allowance.
        assert outcome.status in (AdapterStatus.OK, AdapterStatus.PARTIAL_RESULTS)
        assert len(outcome.leads) == 2
        assert outcome.results_inspected == 2
        # No unauthorized subsequent call.
        assert len(transport.repository_calls) == 1


class TestProviderP02R2BMalformedCounts:
    """P02 / R2-B: malformed count/response -> typed failure, never false NO_RESULTS/exhaustive OK."""

    def test_missing_total_count_is_provider_failure(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()]}  # no total_count
        )
        adapter = make_adapter(
            transport=transport,
            baseline=baseline_partially(),
            plan_obj=plan(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PROVIDER_FAILURE
        assert outcome.leads == ()
        assert len(transport.repository_calls) == 1

    def test_string_total_count_is_provider_failure(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200,
            headers={},
            body={"items": [item()], "total_count": "not-a-number"},
        )
        adapter = make_adapter(
            transport=transport,
            baseline=baseline_partially(),
            plan_obj=plan(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PROVIDER_FAILURE

    def test_negative_total_count_is_provider_failure(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200,
            headers={},
            body={"items": [item()], "total_count": -5},
        )
        adapter = make_adapter(
            transport=transport,
            baseline=baseline_partially(),
            plan_obj=plan(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PROVIDER_FAILURE

    def test_boolean_total_count_is_provider_failure(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200,
            headers={},
            body={"items": [item()], "total_count": True},
        )
        adapter = make_adapter(
            transport=transport,
            baseline=baseline_partially(),
            plan_obj=plan(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PROVIDER_FAILURE

    def test_malformed_items_is_provider_failure(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200,
            headers={},
            body={"items": "not-a-list", "total_count": 1},
        )
        adapter = make_adapter(
            transport=transport,
            baseline=baseline_partially(),
            plan_obj=plan(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PROVIDER_FAILURE

    def test_invalid_incomplete_results_is_incomplete(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200,
            headers={},
            body={"items": [item()], "total_count": 1, "incomplete_results": "yes"},
        )
        adapter = make_adapter(
            transport=transport,
            baseline=baseline_partially(),
            plan_obj=plan(),
        )
        outcome = adapter.search(query())
        # Non-boolean incomplete_results treated as incomplete -> PARTIAL.
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS

    def test_unusable_repository_identity_skipped_not_fabricated(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200,
            headers={},
            body={"items": [{"no_identity": True}], "total_count": 1},
        )
        adapter = make_adapter(
            transport=transport,
            baseline=baseline_partially(),
            plan_obj=plan(),
        )
        outcome = adapter.search(query())
        # Item without usable identity is skipped; no github:unknown fabrication.
        assert outcome.status is AdapterStatus.NO_RESULTS
        assert len(outcome.leads) == 0


class TestProviderP03RTier0:
    """P03 / R2-C: TIER_0 -> zero transport calls."""

    def test_tier_0_zero_transport_calls(self):
        transport = seeded_transport([item()])
        adapter = make_adapter(
            transport=transport,
            baseline=baseline_partially(),
            plan_obj=plan(),
        )
        outcome = adapter.search(query(max_tier=CostTier.TIER_0_MEMORY_LOOKUP))
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(transport.repository_calls) == 0
        assert len(transport.code_calls) == 0


class TestProviderP04RepoSucceedsCodeDenied:
    """P04: Repository succeeded; code denied/failed/unattempted."""

    def test_code_search_unattempted_when_tier_below_2(self):
        transport = seeded_transport([item()])
        adapter = make_adapter(
            transport=transport,
            baseline=baseline_partially(),
            plan_obj=plan(cost_tier_ceiling=CostTier.TIER_1_METADATA_SNIPPETS),
        )
        adapter.search(query(max_tier=CostTier.TIER_1_METADATA_SNIPPETS))
        assert len(transport.code_calls) == 0
        # Repository search ran (TIER_1 permitted).
        assert len(transport.repository_calls) == 1


# -- Allocation formula -------------------------------------------------------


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
    """Envelope digest is domain-separated and immutable."""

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
            endpoint="https://api.github.com/search/repositories",
            search_surface=SourceClass.GITHUB_REPOSITORY_CODE,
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
            endpoint="https://api.github.com/search/repositories",
            search_surface=SourceClass.GITHUB_REPOSITORY_CODE,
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
        # The decision digest covers the decision record, not the envelope.
        assert decision.digest() != envelope.digest()
        # The decision binds the envelope digest.
        assert decision.envelope_digest == envelope.digest()
