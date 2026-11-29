"""P3-T02-C01/C02/C03 — GitHub discovery adapter, policy-gated egress, statuses.

Covers:
- C01: injectable transport, provider-specific adapter behind the DiscoverySourceAdapter
  port, no default live network.
- C02: the seven pre-flight egress gates (baseline, assert_external_execution_authorized,
  plan/query identity, source-class/scope allocation, AuthorityProvider may_discover
  decision, budgets), fail-closed with zero transport calls on any denial.
- C03: typed provider outcome truth (OK/NO_RESULTS/PARTIAL_RESULTS/RATE_LIMITED/
  AUTH_FAILURE/PROVIDER_FAILURE/UNSUPPORTED_QUERY/NOT_CONFIGURED), pagination and
  budget behaviour, and C04 provenance firewall (no verification, mutable anchor
  represented as missing, popularity as raw signal only).
"""

from __future__ import annotations

from qcae.core.decisions.authority import (
    AuthorityDecision,
    AuthorityOutcome,
    AuthorityProvider,
    PolicyAction,
    AuthorityRequest,
)
from qcae.core.discovery.lead import (
    AdapterStatus,
    CandidateKind,
    VerificationLevel,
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

from qcae.discovery.internal.baseline import (
    InternalBaselineClassification,
    InternalBaselineRecord,
)
from qcae.core.ports.discovery import DiscoveryQuery
from qcae.discovery.github.adapter import (
    GitHubDiscoveryAdapter,
    MISSING_REVISION,
    FakeGitHubTransport,
    GitHubResponse,
)
from qcae.core.external_egress.authority import (
    InMemoryGrantStore,
)
from qcae.core.external_egress.budget import (
    BudgetDimension,
    InMemoryRunBudgetOwner,
)
from qcae.tests.unit.test_a002_adversarial import (
    authority_with,
    make_grant,
    plan_bound_owner,
)

TRUSTED_ISSUER = "id-operator-local"
ACTING_PRINCIPAL = "operator-alice"
RUN_ID = "run-001"
BUDGET_ID = "budget-001"
AUTHORITY_DOMAIN = "qcae-external-egress"
AUTHORITY_POLICY_ID = "pol-001"
AUTHORITY_POLICY_VERSION = "external-egress-policy-1.0"
STANDARD_CEILINGS = {
    BudgetDimension.QUERIES: 10,
    BudgetDimension.CALLS: 10,
    BudgetDimension.RESULTS: 50,
    BudgetDimension.WALL_CLOCK_SECONDS: 300,
    BudgetDimension.MONETARY_COST_USD: None,
}

ATOM = "atom-causal-ordering"
CAP = "CAP-REPLAY-001"
QUERY_ID = "fam-behavioral:causal-ordering"
FAMILY = "fam-behavioral"
CONCRETE_QUERY = "causal ordering library"


# -- fakes -------------------------------------------------------------------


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
            decided_at="2026-09-21T12:00:00Z",
            reason=self.reason,
        )


def plan(**overrides) -> object:
    """A valid DiscoveryPlan allocating GITHUB_REPOSITORY_CODE for ATOM."""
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


# Baseline records: coverage must be internally consistent (validate checks it).


def baseline_record(*, covered_atoms, external_target_atoms, verdict) -> InternalBaselineRecord:
    requested = tuple(covered_atoms) + tuple(external_target_atoms)
    return InternalBaselineRecord(
        baseline_id="baseline-001",
        capability_id=CAP,
        contract_id=CAP,
        contract_version=1,
        requested_atoms=requested,
        covered_atoms=tuple(covered_atoms),
        missing_atoms=tuple(external_target_atoms),
        external_target_atoms=tuple(external_target_atoms),
        classifications=(verdict,),
        sufficiency_verdict=verdict,
        query_provenance=("internal:capability-registry:" + CAP,),
        created_at="2026-09-21T12:00:00Z",
        created_by="qcae-internal-discovery",
    )


def fully_satisfied():
    return baseline_record(
        covered_atoms=(ATOM,), external_target_atoms=(),
        verdict=InternalBaselineClassification.FULLY_SATISFIED_INTERNAL,
    )


def partially_satisfied():
    return baseline_record(
        covered_atoms=(), external_target_atoms=(ATOM,),
        verdict=InternalBaselineClassification.PARTIALLY_SATISFIED_INTERNAL,
    )


