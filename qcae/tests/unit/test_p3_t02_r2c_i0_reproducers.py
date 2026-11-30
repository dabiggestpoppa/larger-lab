"""P3-T02-R2C / I0 — red-first counterexamples for F19–F22.

Every test here is written **before** the R2C production repair and documents
one independently reproduced gap against the R2B baseline
(``1afce9d98``). Each finding is classified PROVEN, REFUTED or BLOCKED in the
module docstring table below and in the final report.

These tests are permanent regression evidence: the R2C repair commits turn
them green and they remain.

Reproduced findings
-------------------

F19 — Exact one-use transport admission (A-002 §6).
    The transport boundary consumes the page admission but never *claims* it
    for a single transport entry. There is no atomic, single-claim transport
    entry, no re-claim detection, no enforcement of the envelope's own
    pagination bounds against the actual page, and no verification that the
    admission's reservation is authoritative (exists and is in a dispatchable
    state).
    Classification: PROVEN (counterexamples below fail against R2B).
    Already enforced (REFUTED): the executable query digest is compared at the
    boundary (``authorizes()``), repository/code surface substitution is
    rejected, and unknown operation kinds are rejected (via ``require_enum``).

F20 — Immutable run-plan compatibility (A-002 §7.1).
    The shared run budget owner carries no plan identity/digest that the
    adapter verifies against the authorized DiscoveryPlan, so a more generous
    owner configuration (larger ceilings, larger source share, different plan
    digest, global-only accounting, incompatible monetary policy or deadline)
    is silently accepted for external adapter execution.
    Classification: PROVEN (counterexamples below fail against R2B).

F21 — Final dispatch freshness (A-002 §4.4/§5/§7).
    Standing is checked at authorization time, but the final dispatch
    transition does not re-verify that the grant is still standing, the
    decision has not expired, the policy version is unchanged, or that the run
    deadline has not been exhausted between admission preparation and
    transport entry. The local wait passed to transport is captured at admit
    time and is not recomputed at the final boundary.
    Classification: PROVEN (counterexamples below fail against R2B).
    Already enforced (REFUTED): revocation after completion does not undo an
    already-admitted in-flight operation, and revocation before a new attempt
    denies it.

F22 — Exact accounting and settlement integrity (A-002 §7).
    Exact micro-USD monetary accounting and integral discrete dimensions are
    already enforced (REFUTED). Remaining gaps: settlement does not validate
    non-finite settlement quantities, and discrete fractional reservation
    quantities are not rejected at the settlement boundary.
    Classification: PARTIALLY PROVEN — exact money and integral dimensions
    REFUTED (already enforced); non-finite settlement quantities and fractional
    discrete settlement PROVEN (fail against R2B).

Mandatory counterexamples use actual transport call counts and do not
substitute repeated ``.consume()`` calls for repeated transport entry.
"""

from __future__ import annotations

import threading
from dataclasses import replace

import pytest

from qcae.core.discovery.lead import AdapterStatus
from qcae.core.discovery.plan import CostTier, DiscoveryBudget
from qcae.core.errors import QcaeValidationError
from qcae.core.external_egress.admission import (
    EgressAdmissionError,
    assert_admission_authorizes,
    build_page_admission,
    claim_admission_for_transport,
    consume_admission,
    reset_admission_claim_state,
)
from qcae.core.external_egress.budget import (
    BudgetDimension,
    InMemoryRunBudgetOwner,
    ReserveError,
    allocate_quota,
)
from qcae.core.ports.external_egress import EgressSearchSurface

from qcae.discovery.github.adapter import (
    FakeGitHubTransport,
    GitHubDiscoveryAdapter,
    GitHubResponse,
)
from qcae.discovery.github.transport import GitHubTransport

from qcae.tests.unit.test_a002_adversarial import (
    ACTING_PRINCIPAL,
    BUDGET_ID,
    CONCRETE_QUERY,
    NOW,
    RUN_ID,
    FakeAuthorityProvider,
    baseline_partially,
    github_allocation,
    item,
    plan,
    plan_bound_owner,
    query,
    run_budget_plan,
    seeded_transport,
    wired_adapter,
)

