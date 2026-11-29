"""P3-T02-R2B / C04 — exact decision validation and standing (A-002 §4.4/§5).

Closes F17. Every returned decision is validated at the adapter boundary
before it may reserve budget or authorize dispatch: decision type and
structure, envelope identity and digest, trusted issuer provenance, authority
domain, policy id/version, and ``issued_at < expiry <= envelope.deadline_utc``.
The standing check re-validates the exact decision against the authoritative
grant record, so a decision whose digest, expiry or scope was changed does not
become standing even though its decision ID still resolves.

Every case starts from a functioning positive control and mutates only the
property under examination. All cases are offline.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from qcae.core.discovery.lead import AdapterStatus
from qcae.core.external_egress.authority import (
    EgressDecisionError,
    validate_grant_decision,
)
from qcae.discovery.github.adapter import GitHubDiscoveryAdapter
from qcae.discovery.github.transport import FakeGitHubTransport

from qcae.tests.unit.test_a002_adversarial import (
    AUTHORITY_DOMAIN,
    AUTHORITY_POLICY_ID,
    AUTHORITY_POLICY_VERSION,
    NOW,
    TRUSTED_ISSUER,
    item,
    plan_bound_owner,
    query,
    seeded_transport,
    wired_adapter,
)
from qcae.tests.unit.test_p3_t02_r2b_i0_reproducers import MutatingAuthority


def tampered(mutate):
    """Wired adapter whose authority returns a mutated decision."""
    base = wired_adapter(transport=FakeGitHubTransport())
    transport = seeded_transport([item()])
    adapter = GitHubDiscoveryAdapter(
        transport=transport,
        authority_provider=base._authority_provider,
        baseline=base._baseline,
        plan=base._plan,
        clock=lambda: NOW,
        egress_authority=MutatingAuthority(base._egress_authority, mutate),
        budget_owner=plan_bound_owner(base._plan),
        run_id=base._run_id,
        budget_id=base._budget_id,
        acting_principal=base._acting_principal,
    )
    return adapter, transport


def repository_envelope(adapter):
    return adapter._build_envelope(
        query(),
        adapter._plan,
        adapter._plan.source_allocations[1],
        adapter._plan.budget,
        surface="repository",
    )


class TestPositiveControl:
    def test_fully_valid_decision_dispatches_once(self):
        transport = seeded_transport([item()])
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1


class TestStructuralValidation:
    def test_non_decision_object_is_refused(self):
        adapter, transport = tampered(lambda decision: {"decision": "fake"})
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is AdapterStatus.NOT_CONFIGURED

    def test_denied_outcome_is_refused(self):
        adapter, transport = tampered(
            lambda decision: replace(decision, outcome=decision.outcome.DENY)
        )
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is AdapterStatus.NOT_CONFIGURED

    def test_missing_required_field_is_refused(self):
        adapter, transport = tampered(lambda decision: replace(decision, reason=""))
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is AdapterStatus.NOT_CONFIGURED


class TestExactBinding:
    def test_changed_envelope_id_is_refused(self):
        adapter, transport = tampered(
            lambda decision: replace(decision, envelope_id="envelope-other")
        )
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is AdapterStatus.NOT_CONFIGURED

    def test_changed_envelope_digest_is_refused(self):
        adapter, transport = tampered(
            lambda decision: replace(decision, envelope_digest="a" * 64)
        )
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is AdapterStatus.NOT_CONFIGURED

    def test_untrusted_issuer_is_refused(self):
        adapter, transport = tampered(
            lambda decision: replace(decision, authenticated_issuer="id-untrusted")
        )
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is AdapterStatus.NOT_CONFIGURED

    def test_wrong_authority_domain_is_refused(self):
        adapter, transport = tampered(
            lambda decision: replace(decision, authority_domain="other-domain")
        )
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is AdapterStatus.NOT_CONFIGURED

    def test_wrong_policy_id_is_refused(self):
        adapter, transport = tampered(
            lambda decision: replace(decision, authority_policy_id="pol-other")
        )
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is AdapterStatus.NOT_CONFIGURED

    def test_wrong_policy_version_is_refused(self):
        adapter, transport = tampered(
            lambda decision: replace(
                decision, authority_policy_version="external-egress-policy-9.9"
            )
        )
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is AdapterStatus.NOT_CONFIGURED

    def test_valid_grant_cannot_authorize_a_different_envelope(self):
        # One grant for the page-1 envelope; a cursor-2 envelope is a different
        # envelope and must not be covered by it.
        transport = seeded_transport([item()])
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query(cursor="2"))
        assert len(transport.repository_calls) == 0
        assert outcome.status is not AdapterStatus.OK


class TestValidityWindow:
    def test_expiry_beyond_envelope_deadline_is_refused(self):
        adapter, transport = tampered(
            lambda decision: replace(decision, expiry="2099-01-01T00:00:00Z")
        )
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is AdapterStatus.NOT_CONFIGURED

    def test_zero_length_window_is_refused(self):
        adapter, transport = tampered(
            lambda decision: replace(decision, expiry=decision.issued_at)
        )
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0
        assert outcome.status is AdapterStatus.NOT_CONFIGURED


class TestStanding:
    def test_revocation_before_admission_denies(self):
        # Positive control.
        control_transport = seeded_transport([item()])
        control = wired_adapter(transport=control_transport)
        assert control.search(query()).status is AdapterStatus.OK
        assert len(control_transport.repository_calls) == 1

        transport = seeded_transport([item()])
        adapter = wired_adapter(transport=transport)
        adapter._egress_authority.revoke("grant-repository-001")
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 0, (
            "a revoked grant still authorized dispatch"
        )
        assert outcome.status is not AdapterStatus.OK

    def test_revocation_after_completion_is_not_retroactive(self):
        # Revocation linearizes before admission. It does not promise
        # retroactive cancellation of external activity that already happened.
        transport = seeded_transport([item()])
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.OK
        adapter._egress_authority.revoke("grant-repository-001")
        # The completed outcome is unchanged...
        assert len(outcome.leads) == 1
        assert outcome.status is AdapterStatus.OK
        # ...and a new attempt is denied.
        second = seeded_transport([item()])
        again = wired_adapter(transport=second)
        again._egress_authority.revoke("grant-repository-001")
        assert again.search(query()).status is not AdapterStatus.OK
        assert len(second.repository_calls) == 0


class TestDecisionReconstruction:
    def test_authority_rebuilds_the_exact_decision(self):
        adapter = wired_adapter(transport=FakeGitHubTransport())
        authority = adapter._egress_authority
        envelope = repository_envelope(adapter)
        decision = authority.decide(envelope)
        # The authority-issued decision always satisfies the validation law.
        authority.validate_decision(envelope, decision)
        grant = authority._store.get(decision.decision_id)
        rebuilt = authority._grant_decision(envelope, grant)
        assert rebuilt.digest() == decision.digest()
        # The decision never claims validity beyond the envelope deadline.
        assert decision.expiry <= envelope.deadline_utc

    def test_changed_decision_is_not_standing_even_with_valid_id(self):
        adapter = wired_adapter(transport=FakeGitHubTransport())
        authority = adapter._egress_authority
        envelope = repository_envelope(adapter)
        decision = authority.decide(envelope)
        assert authority.check_standing(
            envelope.envelope_id,
            decision.decision_id,
            decision_digest=decision.digest(),
            envelope=envelope,
        )
        changed = replace(decision, expiry="2026-11-29T12:04:59Z")
        assert not authority.check_standing(
            envelope.envelope_id,
            changed.decision_id,
            decision_digest=changed.digest(),
            envelope=envelope,
        )

    def test_validate_grant_decision_rejects_non_decision(self):
        adapter = wired_adapter(transport=FakeGitHubTransport())
        envelope = repository_envelope(adapter)
        with pytest.raises(EgressDecisionError):
            validate_grant_decision(
                envelope,
                "not-a-decision",
                trusted_issuer=TRUSTED_ISSUER,
                authority_domain=AUTHORITY_DOMAIN,
                authority_policy_id=AUTHORITY_POLICY_ID,
                authority_policy_version=AUTHORITY_POLICY_VERSION,
            )