def no_internal():
    return baseline_record(
        covered_atoms=(), external_target_atoms=(ATOM,),
        verdict=InternalBaselineClassification.NO_INTERNAL_CAPABILITY_FOUND,
    )


def make_adapter(
    *,
    transport=None,
    authority=None,
    baseline=None,
    plan_obj=None,
    clock="2026-09-21T12:00:05Z",
    max_results_cap=None,
    # A-002 v1.1: wire explicit egress authorization and budget admission by
    # default. Tests that assert denials may pass egress_authority=None or
    # budget_owner=None to exercise the fail-closed boundary directly.
    egress_authority=None,
    budget_owner=None,
    acting_principal=ACTING_PRINCIPAL,
    cost_usd_per_call=None,
    query_obj=None,
    code_grant=True,
) -> GitHubDiscoveryAdapter:
    transport = transport or FakeGitHubTransport()
    plan_obj = plan_obj or plan()
    query_obj = query_obj or query()

    # The adapter receives the injected dependencies as-is (None included),
    # so early gates (no baseline, no authority provider) still fire first.
    adapter_authority = authority
    adapter_baseline = baseline
    # Wiring uses stand-ins for any dependency the caller did not provide.
    wiring_authority = authority if authority is not None else FakeAuthorityProvider()
    wiring_baseline = baseline if baseline is not None else partially_satisfied()

    # Wire explicit A-002 egress authorization and budget admission when a
    # baseline and a GitHub allocation exist.
    if wiring_baseline is not None and (egress_authority is None or budget_owner is None):
        alloc = next(
            (
                a
                for a in plan_obj.source_allocations
                if a.source_class == SourceClass.GITHUB_REPOSITORY_CODE
            ),
            None,
        )
        if alloc is not None:
            probe = GitHubDiscoveryAdapter(
                transport=transport,
                authority_provider=wiring_authority,
                baseline=wiring_baseline,
                plan=plan_obj,
                clock=lambda: clock,
                acting_principal=acting_principal,
                run_id=RUN_ID,
                budget_id=BUDGET_ID,
            )
            store = InMemoryGrantStore()
            for surface in (["repository", "code"] if code_grant else ["repository"]):
                digest = probe._build_envelope(
                    query_obj, plan_obj, alloc, plan_obj.budget, surface=surface
                ).digest()
                store.save(make_grant(envelope_digest=digest, surface=surface, principal=acting_principal, grant_id="grant-" + surface, valid_from=clock))
            if egress_authority is None:
                egress_authority = authority_with(
                    store=store,
                    trusted_issuer=TRUSTED_ISSUER,
                    clock=clock,
                )
            if budget_owner is None:
                # C03: bind the run to the plan's immutable ceiling vector and
                # allocation policy, not to a global-only stand-in.
                budget_owner = plan_bound_owner(plan_obj, clock=lambda: clock)

    return GitHubDiscoveryAdapter(
        transport=transport,
        authority_provider=adapter_authority,
        baseline=adapter_baseline,
        plan=plan_obj,
        clock=lambda: clock,
        max_results_cap=max_results_cap,
        egress_authority=egress_authority,
        budget_owner=budget_owner,
        run_id=RUN_ID,
        budget_id=BUDGET_ID,
        acting_principal=acting_principal,
        cost_usd_per_call=cost_usd_per_call,
    )


# -- C01: transport injection + port contract -------------------------------


class TestAdapterPortContract:
    def test_adapter_id_and_source_class(self) -> None:
        adapter = make_adapter(authority=FakeAuthorityProvider(), baseline=partially_satisfied())
        assert adapter.adapter_id == "github-discovery"
        assert adapter.source_class is SourceClass.GITHUB_REPOSITORY_CODE

    def test_transport_is_injected_and_used(self) -> None:
        transport = FakeGitHubTransport()
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        response = adapter.search(query())
        # Gates pass; the injected transport was called exactly once.
        assert len(transport.repository_calls) == 1
        assert response.status is not AdapterStatus.NOT_CONFIGURED

    def test_only_github_source_class_is_served(self) -> None:
        adapter = make_adapter(authority=FakeAuthorityProvider(), baseline=partially_satisfied())
        q = query(source_class=SourceClass.PACKAGE_ECOSYSTEM)
        outcome = adapter.search(q)
        assert outcome.status is AdapterStatus.UNSUPPORTED_QUERY


# -- C02: egress authority gates -------------------------------------------


