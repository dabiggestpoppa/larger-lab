"""P3-T02-R2B / I0 — red-first counterexamples for F13–F18.

This module is the I0 evidence artifact. Every test here was written and
executed **before** the R2B production repair and failed against the R2A
baseline (``c2a7927cd``). Each documents one independently reproduced
failure; the R2B repair commits turn them green and they remain as permanent
regression evidence.

Reproduced findings
-------------------

F13 — Exact surface admission binding (A-002 §6).
    ``_run_search`` built its ``admit``/``settle`` closures once from the
    *repository* envelope and decision, then reused them for the code surface.
    The code page therefore recorded ``endpoint=.../search/repositories``,
    the repository ``envelope_id`` and the repository ``decision_id``. The
    ``ExternalEgressAdmission`` was constructed, validated and discarded: the
    guarded transport call received no admission at all, so no page admission
    was ever consumed. Both surfaces also shared the identity
    ``envelope-<query_id>``, so a repository grant and a code grant were not
    separable by envelope identity.

F14 — Single immutable run deadline (A-002 §7.1).
    ``_build_envelope`` computed ``deadline_utc`` as ``now + wall_clock`` on
    every call, so building the code envelope after the repository envelope
    silently extended the deadline. No monotonic clock existed, the transport
    had no bounded-wait contract or timeout argument, and pages reserved a
    literal 1.0 wall-clock second while settlement always charged 0.0.

F15 — Shared source-budget enforcement (A-002 §7.1).
    Source quotas were computed and enforced in the adapter
    (``self._source_calls``/``self._results_inspected``), so a second adapter
    instance sharing the same run replenished its source capacity from zero.
    The budget owner had no source dimension, no quota vector, accepted a
    caller-supplied budget/plan identity without validating it, accepted
    duplicate ``attempt_id`` values, and accepted non-finite quantities
    (``NaN``/``inf``).

F16 — Admission cannot authorize a different surface (A-002 §6).
    Because the page admission was discarded, nothing at the transport
    boundary could distinguish a repository page from a code page.

F17 — Exact decision validation and standing (A-002 §4.4/§5).
    The adapter checked only ``decision.outcome is GRANT``. It never compared
    the decision's ``envelope_id``/``envelope_digest`` to the envelope it was
    about to execute, never checked ``authority_domain`` or
    ``authority_policy_version``, never enforced
    ``issued_at < expiry <= envelope.deadline_utc``, and never verified that
    the standing check referred to the exact decision that was issued. A
    decision whose digest or expiry had been changed still dispatched.

F18 — Provider-neutral port consistency (A-002 §4.1).
    ``RunBudgetOwner.reserve`` declared only ``(run_id, budget_id,
    quantities)`` while the adapter passed ``plan_id``, ``source_class``,
    ``execution_id`` and ``attempt_id``. The abstract port did not describe
    the normative identity contract, and quantities were loose dictionaries.

C05 edge cases (A-002 §8/§9).
    Malformed result entries were silently filtered out of both the lead set
    and the inspection accounting; a page containing only malformed entries
    could be reported as an exhaustive ``NO_RESULTS``. Entries beyond the
    admitted page allowance were processed anyway.
"""

from __future__ import annotations

import inspect
from dataclasses import replace

import pytest

from qcae.core.discovery.lead import AdapterStatus
from qcae.core.discovery.plan import (
    CostTier,
    DiscoveryBudget,
    SourceClass,
)
from qcae.core.external_egress.budget import (
    BudgetDimension,
    InMemoryRunBudgetOwner,
    ReserveError,
)
from qcae.core.ports.external_egress import RunBudgetOwner
from qcae.discovery.github import adapter as adapter_module
from qcae.discovery.github.adapter import (
    FakeGitHubTransport,
    GitHubDiscoveryAdapter,
    GitHubResponse,
)
from qcae.discovery.github.transport import GitHubTransport

from qcae.tests.unit.test_a002_adversarial import (
    CONCRETE_QUERY,
    NOW,
    REPO_ENDPOINT,
    CODE_ENDPOINT,
    RUN_ID,
    BUDGET_ID,
    baseline_partially,
    budget_owner,
    default_ceilings,
    github_allocation,
    item,
    plan,
    plan_bound_owner,
    query,
    seeded_transport,
    wired_adapter,
    FakeAuthorityProvider,
)

ACTING_PRINCIPAL = "operator-alice"


# -- helpers -----------------------------------------------------------------