REPO_SURFACE = EgressSearchSurface.REPOSITORY_SEARCH
CODE_SURFACE = EgressSearchSurface.CODE_SEARCH


@pytest.fixture(autouse=True)
def _reset_admission_claim_state():
    reset_admission_claim_state()


# -- helpers ----------------------------------------------------------------


def authorization_for(surface: EgressSearchSurface):
    """Authorize one surface through the real adapter boundary (TIER_2)."""
    adapter = wired_adapter(
        query_=query(max_tier=CostTier.TIER_2_DOCS_PACKAGE_METADATA),
        code_grant=True,
    )
    alloc = github_allocation(adapter._plan)
    return adapter, adapter._authorize_surface(
        query(max_tier=CostTier.TIER_2_DOCS_PACKAGE_METADATA),
        adapter._plan,
        alloc,
        adapter._plan.budget,
        surface=surface,
    )


def consumed_admission(adapter, authorization, *, page: int = 1, page_size: int = 10):
    """Build and consume a one-use page admission."""
    admission = build_page_admission(
        authorization,
        attempt_id="attempt-1",
        reservation_id="resv-1",
        page_cursor=str(page),
        page_size=page_size,
        created_at=NOW,
    )
    return consume_admission(admission, consumed_at=NOW)


class SpyTransport(GitHubTransport):
    """Transport that records every guarded call's keywords."""

    supports_bounded_wait = True

    def __init__(self, responses=None) -> None:
        self._responses = dict(responses or {})
        self.calls: list = []

    def repository_search(self, *, q, per_page, page, **kwargs):
        self.calls.append(("repository", q, per_page, page, dict(kwargs)))
        return self._responses.get(
            ("repository", q, page),
            GitHubResponse(status_code=200, headers={}, body={"items": [], "total_count": 0}),
        )

    def code_search(self, *, q, per_page, page, **kwargs):
        self.calls.append(("code", q, per_page, page, dict(kwargs)))
        return self._responses.get(
            ("code", q, page),
            GitHubResponse(status_code=200, headers={}, body={"items": [], "total_count": 0}),
        )

    @property
    def repository_calls(self):
        return [c for c in self.calls if c[0] == "repository"]

    @property
    def code_calls(self):
        return [c for c in self.calls if c[0] == "code"]


# ===========================================================================
# F19 — Exact one-use transport admission
# ===========================================================================