class TestEgressGates:
    def _transport_calls(self, adapter) -> int:
        return len(adapter._transport.repository_calls) + len(adapter._transport.code_calls)

    def test_fully_satisfied_baseline_blocks_all_external_search(self) -> None:
        transport = FakeGitHubTransport()
        adapter = make_adapter(transport=transport, authority=FakeAuthorityProvider(), baseline=fully_satisfied())
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert self._transport_calls(adapter) == 0
        assert "baseline" in outcome.message.lower()

    def test_no_baseline_is_not_configured(self) -> None:
        adapter = make_adapter(authority=FakeAuthorityProvider(), baseline=None)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert self._transport_calls(adapter) == 0

    def test_authority_absent_is_not_configured(self) -> None:
        adapter = make_adapter(authority=None, baseline=partially_satisfied())
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert self._transport_calls(adapter) == 0

    def test_authority_deny_causes_zero_transport_calls(self) -> None:
        transport = FakeGitHubTransport()
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(outcome=AuthorityOutcome.DENY, reason="policy denies egress"),
            baseline=partially_satisfied(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert self._transport_calls(adapter) == 0
        assert "zero transport calls" in outcome.message

    def test_authority_require_more_evidence_causes_zero_transport_calls(self) -> None:
        transport = FakeGitHubTransport()
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(outcome=AuthorityOutcome.REQUEST_MORE_EVIDENCE, reason="needs review"),
            baseline=partially_satisfied(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert self._transport_calls(adapter) == 0

    def test_wrong_query_identity_refused(self) -> None:
        transport = FakeGitHubTransport()
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        q = query(query_id="not-a-planned-query")
        outcome = adapter.search(q)
        assert outcome.status is AdapterStatus.UNSUPPORTED_QUERY
        assert self._transport_calls(adapter) == 0

    def test_atom_outside_plan_scope_refused(self) -> None:
        transport = FakeGitHubTransport()
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        q = query(atom_id="atom-not-in-plan")
        outcome = adapter.search(q)
        assert outcome.status is AdapterStatus.UNSUPPORTED_QUERY
        assert self._transport_calls(adapter) == 0

    def test_undeclared_concrete_query_refused(self) -> None:
        transport = FakeGitHubTransport()
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        q = query(concrete_query="something never planned")
        outcome = adapter.search(q)
        assert outcome.status is AdapterStatus.UNSUPPORTED_QUERY
        assert self._transport_calls(adapter) == 0

    def test_unallocated_source_class_refused(self) -> None:
        transport = FakeGitHubTransport()
        # Family does not reference GITHUB and GITHUB has no enabled allocation.
        valid_without_github = plan(
            query_families=(
                QueryFamilyRecord(
                    family_id=FAMILY,
                    kind=QueryFamilyKind.BEHAVIORAL,
                    hypothesis_ids=("hyp-focused",),
                    terms=(CONCRETE_QUERY,),
                    source_classes=(SourceClass.INTERNAL_REGISTRY_CODE,
                                    SourceClass.PACKAGE_ECOSYSTEM),
                ),
            ),
            source_allocations=(
                SourceAllocation(
                    source_class=SourceClass.INTERNAL_REGISTRY_CODE,
                    budget_share=0.5,
                    max_tier=CostTier.TIER_0_MEMORY_LOOKUP,
                ),
                SourceAllocation(
                    source_class=SourceClass.PACKAGE_ECOSYSTEM,
                    budget_share=0.5,
                    max_tier=CostTier.TIER_1_METADATA_SNIPPETS,
                ),
            ),
            diversity_requirements=DiversityRequirement(
                max_single_source_share=0.9, min_distinct_source_classes=2
            ),
        )
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
            plan_obj=valid_without_github,
        )
        q = query()
        outcome = adapter.search(q)
        assert outcome.status is AdapterStatus.UNSUPPORTED_QUERY
        assert self._transport_calls(adapter) == 0

    def test_all_gates_pass_calls_transport_once(self) -> None:
        transport = FakeGitHubTransport()
        tier3_query = query(max_tier=CostTier.TIER_3_SOURCE_TREE)
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
            query_obj=tier3_query,
            code_grant=True,
        )
        adapter.search(tier3_query)
        # One repository page plus one code-search page (effective tier permits code search).
        assert self._transport_calls(adapter) == 2
        assert len(transport.repository_calls) == 1
        assert transport.repository_calls[0][0] == CONCRETE_QUERY

    def test_may_discover_request_names_the_plan_and_action(self) -> None:
        authority = FakeAuthorityProvider()
        adapter = make_adapter(
            authority=authority, baseline=partially_satisfied(),
        )
        adapter.search(query())
        assert len(authority.requests) == 1
        req = authority.requests[0]
        assert req.action is PolicyAction.MAY_DISCOVER
        assert req.subject_id == CAP
        assert req.context["budget_ref"] == "plan-001"

    def test_budget_exhaustion_blocks_transport(self) -> None:
        transport = FakeGitHubTransport()
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
            # C03: the query dimension is allocated per source too, so a
            # plan with one global query and a 0.5 share yields
            # floor(0.5 x 1) = 0 query capacity. Two globals give this
            # surface exactly one admitted query.
            plan_obj=plan(budget=DiscoveryBudget(max_queries=2, max_results_inspected=50,
                                                max_source_calls=10, max_wall_clock_seconds=300)),
        )
        # First search consumes the per-source query budget.
        first = adapter.search(query())
        assert first.status is not AdapterStatus.RATE_LIMITED
        calls_before = self._transport_calls(adapter)
        # Second search is blocked by the exhausted query budget: zero new calls.
        second = adapter.search(query())
        assert second.status is AdapterStatus.RATE_LIMITED
        assert self._transport_calls(adapter) == calls_before