class AdmissionRecorder:
    """Capture every ``ExternalEgressAdmission`` the adapter constructs.

    Production code constructs the admission record and is required to retain
    and consume it at the transport boundary. Recording construction is enough
    to prove exactly which envelope/decision/endpoint a page was admitted
    under, without reading adapter internals.
    """

    def __init__(self, monkeypatch) -> None:
        self._by_id: dict = {}
        recorder = self

        def recording_subclass(real):
            class _Recording(real):
                def __post_init__(self) -> None:
                    super().__post_init__()
                    # Consumption re-creates the record via replace(); the
                    # consumed form replaces the unconsumed one by identity.
                    recorder._by_id[self.admission_id] = self

            return _Recording

        import qcae.core.external_egress.admission as admission_module

        # R2B moved admission construction into the admission boundary itself,
        # so that is where the recording subclass is installed. Both the
        # adapter import and the boundary's own symbol are covered.
        recorded = recording_subclass(admission_module.ExternalEgressAdmission)
        monkeypatch.setattr(admission_module, "ExternalEgressAdmission", recorded)
        monkeypatch.setattr(adapter_module, "ExternalEgressAdmission", recorded)

    @property
    def created(self) -> list:
        return list(self._by_id.values())


class SpyTransport(GitHubTransport):
    """Transport that records the exact keywords of every guarded call."""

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


class MutatingAuthority:
    """Authority wrapper that returns a tampered decision.

    Models a compromised or misconfigured authority boundary: the grant store
    is genuine and ``check_standing`` resolves, but the returned decision is
    not the decision the authority actually issued for this envelope.
    """

    def __init__(self, inner, mutate) -> None:
        self._inner = inner
        self._mutate = mutate

    def decide(self, envelope):
        return self._mutate(self._inner.decide(envelope))

    def validate_decision(self, envelope, decision):
        return self._inner.validate_decision(envelope, decision)

    def check_standing(self, envelope_id, decision_id, *args, **kwargs):
        return self._inner.check_standing(envelope_id, decision_id, *args, **kwargs)

    def revoke(self, decision_id):
        return self._inner.revoke(decision_id)


def tier2_query():
    return query(max_tier=CostTier.TIER_2_DOCS_PACKAGE_METADATA)


def wired_two_surface(monkeypatch, *, transport=None):
    """Fully authorized repository **and** code surfaces at TIER_2."""
    transport = transport or SpyTransport()
    adapter = wired_adapter(
        transport=transport, query_=tier2_query(), code_grant=True
    )
    recorder = AdmissionRecorder(monkeypatch)
    return adapter, transport, recorder


# -- F13 / F16: exact surface admission binding -----------------------------


class TestF13SurfaceAdmissionBinding:
    def test_code_page_admission_binds_the_code_envelope(self, monkeypatch):
        adapter, transport, recorder = wired_two_surface(monkeypatch)
        outcome = adapter.search(tier2_query())

        # Positive control: both surfaces actually dispatched.
        assert len(transport.repository_calls) >= 1
        assert len(transport.code_calls) >= 1
        assert outcome.pages_inspected >= 2

        endpoints = [a.endpoint for a in recorder.created]
        assert REPO_ENDPOINT in endpoints
        # The code page must be admitted against the code endpoint, not the
        # repository envelope the closure captured.
        assert CODE_ENDPOINT in endpoints, (
            "code page admission reused the repository endpoint: " + repr(endpoints)
        )

    def test_repository_and_code_envelopes_have_distinct_identity(self):
        adapter = wired_adapter(query_=tier2_query(), code_grant=True)
        alloc = github_allocation(adapter._plan)
        repo = adapter._build_envelope(
            tier2_query(), adapter._plan, alloc, adapter._plan.budget, surface="repository"
        )
        code = adapter._build_envelope(
            tier2_query(), adapter._plan, alloc, adapter._plan.budget, surface="code"
        )
        assert repo.endpoint != code.endpoint
        assert repo.envelope_id != code.envelope_id, (
            "repository and code envelopes share one identity: " + repo.envelope_id
        )

    def test_every_page_admission_is_consumed_exactly_once(self, monkeypatch):
        adapter, transport, recorder = wired_two_surface(monkeypatch)
        adapter.search(tier2_query())

        total_calls = len(transport.repository_calls) + len(transport.code_calls)
        assert total_calls >= 2
        assert len(recorder.created) == total_calls, (
            "one consumed admission must exist per transport call: "
            f"{len(recorder.created)} admissions for {total_calls} calls"
        )
        assert all(a.consumed for a in recorder.created), (
            "page admissions were validated then discarded, never consumed"
        )
        assert all(a.consumed_at for a in recorder.created)

    def test_admission_binds_the_authorized_surface_not_only_source_class(self):
        adapter = wired_adapter(query_=tier2_query(), code_grant=True)
        alloc = github_allocation(adapter._plan)
        repo = adapter._build_envelope(
            tier2_query(), adapter._plan, alloc, adapter._plan.budget, surface="repository"
        )
        code = adapter._build_envelope(
            tier2_query(), adapter._plan, alloc, adapter._plan.budget, surface="code"
        )
        # Search surface is a distinct contract field from source class.
        assert repo.search_surface != code.search_surface
        assert repo.source_class == code.source_class == SourceClass.GITHUB_REPOSITORY_CODE


