"""WAVE 3 CANDIDATE - ``REPLAY_EVIDENCE_RECORD_BINDING_V2``.

The frozen I05 ``ReplayEvidence`` record answers "is this evidence eligible"; it
carries no record identity, provider, record kind, artifact identity, source
revision, cutoff or producer provenance, so the same eligible row passes whether
it was derived from THIS record or from an unrelated one, at THIS cutoff or a
later one.  ``TrustConsumerPolicy._bind_replay`` binds the axes the frozen schema
does carry and names this contract as unresolved.

This module is the CANDIDATE for the missing schema, not its admission:

* the record shape is versioned and every identity, temporal and provenance
  dimension is mandatory;
* the artifact is bound to the record's OWN verified lineage: a digest found in
  an arbitrary caller-supplied mapping is not proof that the artifact belongs to
  the evaluated record, so :class:`VerifiedArtifactEvidence` is derived FROM the
  record and intersected with the approved evidence context;
* :data:`OPERATOR_ADMITTED_BINDING_VERSIONS` is EMPTY, so the shipped build
  reports ``CANDIDATE_IMPLEMENTED_NOT_ADMITTED`` for every bind and grants
  nothing.  Admitting a version is an operator act on a producer-owned schema --
  it cannot be done by a flag, an environment variable or a test seam here.

``consumer.policy.REPLAY_RECORD_BINDING_ESTABLISHED`` therefore stays ``False``.
Enabling this contract is a separate, operator-approved change.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from enum import Enum
from typing import Mapping

from pydantic import ConfigDict, Field, field_validator, model_validator

from ...contracts.base import coerce_utc
from ..models import NormalizationModelBase, OpaqueIdentifier

__all__ = [
    "CANDIDATE_ONLY",
    "OPERATOR_ADMITTED_BINDING_VERSIONS",
    "REPLAY_BINDING_SCHEMA_VERSION",
    "ProducerProvenance",
    "ReplayBindingRefusal",
    "ReplayBindingState",
    "ReplayBindingVerdict",
    "ReplayEvidenceRecordBinding",
    "VerifiedArtifactEvidence",
    "bind_replay_evidence",
    "replay_binding_state",
    "unbound_evidence_verdict",
    "verified_artifacts_for",
]

#: Candidate schema version.  A change to what a binding MEANS is a new version,
#: never a silent reinterpretation of records already minted.
REPLAY_BINDING_SCHEMA_VERSION = "b5-replay-evidence-record-binding-2"

#: Operator admission of producer schema versions.  EMPTY on purpose: no
#: engineering artefact can admit the contract the operator has not approved.
OPERATOR_ADMITTED_BINDING_VERSIONS: frozenset[str] = frozenset()

#: The state an unadmitted but implemented candidate reports.
CANDIDATE_ONLY = "CANDIDATE_IMPLEMENTED_NOT_ADMITTED"

_RECORD_KINDS = {
    "MECHANICAL_TRADE": "TRADE",
    "MECHANICAL_LIQUIDATION": "LIQUIDATION",
}


class ReplayBindingState(str, Enum):
    """Whether the schema version may bind in THIS build."""

    ADMITTED = "ADMITTED"
    CANDIDATE_IMPLEMENTED_NOT_ADMITTED = CANDIDATE_ONLY


class ReplayBindingRefusal(str, Enum):
    """Every way a binding can fail to identify the record under test."""

    RECORD_ID_MISMATCH = "RECORD_ID_MISMATCH"
    PROVIDER_MISMATCH = "PROVIDER_MISMATCH"
    RECORD_KIND_MISMATCH = "RECORD_KIND_MISMATCH"
    ARTIFACT_ID_MISMATCH = "ARTIFACT_ID_MISMATCH"
    ARTIFACT_DIGEST_MISMATCH = "ARTIFACT_DIGEST_MISMATCH"
    SOURCE_REVISION_MISMATCH = "SOURCE_REVISION_MISMATCH"
    CUTOFF_MISMATCH = "CUTOFF_MISMATCH"
    FUTURE_AVAILABILITY = "FUTURE_AVAILABILITY"
    PRODUCER_PROVENANCE_MISMATCH = "PRODUCER_PROVENANCE_MISMATCH"
    LEGACY_UNBOUND_EVIDENCE = "LEGACY_UNBOUND_EVIDENCE"
    DUPLICATE_BINDINGS = "DUPLICATE_BINDINGS"


class ProducerProvenance(NormalizationModelBase):
    """Who produced the evidence, and over which source chain.

    ``evidence_chain_digest`` is a digest over the record's own verified
    evidence blobs, so a provenance block copied from another record cannot name
    this one's chain.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    producer_id: OpaqueIdentifier
    producer_version: OpaqueIdentifier
    evidence_chain_digest: str = Field(min_length=64, max_length=64)

    @field_validator("evidence_chain_digest")
    @classmethod
    def _hex_digest(cls, value: str) -> str:
        if any(character not in "0123456789abcdef" for character in value.lower()):
            raise ValueError("evidence_chain_digest must be a hex SHA-256")
        return value.lower()