# -- C03: provider outcome truth ------------------------------------------


class TestProviderStatuses:
    def _item(self, full_name="owner/repo", stars=42):
        return {
            "full_name": full_name,
            "html_url": "https://github.com/" + full_name,
            "stargazers_count": stars,
            "forks_count": 7,
            "language": "Python",
            "license": {"spdx_id": "MIT"},
            "updated_at": "2026-01-01T00:00:00Z",
        }

    def _seeded(self, transport, items, status_code=200, headers=None, total_count=None):
        body = {"items": items, "total_count": len(items) if total_count is None else total_count}
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=status_code, headers=headers or {}, body=body
        )

    def test_ok_with_actual_leads(self) -> None:
        transport = FakeGitHubTransport()
        self._seeded(transport, [self._item(), self._item("other/tool")])
        tier3_query = query(max_tier=CostTier.TIER_3_SOURCE_TREE)
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
            query_obj=tier3_query,
            code_grant=True,
        )
        outcome = adapter.search(tier3_query)
        assert outcome.status is AdapterStatus.OK
        assert len(outcome.leads) == 2
        assert outcome.results_inspected == 2
        # One repository page plus one code-search page (effective tier permits code search).
        assert outcome.pages_inspected == 2
        assert len(transport.repository_calls) == 1
        assert outcome.exhaustive is True

    def test_empty_successful_response_is_no_results_not_ok(self) -> None:
        transport = FakeGitHubTransport()
        self._seeded(transport, [])
        tier3_query = query(max_tier=CostTier.TIER_3_SOURCE_TREE)
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
            query_obj=tier3_query,
            code_grant=True,
        )
        outcome = adapter.search(tier3_query)
        assert outcome.status is AdapterStatus.NO_RESULTS
        assert outcome.leads == ()
        # One repository page plus one code-search page (effective tier permits code search).
        assert outcome.pages_inspected == 2

    def test_401_is_auth_failure(self) -> None:
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=401, headers={}, body={}
        )
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.AUTH_FAILURE
        assert outcome.leads == ()

    def test_403_is_auth_failure(self) -> None:
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=403, headers={}, body={}
        )
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.AUTH_FAILURE

    def test_429_is_rate_limited(self) -> None:
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=429, headers={"X-RateLimit-Reset": "1700000000"}, body={}
        )
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.RATE_LIMITED
        # C06: retry_after_seconds is a duration, never the raw X-RateLimit-Reset epoch.
        assert outcome.retry_after_seconds is not None
        assert outcome.retry_after_seconds != 1700000000

    def test_500_is_provider_failure(self) -> None:
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=500, headers={}, body={}
        )
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PROVIDER_FAILURE

    def test_malformed_payload_is_provider_failure(self) -> None:
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body="not a json object"
        )
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PROVIDER_FAILURE

    def test_incomplete_results_is_partial_results_with_note(self) -> None:
        transport = FakeGitHubTransport()
        body = {"items": [self._item()], "total_count": 5, "incomplete_results": True}
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body=body
        )
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS
        assert outcome.completeness_note.strip()
        assert outcome.exhaustive is False

    def test_result_limit_exhaustion_is_partial_results(self) -> None:
        transport = FakeGitHubTransport()
        body = {"items": [self._item(), self._item("b/repo")], "total_count": 100}
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body=body
        )
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
            max_results_cap=1,
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS
        assert len(outcome.leads) == 1
        assert "result limit reached" in outcome.completeness_note

    def test_pagination_tracks_pages_inspected(self) -> None:
        transport = FakeGitHubTransport()
        # Page 1 has all results (total_count == 1) -> one page inspected.
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [self._item()], "total_count": 1}
        )
        transport._responses[("repository", CONCRETE_QUERY, 2)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [], "total_count": 1}
        )
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        outcome = adapter.search(query())
        assert outcome.pages_inspected == 1
        assert outcome.results_inspected == 1