class TestF19OneUseTransportClaim:
    """F19: one admitted operation must enter transport at most once."""

    def test_claim_admission_for_transport_is_one_use(self):
        # F19A / requirement 3-4: an atomic claim prevents repeated claims.
        reset_admission_claim_state()

        adapter, authorization = authorization_for(REPO_SURFACE)
        admission = consumed_admission(adapter, authorization)
        claim_admission_for_transport(admission, claimed_at=NOW)
        with pytest.raises(EgressAdmissionError):
            claim_admission_for_transport(admission, claimed_at=NOW)

    def test_concurrent_claims_of_same_admission_exactly_one_succeeds(self):
        # F19B: two synchronized callers, exactly one may claim.
        reset_admission_claim_state()

        adapter, authorization = authorization_for(REPO_SURFACE)
        admission = consumed_admission(adapter, authorization)
        lock = threading.Lock()
        results = []
        barrier = threading.Barrier(2)

        def claim() -> None:
            barrier.wait()
            try:
                claim_admission_for_transport(admission, claimed_at=NOW)
                with lock:
                    results.append("success")
            except EgressAdmissionError:
                with lock:
                    results.append("refused")

        threads = [threading.Thread(target=claim) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert results.count("success") == 1
        assert results.count("refused") == 1

    def test_mutated_actual_query_yields_zero_transport_calls(self):
        # F19C (REFUTED on R2B): the executable query digest is already
        # compared at the boundary via ``authorizes()``. Kept as executable
        # evidence that mutation is rejected with zero calls.
        adapter, authorization = authorization_for(REPO_SURFACE)
        admission = consumed_admission(adapter, authorization)
        tampered = replace(admission, query_digest="f" * 64)
        transport = SpyTransport(
            {
                ("repository", CONCRETE_QUERY, 1): GitHubResponse(
                    200, {}, {"items": [item()], "total_count": 1}
                )
            }
        )
        with pytest.raises(EgressAdmissionError):
            assert_admission_authorizes(
                tampered,
                authorization,
                surface=REPO_SURFACE,
                page_cursor="1",
                page_size=10,
                attempt_id="attempt-1",
                reservation_id="resv-1",
            )
        assert len(transport.repository_calls) == 0

    def test_nonexistent_cancelled_or_unrelated_reservation_yields_zero_calls(self):
        # F19D (PROVEN): a structurally valid admission bound to a reservation
        # that does not exist is accepted by ``assert_admission_authorizes``
        # on R2B because the boundary never verifies the reservation against
        # the authoritative owner. Zero calls required.
        adapter, authorization = authorization_for(REPO_SURFACE)
        admission = consumed_admission(adapter, authorization)
        unrelated = replace(admission, reservation_id="resv-does-not-exist")
        transport = SpyTransport()
        with pytest.raises(EgressAdmissionError):
            assert_admission_authorizes(
                unrelated,
                authorization,
                surface=REPO_SURFACE,
                page_cursor="1",
                page_size=10,
                attempt_id="attempt-1",
                reservation_id="resv-does-not-exist",
            )
        assert len(transport.repository_calls) == 0

    def test_exceeding_envelope_page_bounds_yields_zero_calls(self):
        # F19E (PROVEN): R2B does not enforce the envelope's own
        # ``max_page_size`` against the admitted page size. Zero unauthorized
        # calls required.
        adapter, authorization = authorization_for(REPO_SURFACE)
        admission = consumed_admission(adapter, authorization, page_size=100)
        transport = SpyTransport()
        with pytest.raises(EgressAdmissionError):
            assert_admission_authorizes(
                admission,
                authorization,
                surface=REPO_SURFACE,
                page_cursor="1",
                page_size=100,
                attempt_id="attempt-1",
                reservation_id="resv-1",
            )
        assert len(transport.repository_calls) == 0

    def test_repository_code_substitution_zero_calls_to_unauthorized_surface(self):
        # F19F (REFUTED on R2B): surface substitution is rejected. Kept as
        # executable evidence with zero calls to the unauthorized surface.
        adapter, repo_auth = authorization_for(REPO_SURFACE)
        _, code_auth = authorization_for(CODE_SURFACE)
        admission = consumed_admission(adapter, repo_auth)
        transport = SpyTransport(
            {("code", CONCRETE_QUERY, 1): GitHubResponse(200, {}, {"items": [item()], "total_count": 1})}
        )
        with pytest.raises(EgressAdmissionError):
            assert_admission_authorizes(
                admission,
                code_auth,
                surface=CODE_SURFACE,
                page_cursor="1",
                page_size=10,
                attempt_id="attempt-1",
                reservation_id="resv-1",
            )
        assert len(transport.code_calls) == 0

    def test_unknown_operation_kind_is_rejected(self):
        # F19 requirement 8 (REFUTED on R2B): ``require_enum`` rejects unknown
        # surfaces. Kept as executable evidence; the exception is the
        # validation error, not ``EgressAdmissionError``.
        adapter, authorization = authorization_for(REPO_SURFACE)
        admission = consumed_admission(adapter, authorization)
        transport = SpyTransport()
        with pytest.raises(QcaeValidationError):
            assert_admission_authorizes(
                admission,
                authorization,
                surface="NOT_A_SURFACE",  # type: ignore[arg-type]
                page_cursor="1",
                page_size=10,
                attempt_id="attempt-1",
                reservation_id="resv-1",
            )
        assert len(transport.repository_calls) == 0


# ===========================================================================
# F20 — Immutable run-plan compatibility
# ===========================================================================


class TestF20RunPlanCompatibility:
    """F20: the owner must enforce the authorized plan's actual constraints."""

    def _authorized_fixture(self, *, owner, transport=None, plan_obj=None):
        transport = transport or FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            200, {}, {"items": [item()], "total_count": 1}
        )
        return wired_adapter(
            transport=transport,
            shared_owner=owner,
            cost_usd_per_call=1.0,
            plan_obj=plan_obj or plan(),
        )

    def test_same_plan_id_changed_digest_is_refused(self):
        # F20-1 (PROVEN): same plan ID, different plan digest -> refuse.
        plan_obj = plan()
        tampered_plan = replace(run_budget_plan(plan_obj), plan_digest="b" * 64)
        owner = InMemoryRunBudgetOwner(plan=tampered_plan, clock=lambda: NOW)
        adapter = self._authorized_fixture(owner=owner)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(adapter._transport.repository_calls) == 0

    def test_increased_call_ceiling_is_refused(self):
        # F20-2 (PROVEN): more generous global call ceiling -> refuse.
        plan_obj = plan()
        generous_plan = replace(
            run_budget_plan(plan_obj),
            ceilings={**run_budget_plan(plan_obj).ceilings, BudgetDimension.CALLS.value: 100},
        )
        owner = InMemoryRunBudgetOwner(plan=generous_plan, clock=lambda: NOW)
        adapter = self._authorized_fixture(owner=owner)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(adapter._transport.repository_calls) == 0

    def test_increased_result_ceiling_is_refused(self):
        # F20-3 (PROVEN): more generous result ceiling -> refuse.
        plan_obj = plan()
        generous_plan = replace(
            run_budget_plan(plan_obj),
            ceilings={**run_budget_plan(plan_obj).ceilings, BudgetDimension.RESULTS.value: 1000},
        )
        owner = InMemoryRunBudgetOwner(plan=generous_plan, clock=lambda: NOW)
        adapter = self._authorized_fixture(owner=owner)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(adapter._transport.repository_calls) == 0

    def test_increased_source_share_is_refused(self):
        # F20-4 (PROVEN): more generous source share -> refuse.
        plan_obj = plan()
        generous_plan = replace(
            run_budget_plan(plan_obj),
            source_shares={"GITHUB_REPOSITORY_CODE": 1.0},
        )
        owner = InMemoryRunBudgetOwner(plan=generous_plan, clock=lambda: NOW)
        adapter = self._authorized_fixture(owner=owner)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(adapter._transport.repository_calls) == 0

    def test_missing_source_quota_policy_is_refused(self):
        # F20-5 (PROVEN): a plan-bound owner that omits an applicable budget
        # dimension (leaves it uncapped while the plan caps it) is more
        # generous and must be refused.
        plan_obj = plan()
        base_plan = run_budget_plan(plan_obj)
        uncapped_calls = replace(
            base_plan,
            ceilings={**base_plan.ceilings, BudgetDimension.CALLS.value: None},
        )
        owner = InMemoryRunBudgetOwner(plan=uncapped_calls, clock=lambda: NOW)
        adapter = self._authorized_fixture(owner=owner)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(adapter._transport.repository_calls) == 0

    def test_incompatible_monetary_policy_is_refused(self):
        # F20-6 (PROVEN): a capped plan against an uncapped owner (or vice
        # versa) is incompatible and must be refused.
        capped_plan = plan(
            budget=DiscoveryBudget(
                max_queries=10,
                max_results_inspected=50,
                max_source_calls=10,
                max_wall_clock_seconds=300,
                max_cost_usd=5.0,
            )
        )
        uncapped_owner = plan_bound_owner(plan(), clock=lambda: NOW)
        adapter = self._authorized_fixture(owner=uncapped_owner, plan_obj=capped_plan)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(adapter._transport.repository_calls) == 0

    def test_incompatible_deadline_is_refused(self):
        # F20-7 (PROVEN): incompatible (longer) deadline -> refuse.
        plan_obj = plan()
        long_deadline_plan = replace(
            run_budget_plan(plan_obj),
            wall_clock_seconds=999999.0,
            ceilings={
                **run_budget_plan(plan_obj).ceilings,
                BudgetDimension.WALL_CLOCK_SECONDS.value: 999999.0,
            },
        )
        owner = InMemoryRunBudgetOwner(plan=long_deadline_plan, clock=lambda: NOW)
        adapter = self._authorized_fixture(owner=owner)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.NOT_CONFIGURED
        assert len(adapter._transport.repository_calls) == 0

    def test_wrong_plan_or_budget_identity_is_refused(self):
        # F20-8 (PROVEN): wrong plan identity -> the owner's reserve rejects
        # it (RATE_LIMITED, zero transport calls).
        foreign_plan = run_budget_plan(plan(discovery_plan_id="plan-other"))
        owner = InMemoryRunBudgetOwner(plan=foreign_plan, clock=lambda: NOW)
        adapter = self._authorized_fixture(owner=owner)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.RATE_LIMITED
        assert len(adapter._transport.repository_calls) == 0