class ReplayEvidenceRecordBinding(NormalizationModelBase):
    """Every identity, temporal and provenance dimension of one replay row.

    ``record_kind`` has no wildcard: an authorization for "any record kind" is
    exactly the reuse axis this contract exists to close.  ``artifact_evidence_digest``
    ties the replay row to the record's own verified artifact bytes, and
    ``source_revision_id``, ``knowledge_cutoff`` and ``evidence_available_at``
    stop a row selected at another revision or cutoff from passing here.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: OpaqueIdentifier = REPLAY_BINDING_SCHEMA_VERSION
    record_id: OpaqueIdentifier
    provider: OpaqueIdentifier
    record_kind: OpaqueIdentifier
    artifact_id: OpaqueIdentifier
    artifact_evidence_digest: str = Field(min_length=64, max_length=64)
    source_revision_id: OpaqueIdentifier
    knowledge_cutoff: datetime
    evidence_available_at: datetime
    producer: ProducerProvenance

    @field_validator("artifact_evidence_digest")
    @classmethod
    def _hex_digest(cls, value: str) -> str:
        if any(character not in "0123456789abcdef" for character in value.lower()):
            raise ValueError("artifact_evidence_digest must be a hex SHA-256")
        return value.lower()

    @field_validator("knowledge_cutoff", "evidence_available_at")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        return coerce_utc(value)

    @model_validator(mode="after")
    def _kind_law(self) -> ReplayEvidenceRecordBinding:
        if self.schema_version != REPLAY_BINDING_SCHEMA_VERSION:
            raise ValueError(
                f"schema_version must be {REPLAY_BINDING_SCHEMA_VERSION}; a "
                "caller-chosen version is an unadmitted schema wearing a known name"
            )
        if self.record_kind not in set(_RECORD_KINDS.values()):
            raise ValueError(
                f"record_kind must be one of {sorted(set(_RECORD_KINDS.values()))}; "
                "a binding that does not name its kind is a wildcard"
            )
        return self


class VerifiedArtifactEvidence(NormalizationModelBase):
    """The artifacts the RECORD itself proves, not a caller's claim.

    Built by :func:`verified_artifacts_for`, which intersects the approved
    evidence context with the record's own lineage references and keeps only
    digests the record's own ``evidence_blob_hashes`` already carry.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    record_id: OpaqueIdentifier
    source_revision_id: OpaqueIdentifier
    producer_id: OpaqueIdentifier
    producer_version: OpaqueIdentifier
    evidence_chain_digest: str
    artifact_digests: Mapping[str, str] = Field(default_factory=dict)


def verified_artifacts_for(
    record: object, *, approved_artifacts: Mapping[str, str]
) -> VerifiedArtifactEvidence:
    """Derive the artifact evidence THIS record can prove.

    A digest sitting in ``approved_artifacts`` proves nothing on its own: the
    artifact must also be named by the record's lineage references, and its
    digest must be one of the record's own evidence blob hashes.  Everything else
    is dropped rather than trusted.
    """
    lineage = getattr(record, "lineage", None)
    refs: set[str] = set()
    blob_hashes: set[str] = set()
    for holder in (record, lineage):
        if holder is None:
            continue
        refs |= set(getattr(holder, "raw_projection_refs", ()) or ())
        refs |= set(getattr(holder, "acquisition_refs", ()) or ())
        blob_hashes |= {
            str(value).lower()
            for value in (getattr(holder, "evidence_blob_hashes", ()) or ())
        }
    digests: dict[str, str] = {}
    for artifact_id in sorted(refs):
        claimed = approved_artifacts.get(artifact_id)
        if claimed is None:
            continue
        normalized = claimed.lower()
        if normalized in blob_hashes:
            digests[artifact_id] = normalized
    chain_digest = hashlib.sha256(
        "\n".join(sorted(blob_hashes)).encode("utf-8")
    ).hexdigest()

    def _provenance(name: str) -> str:
        for holder in (record, lineage):
            value = getattr(holder, name, None) if holder is not None else None
            if value:
                return str(value)
        raise ValueError(
            f"the record carries no {name}: a binding without producer "
            "provenance cannot say who produced its evidence"
        )

    return VerifiedArtifactEvidence(
        record_id=getattr(record, "t1_record_id", None) or "",
        source_revision_id=getattr(record, "source_revision_id", None) or "",
        producer_id=_provenance("code_version"),
        producer_version=_provenance("config_version"),
        evidence_chain_digest=chain_digest,
        artifact_digests=digests,
    )