# -- C04: provenance firewall ----------------------------------------------


class TestProvenanceFirewall:
    def _item(self, full_name="owner/repo", stars=42):
        return {
            "full_name": full_name,
            "html_url": "https://github.com/" + full_name,
            "stargazers_count": stars,
            "forks_count": 7,
            "language": "Python",
            "license": {"spdx_id": "MIT"},
            "updated_at": "2026-01-01T00:00:00Z",
        }

    def _seeded(self, transport, items, status_code=200, headers=None):
        body = {"items": items, "total_count": len(items)}
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=status_code, headers=headers or {}, body=body
        )

    def test_lead_carries_exact_query_lineage(self) -> None:
        transport = FakeGitHubTransport()
        self._seeded(transport, [self._item()])
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        outcome = adapter.search(query())
        lead = outcome.leads[0]
        assert lead.query_lineage.atom_id == ATOM
        assert lead.query_lineage.family_id == FAMILY
        assert lead.query_lineage.concrete_query == CONCRETE_QUERY
        assert lead.query_lineage.adapter_id == "github-discovery"
        assert lead.query_lineage.source_class is SourceClass.GITHUB_REPOSITORY_CODE

    def test_retrieved_revision_explicitly_missing(self) -> None:
        transport = FakeGitHubTransport()
        self._seeded(transport, [self._item()])
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        lead = adapter.search(query()).leads[0]
        assert lead.retrieved_revision == MISSING_REVISION
        assert lead.retrieved_revision == ""
        assert lead.deeper_intelligence_ready is False

    def test_lead_never_carries_verification(self) -> None:
        transport = FakeGitHubTransport()
        self._seeded(transport, [self._item()])
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        lead = adapter.search(query()).leads[0]
        assert lead.claim_verification is VerificationLevel.DISCOVERED

    def test_popularity_is_raw_signal_never_interpreted(self) -> None:
        transport = FakeGitHubTransport()
        self._seeded(transport, [self._item(stars=100000)])
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        lead = adapter.search(query()).leads[0]
        assert lead.popularity_signals["stargazers_count"] == 100000
        # No verification or ranking field is derived from popularity.
        assert lead.claim_verification is VerificationLevel.DISCOVERED

    def test_lead_is_repository_kind_with_github_locator(self) -> None:
        transport = FakeGitHubTransport()
        self._seeded(transport, [self._item("acme/causal-engine")])
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        lead = adapter.search(query()).leads[0]
        assert lead.candidate_kind is CandidateKind.REPOSITORY
        assert lead.source_locator == "github:acme/causal-engine"
        assert lead.possible_atom_matches == (ATOM,)

    def test_duplicate_identities_are_emitted_as_duplicates_not_corroboration(self) -> None:
        transport = FakeGitHubTransport()
        item = self._item("dup/repo")
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={},
            body={"items": [item, item], "total_count": 2},
        )
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.OK
        assert len(outcome.leads) == 2
        assert outcome.leads[0].source_locator == outcome.leads[1].source_locator
        # Deduplication/corroboration belongs to the merge layer, not the adapter.

    def test_raw_artifact_ref_preserved_per_page(self) -> None:
        transport = FakeGitHubTransport()
        self._seeded(transport, [self._item()])
        adapter = make_adapter(
            transport=transport,
            authority=FakeAuthorityProvider(),
            baseline=partially_satisfied(),
        )
        outcome = adapter.search(query())
        assert outcome.raw_artifact_refs
        assert all(ref.startswith("sha256:") for ref in outcome.raw_artifact_refs)
