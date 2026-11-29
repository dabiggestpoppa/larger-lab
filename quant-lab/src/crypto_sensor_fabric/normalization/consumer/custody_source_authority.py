"""WAVE 3 CANDIDATE - ``OPERATOR_CUSTODY_SOURCE_AUTHORITY_RECORD_V1``.

``ApprovalManifest`` approves a registry ARTIFACT and its evidence blobs; it
carries no record type that names a custody SOURCE (store, operating entity,
record kinds, providers) as operator-authorized.  Artifact approval is not source
authorization, and ``derive_custody_authority`` therefore returns
``INTEGRATION_REQUIRED`` naming the missing contract.

This module is the CANDIDATE record shape and its checker, not an authorization:

* the source record is operator-authored and bound to the manifest root by
  ``manifest_sha256``;
* every grant is enumerated (record kinds, providers, validity window) with no
  wildcard;
* :data:`ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS` is EMPTY, so a record that
  parses and binds is still reported ``INTEGRATION_REQUIRED``.  Admission is the
  operator signing and publishing a record, which engineering cannot synthesize
  through a flag, an environment variable or a test seam.

Consequence, stated plainly: **the shipped build still cannot return
``AUTHORIZED``.**  The negative branches are measured; the positive branch is
mechanism-only until an operator record exists.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from enum import Enum

from pydantic import ConfigDict, Field, field_validator, model_validator

from ...contracts.base import coerce_utc
from ..models import NormalizationModelBase, OpaqueIdentifier
from .custody_authority import SUPPORTED_RECORD_KINDS
from .models import CustodyAuthorityBasis, KnowledgeCutoffInstant

__all__ = [
    "ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS",
    "CustodySourceAuthorityRecord",
    "CustodySourceAuthorityRecordSet",
    "CustodySourceAuthorityRefusal",
    "CustodySourceAuthorityVerdict",
    "OPERATOR_CUSTODY_SOURCE_AUTHORITY_VERSION",
    "authorize_custody_source",
]

OPERATOR_CUSTODY_SOURCE_AUTHORITY_VERSION = (
    "b5-operator-custody-source-authority-1"
)

#: Digests of operator-issued source records this build may rely on.  EMPTY:
#: no engineering artefact can admit a source the operator has not signed.
ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS: frozenset[str] = frozenset()


class CustodySourceAuthorityRefusal(str, Enum):
    UNLISTED_SOURCE = "UNLISTED_SOURCE"
    MANIFEST_ROOT_MISMATCH = "MANIFEST_ROOT_MISMATCH"
    RECORD_KIND_NOT_GRANTED = "RECORD_KIND_NOT_GRANTED"
    PROVIDER_NOT_GRANTED = "PROVIDER_NOT_GRANTED"
    STORE_MISMATCH = "STORE_MISMATCH"
    OPERATING_ENTITY_MISMATCH = "OPERATING_ENTITY_MISMATCH"
    AMBIGUOUS_SOURCE_RECORD = "AMBIGUOUS_SOURCE_RECORD"
    REVOKED = "REVOKED"
    NOT_YET_VALID = "NOT_YET_VALID"
    EXPIRED = "EXPIRED"
    IDENTITY_DIGEST_MISMATCH = "IDENTITY_DIGEST_MISMATCH"


class CustodySourceAuthorityRecord(NormalizationModelBase):
    """One operator-signed custody-source grant, bound to one manifest root."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: OpaqueIdentifier = OPERATOR_CUSTODY_SOURCE_AUTHORITY_VERSION
    source_id: OpaqueIdentifier
    store_id: OpaqueIdentifier
    operating_entity: OpaqueIdentifier
    record_kinds: tuple[OpaqueIdentifier, ...] = Field(min_length=1)
    providers: tuple[OpaqueIdentifier, ...] = Field(min_length=1)
    valid_from: datetime
    valid_until: datetime | None = None
    manifest_sha256: OpaqueIdentifier
    issued_by: OpaqueIdentifier
    revoked: bool = False

    @field_validator("valid_from", "valid_until")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        return coerce_utc(value) if value is not None else None

    @model_validator(mode="after")
    def _grant_laws(self) -> CustodySourceAuthorityRecord:
        if self.schema_version != OPERATOR_CUSTODY_SOURCE_AUTHORITY_VERSION:
            raise ValueError(
                "schema_version must be "
                f"{OPERATOR_CUSTODY_SOURCE_AUTHORITY_VERSION}; an unknown "
                "authority version is not a grant"
            )
        if len(set(self.record_kinds)) != len(self.record_kinds):
            raise ValueError("record_kinds contains duplicates")
        if len(set(self.providers)) != len(self.providers):
            raise ValueError("providers contains duplicates")
        unknown = set(self.record_kinds) - set(SUPPORTED_RECORD_KINDS)
        if unknown:
            raise ValueError(
                f"record_kinds {sorted(unknown)} are outside the supported kinds; "
                "a wildcard or invented kind is not a grant"
            )
        if self.valid_until is not None and self.valid_until < self.valid_from:
            raise ValueError("valid_until must be >= valid_from")
        return self

    def digest(self) -> str:
        """Canonical digest of the record, as the operator issued it."""
        return hashlib.sha256(self.model_dump_json().encode("utf-8")).hexdigest()


class CustodySourceAuthorityRecordSet(NormalizationModelBase):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: OpaqueIdentifier = OPERATOR_CUSTODY_SOURCE_AUTHORITY_VERSION
    records: tuple[CustodySourceAuthorityRecord, ...] = ()

    def for_source(self, source_id: str) -> tuple[CustodySourceAuthorityRecord, ...]:
        return tuple(record for record in self.records if record.source_id == source_id)