class ReplayBindingVerdict(NormalizationModelBase):
    """The measured failures and whether this build may rely on the binding."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    state: ReplayBindingState
    failures: tuple[ReplayBindingRefusal, ...] = ()

    @property
    def bound(self) -> bool:
        return (
            self.state is ReplayBindingState.ADMITTED and not self.failures
        )


def replay_binding_state(
    version: str = REPLAY_BINDING_SCHEMA_VERSION,
) -> ReplayBindingState:
    """ADMITTED only if the operator admitted this exact schema version."""
    if version in OPERATOR_ADMITTED_BINDING_VERSIONS:
        return ReplayBindingState.ADMITTED
    return ReplayBindingState.CANDIDATE_IMPLEMENTED_NOT_ADMITTED


def unbound_evidence_verdict() -> ReplayBindingVerdict:
    """The verdict for evidence that carries no binding at all (legacy)."""
    return ReplayBindingVerdict(
        state=replay_binding_state(),
        failures=(ReplayBindingRefusal.LEGACY_UNBOUND_EVIDENCE,),
    )


def bind_replay_evidence(
    binding: ReplayEvidenceRecordBinding,
    *,
    record: object,
    artifacts: VerifiedArtifactEvidence,
    expected_cutoff: datetime,
    expected_revision_id: str | None = None,
) -> ReplayBindingVerdict:
    """Check every axis of ``binding`` against the record under test.

    The artifact evidence is the RECORD's derived set, never a caller mapping;
    the cutoff and revision can be checked against the caller's own expectations
    as well as the record's.  The state is independent of the checks: a build
    without operator admission reports the failures AND refuses to rely on the
    bind.
    """
    failures: list[ReplayBindingRefusal] = []

    if binding.record_id != getattr(record, "t1_record_id", None):
        failures.append(ReplayBindingRefusal.RECORD_ID_MISMATCH)
    if binding.provider != getattr(record, "provider", None):
        failures.append(ReplayBindingRefusal.PROVIDER_MISMATCH)

    family = getattr(getattr(record, "sensor_family", None), "value", None)
    expected_kind = _RECORD_KINDS.get(family or "")
    if expected_kind is None or binding.record_kind != expected_kind:
        failures.append(ReplayBindingRefusal.RECORD_KIND_MISMATCH)

    record_revision = getattr(record, "source_revision_id", None)
    if binding.source_revision_id != record_revision or (
        expected_revision_id is not None
        and binding.source_revision_id != expected_revision_id
    ):
        failures.append(ReplayBindingRefusal.SOURCE_REVISION_MISMATCH)

    if coerce_utc(expected_cutoff) != binding.knowledge_cutoff:
        failures.append(ReplayBindingRefusal.CUTOFF_MISMATCH)

    if binding.evidence_available_at > binding.knowledge_cutoff:
        failures.append(ReplayBindingRefusal.FUTURE_AVAILABILITY)

    if (
        artifacts.record_id != binding.record_id
        or artifacts.source_revision_id != binding.source_revision_id
        or binding.producer.producer_id != artifacts.producer_id
        or binding.producer.producer_version != artifacts.producer_version
        or binding.producer.evidence_chain_digest != artifacts.evidence_chain_digest
    ):
        failures.append(ReplayBindingRefusal.PRODUCER_PROVENANCE_MISMATCH)

    digest = artifacts.artifact_digests.get(binding.artifact_id)
    if digest is None:
        failures.append(ReplayBindingRefusal.ARTIFACT_ID_MISMATCH)
    elif digest != binding.artifact_evidence_digest:
        failures.append(ReplayBindingRefusal.ARTIFACT_DIGEST_MISMATCH)

    return ReplayBindingVerdict(
        state=replay_binding_state(binding.schema_version),
        failures=tuple(failures),
    )
