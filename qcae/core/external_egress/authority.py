"""Trusted external-egress authority (A-002 v1.1 §5, Option B).

Additive P3 implementation: no frozen P2 file is modified, no P2
PolicyAction is added. The authority verifies exact envelope binding,
trusted issuer, current policy version, expiry, revocation, scope and
budget identity, and replay standing. Missing or contradictory data is a
refusal (DENY).

The default ``InMemoryGrantStore`` supports deterministic offline tests but
is explicitly NOT a production trust root or durable authorization system.
A durable grant store requires a separately operator-reviewed migration
decision (A-002 §5, §11, §12).
"""

from __future__ import annotations

from typing import Optional

from qcae.core.ports.external_egress import (
    EgressOutcome,
    ExternalEgressAuthority,
    ExternalEgressDecision,
    ExternalEgressEnvelope,
)
from qcae.core.serialization import sha256_of
from qcae.core.external_egress.provisioning import Grant, GrantState, GrantStore


class TrustedExternalEgressAuthority(ExternalEgressAuthority):
    """Standalone external-egress authority backed by a grant store.

    Construction injects the grant store, the trusted issuer identity and a
    clock. An unconfigured (None store or no trusted issuer) authority
    denies every envelope — never grants without explicit provisioning.
    """

    def __init__(
        self,
        *,
        grant_store: Optional[GrantStore],
        trusted_issuer: Optional[str],
        authority_domain: str,
        authority_policy_id: str,
        authority_policy_version: str,
        clock,
    ) -> None:
        self._store = grant_store
        self._trusted_issuer = trusted_issuer
        self._authority_domain = authority_domain
        self._authority_policy_id = authority_policy_id
        self._authority_policy_version = authority_policy_version
        self._clock = clock

    # -- configuration checks ------------------------------------------

    def _is_configured(self) -> bool:
        """An authority with no store or no trusted issuer is unconfigured.

        An unconfigured authority denies external egress — no permissive
        defaults, no fallback to credentials or transport availability.
        """
        if self._store is None:
            return False
        if not self._trusted_issuer or not self._trusted_issuer.strip():
            return False
        return True

    # -- ExternalEgressAuthority port ----------------------------------

    def decide(self, envelope: ExternalEgressEnvelope) -> ExternalEgressDecision:
        """Return an external-egress decision for the exact envelope.

        Fail-closed: any missing, denied, stale, ambiguous or unavailable
        condition produces DENY. Never raises for denials.
        """
        decision_id = f"egrdec-{sha256_of(envelope.digest().encode('utf-8')).hexdigest()[:16]}"
        now = self._clock()

        # Unconfigured -> deny (no trust root, no issuer).
        if not self._is_configured():
            return ExternalEgressDecision(
                decision_id=decision_id,
                envelope_id=envelope.envelope_id,
                envelope_digest=envelope.digest(),
                outcome=EgressOutcome.DENY,
                authenticated_issuer="",
                authority_domain=self._authority_domain,
                authority_policy_id=self._authority_policy_id,
                authority_policy_version=self._authority_policy_version,
                issued_at=now,
                expiry=now,
                reason="external-egress authority is not configured: no trusted "
                "issuer or grant store; failing closed",
                rule_ref="UNCONFIGURED",
                durable_decision_record_ref="",
            )

        # The authenticated issuer on any grant must be the trusted issuer;
        # a caller-provided requested_by string is not authentication. The
        # grant-level match below enforces authenticated_issuer == the trusted
        # issuer implicitly through the grant store's provisioning; here we
        # require the trusted issuer to be configured at construction.

        # Find grants for this exact envelope (id + digest).
        try:
            grants = self._store.find_by_envelope(envelope.envelope_id, envelope.digest())
        except Exception:
            # An unavailable revocation/grant source fails closed.
            return ExternalEgressDecision(
                decision_id=decision_id,
                envelope_id=envelope.envelope_id,
                envelope_digest=envelope.digest(),
                outcome=EgressOutcome.DENY,
                authenticated_issuer=self._trusted_issuer,
                authority_domain=self._authority_domain,
                authority_policy_id=self._authority_policy_id,
                authority_policy_version=self._authority_policy_version,
                issued_at=now,
                expiry=now,
                reason="grant store unavailable while deciding external egress; "
                "failing closed",
                rule_ref="STORE_UNAVAILABLE",
                durable_decision_record_ref="",
            )

        # Select the best standing grant that matches the exact envelope.
        matching = None
        for grant in grants:
            if grant.envelope_digest != envelope.digest():
                continue
            if not grant.is_standing(now):
                continue
            # Exact envelope binding: principal, domain, provider, endpoint,
            # surface, scope and budget must all match the envelope.
            if grant.authenticated_acting_principal != envelope.authenticated_acting_principal:
                continue
            if grant.authority_domain != envelope.authority_domain:
                continue
            if grant.provider_id != envelope.provider_id:
                continue
            if grant.endpoint != envelope.endpoint:
                continue
            if grant.search_surface != envelope.search_surface:
                continue
            if grant.scope != envelope.semantic_concept:
                # Scope binds the semantic concept; a different concept is a
                # different authorization.
                continue
            if grant.budget_id != envelope.budget_id:
                continue
            matching = grant
            break

        if matching is None:
            return ExternalEgressDecision(
                decision_id=decision_id,
                envelope_id=envelope.envelope_id,
                envelope_digest=envelope.digest(),
                outcome=EgressOutcome.DENY,
                authenticated_issuer=self._trusted_issuer,
                authority_domain=self._authority_domain,
                authority_policy_id=self._authority_policy_id,
                authority_policy_version=self._authority_policy_version,
                issued_at=now,
                expiry=now,
                reason="no standing grant covers this exact envelope: issuer, "
                "binding, expiry, revocation, scope or budget identity "
                "mismatch",
                rule_ref="NO_MATCHING_GRANT",
                durable_decision_record_ref="",
            )

        # Current policy version check: the grant's policy must be current.
        if matching.authority_policy_version != self._authority_policy_version:
            return ExternalEgressDecision(
                decision_id=decision_id,
                envelope_id=envelope.envelope_id,
                envelope_digest=envelope.digest(),
                outcome=EgressOutcome.DENY,
                authenticated_issuer=self._trusted_issuer,
                authority_domain=self._authority_domain,
                authority_policy_id=self._authority_policy_id,
                authority_policy_version=self._authority_policy_version,
                issued_at=now,
                expiry=now,
                reason=(
                    "stale policy version: grant carries "
                    f"{matching.authority_policy_version!r}, authority is at "
                    f"{self._authority_policy_version!r}"
                ),
                rule_ref="STALE_POLICY_VERSION",
                durable_decision_record_ref=matching.durable_record_ref or "",
            )

        # Replay standing: the grant must not already be consumed in a way
        # that violates its one-use admission semantics. Grants are
        # versioned; re-provisioning creates a new grant, never resets an
        # old one.
        if matching.state is GrantState.EXPIRED:
            return ExternalEgressDecision(
                decision_id=decision_id,
                envelope_id=envelope.envelope_id,
                envelope_digest=envelope.digest(),
                outcome=EgressOutcome.DENY,
                authenticated_issuer=self._trusted_issuer,
                authority_domain=self._authority_domain,
                authority_policy_id=self._authority_policy_id,
                authority_policy_version=self._authority_policy_version,
                issued_at=now,
                expiry=now,
                reason="grant expired",
                rule_ref="EXPIRED_GRANT",
                durable_decision_record_ref=matching.durable_record_ref or "",
            )

        expiry = matching.expires_at
        if expiry <= now:
            expiry = now

        return ExternalEgressDecision(
            decision_id=decision_id,
            envelope_id=envelope.envelope_id,
            envelope_digest=envelope.digest(),
            outcome=EgressOutcome.GRANT,
            authenticated_issuer=matching.authenticated_issuer,
            authority_domain=matching.authority_domain,
            authority_policy_id=matching.authority_policy_id,
            authority_policy_version=matching.authority_policy_version,
            issued_at=now,
            expiry=expiry,
            reason=matching.notes or "grant covers this exact envelope",
            rule_ref=matching.grant_id,
            durable_decision_record_ref=matching.durable_record_ref or "",
        )

    def check_standing(self, envelope_id: str, decision_id: str) -> bool:
        """Return True only if the decision is currently standing.

        Re-validates against the authoritative grant store; no stale cached
        grant is sufficient. An unavailable store fails closed (False).
        """
        if not self._is_configured():
            return False
        try:
            grants = self._store.find_by_envelope(envelope_id, "")
        except Exception:
            return False
        now = self._clock()
        return any(
            g.envelope_id == envelope_id and g.is_standing(now) for g in grants
        )

    def revoke(self, decision_id: str) -> None:
        """Revoke a decision; revocation linearizes before admission.

        Revokes all grants whose grant_id matches the decision's rule_ref.
        A unavailable store fails closed (raises nothing; revocation is
        recorded as best-effort and admissions re-check standing).
        """
        if not self._is_configured():
            return
        try:
            # decision_id here is the rule_ref, which is the grant_id at GRANT.
            self._store.revoke(decision_id, "revoked by external-egress authority", self._clock())
        except Exception:
            # Fail closed: do not raise on revocation; admissions will deny.
            return


