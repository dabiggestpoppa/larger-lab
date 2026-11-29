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

from qcae.core.errors import QcaeValidationError
from qcae.core.ports.external_egress import (
    EgressOutcome,
    ExternalEgressAuthority,
    ExternalEgressDecision,
    ExternalEgressEnvelope,
)
from qcae.core.serialization import sha256_of
from qcae.core.validation import require_rfc3339_utc
from qcae.core.external_egress.provisioning import Grant, GrantState, GrantStore


class EgressDecisionError(QcaeValidationError):
    """A returned decision does not authorize the exact envelope."""


#: Decision fields that must be present and non-empty for a GRANT to be
#: structurally valid. A missing field is a refusal, never a default.
_REQUIRED_DECISION_FIELDS = (
    "decision_id",
    "envelope_id",
    "envelope_digest",
    "authenticated_issuer",
    "authority_domain",
    "authority_policy_id",
    "authority_policy_version",
    "issued_at",
    "expiry",
    "reason",
    "rule_ref",
)


def validate_grant_decision(
    envelope: ExternalEgressEnvelope,
    decision,
    *,
    trusted_issuer: str,
    authority_domain: str,
    authority_policy_id: str,
    authority_policy_version: str,
) -> None:
    """Raise :class:`EgressDecisionError` unless this decision authorizes
    exactly this envelope under the configured authority policy.

    Every check is exact: decision type and structure, envelope identity and
    digest, trusted issuer provenance, authority domain, policy id/version,
    and the issuance window ``issued_at < expiry <= envelope.deadline_utc``.
    A valid GRANT record cannot authorize a different envelope, and a
    decision whose digest, scope or expiry was changed cannot authorize this
    one.
    """
    if not isinstance(decision, ExternalEgressDecision):
        raise EgressDecisionError(
            "authority returned " + type(decision).__name__ + ", not a decision"
        )
    if decision.outcome is not EgressOutcome.GRANT:
        raise EgressDecisionError(
            "decision outcome " + str(decision.outcome) + " is not GRANT"
        )
    for name in _REQUIRED_DECISION_FIELDS:
        value = getattr(decision, name, None)
        if not isinstance(value, str) or not value.strip():
            raise EgressDecisionError(
                "decision is missing required field " + repr(name)
            )
    if decision.envelope_id != envelope.envelope_id:
        raise EgressDecisionError(
            "decision envelopes " + decision.envelope_id + " != " + envelope.envelope_id
        )
    if decision.envelope_digest != envelope.digest():
        raise EgressDecisionError("decision does not bind this exact envelope digest")
    if decision.authenticated_issuer != trusted_issuer:
        raise EgressDecisionError(
            "decision issuer " + decision.authenticated_issuer + " is not trusted"
        )
    if decision.authority_domain != authority_domain:
        raise EgressDecisionError(
            "decision authority domain "
            + decision.authority_domain
            + " != "
            + authority_domain
        )
    if decision.authority_policy_id != authority_policy_id:
        raise EgressDecisionError("decision authority policy id mismatch")
    if decision.authority_policy_version != authority_policy_version:
        raise EgressDecisionError("decision authority policy version mismatch")
    for field_name in ("issued_at", "expiry"):
        try:
            require_rfc3339_utc(getattr(decision, field_name), field_name)
        except QcaeValidationError as exc:
            raise EgressDecisionError(
                "decision " + field_name + " is not RFC3339 UTC: " + str(exc)
            )
    try:
        require_rfc3339_utc(envelope.deadline_utc, "envelope.deadline_utc")
    except QcaeValidationError as exc:
        raise EgressDecisionError(
            "envelope deadline is not RFC3339 UTC: " + str(exc)
        )
    if not decision.issued_at < decision.expiry:
        raise EgressDecisionError(
            "decision issued_at "
            + decision.issued_at
            + " is not before expiry "
            + decision.expiry
        )
    if decision.expiry > envelope.deadline_utc:
        raise EgressDecisionError(
            "decision expiry "
            + decision.expiry
            + " exceeds the envelope deadline "
            + envelope.deadline_utc
        )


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
        witness=None,
    ) -> None:
        # Optional shared execution witness (T01): the authority records its
        # own decide/validate/standing events into the run's single recorder.
        self._witness = witness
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

        The decision binds the exact envelope digest, the trusted issuer,
        the authority policy id/version and the authoritative grant record.
        A grant matches only when every binding (principal, domain,
        provider, endpoint, surface, scope, budget) and the envelope digest
        are identical, the grant is standing, and its issuer is the trusted
        issuer. A matching digest alone is never sufficient.
        """
        decision_id = "egrdec-" + sha256_of(envelope.digest())[:16]
        now = self._clock()
        from qcae.core.external_egress.witness import record as _record

        _record(
            self._witness,
            "authority",
            "envelope_authorized",
            envelope_id=envelope.envelope_id,
            envelope_digest=envelope.digest(),
            surface=envelope.search_surface.value,
            run_id=envelope.execution_id,
        )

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
            # The authenticated issuer on the grant must be the trusted
            # issuer; a caller-provided string is not authentication.
            if grant.authenticated_issuer != self._trusted_issuer:
                continue
            # The grant must be issued under the authority's current policy.
            if grant.authority_policy_id != self._authority_policy_id:
                continue
            if grant.authority_policy_version != self._authority_policy_version:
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
            if grant.source_class != envelope.source_class:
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

        return self._grant_decision(envelope, matching)

    def _grant_decision(
        self, envelope: ExternalEgressEnvelope, grant: Grant
    ) -> ExternalEgressDecision:
        """The canonical GRANT decision for this exact envelope and grant.

        Fully determined by the authoritative grant record and the envelope,
        so ``check_standing`` can rebuild it and compare digests: a decision
        whose envelope digest, issuer, policy, expiry or scope was changed is
        not the decision this grant issued. The validity window is the
        grant's, clamped to the envelope deadline — a decision never claims
        authority beyond the execution window it authorizes.
        """
        expiry = grant.expires_at
        deadline = envelope.deadline_utc
        if deadline and expiry > deadline:
            expiry = deadline
        return ExternalEgressDecision(
            decision_id=grant.grant_id,
            envelope_id=envelope.envelope_id,
            envelope_digest=envelope.digest(),
            outcome=EgressOutcome.GRANT,
            authenticated_issuer=grant.authenticated_issuer,
            authority_domain=grant.authority_domain,
            authority_policy_id=grant.authority_policy_id,
            authority_policy_version=grant.authority_policy_version,
            # ``valid_from`` is the instant this authorization became
            # effective; the decision's issuance window is that window, never
            # a window that predates or outlives the envelope.
            issued_at=grant.valid_from,
            expiry=expiry,
            reason=grant.notes or "grant covers this exact envelope",
            rule_ref=grant.grant_id,
            durable_decision_record_ref=grant.durable_record_ref or "",
        )

    def validate_decision(
        self, envelope: ExternalEgressEnvelope, decision
    ) -> None:
        """Validate the exact decision against this authority's policy."""
        validate_grant_decision(
            envelope,
            decision,
            trusted_issuer=self._trusted_issuer or "",
            authority_domain=self._authority_domain,
            authority_policy_id=self._authority_policy_id,
            authority_policy_version=self._authority_policy_version,
        )
        from qcae.core.external_egress.witness import record as _record

        _record(
            self._witness,
            "authority",
            "decision_validated",
            envelope_id=envelope.envelope_id,
            decision_id=getattr(decision, "decision_id", ""),
            decision_digest=decision.digest(),
            issued_at=decision.issued_at,
            expiry=decision.expiry,
            envelope_deadline=envelope.deadline_utc,
        )

    def check_standing(
        self,
        envelope_id: str,
        decision_id: str,
        *,
        decision_digest: str = "",
        envelope: Optional[ExternalEgressEnvelope] = None,
    ) -> bool:
        """Return True only if the decision is currently standing.

        Standing is bound to the exact issued decision (the grant that
        issued it), the exact envelope and the authoritative grant record:
        the grant must be ACTIVE, within its finite validity interval,
        under the current authority policy version, and the sole standing
        grant for that envelope/digest. An unrelated decision ID, a
        revoked or expired decision, a changed policy version, an
        unavailable store, or ambiguous duplicate active grants all fail
        closed (False).

        When the caller supplies the exact envelope and the digest of the
        decision it received, the authority rebuilds the decision from the
        authoritative grant and requires an identical digest: a decision
        whose digest, expiry, scope or policy was changed is not standing
        even though its decision ID still resolves.
        """
        if not self._is_configured():
            return False
        try:
            grant = self._store.get(decision_id)
        except Exception:
            # An unavailable revocation source fails closed.
            return False
        if grant is None:
            return False
        if grant.envelope_id != envelope_id:
            return False
        if grant.authority_policy_version != self._authority_policy_version:
            return False
        if envelope is not None:
            if envelope.envelope_id != envelope_id:
                return False
            if grant.envelope_digest != envelope.digest():
                return False
        if decision_digest:
            if envelope is None:
                return False
            expected = self._grant_decision(envelope, grant)
            if expected.digest() != decision_digest:
                return False
        from qcae.core.external_egress.witness import record as _record

        _record(
            self._witness,
            "authority",
            "standing_verified",
            envelope_id=envelope_id,
            decision_id=decision_id,
            decision_digest=decision_digest,
        )
        now = self._clock()
        if not grant.is_standing(now):
            return False
        # Fail closed on duplicate or ambiguous active grants covering the
        # same envelope and digest: authorization must be unambiguous.
        try:
            siblings = self._store.find_by_envelope(envelope_id, "")
        except Exception:
            return False
        standing_siblings = [
            g
            for g in siblings
            if g.grant_id != decision_id
            and g.envelope_digest == grant.envelope_digest
            and g.authority_policy_version == self._authority_policy_version
            and g.is_standing(now)
        ]
        if standing_siblings:
            return False
        return True

    def revoke(self, decision_id: str) -> None:
        """Revoke a decision; revocation linearizes before admission.

        Revokes the grant that issued the decision (rule_ref == grant_id at
        GRANT). A failed revocation is not silently reported as successful:
        an unknown decision or an unavailable store propagates the error so
        callers cannot mistake silence for success. Admissions re-check
        standing, so a revoked grant can never validate a stale decision.
        """
        if not self._is_configured():
            return
        self._store.revoke(
            decision_id, "revoked by external-egress authority", self._clock()
        )


