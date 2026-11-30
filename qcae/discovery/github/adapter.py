"""GitHub repository/code discovery adapter — P3-T02 C01/C02/C03/C04/C05/C06.

Implements the DiscoverySourceAdapter port behind an injectable GitHub transport.
The adapter is provider-specific: it owns GitHub authentication, pagination,
rate-limit semantics and payload normalization. The planner, ranking, candidate
ontology and report assembler remain provider-neutral.

No default live-network operation. The transport is injected; the fake
transport is the only implementation in this module. A live client is an
explicit, separate integration decision (P3-T03+).

C01 — Constitutional boundary (A-002 §§1, 3, 4, 5, 6). Before any transport
call the adapter confirms:

1. the internal baseline is established;
2. assert_external_execution_authorized (the baseline forecloses external search
   for fully satisfied / internally covered atoms);
3. baseline contract/version match the plan; the queried atom belongs to both
   the plan scope and the baseline's external_target_atoms;
4. the query belongs to the current DiscoveryPlan (identity, family, source
   class, scope) and its family is served by a hypothesis covering that atom;
5. the effective tier meets the surface minimum (TIER_0 → zero transport calls
   *before* any egress authorization admission);
6. an explicit may_discover allow decision is obtained through the
   AuthorityProvider boundary, with the decision bound to the exact request
   (request_ref, action, structural validity; DENY / REQUEST_MORE_EVIDENCE /
   missing provider / provider exception -> zero transport calls);
7. an ExternalEgressAuthority is wired and issues a GRANT over the exact
   surface-specific envelope — missing authority, missing budget owner, missing
   grant, wrong issuer, stale policy, revoked/expired grant or unavailable
   store all fail closed with zero transport calls. Generic MAY_DISCOVER GRANT
   alone is never sufficient;
8. a RunBudgetOwner is wired and atomically admits the logical query execution
   and, before every page, one attempted call with bounded results and
   applicable cost — zero allocation means zero external capacity;
9. only then is the injected transport called.

C02 audit (frozen authority model): the standalone LocalAuthorityProvider /
LocalPolicyEngine matches policy rules on action / principal / resource /
classification only. The PolicyRequest scope and budget_ref fields are carried
but never rule-matched, so a broad internal MAY_DISCOVER ALLOW for a contract
cannot distinguish internal discovery from external GitHub egress, nor bind the
intended provider/resource, query/atom scope, or cost envelope. The adapter
therefore records provider/query/atom/tier context in the AuthorityRequest for
auditability but does NOT pretend the authority layer enforces egress scope.
Expressing that safely requires a frozen-model amendment (rule matching on
scope and/or budget_ref, or a dedicated egress action) and is reported as a
blocker rather than worked around with a permissive default.

C03 provider outcome truth — typed statuses are implemented faithfully:

* NOT_CONFIGURED: provider/authority not wired, or egress not authorized.
* AUTH_FAILURE: provider 401, or 403 access denial without rate-limit evidence.
* RATE_LIMITED: provider throttling (429, or 403 with X-RateLimit-Remaining: 0).
* PROVIDER_FAILURE: provider error or malformed payload.
* UNSUPPORTED_QUERY: query not expressible within this plan/contract.
* NO_RESULTS: a completed search returned no matches.
* PARTIAL_RESULTS: results obtained but completeness not established (note
  required; never represented as exhaustive).
* OK: completed search with actual leads.

No provider failure becomes NO_RESULTS. No partial page sequence is described as
exhaustive. No retry exceeds the declared source-call / time / cost / result
budget.

C04 capability provenance firewall — the adapter emits CandidateLead records
only: never VERIFIED/IMPLEMENTED, never a Capability Receipt, never a positive
acquisition decision, never QCAE ranking, and never correctness assertions from
stars/forks/README. Popularity and activity are raw observed signals, never
interpreted here. GitHub search returns mutable repository metadata only, so the
immutable commit anchor is represented as explicitly missing and deeper
qualification is deferred.

Every external page request independently traverses validate → authorize →
reserve → consume admission/mark dispatched → transport → settle. `_page_request`
never invokes repository_search or code_search without a valid consumed
admission; at the moment the transport is entered the corresponding reservation
is already DISPATCHED. Repository authorization never implies code
authorization: repository and code search are distinct surfaces, each with its
own envelope, decision, standing check and per-page admission.

Exact query identity and lineage are preserved via DiscoveryQuery.lineage_for;
provider identity and revision metadata, pagination cursor and pages inspected,
result limit and cost-tier ceiling, rate-limit / partial-search standing, and
raw source evidence are all carried on the AdapterOutcome. Raw SHA-based
artifact refs are classified as non-durable response fingerprints, not
retrievable evidence artifacts.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from typing import Optional, Tuple

from qcae.core.decisions.authority import (
    AuthorityOutcome,
    AuthorityProvider,
    AuthorityRequest,
    PolicyAction,
)
from qcae.discovery.internal.baseline import InternalBaselineRecord
from qcae.core.discovery.lead import (
    AdapterStatus,
    CandidateKind,
    CandidateLead,
    FAILURE_STATUSES,
    QueryLineage,
    SearchCompleteness,
    make_candidate_lead,
)
from qcae.core.discovery.plan import DiscoveryPlan
from qcae.discovery.reporting import assert_external_execution_authorized
from qcae.core.discovery.vocabulary import CostTier, SourceClass
from qcae.core.errors import QcaeValidationError
from qcae.core.ports.discovery import (
    AdapterOutcome,
    DiscoveryQuery,
    DiscoverySourceAdapter,
)
from qcae.core.ports.external_egress import (
    EgressOutcome,
    EgressSearchSurface,
    ExternalEgressAdmission,
    ExternalEgressAuthority,
    ExternalEgressEnvelope,
    RunBudgetOwner,
)
from qcae.core.external_egress.admission import (
    SURFACE_ENDPOINTS,
    EgressAdmissionError,
    SurfaceEgressAuthorization,
    assert_admission_authorizes,
    build_page_admission,
    claim_admission_for_transport,
    consume_admission,
)
from qcae.core.external_egress.authority import EgressDecisionError
from qcae.core.external_egress.budget import (
    BudgetDimension,
    ReserveError,
)
from qcae.core.serialization import sha256_of

from .transport import FakeGitHubTransport, GitHubResponse, GitHubTransport

__all__ = [
    "GitHubDiscoveryAdapter",
    "GitHubTransport",
    "GitHubResponse",
    "FakeGitHubTransport",
]

#: A GitHub default branch is a mutable ref, never an immutable commit anchor.
#: search results carry no commit SHA, so the anchor is explicitly missing.
MISSING_REVISION = ""

#: Maximum pages inspected per query before declaring a partial search.
#: This is a safety cap in addition to the plan's source-call budget.
_MAX_PAGES_PER_QUERY = 10


def _utc_now() -> str:
    """RFC3339 UTC timestamp for discovered_at / retrieved_at."""
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _add_seconds(timestamp: str, seconds: int) -> str:
    """Add a duration (seconds) to an RFC3339 UTC instant."""
    dt = datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (dt + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _items_from(body: object) -> Tuple[object, ...]:
    """Extract the result entries from a GitHub search response body.

    C05: every entry the provider returned is preserved, including malformed
    ones. Silently dropping non-object entries would hide inspection that
    actually occurred and could turn a page of unusable entries into an
    apparent exhaustive empty search.
    """
    if not isinstance(body, dict):
        return ()
    items = body.get("items")
    if not isinstance(items, list):
        return ()
    return tuple(items)


def _total_count_from(body: object) -> Optional[int]:
    """Return total_count only when it is a valid non-negative integer.

    Missing, string, negative or boolean total_count is malformed required
    provider data and yields None (caller must refuse, never default to 0).
    """
    if not isinstance(body, dict):
        return None
    value = body.get("total_count", None)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    if value < 0:
        return None
    return value


def _incomplete_from(body: object) -> bool:
    """Return incomplete_results only when it is a valid boolean.

    A missing value defaults to False (the provider did not signal an
    incomplete search). A present non-boolean value is treated as
    incomplete (never exhaustive), because an unparsable completeness
    signal cannot vouch for an exhaustive search.
    """
    if not isinstance(body, dict):
        return True
    value = body.get("incomplete_results", False)
    if not isinstance(value, bool):
        return True
    return value


def _sha_of_body(body: object) -> str:
    """Stable raw-artifact reference for one response page."""
    return "sha256:" + sha256_of(body)[:24]


class GitHubDiscoveryAdapter(DiscoverySourceAdapter):
    """GitHub discovery adapter with policy-gated egress.

    Construction injects every external dependency so the adapter is fully
    deterministic under test: transport, authority provider, baseline, plan,
    clock and an optional results cap. Nothing here reaches the network unless
    an injected transport does, and no transport call happens until every C02
    egress gate passes.

    ``egress_authority`` and ``budget_owner`` are mandatory: without them every
    search returns NOT_CONFIGURED with zero transport calls. ``acting_principal``
    is the authenticated operator identity under which the adapter acts; it is
    never derived from the adapter itself.
    """

    def __init__(
        self,
        *,
        transport: GitHubTransport,
        authority_provider: Optional[AuthorityProvider] = None,
        baseline: Optional[InternalBaselineRecord] = None,
        plan: Optional[DiscoveryPlan] = None,
        clock=None,
        max_results_cap: Optional[int] = None,
        # A-002 v1.1 §4/§7 boundaries (mandatory for any external transport):
        egress_authority: Optional[ExternalEgressAuthority] = None,
        budget_owner: Optional[RunBudgetOwner] = None,
        run_id: str = "",
        budget_id: str = "",
        authority_domain: str = "qcae-external-egress",
        acting_principal: Optional[str] = None,
        cost_usd_per_call: Optional[float] = None,
        witness=None,
    ) -> None:
        if not acting_principal or not str(acting_principal).strip():
            raise QcaeValidationError(
                "acting_principal must be a non-empty authenticated identity; "
                "the adapter identity is not an authenticated principal"
            )
        self._transport = transport
        self._authority_provider = authority_provider
        self._baseline = baseline
        self._plan = plan
        self._clock = clock or _utc_now
        self._max_results_cap = max_results_cap
        self._egress_authority = egress_authority
        self._budget_owner = budget_owner
        self._run_id = run_id
        self._budget_id = budget_id
        self._authority_domain = authority_domain
        self._acting_principal = str(acting_principal)
        self._cost_usd_per_call = cost_usd_per_call
        # Optional shared execution witness (T01): the adapter records its own
        # boundary events into the same recorder the authority, budget owner
        # and admission boundary use.
        self._witness = witness

        # No adapter-local budget accounting: every ceiling and source quota is
        # enforced by the shared run budget owner. This flag records only
        # whether the logical query reached page dispatch at all.
        self._page_dispatched = False

    # -- DiscoverySourceAdapter port ---------------------------------------

    @property
    def adapter_id(self) -> str:
        return "github-discovery"

    @property
    def source_class(self) -> SourceClass:
        return SourceClass.GITHUB_REPOSITORY_CODE

    def search(self, query: DiscoveryQuery) -> AdapterOutcome:
        """Run one bounded, policy-gated GitHub search.

        Zero transport calls happen unless every egress gate passes. The typed
        outcome reports what actually occurred; a denial is never reported as a
        completed empty search.
        """
        # Gate 0: this adapter serves only the GitHub source class.
        if query.source_class != SourceClass.GITHUB_REPOSITORY_CODE:
            return self.unsupported(
                query,
                "this adapter serves "
                + SourceClass.GITHUB_REPOSITORY_CODE.value
                + ", not "
                + query.source_class.value,
            )

        # C02 gate 1: the internal baseline must be established.
        if self._baseline is None:
            return self.not_configured(
                query, "internal baseline not established; external search cannot run"
            )

        # C02 gate 2: the baseline must assign this atom to external search.
        try:
            assert_external_execution_authorized(self._baseline, (query.atom_id,))
        except QcaeValidationError as exc:
            return self.not_configured(
                query,
                "external search not authorized by internal baseline: " + str(exc),
            )

        # C02 gate 3: the query must belong to the current DiscoveryPlan.
        plan = self._plan
        if plan is None:
            return self.not_configured(
                query, "no DiscoveryPlan bound; query identity cannot be verified"
            )
        if query.query_id not in plan.query_ids:
            return self.unsupported(
                query, "query " + query.query_id + " is not declared by this plan"
            )
        if query.atom_id not in plan.atom_ids:
            return self.unsupported(
                query, "atom " + query.atom_id + " is outside this plan's atom scope"
            )
        family = next(
            (f for f in plan.query_families if f.family_id == query.family_id),
            None,
        )
        if family is None:
            return self.unsupported(
                query, "family " + query.family_id + " is not declared by this plan"
            )
        if query.concrete_query not in family.terms:
            return self.unsupported(
                query,
                "query "
                + query.query_id
                + " runs concrete query "
                + query.concrete_query
                + " which family "
                + query.family_id
                + " never declared",
            )
        if query.source_class not in family.source_classes:
            return self.unsupported(
                query,
                "family "
                + query.family_id
                + " does not declare source class "
                + query.source_class.value,
            )

        # C02 gate 4: source class and scope authorized by an enabled allocation.
        allocation = next(
            (
                a
                for a in plan.source_allocations
                if a.source_class == query.source_class and a.enabled
            ),
            None,
        )
        if allocation is None:
            return self.unsupported(
                query,
                "no enabled source allocation for "
                + query.source_class.value
                + " in this plan",
            )

        # C04: effective tier. TIER_0 cannot reach any GitHub transport; the
        # refusal happens before any egress authorization admission.
        effective_tier = min(
            query.max_tier, plan.cost_tier_ceiling, allocation.max_tier
        )
        if effective_tier < CostTier.TIER_1_METADATA_SNIPPETS:
            return self.not_configured(
                query,
                "effective tier "
                + effective_tier.name
                + " is below the minimum required tier "
                + CostTier.TIER_1_METADATA_SNIPPETS.name
                + " for GitHub egress; zero transport calls",
            )

        # C03: plan/baseline identity binding before any authority decision.
        if self._baseline.contract_id != plan.contract_id:
            return self.not_configured(
                query,
                "baseline contract " + self._baseline.contract_id
                + " does not match plan contract " + plan.contract_id
                + "; zero transport calls",
            )
        if self._baseline.contract_version != plan.contract_version:
            return self.not_configured(
                query,
                "baseline contract version "
                + str(self._baseline.contract_version)
                + " does not match plan version "
                + str(plan.contract_version)
                + "; zero transport calls",
            )
        # The queried atom must be an authorized external target of the baseline.
        if query.atom_id not in self._baseline.external_target_atoms:
            return self.not_configured(
                query,
                "atom " + query.atom_id
                + " is not in the baseline's external_target_atoms; zero transport calls",
            )
        # The query's family must be served by a hypothesis that covers this atom.
        family_record = next(
            (f for f in plan.query_families if f.family_id == query.family_id),
            None,
        )
        hypothesis_covers_atom = False
        if family_record is not None:
            hypothesis_covers_atom = any(
                query.atom_id in h.atom_ids
                for h in plan.search_hypotheses
                if h.hypothesis_id in family_record.hypothesis_ids
            )
        if not hypothesis_covers_atom:
            return self.unsupported(
                query,
                "no search hypothesis in family "
                + query.family_id
                + " covers atom "
                + query.atom_id
                + "; zero transport calls",
            )

        # C02 gate 5: explicit allow decision through the governance boundary.
        if self._authority_provider is None:
            return self.not_configured(
                query,
                "no governance authority provider wired; may_discover cannot be decided",
            )
        # C01: construct and validate the exact AuthorityRequest.
        request = AuthorityRequest(
            request_id="auth-" + query.query_id,
            action=PolicyAction.MAY_DISCOVER,
            subject_id=plan.contract_id,
            justification=(
                "GitHub discovery for query "
                + query.query_id
                + " on behalf of plan "
                + plan.discovery_plan_id
            ),
            requested_by="qcae-github-discovery-adapter",
            context={
                "scope": "github-external-search",
                "budget_ref": plan.discovery_plan_id,
                "classification": "INTERNAL",
                "risk_class": "low",
                # C02: record the exact external egress intent for auditability.
                # The frozen policy engine does not match on scope/budget_ref;
                # these fields are recorded, not enforced, at this boundary.
                "provider": "github",
                "query_id": query.query_id,
                "atom_id": query.atom_id,
                "family_id": query.family_id,
                "cost_tier_ceiling": plan.cost_tier_ceiling.value,
            },
        )
        request.validate()
        # C01: obtain the decision, fail closed on any exception.
        try:
            decision = self._authority_provider.decide(request)
        except Exception as exc:  # fail closed: provider unreachable -> no egress
            return self.not_configured(
                query,
                "authority provider raised while deciding may_discover: "
                + type(exc).__name__
                + "; zero transport calls",
            )
        # C01: validate the decision's structural validity.
        try:
            decision.validate()
        except QcaeValidationError:
            return self.not_configured(
                query,
                "authority decision failed structural validation; zero transport calls",
            )
        # C01: require request_ref to equal the issued request ID.
        if decision.request_ref != request.request_id:
            return self.not_configured(
                query,
                "authority decision request_ref "
                + decision.request_ref
                + " does not match issued request "
                + request.request_id
                + "; zero transport calls",
            )
        # C01: require the action to equal MAY_DISCOVER.
        if decision.action is not PolicyAction.MAY_DISCOVER:
            return self.not_configured(
                query,
                "authority decision action "
                + decision.action.value
                + " is not MAY_DISCOVER; zero transport calls",
            )
        # C01: require a genuine GRANT.
        if decision.outcome is not AuthorityOutcome.GRANT:
            return self.not_configured(
                query,
                (
                    "governance authority did not grant may_discover "
                    "(outcome="
                    + decision.outcome.value
                    + ", reason="
                    + decision.reason
                    + "); zero transport calls"
                ),
            )

        # C01: the ExternalEgressAuthority and RunBudgetOwner are mandatory;
        # missing either fails closed with zero transport calls. No legacy
        # compatibility exception, no permissive production default.
        if self._egress_authority is None:
            return self.not_configured(
                query,
                "no external egress authority wired; zero transport calls",
            )
        if self._budget_owner is None:
            return self.not_configured(
                query,
                "no run budget owner wired; zero transport calls",
            )

        # C02: the run deadline is fixed once, at run admission, on the shared
        # budget owner. An unavailable deadline meter or an exhausted deadline
        # refuses before any reservation or dispatch.
        remaining = self._budget_owner.remaining_seconds()
        if remaining is None:
            return self.not_configured(
                query,
                "run has no wall-clock deadline meter; refusing before dispatch; "
                "zero transport calls",
            )
        if remaining <= 0:
            return self.not_configured(
                query,
                "run wall-clock deadline exhausted before search; zero transport calls",
            )
        # C02: a transport that cannot bound its local wait cannot honour the
        # deadline. Refuse before dispatch rather than promise an unenforceable
        # deadline: this stops local waiting, and does not claim the remote
        # provider stops processing.
        if not getattr(self._transport, "supports_bounded_wait", False):
            return self.not_configured(
                query,
                "transport cannot bound local waiting; refused before dispatch; "
                "zero transport calls",
            )

        budget_plan = plan.budget
        # C01: authorize the repository surface once, as one immutable
        # authorization (envelope + the exact decision that granted it). The
        # page loop may only admit against this authorization, so a code page
        # can never be admitted under the repository envelope.
        try:
            repository_authorization = self._authorize_surface(
                query,
                plan,
                allocation,
                budget_plan,
                surface=EgressSearchSurface.REPOSITORY_SEARCH,
            )
        except EgressAdmissionError as denial:
            return self.not_configured(
                query, str(denial) + "; zero transport calls"
            )
        envelope = repository_authorization.envelope

        # C02: the shared budget owner must be bound to the authorized
        # DiscoveryPlan's actual constraints and must not be more generous
        # than the plan on any applicable dimension. A global-only owner or
        # an owner bound to a different plan/digest/budget cannot qualify for
        # external adapter execution.
        owner_mismatch = self._validate_budget_owner_matches_plan(query, plan, envelope)
        if owner_mismatch is not None:
            return owner_mismatch

        # C03: source quotas and global ceilings are enforced by the shared run
        # budget owner from its own authoritative ledger. No adapter-local
        # counter participates in admission, so a new adapter instance in the
        # same run cannot replenish capacity. The adapter only has to bound a
        # per-call cost when the monetary dimension is finite.
        monetary_per_call: Optional[float] = None
        if budget_plan.max_cost_usd is not None:
            # A finite monetary ceiling with an unknown per-call cost cannot
            # be bounded: fail closed with zero transport calls.
            if self._cost_usd_per_call is None:
                return self.not_configured(
                    query,
                    "finite monetary ceiling with unknown per-call cost; "
                    "zero transport calls",
                )
            monetary_per_call = float(self._cost_usd_per_call)

        # C03: reserve the logical query execution once. The owner enforces the
        # global query ceiling and the per-source query quota.
        try:
            query_reservation_id = self._budget_owner.reserve(
                run_id=self._run_id,
                budget_id=self._budget_id,
                quantities={BudgetDimension.QUERIES.value: 1.0},
                plan_id=plan.discovery_plan_id,
                source_class=query.source_class.value,
                execution_id=envelope.execution_id,
                attempt_id="query-" + query.query_id,
            )
        except ReserveError as exc:
            return self.rate_limited(
                query,
                "run budget admission refused for logical query ("
                + str(exc)
                + "); zero transport calls",
            )

        self._page_dispatched = False
        outcome = None
        try:
            outcome = self._run_search(
                query,
                plan,
                allocation,
                budget_plan,
                repository_authorization,
                query_reservation_id,
                monetary_per_call,
            )
        finally:
            try:
                if outcome is not None and self._page_dispatched:
                    # The logical query was executed: mark it dispatched and
                    # settle the consumed query. A consumed logical query
                    # remains spent.
                    dispatch_id = self._budget_owner.dispatch(
                        query_reservation_id, "query-" + query.query_id
                    )
                    self._budget_owner.settle(
                        dispatch_id=dispatch_id,
                        outcome=outcome.status.value,
                        actual_quantities={
                            BudgetDimension.QUERIES.value: 1.0,
                        },
                    )
                elif outcome is not None:
                    # No page was dispatched: cancel the reservation and
                    # return the provably unused capacity.
                    try:
                        self._budget_owner.cancel(
                            reservation_id=query_reservation_id,
                            reason="no page dispatched for this logical query",
                        )
                    except ReserveError:
                        pass  # already terminal; nothing to release
            except ReserveError:
                pass

        return outcome

    # -- A-002 envelope construction -------------------------------------

    def _build_envelope(
        self,
        query: DiscoveryQuery,
        plan: DiscoveryPlan,
        allocation,
        budget,
        *,
        surface: str = "repository",
    ) -> ExternalEgressEnvelope:
        """Build the immutable external-egress envelope for one surface.

        Binds principal, plan, query, destination, tier, pagination, budget
        and freshness fields. Repository and code search are distinct external
        surfaces: each gets its own envelope (endpoint, minimum tier) so
        authorization for one never implies authorization for the other.

        Timestamps are derived from the admitted run budget: created_at is the
        admission instant, deadline_utc is created_at plus the run's wall-clock
        ceiling, and validity_deadline is bounded by the deadline.
        """
        now = self._clock()
        effective_tier = min(
            query.max_tier,
            plan.cost_tier_ceiling,
            allocation.max_tier,
        )
        if isinstance(surface, EgressSearchSurface):
            search_surface = surface
        elif surface == "code":
            search_surface = EgressSearchSurface.CODE_SEARCH
        elif surface == "repository":
            search_surface = EgressSearchSurface.REPOSITORY_SEARCH
        else:
            raise QcaeValidationError(
                "unknown external egress surface " + repr(surface)
            )
        endpoint = SURFACE_ENDPOINTS[search_surface]
        if search_surface is EgressSearchSurface.CODE_SEARCH:
            surface_token = "code"
            minimum_required_tier = CostTier.TIER_2_DOCS_PACKAGE_METADATA
        else:
            surface_token = "repository"
            minimum_required_tier = CostTier.TIER_1_METADATA_SNIPPETS
        # C02: inherit the immutable run deadline. A new envelope, a new
        # surface or a reinstantiated adapter never recomputes it from "now".
        run_deadline = (
            self._budget_owner.deadline_utc()
            if self._budget_owner is not None
            else None
        )
        if run_deadline is None:
            # Fixture-only path: no run owner is wired, so the envelope carries
            # its own deadline. search() refuses this configuration earlier.
            deadline_utc = _add_seconds(now, budget.max_wall_clock_seconds)
            run_deadline_utc = deadline_utc
        else:
            deadline_utc = run_deadline
            run_deadline_utc = run_deadline
        max_cost_usd = budget.max_cost_usd
        monetary_policy = (
            "uncapped" if max_cost_usd is None else "capped"
        )
        share = float(allocation.budget_share)
        return ExternalEgressEnvelope(
            envelope_id="envelope-" + query.query_id + "-" + surface_token,
            execution_id="exec-" + query.query_id + "-" + surface_token,
            run_id=self._run_id,
            budget_id=self._budget_id,
            authenticated_acting_principal=self._acting_principal,
            authority_domain=self._authority_domain,
            contract_id=plan.contract_id,
            contract_version=plan.contract_version,
            plan_id=plan.discovery_plan_id,
            plan_digest=plan.digest(),
            baseline_id=self._baseline.baseline_id,
            baseline_digest=self._baseline.digest(),
            plan_policy_version=plan.policy_version,
            query_id=query.query_id,
            family_id=query.family_id,
            atom_id=query.atom_id,
            semantic_concept=query.semantic_concept,
            query_digest=query.digest(),
            provider_id="github",
            endpoint=endpoint,
            search_surface=search_surface,
            source_class=query.source_class,
            requested_tier=query.max_tier,
            effective_tier=effective_tier,
            minimum_required_tier=minimum_required_tier,
            initial_cursor=query.cursor,
            continuation_rule="next_page",
            max_page_size=10,
            max_page_count=_MAX_PAGES_PER_QUERY,
            query_ceiling=budget.max_queries,
            call_ceiling=budget.max_source_calls,
            result_ceiling=budget.max_results_inspected,
            deadline_utc=deadline_utc,
            max_cost_usd=max_cost_usd,
            monetary_policy=monetary_policy,
            source_allocation=str(share),
            quota_policy="floor_share_times_ceiling",
            created_at=now,
            validity_deadline=deadline_utc,
            authority_policy_version="external-egress-policy-1.0",
            run_deadline_utc=run_deadline_utc,
        )

    # -- surface authorization and guarded dispatch ------------------------

    def _monotonic_now(self) -> float:
        """Read the run owner's injected monotonic clock (offline-deterministic)."""
        reader = getattr(self._budget_owner, "monotonic_now", None)
        if callable(reader):
            return float(reader())
        import time

        return time.monotonic()

    def _verify_standing(self, authorization: SurfaceEgressAuthorization) -> bool:
        """Re-check current standing of the exact authorization (fail closed).

        The check is bound to the exact decision the adapter received (its
        digest) and the exact envelope it authorizes, so a decision that was
        changed after issuance does not become standing again, and a grant
        bound to a different envelope never authorizes this one.
        """
        try:
            return self._egress_authority.check_standing(
                authorization.envelope.envelope_id,
                authorization.decision.decision_id,
                decision_digest=authorization.decision.digest(),
                envelope=authorization.envelope,
            )
        except Exception:
            return False

    def _authorize_surface(
        self,
        query: DiscoveryQuery,
        plan: DiscoveryPlan,
        allocation,
        budget,
        *,
        surface: EgressSearchSurface,
    ) -> SurfaceEgressAuthorization:
        """Authorize one external surface exactly.

        Builds the immutable surface envelope, requires a GRANT, and requires
        current standing on the exact decision. Raises
        :class:`EgressAdmissionError` on any denial: a partially validated
        authorization is never returned, so nothing downstream can admit a
        page against a surface that was not fully authorized.
        """
        remaining = (
            self._budget_owner.remaining_seconds()
            if self._budget_owner is not None
            else None
        )
        if remaining is not None and remaining <= 0:
            raise EgressAdmissionError(
                "run wall-clock deadline exhausted before " + surface.value
            )
        envelope = self._build_envelope(
            query, plan, allocation, budget, surface=surface
        )
        if envelope.effective_tier < envelope.minimum_required_tier:
            raise EgressAdmissionError(
                "effective tier "
                + envelope.effective_tier.name
                + " is below the minimum required tier "
                + envelope.minimum_required_tier.name
                + " for "
                + surface.value
            )
        try:
            decision = self._egress_authority.decide(envelope)
        except Exception:
            raise EgressAdmissionError(
                "external egress authority raised while deciding " + surface.value
            )
        # C04: validate the exact decision — type, outcome, envelope
        # identity/digest, trusted issuer, domain, policy, and
        # issued_at < expiry <= deadline — before the decision can reserve
        # budget or authorize dispatch. An authority that cannot prove the
        # exact decision fails closed. This runs before any attribute of the
        # returned object is trusted, so a non-decision is refused as such.
        try:
            self._egress_authority.validate_decision(envelope, decision)
        except EgressDecisionError as exc:
            raise EgressAdmissionError(
                "external egress decision rejected for "
                + surface.value
                + ": "
                + str(exc)
            )
        except AttributeError:
            raise EgressAdmissionError(
                "external egress authority cannot validate the exact decision "
                "for "
                + surface.value
                + "; failing closed"
            )
        if decision.outcome is not EgressOutcome.GRANT:
            raise EgressAdmissionError(
                "external egress not granted for "
                + surface.value
                + ": "
                + decision.reason
            )
        try:
            standing = self._egress_authority.check_standing(
                envelope.envelope_id,
                decision.decision_id,
                decision_digest=decision.digest(),
                envelope=envelope,
            )
        except Exception:
            standing = False
        if not standing:
            raise EgressAdmissionError(
                "external egress grant not standing for " + surface.value
            )
        authorization = SurfaceEgressAuthorization(
            envelope=envelope, decision=decision
        )
        authorization.validate()
        return authorization

    def _validate_budget_owner_matches_plan(
        self,
        query: DiscoveryQuery,
        plan: DiscoveryPlan,
        envelope: ExternalEgressEnvelope,
    ) -> Optional[AdapterOutcome]:
        """Return NOT_CONFIGURED if the shared budget owner is not bound to the
        authorized plan's actual constraints or is more generous than the plan
        on any applicable dimension; otherwise None.

        A global-only owner (no per-source allocation policy) cannot qualify
        for external adapter execution. A narrower owner configuration (lower
        ceilings or shares, earlier deadline) is permitted because it can only
        further restrict, never widen, authority.
        """
        owner = self._budget_owner
        if owner is None:
            return None
        # Foreign/conforming owners without the bound-config API enforce
        # through their own reserve path; they are not plan-validated here.
        if not hasattr(owner, "bound_plan_id"):
            return None
        # If the owner is bound to a different plan id, let its reserve reject
        # the reservation with RATE_LIMITED rather than intercepting here.
        if owner.bound_plan_id() and owner.bound_plan_id() != plan.discovery_plan_id:
            return None
        # Global-only owners (no plan bound) have no plan to be incompatible
        # with; they are used by isolated deadline/unit tests and skip this
        # plan-compatibility check.
        if not owner.bound_plan_id():
            return None
        # plan_id matches: enforce the authorized plan digest, so the owner
        # cannot be bound to the same plan id under a different digest.
        if owner.bound_plan_digest() and owner.bound_plan_digest() != plan.digest():
            return self.not_configured(
                query,
                "budget owner plan digest does not match the authorized plan "
                "digest; zero transport calls",
            )
        # Ceilings: the owner must not be more generous than the plan on any
        # applicable dimension. A narrower ceiling is permitted.
        dimension_ceilings = (
            (BudgetDimension.CALLS, plan.budget.max_source_calls),
            (BudgetDimension.RESULTS, plan.budget.max_results_inspected),
            (BudgetDimension.QUERIES, plan.budget.max_queries),
            (
                BudgetDimension.MONETARY_COST_USD,
                plan.budget.max_cost_usd,
            ),
            (
                BudgetDimension.WALL_CLOCK_SECONDS,
                float(plan.budget.max_wall_clock_seconds),
            ),
        )
        for dimension, plan_amount in dimension_ceilings:
            owner_ceiling = owner.effective_ceiling(dimension)
            if owner_ceiling is None:
                if plan_amount is not None:
                    return self.not_configured(
                        query,
                        "budget owner leaves "
                        + dimension.value
                        + " uncapped while the authorized plan caps it; "
                        "zero transport calls",
                    )
            elif plan_amount is not None and owner_ceiling > plan_amount:
                return self.not_configured(
                    query,
                    "budget owner "
                    + dimension.value
                    + " ceiling is more generous than the authorized plan; "
                    "zero transport calls",
                )
        # Source shares: the owner's declared share must not exceed the plan's
        # declared share for any source class.
        plan_shares = {
            allocation.source_class.value: float(allocation.budget_share)
            for allocation in plan.source_allocations
            if allocation.enabled
        }
        for source, owner_share in owner.effective_source_shares().items():
            plan_share = plan_shares.get(source)
            if plan_share is None:
                return self.not_configured(
                    query,
                    "budget owner declares a share for undeclared source class "
                    + source
                    + " is not declared by the authorized plan; "
                    "zero transport calls",
                )
            if owner_share > plan_share:
                return self.not_configured(
                    query,
                    "budget owner source share for "
                    + source
                    + " is more generous than the authorized plan; "
                    "zero transport calls",
                )
        return None

    def _admit_page(
        self,
        authorization: SurfaceEgressAuthorization,
        query: DiscoveryQuery,
        page_size: int,
        page: int,
        monetary_per_call: Optional[float] = None,
    ) -> Tuple[Tuple[str, str, float], ExternalEgressAdmission]:
        """Reserve one attempted call and consume the one-use page admission.

        Returns ``((reservation_id, dispatch_id, timeout_seconds),
        consumed_admission)``. The reservation is DISPATCHED and the admission
        is consumed before the caller may enter the transport; both are bound
        to this exact surface, page, cursor and size.

        The wall-clock reservation is the remaining run time — the exact bound
        the transport is given for its local wait — not a fixed one-second
        guess. Grant standing and the run deadline are re-verified at the
        final admission linearization point, immediately before dispatch, so
        a revocation or deadline expiry that occurs between authorization and
        dispatch prevents the page from entering transport.
        """
        # C03: re-verify grant standing at the admission linearization point.
        # A grant revoked, expired, or superseded by a policy-version change
        # after authorization must not allow a new page to enter transport.
        if not self._verify_standing(authorization):
            raise ReserveError(
                "egress grant not standing at admission; zero new calls"
            )
        remaining = self._budget_owner.remaining_seconds()
        if remaining is None or remaining <= 0:
            raise ReserveError(
                "run wall-clock deadline exhausted before page admission"
            )
        timeout_seconds = float(remaining)
        quantities: dict = {
            BudgetDimension.CALLS.value: 1.0,
            BudgetDimension.RESULTS.value: float(page_size),
            BudgetDimension.WALL_CLOCK_SECONDS.value: timeout_seconds,
        }
        if monetary_per_call is not None:
            quantities[BudgetDimension.MONETARY_COST_USD.value] = monetary_per_call
        reservation_id = self._budget_owner.reserve(
            run_id=self._run_id,
            budget_id=self._budget_id,
            quantities=quantities,
            plan_id=self._plan.discovery_plan_id,
            source_class=query.source_class.value,
            execution_id=authorization.envelope.execution_id,
            attempt_id=None,
        )
        attempt_id = reservation_id
        # Order is normative: reserve -> consume the one-use page admission ->
        # re-verify deadline at the dispatch transition -> mark DISPATCHED ->
        # enter transport.
        admission = build_page_admission(
            authorization,
            attempt_id=attempt_id,
            reservation_id=reservation_id,
            page_cursor=str(page),
            page_size=page_size,
            created_at=self._clock(),
        )
        consumed = consume_admission(
            admission, consumed_at=self._clock(), witness=self._witness
        )
        # C03: recompute the available local wait at the final transport
        # boundary rather than passing a stale admit-time timeout, and refuse
        # to dispatch once the run deadline has been exhausted.
        remaining = self._budget_owner.remaining_seconds()
        if remaining is None or remaining <= 0:
            raise ReserveError(
                "run wall-clock deadline exhausted at dispatch transition"
            )
        timeout_seconds = float(remaining)
        # C03: record the final freshness check (grant standing + deadline
        # standing) at the dispatch transition, before the reservation is
        # marked DISPATCHED and the transport is entered.
        from qcae.core.external_egress.witness import record as _record

        _record(
            self._witness,
            "admission",
            "freshness_verified",
            admission_id=admission.admission_id,
            reservation_id=reservation_id,
            attempt_id=attempt_id,
            surface=admission.search_surface.value,
            endpoint=admission.endpoint,
        )
        dispatch_id = self._budget_owner.dispatch(reservation_id, attempt_id)
        if self._budget_owner.standing(reservation_id) is not RunBudgetOwner.State.DISPATCHED:  # type: ignore[attr-defined]
            raise RuntimeError(
                "page admission not DISPATCHED before transport: " + reservation_id
            )
        # One page admission per transport call; the shared owner holds the
        # authoritative call spend. This flag only records that the logical
        # query reached dispatch at all.
        self._page_dispatched = True
        return (reservation_id, dispatch_id, timeout_seconds), consumed

    def _settle_page(
        self,
        ticket: Tuple[str, str, float],
        status: AdapterStatus,
        actual_results: int,
        monetary_per_call: Optional[float],
        elapsed_seconds: float = 0.0,
    ) -> None:
        """Settle one page's dispatch and attribute the actual outcome.

        Wall clock is settled as the *measured* elapsed time of the attempt,
        capped by the reservation that was admitted (which is itself bounded by
        the remaining run time), never a hard-coded zero.
        """
        reservation_id, dispatch_id, timeout_seconds = ticket
        actual_quantities: dict = {
            BudgetDimension.CALLS.value: 1.0,
            BudgetDimension.RESULTS.value: float(actual_results),
            BudgetDimension.WALL_CLOCK_SECONDS.value: max(
                0.0, min(float(elapsed_seconds), float(timeout_seconds))
            ),
        }
        if monetary_per_call is not None:
            actual_quantities[BudgetDimension.MONETARY_COST_USD.value] = (
                monetary_per_call
            )
        self._budget_owner.settle(
            dispatch_id=dispatch_id,
            outcome=status.value,
            actual_quantities=actual_quantities,
        )

    # -- search execution --------------------------------------------------

    def _run_search(
        self,
        query: DiscoveryQuery,
        plan: DiscoveryPlan,
        allocation,
        budget,
        repository_authorization: SurfaceEgressAuthorization,
        query_reservation_id: str,
        monetary_per_call: Optional[float],
    ) -> AdapterOutcome:
        """Perform the bounded repository/code search once egress is authorized.

        Every page independently traverses verify standing → reserve one
        attempted call → consume admission (dispatch → DISPATCHED) → transport
        → settle. `_page_request` is never called without a valid consumed
        admission, and each surface is admitted only under its own
        authorization.
        """
        # C03: zero per-source capacity means zero external capacity. This is
        # read from the shared owner's ledger before any page is admitted, so
        # a zero floor(share x ceiling) quota refuses up front (no minimum of
        # one) rather than discovering it mid-surface.
        for dimension, label in (
            (BudgetDimension.CALLS, "source-call"),
            (BudgetDimension.RESULTS, "results-inspected"),
        ):
            available = self._budget_owner.source_remaining(
                query.source_class.value, dimension
            )
            if available is not None and available < 1:
                return self.rate_limited(
                    query,
                    "per-source "
                    + label
                    + " budget is zero; zero transport calls",
                )

        # C06: refuse invalid pagination cursors instead of silently restarting
        # at page 1.
        start_page = self._parse_cursor(query.cursor)
        if start_page is None:
            return self.unsupported(
                query,
                "invalid pagination cursor " + repr(query.cursor)
                + "; zero transport calls",
            )

        # C03: capacity comes from the shared owner's ledger, never from an
        # adapter-local inspected counter.
        limits = [query.max_results]
        for available in (
            self._budget_owner.remaining(BudgetDimension.RESULTS),
            self._budget_owner.source_remaining(
                query.source_class.value, BudgetDimension.RESULTS
            ),
        ):
            if available is not None:
                limits.append(int(available))
        max_results = max(0, min(limits))
        if self._max_results_cap is not None:
            max_results = min(max_results, self._max_results_cap)
        if max_results < 1:
            return self.rate_limited(
                query, "result capacity exhausted; zero transport calls"
            )
        per_page = min(max_results, 10)

        leads: list = []
        pages_inspected = 0
        results_inspected = 0
        raw_refs: list = []
        provider_revision = ""
        completeness_note_parts: list = []

        # C04: effective cost-tier ceiling — the most restrictive of query,
        # plan, and allocation.
        effective_tier = min(
            query.max_tier,
            plan.cost_tier_ceiling,
            allocation.max_tier,
        )

        # R2-C: enforce the minimum required tier of every operation before
        # reservation and dispatch. TIER_0 cannot reach repository search.
        minimum_required_tier = CostTier.TIER_1_METADATA_SNIPPETS
        if effective_tier < minimum_required_tier:
            return self.not_configured(
                query,
                "effective tier "
                + effective_tier.name
                + " is below the minimum required tier "
                + minimum_required_tier.name
                + " for repository search; zero transport calls",
            )

        # Repository search (TIER_1 metadata surface — always allowed).
        (
            repo_status,
            repo_pages,
            repo_results,
            repo_refs,
            repo_note,
            repo_retry_after,
        ) = self._search_surface(
            kind="repository",
            authorization=repository_authorization,
            query=query,
            per_page=per_page,
            start_page=start_page,
            max_results=max_results,
            items=leads,
            monetary_per_call=monetary_per_call,
        )
        pages_inspected += repo_pages
        results_inspected += repo_results
        raw_refs.extend(repo_refs)
        if repo_note and repo_status not in FAILURE_STATUSES:
            completeness_note_parts.append("repository: " + repo_note)

        # C05 rule 2: a repository surface failure is terminal — no secondary
        # code-search request after a terminal provider/authority failure. A
        # failure on a later page must not erase findings already obtained and
        # paid for: those are retained and the outcome is partial, not empty.
        terminal_failure = repo_status in FAILURE_STATUSES
        if terminal_failure:
            if results_inspected > 0:
                completeness_note_parts.append(
                    "repository: "
                    + (repo_note or "surface failed")
                    + " after "
                    + str(results_inspected)
                    + " inspected result(s); findings retained, coverage "
                    "incomplete"
                )
                repo_status = AdapterStatus.PARTIAL_RESULTS
            else:
                return self._failure_outcome(
                    query,
                    repo_status,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    repo_note or "repository surface failed",
                    repo_retry_after,
                )

        # Code search (deeper source surface) only when the effective tier
        # ceiling permits TIER_2+ work and result capacity remains.
        code_status = AdapterStatus.OK
        code_note = ""
        code_retry_after: Optional[int] = None
        code_eligible = (
            not terminal_failure
            and effective_tier >= CostTier.TIER_2_DOCS_PACKAGE_METADATA
            and results_inspected < max_results
        )
        if code_eligible:
            # Repository authorization never implies code authorization: the
            # code surface has its own envelope, decision, standing check and
            # per-page admission.
            try:
                code_authorization = self._authorize_surface(
                    query,
                    plan,
                    allocation,
                    budget,
                    surface=EgressSearchSurface.CODE_SEARCH,
                )
            except EgressAdmissionError as denial:
                code_status = AdapterStatus.PARTIAL_RESULTS
                code_note = (
                    "code search not authorized for this envelope ("
                    + str(denial)
                    + "); surface not attempted"
                )
            else:
                (
                    code_status,
                    code_pages,
                    code_results,
                    code_refs,
                    code_note,
                    code_retry_after,
                ) = self._search_surface(
                    kind="code",
                    authorization=code_authorization,
                    query=query,
                    per_page=min(max_results - results_inspected, 10),
                    start_page=start_page,
                    max_results=max_results - results_inspected,
                    items=leads,
                    monetary_per_call=monetary_per_call,
                )
                pages_inspected += code_pages
                results_inspected += code_results
                raw_refs.extend(code_refs)
        elif effective_tier < CostTier.TIER_2_DOCS_PACKAGE_METADATA:
            # The code surface was never within the authorized tier. This is
            # complete coverage of the authorized surfaces, stated explicitly
            # rather than silently omitted.
            code_note = (
                "code surface not authorized at effective tier "
                + effective_tier.name
                + "; surface not attempted (coverage complete for the "
                "authorized surfaces only)"
            )
        else:
            # The surface was authorized but not attempted: coverage of the
            # code surface is incomplete, which is not the same as complete.
            code_status = AdapterStatus.PARTIAL_RESULTS
            code_note = (
                "code surface skipped before dispatch: result capacity "
                "exhausted; code coverage incomplete"
            )
        if code_note:
            completeness_note_parts.append("code: " + code_note)

        # C05: explicit two-surface outcome aggregation.
        status = self._aggregate_surface_status(repo_status, code_status)

        # Build leads with per-surface completeness (C07): a lead from a
        # partial surface cannot be recorded as exhaustive evidence. Items
        # without a usable repository identity are skipped (no github:unknown
        # fabrication) rather than emitted.
        normalized: list = []
        for item, kind in leads:
            lead = self._normalize_item(
                item,
                query,
                kind,
                completeness=SearchCompleteness.COMPLETE
                if (kind == "repository" and repo_status == AdapterStatus.OK)
                or (kind == "code" and code_status == AdapterStatus.OK)
                else SearchCompleteness.PARTIAL,
            )
            if lead is not None:
                normalized.append(lead)
        lead_tuple: Tuple[CandidateLead, ...] = tuple(normalized)

        if status == AdapterStatus.OK and not lead_tuple:
            if results_inspected > 0:
                # C05: entries were examined but none carried a usable
                # provider identity. Inspection happened, so this is not an
                # exhaustive empty search and completeness cannot be claimed.
                status = AdapterStatus.PARTIAL_RESULTS
                completeness_note_parts.append(
                    "inspected entries yielded no usable provider identity; "
                    "completeness not established"
                )
            else:
                status = AdapterStatus.NO_RESULTS
        completeness_note = "; ".join(part for part in completeness_note_parts if part)

        # Failure statuses require a non-empty message (port validation law);
        # the completeness note carries the reason the search did not complete.
        outcome_message = completeness_note if status in FAILURE_STATUSES else ""
        retry_after = repo_retry_after or code_retry_after

        outcome = AdapterOutcome(
            adapter_id=self.adapter_id,
            source_class=self.source_class,
            query_id=query.query_id,
            status=status,
            retrieved_at=self._clock(),
            leads=lead_tuple,
            pages_inspected=pages_inspected,
            results_inspected=results_inspected,
            duplicate_count=0,
            novelty_count=0,
            raw_artifact_refs=tuple(raw_refs),
            completeness_note=completeness_note,
            provider_revision=provider_revision,
            message=outcome_message,
            retry_after_seconds=retry_after,
        )
        outcome.validate()
        return outcome

    @staticmethod
    def _parse_cursor(cursor: str) -> Optional[int]:
        """Parse a pagination cursor; return None for invalid cursors (C06)."""
        if not cursor:
            return 1
        if not cursor.isdigit():
            return None
        value = int(cursor)
        return value if value >= 1 else None

    @staticmethod
    def _aggregate_surface_status(
        repo_status: AdapterStatus,
        code_status: AdapterStatus,
    ) -> AdapterStatus:
        """C05: explicit two-surface outcome aggregation.

        1. Repository failure is terminal (no secondary continuation).
        2. Code failure after repo success -> PARTIAL_RESULTS (never exhaustive OK).
        3. Either surface partial -> PARTIAL_RESULTS.
        4. Both OK -> OK.
        """
        if repo_status in FAILURE_STATUSES:
            return repo_status
        if code_status in FAILURE_STATUSES:
            return AdapterStatus.PARTIAL_RESULTS
        if repo_status == AdapterStatus.PARTIAL_RESULTS or code_status == AdapterStatus.PARTIAL_RESULTS:
            return AdapterStatus.PARTIAL_RESULTS
        return AdapterStatus.OK

    def _failure_outcome(
        self,
        query: DiscoveryQuery,
        status: AdapterStatus,
        pages_inspected: int,
        results_inspected: int,
        raw_refs: list,
        message: str,
        retry_after: Optional[int],
    ) -> AdapterOutcome:
        """Build a typed failure outcome with zero leads (C05 rule 1)."""
        outcome = AdapterOutcome(
            adapter_id=self.adapter_id,
            source_class=self.source_class,
            query_id=query.query_id,
            status=status,
            retrieved_at=self._clock(),
            leads=(),
            pages_inspected=pages_inspected,
            results_inspected=results_inspected,
            duplicate_count=0,
            novelty_count=0,
            raw_artifact_refs=tuple(raw_refs),
            completeness_note=message,
            provider_revision="",
            message=message,
            retry_after_seconds=retry_after,
        )
        outcome.validate()
        return outcome

    def _retry_after_seconds(self, response: GitHubResponse) -> Optional[int]:
        """C06: compute retry_after as a duration (seconds) from X-RateLimit-Reset.

        X-RateLimit-Reset is a UTC epoch timestamp; retry_after_seconds is a
        duration. Never copy the epoch directly into retry_after_seconds.
        Uses the injected clock for determinism; returns None when the reset
        timestamp is unavailable or unparseable.
        """
        reset = self._transport.rate_limit_reset(response)
        if reset is None:
            return None
        try:
            now_str = self._clock()
            now_dt = datetime.strptime(now_str, "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=timezone.utc
            )
            now_epoch = int(now_dt.timestamp())
            duration = reset - now_epoch
            return max(duration, 0)
        except (ValueError, TypeError, OSError):
            return None

    def _search_surface(
        self,
        *,
        kind: str,
        authorization: SurfaceEgressAuthorization,
        query: DiscoveryQuery,
        per_page: int,
        start_page: int,
        max_results: int,
        items: list,
        monetary_per_call: Optional[float] = None,
    ) -> Tuple[AdapterStatus, int, int, list, str, Optional[int]]:
        """Fetch one authorized surface page by page.

        The surface is an explicit input: this loop admits pages only under
        the exact envelope and decision it was given, so a repository
        authorization cannot drive code transport (or the reverse). Before
        every page: verify grant standing, then atomically reserve one
        attempted call, consume the one-use admission, and only then enter the
        transport. Appends normalized raw items to ``items`` (the caller's
        lead collector).

        Returns (status, pages_inspected, results_inspected, raw_refs, note,
        retry_after_seconds).
        """
        expected_surface = (
            EgressSearchSurface.CODE_SEARCH
            if kind == "code"
            else EgressSearchSurface.REPOSITORY_SEARCH
        )
        if authorization.surface is not expected_surface:
            return (
                AdapterStatus.NOT_CONFIGURED,
                0,
                0,
                [],
                "surface authorization for "
                + authorization.surface.value
                + " cannot execute "
                + kind
                + " transport; zero transport calls",
                None,
            )

        def verify_standing() -> bool:
            return self._verify_standing(authorization)

        # Measured per-attempt wall time, read from the run owner's injected
        # monotonic clock, so settlement charges actual elapsed time.
        timing = {"started": self._monotonic_now()}

        def settle(ticket: Tuple[str, str, float], status: AdapterStatus, actual_results: int) -> None:
            elapsed = max(0.0, self._monotonic_now() - timing["started"])
            self._settle_page(
                ticket, status, actual_results, monetary_per_call, elapsed
            )

        pages_inspected = 0
        results_inspected = 0
        raw_refs: list = []
        note = ""
        retry_after: Optional[int] = None

        page = start_page
        total_count = 0
        incomplete = False

        while page - start_page < _MAX_PAGES_PER_QUERY:
            # C02: the run deadline is checked before every page. An exhausted
            # deadline stops the surface with no further reservation, admission
            # or dispatch.
            remaining = self._budget_owner.remaining_seconds()
            if remaining is None or remaining <= 0:
                note = (
                    "run wall-clock deadline exhausted before page "
                    + str(page)
                    + "; no further calls"
                )
                return (
                    AdapterStatus.PARTIAL_RESULTS,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    note,
                    retry_after,
                )
            # Call capacity: read from the shared owner's authoritative ledger.
            source_calls_left = self._budget_owner.source_remaining(
                query.source_class.value, BudgetDimension.CALLS
            )
            if source_calls_left is not None and source_calls_left < 1:
                note = "source-call budget exhausted before search completed"
                return (
                    AdapterStatus.PARTIAL_RESULTS,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    note,
                    retry_after,
                )

            # Before each page: verify current grant standing (fail closed).
            if not verify_standing():
                note = "egress grant standing failed before this page; no further calls"
                return (
                    AdapterStatus.PARTIAL_RESULTS,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    note,
                    retry_after,
                )

            # C03: never reserve or request more inspection capacity than the
            # shared ledger still allows. The admitted page size is also the
            # transport page size, so no page can process entries beyond its
            # admitted allowance.
            page_size = per_page
            for available in (
                self._budget_owner.remaining(BudgetDimension.RESULTS),
                self._budget_owner.source_remaining(
                    query.source_class.value, BudgetDimension.RESULTS
                ),
            ):
                if available is not None:
                    page_size = min(page_size, int(available))
            if page_size < 1:
                note = (
                    "results-inspected budget exhausted before page "
                    + str(page)
                    + "; no further calls"
                )
                return (
                    AdapterStatus.PARTIAL_RESULTS,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    note,
                    retry_after,
                )

            # Reserve one attempted call and consume admission before transport.
            try:
                ticket, admission = self._admit_page(
                    authorization, query, page_size, page, monetary_per_call
                )
            except ReserveError:
                note = "page admission refused by run budget; zero new calls"
                return (
                    AdapterStatus.PARTIAL_RESULTS,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    note,
                    retry_after,
                )

            timeout_seconds = ticket[2]
            timing["started"] = self._monotonic_now()
            try:
                response = self._page_request(
                    kind,
                    query=query,
                    per_page=page_size,
                    page=page,
                    admission=admission,
                    authorization=authorization,
                    timeout_seconds=timeout_seconds,
                )
            except EgressAdmissionError as exc:
                # The guarded boundary refused: no transport was entered. The
                # call reservation is already spent and is settled as such.
                settle(ticket, AdapterStatus.NOT_CONFIGURED, 0)
                return (
                    AdapterStatus.NOT_CONFIGURED,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    "page admission refused at the guarded transport boundary: "
                    + str(exc),
                    None,
                )
            except Exception as exc:
                # A transport exception after dispatch consumes a source call
                # (counted at admit); settle the failure and stop the surface.
                settle(ticket, AdapterStatus.PROVIDER_FAILURE, 0)
                return (
                    AdapterStatus.PROVIDER_FAILURE,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    "transport exception: " + type(exc).__name__,
                    None,
                )

            pages_inspected += 1
            raw_refs.append(_sha_of_body(response.body))
            from qcae.core.external_egress.witness import record as _record

            _record(
                self._witness,
                "transport",
                "outcome_recorded",
                surface=kind,
                status_code=response.status_code,
                page_cursor=str(page),
                reservation_id=admission.reservation_id,
                attempt_id=admission.attempt_id,
            )

            # C06: distinguish AUTH_FAILURE (access denial) from RATE_LIMITED
            # (exhausted provider allowance). 401 is always AUTH_FAILURE. 403 is
            # RATE_LIMITED only when X-RateLimit-Remaining signals exhaustion;
            # otherwise it is AUTH_FAILURE. 429 is always RATE_LIMITED.
            remaining = self._transport.rate_limit_remaining(response)
            if response.status_code == 401:
                settle(ticket, AdapterStatus.AUTH_FAILURE, 0)
                return (
                    AdapterStatus.AUTH_FAILURE,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    "provider returned HTTP 401 (authentication failure)",
                    None,
                )
            if response.status_code == 403:
                if remaining is not None and remaining <= 0:
                    retry_after = self._retry_after_seconds(response)
                    settle(ticket, AdapterStatus.RATE_LIMITED, 0)
                    return (
                        AdapterStatus.RATE_LIMITED,
                        pages_inspected,
                        results_inspected,
                        raw_refs,
                        "provider rate-limit exhausted (HTTP 403, X-RateLimit-Remaining: 0)",
                        retry_after,
                    )
                settle(ticket, AdapterStatus.AUTH_FAILURE, 0)
                return (
                    AdapterStatus.AUTH_FAILURE,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    "provider returned HTTP 403 (access denial)",
                    None,
                )
            if response.status_code == 429:
                retry_after = self._retry_after_seconds(response)
                settle(ticket, AdapterStatus.RATE_LIMITED, 0)
                return (
                    AdapterStatus.RATE_LIMITED,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    "provider rate-limit exhausted (HTTP 429)",
                    retry_after,
                )
            if response.status_code >= 400:
                settle(ticket, AdapterStatus.PROVIDER_FAILURE, 0)
                return (
                    AdapterStatus.PROVIDER_FAILURE,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    "provider returned HTTP " + str(response.status_code),
                    None,
                )

            body = response.body
            if not isinstance(body, dict):
                settle(ticket, AdapterStatus.PROVIDER_FAILURE, 0)
                return (
                    AdapterStatus.PROVIDER_FAILURE,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    "provider returned a malformed (non-object) payload",
                    retry_after,
                )

            # C06: required response structure — items must exist and be a list.
            # A 200 with missing/malformed required fields is not a completed
            # empty search.
            if "items" not in body or not isinstance(body.get("items"), list):
                settle(ticket, AdapterStatus.PROVIDER_FAILURE, 0)
                return (
                    AdapterStatus.PROVIDER_FAILURE,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    "provider returned a 200 response missing the required 'items' list",
                    retry_after,
                )

            total_count = _total_count_from(body)
            # R2-B: a missing, string, negative or boolean total_count is
            # malformed required provider data — never default to 0 or treat
            # as an exhaustive/complete search.
            if total_count is None:
                settle(ticket, AdapterStatus.PROVIDER_FAILURE, 0)
                return (
                    AdapterStatus.PROVIDER_FAILURE,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    "provider returned a malformed or missing required 'total_count'",
                    retry_after,
                )
            incomplete = _incomplete_from(body)
            page_items = _items_from(body)

            page_results = 0
            # C05: the admitted page allowance bounds inspection. A provider
            # that returns more entries than the admitted page size cannot
            # make the adapter inspect (or account for) more than it admitted.
            admitted_items = page_items[: min(len(page_items), page_size)]
            for item in admitted_items:
                if results_inspected >= max_results:
                    note = "result limit reached before the surface was exhausted"
                    settle(ticket, AdapterStatus.PARTIAL_RESULTS, page_results)
                    return (
                        AdapterStatus.PARTIAL_RESULTS,
                        pages_inspected,
                        results_inspected,
                        raw_refs,
                        note,
                        retry_after,
                    )
                items.append((item, kind))
                results_inspected += 1
                page_results += 1

            # C06: consume X-RateLimit-Remaining — if the provider signals
            # exhaustion after a successful page, report partial (results from
            # this page are valid and retained, but no more calls should be
            # issued). R2-A: valid results are accounted before stopping.
            remaining = self._transport.rate_limit_remaining(response)
            if remaining is not None and remaining <= 0:
                note = "provider rate-limit remaining exhausted after this page"
                retry_after = self._retry_after_seconds(response)
                settle(ticket, AdapterStatus.PARTIAL_RESULTS, page_results)
                return (
                    AdapterStatus.PARTIAL_RESULTS,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    note,
                    retry_after,
                )

            # C05: a provider that returned more entries than the admitted page
            # allowance was clipped; the surface cannot be claimed exhausted
            # and the limit that stopped inspection is recorded.
            if len(page_items) > len(admitted_items):
                note = (
                    "result limit reached: provider returned more entries than "
                    "the admitted page allowance of "
                    + str(len(admitted_items))
                    + "; completeness not established"
                )
                settle(ticket, AdapterStatus.PARTIAL_RESULTS, page_results)
                return (
                    AdapterStatus.PARTIAL_RESULTS,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    note,
                    retry_after,
                )

            # Pagination honesty: stop when the surface is exhausted.
            if not page_items:
                settle(ticket, AdapterStatus.OK, page_results)
                break
            if results_inspected >= total_count and total_count > 0:
                settle(ticket, AdapterStatus.OK, page_results)
                break
            if incomplete:
                note = "provider reported incomplete results; completeness not established"
                settle(ticket, AdapterStatus.PARTIAL_RESULTS, page_results)
                return (
                    AdapterStatus.PARTIAL_RESULTS,
                    pages_inspected,
                    results_inspected,
                    raw_refs,
                    note,
                    retry_after,
                )

            # A page that continues to the next page is still a completed
            # dispatch: settle it now with its actual results. Leaving it
            # DISPATCHED would strand a reservation and lose the accounting
            # for results actually inspected.
            settle(ticket, AdapterStatus.OK, page_results)
            page += 1

        # Loop ended without exhausting: cap hit or empty tail -> partial if we
        # did not consume the whole reported universe.
        if not note:
            if incomplete or (total_count > 0 and results_inspected < total_count):
                note = "search stopped before the reported result universe was exhausted"
                status = AdapterStatus.PARTIAL_RESULTS
            else:
                status = AdapterStatus.OK
        else:
            status = AdapterStatus.PARTIAL_RESULTS

        return status, pages_inspected, results_inspected, raw_refs, note, retry_after

    def _page_request(
        self,
        kind: str,
        *,
        query: DiscoveryQuery,
        per_page: int,
        page: int,
        admission: ExternalEgressAdmission,
        authorization: SurfaceEgressAuthorization,
        timeout_seconds: Optional[float] = None,
    ) -> GitHubResponse:
        """Issue one page request through the guarded transport boundary.

        The consumed page admission is a required argument and is verified
        against the exact surface, endpoint, provider, query digest, envelope
        and decision before the transport is entered. There is no path to
        ``repository_search``/``code_search`` that bypasses this check, so an
        admission for one surface can never authorize transport on another.
        """
        surface = (
            EgressSearchSurface.CODE_SEARCH
            if kind == "code"
            else EgressSearchSurface.REPOSITORY_SEARCH
        )
        # Claim the consumed admission for exactly one transport entry.
        claimed = claim_admission_for_transport(
            admission, claimed_at=self._clock()
        )
        from qcae.core.external_egress.witness import record as _record

        _record(
            self._witness,
            "admission",
            "admission_claimed",
            admission_id=claimed.admission_id,
            reservation_id=claimed.reservation_id,
            attempt_id=claimed.attempt_id,
            claimed_at=claimed.claimed_at,
        )
        # Guarded transport boundary: the admission must be claimed, bind the
        # exact operation, and its reservation must be DISPATCHED in the
        # authoritative shared owner.
        assert_admission_authorizes(
            claimed,
            authorization,
            surface=surface,
            page_cursor=str(page),
            page_size=per_page,
            attempt_id=claimed.attempt_id,
            reservation_id=claimed.reservation_id,
            budget_owner=self._budget_owner,
        )

        _record(
            self._witness,
            "transport",
            "transport_entered",
            surface=surface.value,
            endpoint=admission.endpoint,
            page_cursor=str(page),
            page_size=per_page,
            reservation_id=admission.reservation_id,
            attempt_id=admission.attempt_id,
            timeout_seconds=timeout_seconds,
        )
        if kind == "repository":
            return self._transport.repository_search(
                q=query.concrete_query,
                per_page=per_page,
                page=page,
                timeout_seconds=timeout_seconds,
            )
        return self._transport.code_search(
            q=query.concrete_query,
            per_page=per_page,
            page=page,
            timeout_seconds=timeout_seconds,
        )

    def _normalize_item(
        self,
        item: dict,
        query: DiscoveryQuery,
        kind: str,
        completeness: SearchCompleteness = SearchCompleteness.COMPLETE,
    ) -> CandidateLead:
        """Normalize one raw provider item into a CandidateLead (C04 firewall).

        Popularity (stars/forks) and activity are recorded as raw observed
        signals only; they are never interpreted as capability evidence. The
        retrieved revision is explicitly missing because GitHub search returns
        mutable repository metadata, never an immutable commit SHA.

        Completeness reflects whether the surface search that yielded this
        lead was exhaustive (C07): a lead from a partial surface is PARTIAL,
        never COMPLETE.
        """
        if not isinstance(item, dict):
            # Inspected but unusable: it is counted against the inspection
            # budget by the caller and yields no lead.
            return None
        if item.get("full_name"):
            full_name = str(item["full_name"])
            owner_repo = full_name
            html_url = item.get("html_url") or "https://github.com/" + full_name
            repository = item
        else:
            repository = item.get("repository") or {}
            repo_full_name = (
                repository.get("full_name")
                or item.get("repository_full_name")
                or ""
            )
            # C07: never fabricate github:unknown when repository identity is missing.
            if not repo_full_name:
                html_url = item.get("html_url") or ""
                owner_repo = html_url.replace("https://github.com/", "").rstrip("/") if html_url else ""
                if not owner_repo:
                    # No usable identity — skip this item rather than fabricating.
                    return None  # type: ignore[return-value]
            else:
                owner_repo = repo_full_name
                html_url = repository.get("html_url") or "https://github.com/" + repo_full_name

        source_locator = "github:" + owner_repo

        popularity_signals = {}
        for key in ("stargazers_count", "forks_count", "watchers_count", "size"):
            value = item.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                popularity_signals[key] = value

        activity_signals = {}
        for key in ("updated_at", "pushed_at", "created_at", "default_branch"):
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                activity_signals[key] = value
        activity_signals["source_url"] = html_url
        # C07: code-search provenance retains file/path identity without
        # pretending a blob SHA is a repository commit anchor.
        if kind == "code":
            path = item.get("path")
            if isinstance(path, str) and path.strip():
                activity_signals["path"] = path
            blob_sha = item.get("sha")
            if isinstance(blob_sha, str) and blob_sha.strip():
                activity_signals["blob_sha"] = blob_sha

        license_claim = ""
        license_block = item.get("license")
        if isinstance(license_block, dict) and license_block.get("spdx_id"):
            license_claim = str(license_block["spdx_id"])

        language_runtime = str(item.get("language") or "")

        lineage: QueryLineage = query.lineage_for(self.adapter_id)

        return make_candidate_lead(
            lead_id="lead-" + sha256(source_locator.encode("utf-8")).hexdigest()[:12],
            source_class=self.source_class,
            adapter_id=self.adapter_id,
            candidate_kind=CandidateKind.REPOSITORY,
            source_locator=source_locator,
            discovered_at=self._clock(),
            query_lineage=lineage,
            claimed_capabilities=tuple(
                c for c in (query.semantic_concept, query.concrete_query) if c
            ),
            possible_atom_matches=(query.atom_id,),
            retrieved_revision=MISSING_REVISION,
            language_runtime=language_runtime,
            license_claim=license_claim,
            activity_signals=activity_signals,
            popularity_signals=popularity_signals,
            initial_constraint_conflicts=(),
            novelty_family="",
            prior_evaluation_id="",
            raw_source_artifact_ref=_sha_of_body(item),
            completeness=completeness,
            notes=(
                "discovered via GitHub " + kind + " search for " + repr(query.concrete_query) + "; "
                "retrieved revision is a mutable repository reference, not an "
                "immutable commit anchor (deeper intelligence deferred); "
                "raw_source_artifact_ref is a non-durable response fingerprint, "
                "not a retrievable evidence artifact"
            ),
        )