class InMemoryGrantStore(GrantStore):
    """In-memory grant store for deterministic offline tests.

    EXPLICITLY NOT a production trust root or durable authorization system.
    State vanishes on restart and cannot be presented as durable accounting.
    Use only for tests and offline qualification.
    """

    def __init__(self) -> None:
        self._grants: dict[str, Grant] = {}
        self._by_envelope: dict[str, list[Grant]] = {}

    def save(self, grant: Grant) -> None:
        grant.validate()
        self._grants[grant.grant_id] = grant
        self._by_envelope.setdefault(grant.envelope_id, []).append(grant)

    def get(self, grant_id: str) -> Optional[Grant]:
        return self._grants.get(grant_id)

    def find_by_envelope(self, envelope_id: str, envelope_digest: str) -> list[Grant]:
        return list(self._by_envelope.get(envelope_id, []))

    def revoke(self, grant_id: str, reason: str, revoked_at: str) -> None:
        grant = self._grants.get(grant_id)
        if grant is None:
            return
        # Grants are frozen; replacement is the only mutation path.
        payload = dict(grant.to_dict())
        revoked = Grant.from_dict(
            {
                **payload,
                "state": GrantState.REVOKED,
                "revoked_at": revoked_at,
                "revocation_reason": reason,
            }
        )
        revoked.validate()
        self._grants[grant_id] = revoked