class InMemoryGrantStore(GrantStore):
    """In-memory grant store for deterministic offline tests.

    EXPLICITLY NOT a production trust root or durable authorization system.
    State vanishes on restart and cannot be presented as durable accounting.
    Use only for tests and offline qualification.

    The grant record is the single authoritative source: ``_by_envelope`` is
    rebuilt from ``_grants`` on every mutation so revocation is visible
    through every lookup path (no stale index).
    """

    def __init__(self) -> None:
        self._grants: dict[str, Grant] = {}
        self._by_envelope: dict[str, list[Grant]] = {}

    def _rebuild_index(self) -> None:
        self._by_envelope = {}
        for grant in self._grants.values():
            self._by_envelope.setdefault(grant.envelope_id, []).append(grant)

    def save(self, grant: Grant) -> None:
        grant.validate()
        self._grants[grant.grant_id] = grant
        self._rebuild_index()

    def get(self, grant_id: str) -> Optional[Grant]:
        return self._grants.get(grant_id)

    def find_by_envelope(self, envelope_id: str, envelope_digest: str) -> list[Grant]:
        return list(self._by_envelope.get(envelope_id, []))

    def revoke(self, grant_id: str, reason: str, revoked_at: str) -> None:
        grant = self._grants.get(grant_id)
        if grant is None:
            raise KeyError(f"no grant {grant_id!r} to revoke")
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
        self._rebuild_index()