class CustodySourceAuthorityVerdict(NormalizationModelBase):
    """The derivation plus the grant it was measured against, if any."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    basis: CustodyAuthorityBasis
    detail: str = Field(max_length=400)
    refusal: CustodySourceAuthorityRefusal | None = None
    source_record_digest: str | None = None


def authorize_custody_source(
    *,
    records: CustodySourceAuthorityRecordSet,
    manifest_sha256: str,
    source_id: str,
    record_kind: str,
    provider: str,
    store_id: str,
    operating_entity: str,
    knowledge_cutoff: KnowledgeCutoffInstant,
    identity_sha256: str,
    expected_identity_sha256: str,
) -> CustodySourceAuthorityVerdict:
    """Measure one consumption against the operator's source grants.

    Checks run in a fixed order, and each failure is reported rather than
    downgraded.  A record that passes every check is STILL only
    ``INTEGRATION_REQUIRED`` unless its digest is in the operator admission set,
    which is empty in this build.
    """
    candidates = records.for_source(source_id)
    if not candidates:
        return CustodySourceAuthorityVerdict(
            basis=CustodyAuthorityBasis.UNAUTHORIZED,
            detail="no operator source record names this source",
            refusal=CustodySourceAuthorityRefusal.UNLISTED_SOURCE,
        )

    if len(candidates) > 1:
        # Two operator records for one source cannot both be "the" grant: an
        # authorization that depends on which record was read first is not one.
        return CustodySourceAuthorityVerdict(
            basis=CustodyAuthorityBasis.UNAUTHORIZED,
            detail=(
                "more than one operator source record names this source; a grant "
                "must be unique to be relied on"
            ),
            refusal=CustodySourceAuthorityRefusal.AMBIGUOUS_SOURCE_RECORD,
        )

    record = candidates[0]
    if record.manifest_sha256 != manifest_sha256:
        return CustodySourceAuthorityVerdict(
            basis=CustodyAuthorityBasis.UNAUTHORIZED,
            detail=(
                "the source record was granted under a different manifest root; "
                "authority does not travel between roots"
            ),
            refusal=CustodySourceAuthorityRefusal.MANIFEST_ROOT_MISMATCH,
        )
    if record.revoked:
        return CustodySourceAuthorityVerdict(
            basis=CustodyAuthorityBasis.UNAUTHORIZED,
            detail="the source record has been revoked",
            refusal=CustodySourceAuthorityRefusal.REVOKED,
        )
    if knowledge_cutoff < record.valid_from:
        return CustodySourceAuthorityVerdict(
            basis=CustodyAuthorityBasis.UNAUTHORIZED,
            detail="the source record was not yet valid at the knowledge cutoff",
            refusal=CustodySourceAuthorityRefusal.NOT_YET_VALID,
        )
    if record.valid_until is not None and knowledge_cutoff > record.valid_until:
        return CustodySourceAuthorityVerdict(
            basis=CustodyAuthorityBasis.UNAUTHORIZED,
            detail="the source record had expired at the knowledge cutoff",
            refusal=CustodySourceAuthorityRefusal.EXPIRED,
        )
    if record_kind not in record.record_kinds:
        return CustodySourceAuthorityVerdict(
            basis=CustodyAuthorityBasis.UNAUTHORIZED,
            detail=(
                f"the source is not granted for record kind {record_kind!r}; a "
                "grant for one kind never transfers to another"
            ),
            refusal=CustodySourceAuthorityRefusal.RECORD_KIND_NOT_GRANTED,
        )
    if provider not in record.providers:
        return CustodySourceAuthorityVerdict(
            basis=CustodyAuthorityBasis.UNAUTHORIZED,
            detail=(
                f"the source is not granted for provider {provider!r}; a venue's "
                "grant never transfers to another venue"
            ),
            refusal=CustodySourceAuthorityRefusal.PROVIDER_NOT_GRANTED,
        )
    if store_id != record.store_id:
        # Artifact approval is not source authorization, and a grant for one
        # store never transfers to another: the bytes are the same shape either
        # way, and only the record says where they may come from.
        return CustodySourceAuthorityVerdict(
            basis=CustodyAuthorityBasis.UNAUTHORIZED,
            detail=(
                f"the source record authorizes store {record.store_id!r}, not "
                f"{store_id!r}"
            ),
            refusal=CustodySourceAuthorityRefusal.STORE_MISMATCH,
        )
    if operating_entity != record.operating_entity:
        return CustodySourceAuthorityVerdict(
            basis=CustodyAuthorityBasis.UNAUTHORIZED,
            detail=(
                "the source record authorizes a different operating entity; an "
                "operator's custody does not transfer with the data"
            ),
            refusal=CustodySourceAuthorityRefusal.OPERATING_ENTITY_MISMATCH,
        )
    if identity_sha256 != expected_identity_sha256:
        return CustodySourceAuthorityVerdict(
            basis=CustodyAuthorityBasis.UNAUTHORIZED,
            detail=(
                "the derivation names an identity the policy did not build; an "
                "authorization about something else is not an authorization"
            ),
            refusal=CustodySourceAuthorityRefusal.IDENTITY_DIGEST_MISMATCH,
        )

    digest = record.digest()
    if digest not in ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS:
        return CustodySourceAuthorityVerdict(
            basis=CustodyAuthorityBasis.INTEGRATION_REQUIRED,
            detail=(
                "the source record binds every identity axis, but no "
                "operator-issued record digest is admitted in this build; "
                "engineering cannot synthesize the operator's signature"
            ),
            source_record_digest=digest,
        )

    return CustodySourceAuthorityVerdict(
        basis=CustodyAuthorityBasis.AUTHORIZED,
        detail="operator-issued source record admitted for this identity",
        source_record_digest=digest,
    )
