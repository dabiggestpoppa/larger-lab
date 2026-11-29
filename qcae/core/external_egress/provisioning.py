"""Grant provisioning model for the external-egress authority (A-002 §5).

Standalone provisioning is operator-controlled and explicit. The trust root
is an authenticated operator/admin configuration, outside adapter-controlled
inputs, with an allowlisted authority implementation and versioned, durable
grants.

This module defines the grant record and the grant store port. The default
in-memory store supports deterministic offline tests only; it is explicitly
NOT a production trust root or durable authorization system. A durable
grant store requires a separately operator-reviewed migration/compatibility
decision (A-002 §5, §11, §12).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Optional, Protocol, runtime_checkable

from qcae.core.discovery.vocabulary import SourceClass
from qcae.core.errors import QcaeValidationError
from qcae.core.ports.external_egress import EgressSearchSurface
from qcae.core.serialization import SerializableRecord, sha256_of
from qcae.core.validation import (
    require_enum,
    require_hex_hash,
    require_identifier,
    require_non_empty_str,
    require_rfc3339_utc,
)

__all__ = [
    "Grant",
    "GrantState",
    "GrantStore",
]


class GrantState(StrEnum):
    """Grant lifecycle states.

    A grant is ISSUED at provisioning, ACTIVE once validated at admission,
    REVOKED when the operator or delegated authority revokes it, and
    EXPIRED once its validity interval has passed.
    """

    ISSUED = "ISSUED"
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"


@dataclass(frozen=True)
class Grant(SerializableRecord):
    """One versioned, durable grant covering an exact envelope.

    Provisioned by an operator or specifically delegated authority. The
    adapter, planner, worker, provider and discovered repository cannot
    self-issue or widen grants.
    """

    SCHEMA_VERSION = 1

    grant_id: str
    envelope_id: str
    envelope_digest: str
    authenticated_issuer: str
    authority_domain: str
    authenticated_acting_principal: str
    provider_id: str
    endpoint: str
    search_surface: EgressSearchSurface
    source_class: SourceClass
    authority_policy_id: str
    authority_policy_version: str
    scope: str
    budget_id: str
    issued_at: str
    valid_from: str
    expires_at: str
    state: GrantState = GrantState.ISSUED
    revoked_at: Optional[str] = None
    revocation_reason: Optional[str] = None
    durable_record_ref: Optional[str] = None
    notes: str = ""

    _COERCIONS = {
        "search_surface": lambda v: v
        if isinstance(v, EgressSearchSurface)
        else EgressSearchSurface(v),
        "source_class": lambda v: v if isinstance(v, SourceClass) else SourceClass(v),
        "state": lambda v: v if isinstance(v, GrantState) else GrantState(v),
    }

    def validate(self) -> None:
        require_identifier(self.grant_id, "grant_id")
        require_identifier(self.envelope_id, "envelope_id")
        require_hex_hash(self.envelope_digest, "envelope_digest", min_length=64)
        require_non_empty_str(self.authenticated_issuer, "authenticated_issuer")
        require_non_empty_str(self.authority_domain, "authority_domain")
        require_non_empty_str(self.authenticated_acting_principal, "authenticated_acting_principal")
        require_non_empty_str(self.provider_id, "provider_id")
        require_non_empty_str(self.endpoint, "endpoint")
        require_enum(self.search_surface, EgressSearchSurface, "search_surface")
        require_enum(self.source_class, SourceClass, "source_class")
        require_identifier(self.authority_policy_id, "authority_policy_id")
        require_non_empty_str(self.authority_policy_version, "authority_policy_version")
        require_non_empty_str(self.scope, "scope")
        require_identifier(self.budget_id, "budget_id")
        require_rfc3339_utc(self.issued_at, "issued_at")
        require_rfc3339_utc(self.valid_from, "valid_from")
        require_rfc3339_utc(self.expires_at, "expires_at")
        require_enum(self.state, GrantState, "state")
        if self.valid_from > self.expires_at:
            raise QcaeValidationError("valid_from cannot exceed expires_at")
        if self.state is GrantState.REVOKED and not self.revoked_at:
            raise QcaeValidationError("a revoked grant must record revoked_at")
        if self.revoked_at and self.state is not GrantState.REVOKED:
            raise QcaeValidationError("revoked_at is only meaningful for a REVOKED grant")
        if self.revocation_reason and self.state is not GrantState.REVOKED:
            raise QcaeValidationError("revocation_reason is only meaningful for a REVOKED grant")
        if self.durable_record_ref:
            require_identifier(self.durable_record_ref, "durable_record_ref")
        if self.notes:
            require_non_empty_str(self.notes, "notes")

    def digest(self) -> str:
        """Content digest over the canonical serialized payload."""
        return sha256_of(self.to_dict())

    def is_standing(self, now_utc: str) -> bool:
        """Return True only if the grant is active and not expired at now_utc."""
        if self.state is not GrantState.ACTIVE:
            return False
        if now_utc < self.valid_from:
            return False
        if now_utc >= self.expires_at:
            return False
        return True


@runtime_checkable
class GrantStore(Protocol):
    """Port for durable grant persistence.

    Implementations must be transactional and fail closed: an unavailable
    store means no grant can be validated, which denies external egress.
    """

    def save(self, grant: Grant) -> None:
        """Persist a grant; replace on grant_id (single writer per grant)."""
        raise NotImplementedError

    def get(self, grant_id: str) -> Optional[Grant]:
        """Return the grant by id, or None if not present."""
        raise NotImplementedError

    def find_by_envelope(
        self, envelope_id: str, envelope_digest: str
    ) -> list[Grant]:
        """Return all grants for an envelope (exact digest match preferred)."""
        raise NotImplementedError

    def revoke(self, grant_id: str, reason: str, revoked_at: str) -> None:
        """Mark a grant revoked; revocation linearizes before admission."""
        raise NotImplementedError