# -- F14: single immutable run deadline -------------------------------------


class TestF14ImmutableRunDeadline:
    def test_building_a_later_envelope_does_not_extend_the_deadline(self):
        clock = {"now": NOW}
        owner = InMemoryRunBudgetOwner(
            ceilings=default_ceilings(), clock=lambda: clock["now"]
        )
        adapter = GitHubDiscoveryAdapter(
            transport=SpyTransport(),
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=plan(),
            clock=lambda: clock["now"],
            budget_owner=owner,
            acting_principal=ACTING_PRINCIPAL,
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
        )
        alloc = github_allocation(adapter._plan)
        repo = adapter._build_envelope(
            tier2_query(), adapter._plan, alloc, adapter._plan.budget, surface="repository"
        )
        clock["now"] = "2026-11-29T12:01:00Z"  # 60s of run time elapse
        code = adapter._build_envelope(
            tier2_query(), adapter._plan, alloc, adapter._plan.budget, surface="code"
        )
        assert code.deadline_utc == repo.deadline_utc, (
            "a second envelope recomputed a fresh deadline: "
            f"{repo.deadline_utc} -> {code.deadline_utc}"
        )

    def test_run_budget_owner_exposes_the_shared_deadline(self):
        owner = budget_owner()
        assert hasattr(owner, "remaining_seconds"), (
            "run budget owner exposes no shared wall-clock deadline"
        )
        assert hasattr(owner, "deadline_utc")

    def test_guarded_call_receives_a_bounded_timeout(self):
        transport = SpyTransport(
            {
                ("repository", CONCRETE_QUERY, 1): GitHubResponse(
                    status_code=200,
                    headers={},
                    body={"items": [item()], "total_count": 1},
                )
            }
        )
        adapter = wired_adapter(transport=transport)
        assert adapter.search(query()).status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1
        kwargs = transport.repository_calls[0][4]
        assert "timeout_seconds" in kwargs, (
            "guarded transport call carried no bounded local wait: " + repr(kwargs)
        )
        assert kwargs["timeout_seconds"] > 0

    def test_transport_without_bounded_wait_is_refused(self):
        class UnboundedTransport(FakeGitHubTransport):
            supports_bounded_wait = False

        transport = UnboundedTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200, headers={}, body={"items": [item()], "total_count": 1}
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is not AdapterStatus.OK


# -- F15: shared source-budget enforcement ----------------------------------


class TestF15SharedSourceBudget:
    def test_second_adapter_instance_cannot_replenish_source_quota(self):
        # Global ceiling 2 calls, share 0.5 -> floor(0.5 * 2) = 1 call for the
        # GitHub source. Two adapter instances share one run budget owner.
        plan_obj = plan(
            budget=DiscoveryBudget(
                max_queries=10,
                max_results_inspected=50,
                max_source_calls=2,
                max_wall_clock_seconds=300,
            )
        )
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        first_transport = seeded_transport([item("a/one")])
        second_transport = seeded_transport([item("b/two")])

        first = wired_adapter(
            transport=first_transport, plan_obj=plan_obj, shared_owner=owner
        )
        assert first.search(query()).status in (
            AdapterStatus.OK,
            AdapterStatus.NO_RESULTS,
        )
        assert len(first_transport.repository_calls) == 1

        # A brand-new adapter over the same run/budget must not get a fresh
        # per-source allowance.
        second = wired_adapter(
            transport=second_transport, plan_obj=plan_obj, shared_owner=owner
        )
        second.search(query())
        assert len(second_transport.repository_calls) == 0, (
            "reinstantiating the adapter replenished source-call capacity"
        )

    def test_duplicate_attempt_identity_is_refused(self):
        owner = budget_owner()
        q = {BudgetDimension.CALLS.value: 1.0}
        owner.reserve(RUN_ID, BUDGET_ID, q, attempt_id="page-attempt-1")
        with pytest.raises(ReserveError):
            owner.reserve(RUN_ID, BUDGET_ID, q, attempt_id="page-attempt-1")

    def test_non_finite_quantities_are_refused(self):
        owner = budget_owner()
        for bad in (float("nan"), float("inf"), float("-inf")):
            with pytest.raises(ReserveError):
                owner.reserve(
                    RUN_ID, BUDGET_ID, {BudgetDimension.CALLS.value: bad}
                )

    def test_wrong_plan_or_budget_identity_is_refused(self):
        plan_obj = plan()
        owner = plan_bound_owner(plan_obj, clock=lambda: NOW)
        q = {BudgetDimension.CALLS.value: 1.0}
        with pytest.raises(ReserveError):
            owner.reserve(
                RUN_ID,
                "budget-other",
                q,
                plan_id=plan_obj.discovery_plan_id,
                source_class=SourceClass.GITHUB_REPOSITORY_CODE.value,
            )
        with pytest.raises(ReserveError):
            owner.reserve(
                RUN_ID,
                BUDGET_ID,
                q,
                plan_id="plan-other",
                source_class=SourceClass.GITHUB_REPOSITORY_CODE.value,
            )


