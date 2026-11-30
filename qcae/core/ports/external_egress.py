"""Provider-neutral external-egress authority port — A-002 v1.1 §4 (Option B).

Additive, provider-neutral, immutable execution contract. Introduces no new
P2 PolicyAction, touches no frozen P2 file, and changes no frozen P2
semantics. Existing P2 grants, policy actions, approval bindings and
authority behavior are preserved unchanged.

Canon laws implemented here (A-002 v1.1 §3):

1. No external transport call without a validated internal baseline and
   exact plan-authorized query.
2. No external transport call without explicit external-egress permission;
   missing, denied, stale, ambiguous or unavailable permission fails closed.
3. No permission expansion by wildcard, free-form scope, fallback, cursor
   change, provider change, retry or adapter reinstantiation.
4. No external transport call without enforceable admission for every
   applicable budget dimension.
5. Every attempted external call has attributable authorization, budget
   reservation and outcome custody.

The interface returns typed outcomes or controlled failures, never an
unbound boolean. An unconfigured implementation denies external egress.
Fake authorities are test fixtures only, not production composition defaults.

Digest domains are separated: envelope, decision and admission digests are
distinct and never interchangeable. A matching digest does not authenticate
an issuer; the decision must originate from the trusted authority or be
independently verified against its authoritative record.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Optional

from qcae.core.discovery.vocabulary import CostTier, SourceClass
from qcae.core.errors import QcaeValidationError
from qcae.core.serialization import SerializableRecord, sha256_of
import math

from qcae.core.validation import (
    require_enum,
    require_hex_hash,
    require_identifier,
    require_non_empty_str,
    require_rfc3339_utc,
)

__all__ = [
    "EgressOutcome",
    "EgressSearchSurface",
    "ExternalEgressAdmission",
    "ExternalEgressAuthority",
    "ExternalEgressDecision",
    "ExternalEgressEnvelope",
    "RunBudgetOwner",
]


class EgressOutcome(StrEnum):
    """Typed external-egress decision outcomes (A-002 §4.4).

    GRANT / DENY / REQUEST_MORE_EVIDENCE, mirroring the P2 authority
    vocabulary without adding a P2 PolicyAction.
    """

    GRANT = "GRANT"
    DENY = "DENY"
    REQUEST_MORE_EVIDENCE = "REQUEST_MORE_EVIDENCE"


class EgressSearchSurface(StrEnum):
    """The external surface an envelope authorizes (A-002 §6).

    A *surface* is the provider operation that will be dispatched. It is a
    distinct contract field from the *source class*, which names which
    discovery source the results are attributed to. One source class can span
    several surfaces (GitHub code search and repository search are different
    surfaces with different endpoints, tiers and result semantics), so
    authorization for one surface never authorizes another.
    """

    REPOSITORY_SEARCH = "REPOSITORY_SEARCH"
    CODE_SEARCH = "CODE_SEARCH"


@dataclass(frozen=True)
class ExternalEgressEnvelope(SerializableRecord):
    """One bounded query execution on one external surface (A-002 §4.1/§4.2).

    Immutable: any change of bound semantics requires a new authorization.
    The digest is the full SHA-256 of the canonical envelope, including
    schema version and record domain; the digest excludes itself from its
    input. No untrusted provider content may change the authorized
    destination, query, surface or envelope.
    """

    SCHEMA_VERSION = 1

    # -- identity -------------------------------------------------------
    envelope_id: str
    execution_id: str
    run_id: str
    budget_id: str

    # -- principal ------------------------------------------------------
    authenticated_acting_principal: str
    authority_domain: str

    # -- plan -----------------------------------------------------------
    contract_id: str
    contract_version: int
    plan_id: str
    plan_digest: str
    baseline_id: str
    baseline_digest: str
    plan_policy_version: str

    # -- query ----------------------------------------------------------
    query_id: str
    family_id: str
    atom_id: str
    semantic_concept: str
    query_digest: str

    # -- destination ----------------------------------------------------
    provider_id: str
    endpoint: str
    search_surface: EgressSearchSurface
    source_class: SourceClass

    # -- tier -----------------------------------------------------------
    requested_tier: CostTier
    effective_tier: CostTier
    minimum_required_tier: CostTier

    # -- pagination -----------------------------------------------------
    initial_cursor: str
    continuation_rule: str
    max_page_size: int
    max_page_count: int

    # -- budget ---------------------------------------------------------
    query_ceiling: int
    call_ceiling: int
    result_ceiling: int
    deadline_utc: str
    max_cost_usd: Optional[float]
    monetary_policy: str  # "capped" | "uncapped"
    source_allocation: str  # serialized share/quota policy
    quota_policy: str

    # -- freshness ------------------------------------------------------
    created_at: str
    validity_deadline: str
    authority_policy_version: str

    # -- run deadline ---------------------------------------------------
    # The immutable absolute deadline fixed once at run admission. Every
    # envelope in the run inherits it, so building a new envelope (or a new
    # adapter instance) can never extend the run. Empty means "this envelope's
    # own deadline is the run deadline".
    run_deadline_utc: str = ""

    _COERCIONS = {
        "search_surface": lambda v: v
        if isinstance(v, EgressSearchSurface)
        else EgressSearchSurface(v),
        "source_class": lambda v: v if isinstance(v, SourceClass) else SourceClass(v),
        "requested_tier": lambda v: v if isinstance(v, CostTier) else CostTier(v),
        "effective_tier": lambda v: v if isinstance(v, CostTier) else CostTier(v),
        "minimum_required_tier": lambda v: v if isinstance(v, CostTier) else CostTier(v),
    }

    def validate(self) -> None:
        require_identifier(self.envelope_id, "envelope_id")
        require_identifier(self.execution_id, "execution_id")
        require_identifier(self.run_id, "run_id")
        require_identifier(self.budget_id, "budget_id")
        require_non_empty_str(self.authenticated_acting_principal, "authenticated_acting_principal")
        require_non_empty_str(self.authority_domain, "authority_domain")
        require_identifier(self.contract_id, "contract_id")
        if not isinstance(self.contract_version, int) or isinstance(
            self.contract_version, bool
        ) or self.contract_version < 1:
            raise QcaeValidationError("contract_version must be an integer >= 1")
        require_identifier(self.plan_id, "plan_id")
        require_hex_hash(self.plan_digest, "plan_digest", min_length=64)
        require_identifier(self.baseline_id, "baseline_id")
        require_hex_hash(self.baseline_digest, "baseline_digest", min_length=64)
        require_non_empty_str(self.plan_policy_version, "plan_policy_version")
        require_identifier(self.query_id, "query_id")
        require_identifier(self.family_id, "family_id")
        require_identifier(self.atom_id, "atom_id")
        require_non_empty_str(self.semantic_concept, "semantic_concept")
        require_hex_hash(self.query_digest, "query_digest", min_length=64)
        require_non_empty_str(self.provider_id, "provider_id")
        require_non_empty_str(self.endpoint, "endpoint")
        require_enum(self.search_surface, EgressSearchSurface, "search_surface")
        require_enum(self.source_class, SourceClass, "source_class")
        require_enum(self.requested_tier, CostTier, "requested_tier")
        require_enum(self.effective_tier, CostTier, "effective_tier")
        require_enum(self.minimum_required_tier, CostTier, "minimum_required_tier")
        if self.effective_tier > self.requested_tier:
            raise QcaeValidationError(
                "effective_tier cannot exceed requested_tier: the effective tier is "
                "the most restrictive of query, plan, allocation and grant ceilings"
            )
        if self.initial_cursor and not self.initial_cursor.isdigit():
            raise QcaeValidationError(
                "initial_cursor must be a positive integer string or empty, "
                f"got {self.initial_cursor!r}"
            )
        if not isinstance(self.max_page_size, int) or isinstance(
            self.max_page_size, bool
        ) or self.max_page_size < 1:
            raise QcaeValidationError("max_page_size must be an integer >= 1")
        if not isinstance(self.max_page_count, int) or isinstance(
            self.max_page_count, bool
        ) or self.max_page_count < 1:
            raise QcaeValidationError("max_page_count must be an integer >= 1")
        for name in ("query_ceiling", "call_ceiling", "result_ceiling"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise QcaeValidationError(f"{name} must be an integer >= 1")
        require_rfc3339_utc(self.deadline_utc, "deadline_utc")
        require_rfc3339_utc(self.created_at, "created_at")
        require_rfc3339_utc(self.validity_deadline, "validity_deadline")
        if self.validity_deadline > self.deadline_utc:
            raise QcaeValidationError(
                "validity_deadline cannot exceed deadline_utc: a grant's validity "
                "interval is bounded by the envelope deadline"
            )
        if self.run_deadline_utc:
            require_rfc3339_utc(self.run_deadline_utc, "run_deadline_utc")
            if self.deadline_utc > self.run_deadline_utc:
                raise QcaeValidationError(
                    "deadline_utc cannot exceed run_deadline_utc: a new envelope "
                    "may not extend the immutable run deadline"
                )
        if self.max_cost_usd is not None:
            if not isinstance(self.max_cost_usd, (int, float)) or isinstance(
                self.max_cost_usd, bool
            ):
                raise QcaeValidationError(
                    f"max_cost_usd must be a number, got {type(self.max_cost_usd).__name__}"
                )
            if not math.isfinite(self.max_cost_usd):
                raise QcaeValidationError(
                    f"max_cost_usd must be finite, got {self.max_cost_usd!r}; "
                    "non-finite values are rejected"
                )
            if self.max_cost_usd < 0:
                raise QcaeValidationError(
                    f"max_cost_usd must be >= 0, got {self.max_cost_usd!r}"
                )
        if self.monetary_policy not in ("capped", "uncapped"):
            raise QcaeValidationError(
                "monetary_policy must be 'capped' or 'uncapped', "
                f"got {self.monetary_policy!r}"
            )
        if self.monetary_policy == "uncapped" and self.max_cost_usd is not None:
            raise QcaeValidationError(
                "an uncapped monetary policy must carry max_cost_usd=None; an "
                "uncapped policy is not a zero-cost claim"
            )
        require_non_empty_str(self.source_allocation, "source_allocation")
        require_non_empty_str(self.quota_policy, "quota_policy")
        require_non_empty_str(self.authority_policy_version, "authority_policy_version")

    def digest(self) -> str:
        """Content digest over the canonical serialized payload (A-002 §4.3)."""
        return sha256_of(self.to_dict())


@dataclass(frozen=True)
class ExternalEgressDecision(SerializableRecord):
    """A decision over the exact envelope digest (A-002 §4.4).

    A grant has a finite validity interval; expiry cannot exceed the
    envelope deadline. The grant covers only the envelope and any
    explicitly narrower limits; a narrower grant cannot be used as a wider
    one — the effective execution envelope is checked against both the
    request and the grant.
    """

    SCHEMA_VERSION = 1

    decision_id: str
    envelope_id: str
    envelope_digest: str
    outcome: EgressOutcome
    authenticated_issuer: str
    authority_domain: str
    authority_policy_id: str
    authority_policy_version: str
    issued_at: str
    expiry: str
    reason: str
    rule_ref: str
    durable_decision_record_ref: str

    _COERCIONS = {"outcome": lambda v: v if isinstance(v, EgressOutcome) else EgressOutcome(v)}

    def validate(self) -> None:
        require_identifier(self.decision_id, "decision_id")
        require_identifier(self.envelope_id, "envelope_id")
        require_hex_hash(self.envelope_digest, "envelope_digest", min_length=64)
        require_enum(self.outcome, EgressOutcome, "outcome")
        require_non_empty_str(self.authenticated_issuer, "authenticated_issuer")
        require_non_empty_str(self.authority_domain, "authority_domain")
        require_identifier(self.authority_policy_id, "authority_policy_id")
        require_non_empty_str(self.authority_policy_version, "authority_policy_version")
        require_rfc3339_utc(self.issued_at, "issued_at")
        require_rfc3339_utc(self.expiry, "expiry")
        if self.expiry <= self.issued_at:
            raise QcaeValidationError(
                "decision expiry must be after issued_at: a grant must carry a "
                "finite validity interval"
            )
        require_non_empty_str(self.reason, "reason")
        require_non_empty_str(self.rule_ref, "rule_ref")
        require_identifier(self.durable_decision_record_ref, "durable_decision_record_ref")

    def digest(self) -> str:
        """Content digest over the canonical serialized payload."""
        return sha256_of(self.to_dict())


@dataclass(frozen=True)
class ExternalEgressAdmission(SerializableRecord):
    """One page/operation reservation and authorization check, consumed once
    at dispatch (A-002 §6).

    Binds the provider, exact endpoint, search surface, source class, query
    digest, parent envelope/decision identity and digest, page/cursor,
    requested page size, reservation ID and one unique attempt ID. No
    redirects, endpoint substitutions, new query or cursor expansion are
    silently accepted, and no admission for one surface can authorize
    another.

    An admission is *consumed* exactly once, at the guarded transport
    boundary. It is never constructed only to be validated and discarded.
    """

    SCHEMA_VERSION = 1

    admission_id: str
    envelope_id: str
    decision_id: str
    envelope_digest: str
    decision_digest: str
    attempt_id: str
    provider_id: str
    endpoint: str
    search_surface: EgressSearchSurface
    source_class: SourceClass
    query_digest: str
    page_cursor: str
    page_size: int
    reservation_id: str
    created_at: str
    consumed: bool = False
    consumed_at: Optional[str] = None
    claimed: bool = False
    claimed_at: Optional[str] = None

    _COERCIONS = {
        "search_surface": lambda v: v
        if isinstance(v, EgressSearchSurface)
        else EgressSearchSurface(v),
        "source_class": lambda v: v if isinstance(v, SourceClass) else SourceClass(v),
    }

    def validate(self) -> None:
        require_identifier(self.admission_id, "admission_id")
        require_identifier(self.envelope_id, "envelope_id")
        require_identifier(self.decision_id, "decision_id")
        require_hex_hash(self.envelope_digest, "envelope_digest", min_length=64)
        require_hex_hash(self.decision_digest, "decision_digest", min_length=64)
        require_identifier(self.attempt_id, "attempt_id")
        require_non_empty_str(self.provider_id, "provider_id")
        require_non_empty_str(self.endpoint, "endpoint")
        require_enum(self.search_surface, EgressSearchSurface, "search_surface")
        require_enum(self.source_class, SourceClass, "source_class")
        require_hex_hash(self.query_digest, "query_digest", min_length=64)
        if self.page_cursor and not self.page_cursor.isdigit():
            raise QcaeValidationError(
                "page_cursor must be a positive integer string or empty, "
                f"got {self.page_cursor!r}"
            )
        if (
            not isinstance(self.page_size, int)
            or isinstance(self.page_size, bool)
            or self.page_size < 1
        ):
            raise QcaeValidationError("page_size must be an integer >= 1")
        require_identifier(self.reservation_id, "reservation_id")
        require_rfc3339_utc(self.created_at, "created_at")
        if self.consumed_at is not None:
            require_rfc3339_utc(self.consumed_at, "consumed_at")
            if self.consumed_at < self.created_at:
                raise QcaeValidationError("consumed_at cannot precede created_at")
        if not isinstance(self.consumed, bool):
            raise QcaeValidationError("consumed must be a bool")
        if self.consumed and self.consumed_at is None:
            raise QcaeValidationError(
                "a consumed admission must record consumed_at"
            )
        if self.consumed_at is not None and not self.consumed:
            raise QcaeValidationError(
                "consumed_at is only meaningful for a consumed admission"
            )
        if not isinstance(self.claimed, bool):
            raise QcaeValidationError("claimed must be a bool")
        if self.claimed_at is not None:
            require_rfc3339_utc(self.claimed_at, "claimed_at")
            if self.claimed_at < self.created_at:
                raise QcaeValidationError("claimed_at cannot precede created_at")
        if self.claimed and self.claimed_at is None:
            raise QcaeValidationError("a claimed admission must record claimed_at")
        if self.claimed_at is not None and not self.claimed:
            raise QcaeValidationError(
                "claimed_at is only meaningful for a claimed admission"
            )
        if self.claimed and not self.consumed:
            raise QcaeValidationError("a claimed admission must be consumed first")

    def digest(self) -> str:
        """Content digest over the canonical serialized payload."""
        return sha256_of(self.to_dict())

    def consume(self, consumed_at: str) -> "ExternalEgressAdmission":
        """Return the consumed form of this admission.

        Consumption is exactly once: re-consuming an already consumed
        admission raises, so a page admission can never authorize two
        dispatches (A-002 §6/A06).
        """
        if self.consumed:
            raise QcaeValidationError(
                f"admission {self.admission_id} is already consumed"
            )
        require_rfc3339_utc(consumed_at, "consumed_at")
        consumed = replace(self, consumed=True, consumed_at=consumed_at)
        consumed.validate()
        return consumed

    def authorizes(
        self,
        *,
        envelope: "ExternalEgressEnvelope",
        decision: "ExternalEgressDecision",
    ) -> bool:
        """Return True only if this admission admits the exact operation.

        Every identity the transport call depends on is compared: provider,
        endpoint, search surface, source class, query digest, envelope
        identity and digest, decision identity and digest. A repository
        admission therefore cannot authorize code transport and a decision
        with a changed digest admits nothing.
        """
        return (
            self.provider_id == envelope.provider_id
            and self.endpoint == envelope.endpoint
            and self.search_surface is envelope.search_surface
            and self.source_class is envelope.source_class
            and self.query_digest == envelope.query_digest
            and self.envelope_id == envelope.envelope_id
            and self.envelope_digest == envelope.digest()
            and self.decision_id == decision.decision_id
            and self.decision_digest == decision.digest()
        )


class ExternalEgressAuthority(ABC):
    """Port for trusted external-egress decisions (A-002 §5).

    Implementations: additive standalone provisioning (P3) and, in the
    future, an OCE implementation satisfying the same port without changing
    discovery semantics. QCAE core depends only on this Protocol.

    An unconfigured implementation denies external egress: ``decide`` must
    return DENY (never GRANT) when no trusted grant exists for the exact
    envelope. A structural record or matching digest does not authenticate
    an issuer; the decision must originate from the trusted authority or be
    independently verified against its authoritative record.
    """

    @abstractmethod
    def decide(self, envelope: ExternalEgressEnvelope) -> ExternalEgressDecision:
        """Return an external-egress decision for the exact envelope.

        Must not raise for denials. Verifies exact envelope binding,
        trusted issuer, current policy version, expiry, revocation, scope
        and budget identity, and replay standing. Missing or contradictory
        data is a refusal (DENY).
        """
        raise NotImplementedError

    @abstractmethod
    def validate_decision(
        self, envelope: ExternalEgressEnvelope, decision
    ) -> None:
        """Validate the returned decision before it may authorize transport.

        Must raise unless the decision is a structurally valid GRANT that
        binds exactly this envelope (identity and digest), the trusted issuer,
        the authority domain, the current policy id/version, and an issuance
        window ``issued_at < expiry <= envelope.deadline_utc``.

        Concrete authorities must implement this. An authority that cannot
        prove the exact decision fails closed; the adapter refuses to dispatch.
        """
        raise NotImplementedError

    def check_standing(
        self,
        envelope_id: str,
        decision_id: str,
        *,
        decision_digest: str = "",
        envelope: Optional[ExternalEgressEnvelope] = None,
    ) -> bool:
        """Return True only if the decision is currently standing (not
        expired or revoked) at the authoritative source.

        No stale cached grant is sufficient. An unavailable revocation
        source fails closed (returns False).

        ``decision_digest`` is the digest of the exact decision the caller
        received and ``envelope`` is the exact envelope it authorizes; when
        supplied, the authority must re-validate that exact decision against
        the authoritative record (a changed digest, expiry, scope or policy
        is not standing) and reject a grant bound to a different envelope.
        """
        raise NotImplementedError

    @abstractmethod
    def revoke(self, decision_id: str) -> None:
        """Revoke a decision; revocation linearizes before admission."""
        raise NotImplementedError


class RunBudgetOwner(ABC):
    """Shared run-level budget owner — reservation, dispatch and settlement
    (A-002 §7).

    All configured discovery sources draw from the same run-level budget
    owner, keyed by run and plan identity. No adapter instance, fallback,
    retry or restart can replenish it.
    """

    class State(StrEnum):
        RESERVED = "RESERVED"
        DISPATCHED = "DISPATCHED"
        SETTLED = "SETTLED"
        CANCELLED = "CANCELLED"
        UNRESOLVED = "UNRESOLVED"

    @abstractmethod
    def deadline_utc(self) -> Optional[str]:
        """Return the immutable absolute run deadline.

        Fixed once at run admission. ``None`` means no wall-clock meter is
        configured, which is an unavailable deadline meter: callers must
        refuse dispatch rather than invent a deadline.
        """
        raise NotImplementedError

    @abstractmethod
    def remaining_seconds(self) -> Optional[float]:
        """Return monotonic seconds remaining before the run deadline.

        Negative once exhausted. Every adapter, query, surface, retry, page
        and reinstantiated adapter in the run observes this same value.
        """
        raise NotImplementedError

    @abstractmethod
    def reserve(
        self,
        run_id: str,
        budget_id: str,
        quantities: dict,
        *,
        plan_id: Optional[str] = None,
        source_class: Optional[str] = None,
        execution_id: Optional[str] = None,
        attempt_id: Optional[str] = None,
    ) -> str:
        """Atomically reserve budget capacity for one exact execution attempt.

        The normative identity contract: a reservation belongs to one run
        (``run_id``), one immutable plan and budget identity
        (``plan_id``/``budget_id``), one source class, one admitted logical
        execution (``execution_id``) and one attempt (``attempt_id``).
        Identity is part of the reservation, not a comment beside it:

        * a caller-selected ``budget_id``/``plan_id`` that does not match the
          bound run is refused, never silently retargeted;
        * a repeated ``attempt_id`` in the same run is refused instead of
          creating another independent dispatch reservation;
        * ``quantities`` is a mapping of budget dimension name to amount in
          that dimension's exact unit; non-finite amounts are refused.

        Transactional compare-and-reserve: spent + outstanding reservations
        + new reservation must be within both the run ceilings and the
        per-source quota, for every applicable dimension. Concurrent callers
        cannot double spend. Returns a reservation ID.
        """
        raise NotImplementedError

    @abstractmethod
    def dispatch(self, reservation_id: str, attempt_id: str) -> str:
        """Mark a reservation dispatched and record the attempt.

        Consumes one-use dispatch admission atomically immediately before
        invoking transport. Returns a dispatch ID. An exception, timeout or
        HTTP failure after dispatch still spends a call.
        """
        raise NotImplementedError

    @abstractmethod
    def settle(self, dispatch_id: str, outcome: str, actual_quantities: dict) -> str:
        """Settle a dispatch and attribute the actual outcome.

        On successful settlement, return only provably unused reserved
        capacity; preserve actual spend. A crash after dispatch with
        unknown outcome must conservatively retain the reservation as spent
        or in an explicit UNRESOLVED state that blocks re-use.
        """
        raise NotImplementedError

    @abstractmethod
    def cancel(self, reservation_id: str, reason: str) -> str:
        """Cancel a reservation only when dispatch is provably absent.

        RESERVED -> CANCELLED only with proof dispatch did not occur.
        """
        raise NotImplementedError

    @abstractmethod
    def standing(self, reservation_id: str) -> State:
        """Return the current reservation state."""
        raise NotImplementedError