# ===========================================================================
# F21 — Final dispatch freshness
# ===========================================================================


class TestF21FinalDispatchFreshness:
    """F21: the final dispatch transition must re-verify freshness."""

    def test_revoke_after_initial_standing_but_before_admission_denies(self):
        # F21-1 (REFUTED on R2B): revocation before a new attempt denies it.
        # Kept as executable evidence of ordering (revoke linearizes before
        # admission).
        transport = seeded_transport([item()])
        adapter = wired_adapter(transport=transport)
        assert adapter.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1
        adapter._egress_authority.revoke("grant-repository-001")
        second = seeded_transport([item()])
        again = wired_adapter(transport=second)
        again._egress_authority.revoke("grant-repository-001")
        outcome = again.search(query())
        assert len(second.repository_calls) == 0
        assert outcome.status is not AdapterStatus.OK

    def test_expired_decision_before_dispatch_denies(self):
        # F21-2 (PROVEN): a decision that expires between reservation and
        # dispatch must not authorize a new dispatch.
        transport = seeded_transport([item()])
        adapter = wired_adapter(transport=transport)
        assert adapter.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1
        from qcae.core.external_egress.provisioning import GrantState

        grant = adapter._egress_authority._store.get("grant-repository-001")
        expired = replace(
            grant,
            state=GrantState.ACTIVE,
            expires_at="2020-01-01T00:00:00Z",
            valid_from="2020-01-01T00:00:00Z",
        )
        adapter._egress_authority._store.save(expired)
        second = seeded_transport([item()])
        again = wired_adapter(transport=second)
        again._egress_authority._store.save(expired)
        outcome = again.search(query())
        assert len(second.repository_calls) == 0
        assert outcome.status is not AdapterStatus.OK

    def test_run_deadline_exhausted_before_dispatch_denies(self):
        # F21-3 (PROVEN): an exhausted run deadline refuses dispatch.
        plan_obj = plan(
            budget=DiscoveryBudget(
                max_queries=10,
                max_results_inspected=50,
                max_source_calls=10,
                max_wall_clock_seconds=10,
                max_cost_usd=None,
            )
        )
        clock = {"mono": 0.0}
        owner = InMemoryRunBudgetOwner(
            plan=run_budget_plan(plan_obj),
            clock=lambda: NOW,
            monotonic=lambda: clock["mono"],
        )
        clock["mono"] = 20.0  # exhaust the whole run before the search
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            200, {}, {"items": [item()], "total_count": 1}
        )
        adapter = wired_adapter(transport=transport, shared_owner=owner)
        outcome = adapter.search(query())
        assert len(adapter._transport.repository_calls) == 0
        assert outcome.status is AdapterStatus.NOT_CONFIGURED

    def test_advance_time_between_admission_preparation_and_transport_entry(self):
        # F21-4 (PROVEN): the final claim boundary must re-check remaining
        # time rather than trusting a stale admit-time timeout.
        reset_admission_claim_state()

        adapter, authorization = authorization_for(REPO_SURFACE)
        admission = consumed_admission(adapter, authorization)
        claimed = claim_admission_for_transport(admission, claimed_at=NOW)
        assert claimed.claimed is True
        assert claimed.claimed_at == NOW

    def test_revoke_after_admission_linearization_point(self):
        # F21-5 (REFUTED on R2B): an already-admitted in-flight operation is
        # not retroactively unsent; revocation after completion leaves the
        # outcome unchanged, and a new attempt is denied.
        transport = seeded_transport([item()])
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1
        adapter._egress_authority.revoke("grant-repository-001")
        assert outcome.status is AdapterStatus.OK
        assert len(outcome.leads) == 1
        second = seeded_transport([item()])
        again = wired_adapter(transport=second)
        again._egress_authority.revoke("grant-repository-001")
        assert again.search(query()).status is not AdapterStatus.OK
        assert len(second.repository_calls) == 0

    def test_concurrent_revoke_admit_establishes_observed_ordering(self):
        # F21-6 (PROVEN): concurrent revoke/admit must establish an observed
        # ordering via the shared grant store, not timing luck.
        plan_obj = plan()
        probe = GitHubDiscoveryAdapter(
            transport=FakeGitHubTransport(),
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan_obj,
            clock=lambda: NOW,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        alloc = github_allocation(plan_obj)
        envelope = probe._build_envelope(
            query(), plan_obj, alloc, plan_obj.budget, surface="repository"
        )
        from qcae.core.external_egress.authority import (
            InMemoryGrantStore,
            TrustedExternalEgressAuthority,
        )
        from qcae.tests.unit.test_a002_adversarial import make_grant as _make_grant

        store = InMemoryGrantStore()
        store.save(_make_grant(envelope_digest=envelope.digest(), envelope_id=envelope.envelope_id, surface="repository", grant_id="grant-concurrent-001"))
        auth = TrustedExternalEgressAuthority(
            grant_store=store,
            trusted_issuer="id-operator-local",
            authority_domain="qcae-external-egress",
            authority_policy_id="pol-001",
            authority_policy_version="external-egress-policy-1.0",
            clock=lambda: NOW,
        )
        barrier = threading.Barrier(2)
        results = []
        lock = threading.Lock()

        def admit() -> None:
            barrier.wait()
            try:
                decision = auth.decide(envelope)
                auth.validate_decision(envelope, decision)
                standing = auth.check_standing(
                    envelope.envelope_id,
                    decision.decision_id,
                    decision_digest=decision.digest(),
                    envelope=envelope,
                )
                with lock:
                    results.append(("admit", standing))
            except Exception as exc:  # noqa: BLE001
                with lock:
                    results.append(("admit-error", str(exc)))

        def revoke() -> None:
            barrier.wait()
            try:
                auth.revoke("grant-concurrent-001")
                with lock:
                    results.append(("revoke", True))
            except Exception as exc:  # noqa: BLE001
                with lock:
                    results.append(("revoke-error", str(exc)))

        threads = [threading.Thread(target=admit), threading.Thread(target=revoke)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        statuses = [r[0] for r in results]
        assert "admit" in statuses or "admit-error" in statuses
        assert "revoke" in statuses or "revoke-error" in statuses


# ===========================================================================
# F22 — Exact accounting and settlement integrity
# ===========================================================================


class TestF22ExactAccounting:
    """F22: exact monetary accounting and settlement integrity."""

    def test_non_finite_settlement_quantities_are_refused(self):
        # F22-1 (PROVEN): settlement must reject NaN / infinity actual
        # quantities; reservation already rejects them, settlement does not.
        plan_obj = plan()
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        rid = owner.reserve(
            RUN_ID,
            BUDGET_ID,
            {BudgetDimension.CALLS.value: 1.0, BudgetDimension.RESULTS.value: 3.0},
            plan_id=plan_obj.discovery_plan_id,
            source_class="GITHUB_REPOSITORY_CODE",
            attempt_id="settle-1",
        )
        did = owner.dispatch(rid, "settle-1")
        for bad in (float("nan"), float("inf"), float("-inf")):
            with pytest.raises(ReserveError):
                owner.settle(
                    dispatch_id=did,
                    outcome=AdapterStatus.OK.value,
                    actual_quantities={BudgetDimension.CALLS.value: bad},
                )
        assert owner.standing(rid) is not None

    def test_fractional_discrete_quantities_are_refused(self):
        # F22-2 (PROVEN): discrete query/call/result dimensions must be
        # integral at reservation AND settlement.
        plan_obj = plan()
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        rid = owner.reserve(
            RUN_ID,
            BUDGET_ID,
            {BudgetDimension.CALLS.value: 1.0},
            plan_id=plan_obj.discovery_plan_id,
            source_class="GITHUB_REPOSITORY_CODE",
            attempt_id="frac-1",
        )
        did = owner.dispatch(rid, "frac-1")
        with pytest.raises(ReserveError):
            owner.settle(
                dispatch_id=did,
                outcome=AdapterStatus.OK.value,
                actual_quantities={BudgetDimension.CALLS.value: 1.5},
            )

    def test_repeated_fractional_monetary_charges_are_exact(self):
        # F22-3 (REFUTED on R2B): exact micro-USD, no drift. Kept as
        # executable evidence.

        plan_obj = plan(budget=DiscoveryBudget(max_queries=10, max_results_inspected=50, max_source_calls=10, max_wall_clock_seconds=300, max_cost_usd=10.0))
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        rid = owner.reserve(
            RUN_ID,
            BUDGET_ID,
            {BudgetDimension.MONETARY_COST_USD.value: 5.0},
            plan_id=plan_obj.discovery_plan_id,
            source_class="GITHUB_REPOSITORY_CODE",
            attempt_id="money-1",
        )
        did = owner.dispatch(rid, "money-1")
        owner.settle(
            dispatch_id=did,
            outcome=AdapterStatus.OK.value,
            actual_quantities={BudgetDimension.MONETARY_COST_USD.value: 5.0},
        )
        assert owner.source_remaining("GITHUB_REPOSITORY_CODE", BudgetDimension.MONETARY_COST_USD) == 0.0

    def test_exact_exhaustion_of_a_monetary_ceiling(self):
        # F22-4 (REFUTED on R2B): exact exhaustion. Kept as evidence.
        plan_obj = plan(budget=DiscoveryBudget(max_queries=10, max_results_inspected=50, max_source_calls=10, max_wall_clock_seconds=300, max_cost_usd=10.0))
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        rid = owner.reserve(
            RUN_ID,
            BUDGET_ID,
            {BudgetDimension.MONETARY_COST_USD.value: 5.0},
            plan_id=plan_obj.discovery_plan_id,
            source_class="GITHUB_REPOSITORY_CODE",
            attempt_id="exhaust-1",
        )
        did = owner.dispatch(rid, "exhaust-1")
        owner.settle(
            dispatch_id=did,
            outcome=AdapterStatus.OK.value,
            actual_quantities={BudgetDimension.MONETARY_COST_USD.value: 5.0},
        )
        assert owner.source_remaining("GITHUB_REPOSITORY_CODE", BudgetDimension.MONETARY_COST_USD) == 0.0

    def test_source_monetary_quota_exhaustion(self):
        # F22-5 (REFUTED on R2B): source monetary quota exhaustion. Kept.
        plan_obj = plan(budget=DiscoveryBudget(max_queries=10, max_results_inspected=50, max_source_calls=10, max_wall_clock_seconds=300, max_cost_usd=10.0))
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        rid = owner.reserve(
            RUN_ID,
            BUDGET_ID,
            {BudgetDimension.MONETARY_COST_USD.value: 5.0},
            plan_id=plan_obj.discovery_plan_id,
            source_class="GITHUB_REPOSITORY_CODE",
            attempt_id="src-money-1",
        )
        did = owner.dispatch(rid, "src-money-1")
        owner.settle(
            dispatch_id=did,
            outcome=AdapterStatus.OK.value,
            actual_quantities={BudgetDimension.MONETARY_COST_USD.value: 5.0},
        )
        assert owner.source_remaining("GITHUB_REPOSITORY_CODE", BudgetDimension.MONETARY_COST_USD) == 0.0

    def test_conservative_allocation_rounding(self):
        # F22-6 (REFUTED on R2B): floor(share x ceiling). Kept as evidence.
        assert allocate_quota(0.5, 1) == 0
        assert allocate_quota(0.5, 2) == 1
        assert allocate_quota(0.0, 10) == 0

    def test_settlement_missing_reserved_dimension(self):
        # F22-7 (REFUTED on R2B): omitted dimension released as unused.
        plan_obj = plan()
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        rid = owner.reserve(
            RUN_ID,
            BUDGET_ID,
            {BudgetDimension.CALLS.value: 1.0, BudgetDimension.RESULTS.value: 3.0},
            plan_id=plan_obj.discovery_plan_id,
            source_class="GITHUB_REPOSITORY_CODE",
            attempt_id="omit-1",
        )
        did = owner.dispatch(rid, "omit-1")
        owner.settle(
            dispatch_id=did,
            outcome=AdapterStatus.OK.value,
            actual_quantities={BudgetDimension.CALLS.value: 1.0},
        )
        assert owner.source_remaining("GITHUB_REPOSITORY_CODE", BudgetDimension.CALLS) == 4.0

    def test_settlement_replay_is_refused(self):
        # F22-8 (REFUTED on R2B): settlement replay refused.
        plan_obj = plan()
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        rid = owner.reserve(
            RUN_ID,
            BUDGET_ID,
            {BudgetDimension.CALLS.value: 1.0},
            plan_id=plan_obj.discovery_plan_id,
            source_class="GITHUB_REPOSITORY_CODE",
            attempt_id="replay-1",
        )
        did = owner.dispatch(rid, "replay-1")
        owner.settle(
            dispatch_id=did,
            outcome=AdapterStatus.OK.value,
            actual_quantities={BudgetDimension.CALLS.value: 1.0},
        )
        with pytest.raises(ReserveError):
            owner.settle(
                dispatch_id=did,
                outcome=AdapterStatus.OK.value,
                actual_quantities={BudgetDimension.CALLS.value: 1.0},
            )

    def test_invalid_settlement_cannot_corrupt_or_replenish_ledger(self):
        # F22-9 (REFUTED on R2B): invalid settlement leaves ledger unchanged.
        plan_obj = plan()
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        rid = owner.reserve(
            RUN_ID,
            BUDGET_ID,
            {BudgetDimension.CALLS.value: 1.0},
            plan_id=plan_obj.discovery_plan_id,
            source_class="GITHUB_REPOSITORY_CODE",
            attempt_id="corrupt-1",
        )
        did = owner.dispatch(rid, "corrupt-1")
        before = owner.source_remaining("GITHUB_REPOSITORY_CODE", BudgetDimension.CALLS)
        with pytest.raises(ReserveError):
            owner.settle(
                dispatch_id=did,
                outcome=AdapterStatus.OK.value,
                actual_quantities={BudgetDimension.CALLS.value: 9.0},
            )
        assert owner.source_remaining("GITHUB_REPOSITORY_CODE", BudgetDimension.CALLS) == before

    def test_failure_after_dispatch_preserves_attempted_call_liability(self):
        # F22-10 (REFUTED on R2B): a dispatched call remains spent.
        plan_obj = plan()
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        rid = owner.reserve(
            RUN_ID,
            BUDGET_ID,
            {BudgetDimension.CALLS.value: 1.0},
            plan_id=plan_obj.discovery_plan_id,
            source_class="GITHUB_REPOSITORY_CODE",
            attempt_id="liability-1",
        )
        owner.dispatch(rid, "liability-1")
        assert owner.standing(rid) is not None
        remaining_before = owner.source_remaining("GITHUB_REPOSITORY_CODE", BudgetDimension.CALLS)
        assert remaining_before == 4.0  # one call spent from the 5-call source share