# -- F17: exact decision validation and standing ----------------------------


class TestF17DecisionValidation:
    def _tampered(self, mutate, monkeypatch) -> tuple:
        transport = seeded_transport([item()])
        base = wired_adapter(transport=transport)
        # Positive control on the untouched fixture.
        control_transport = seeded_transport([item()])
        control = wired_adapter(transport=control_transport)
        assert control.search(query()).status is AdapterStatus.OK
        assert len(control_transport.repository_calls) == 1

        adapter = GitHubDiscoveryAdapter(
            transport=transport,
            authority_provider=FakeAuthorityProvider(),
            baseline=baseline_partially(),
            plan=base._plan,
            clock=lambda: NOW,
            egress_authority=MutatingAuthority(base._egress_authority, mutate),
            budget_owner=budget_owner(),
            run_id=RUN_ID,
            budget_id=BUDGET_ID,
            acting_principal=ACTING_PRINCIPAL,
        )
        return adapter, transport

    def test_changed_envelope_digest_is_refused(self):
        adapter, transport = self._tampered(
            lambda d: replace(d, envelope_digest="b" * 64), None
        )
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0, (
            "a decision for a different envelope digest authorized transport"
        )
        assert outcome.status is not AdapterStatus.OK

    def test_changed_expiry_beyond_envelope_deadline_is_refused(self):
        adapter, transport = self._tampered(
            lambda d: replace(d, expiry="2099-01-01T00:00:00Z"), None
        )
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0, (
            "a decision whose expiry exceeds the envelope deadline authorized transport"
        )
        assert outcome.status is not AdapterStatus.OK

    def test_changed_authority_domain_is_refused(self):
        adapter, transport = self._tampered(
            lambda d: replace(d, authority_domain="other-domain"), None
        )
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is not AdapterStatus.OK


# -- F18: provider-neutral port consistency ---------------------------------


class TestF18PortConsistency:
    def test_reserve_port_declares_the_normative_identity_contract(self):
        params = inspect.signature(RunBudgetOwner.reserve).parameters
        for required in (
            "plan_id",
            "budget_id",
            "source_class",
            "execution_id",
            "attempt_id",
            "quantities",
        ):
            assert required in params, (
                f"RunBudgetOwner.reserve does not declare {required!r}"
            )

    def test_check_standing_port_accepts_the_exact_decision(self):
        params = inspect.signature(RunBudgetOwner.__class__)  # smoke: port exists
        assert params is not None
        from qcae.core.ports.external_egress import ExternalEgressAuthority

        standing = inspect.signature(ExternalEgressAuthority.check_standing).parameters
        assert "decision_digest" in standing, (
            "check_standing cannot validate the exact issued decision digest"
        )


# -- C05: provider truth and accounting edge cases --------------------------


class TestC05ProviderTruth:
    def test_malformed_entries_are_counted_against_inspection_budget(self):
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200,
            headers={},
            body={"items": [item("ok/repo"), "not-an-object", 42], "total_count": 3},
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 1
        # All three entries were examined; two were malformed.
        assert outcome.results_inspected == 3, (
            "malformed entries were silently dropped from inspection accounting: "
            f"inspected={outcome.results_inspected}"
        )

    def test_page_with_unusable_entries_is_not_exhaustive_no_results(self):
        # One entry with no usable provider identity: it was inspected, so the
        # search was not empty, and completeness cannot be claimed.
        transport = FakeGitHubTransport()
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200,
            headers={},
            body={"items": [{}], "total_count": 1},
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.results_inspected == 1
        assert outcome.status is not AdapterStatus.NO_RESULTS, (
            "a page whose entries were all unusable was reported as an "
            "exhaustive empty search"
        )
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS

    def test_entries_beyond_the_admitted_page_allowance_are_not_processed(self):
        transport = FakeGitHubTransport()
        many = [item(f"owner/repo-{i}") for i in range(20)]
        transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
            status_code=200,
            headers={},
            body={"items": many, "total_count": 20},
        )
        adapter = wired_adapter(transport=transport, query_=query(max_results=50))
        outcome = adapter.search(query(max_results=50))
        # per_page is capped at the GitHub maximum of 10; a conforming provider
        # never returns more than the admitted page allowance.
        assert outcome.results_inspected <= 10, (
            "processed more entries than the admitted page allowance: "
            f"{outcome.results_inspected}"
        )
