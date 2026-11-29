"""WAVE 3 CANDIDATE - ``REPLAY_EVIDENCE_RECORD_BINDING_V1``.

The frozen I05 ``ReplayEvidence`` record answers "is this evidence eligible"; it
carries no record identity, provider, record kind or artifact identity, so the
same eligible row passes whether it was derived from THIS record or from an
unrelated one.  ``TrustConsumerPolicy._bind_replay`` binds the axes the frozen
schema does carry (revision selection, knowledge times, availability instant) and
stops there, naming this contract as unresolved.

This module is the CANDIDATE for the missing schema, not its admission:

* the record shape is versioned and every identity dimension is mandatory;
* binds are checked against the record under test and an artifact digest map the
  caller already holds;
* :data:`OPERATOR_ADMITTED_BINDING_VERSIONS` is EMPTY, so the shipped build
  reports ``CANDIDATE_IMPLEMENTED_NOT_ADMITTED`` for every bind and grants
  nothing.  Admitting a version is an operator act on a producer-owned schema --
  it cannot be done by a flag, an environment variable or a test seam here.

``consumer.policy.REPLAY_RECORD_BINDING_ESTABLISHED`` therefore stays ``False``.
Enabling this contract is a separate, operator-approved change.
"""

from __future__ import annotations

from enum import Enum
from typing import Mapping

from pydantic import ConfigDict, Field, field_validator, model_validator

from ..models import NormalizationModelBase, OpaqueIdentifier

__all__ = [
    "CANDIDATE_ONLY",
    "OPERATOR_ADMITTED_BINDING_VERSIONS",
    "REPLAY_BINDING_SCHEMA_VERSION",
    "ReplayBindingRefusal",
    "ReplayBindingState",
    "ReplayBindingVerdict",
    "ReplayEvidenceRecordBinding",
    "bind_replay_evidence",
    "replay_binding_state",
]

#: Candidate schema version.  A change to what a binding MEANS is a new version,
#: never a silent reinterpretation of records already minted.
REPLAY_BINDING_SCHEMA_VERSION = "b5-replay-evidence-record-binding-1"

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


class ReplayEvidenceRecordBinding(NormalizationModelBase):
    """The identity dimensions the frozen I05 record does not carry.

    ``record_kind`` has no wildcard: an authorization for "any record kind" is
    exactly the reuse axis this contract exists to close.  ``artifact_evidence_digest``
    ties the replay row to the record's own verified artifact bytes, so a row
    copied from a sibling artifact cannot ride in on a matching id.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: OpaqueIdentifier = REPLAY_BINDING_SCHEMA_VERSION
    record_id: OpaqueIdentifier
    provider: OpaqueIdentifier
    record_kind: OpaqueIdentifier
    artifact_id: OpaqueIdentifier
    artifact_evidence_digest: str = Field(min_length=64, max_length=64)

    @field_validator("artifact_evidence_digest")
    @classmethod
    def _hex_digest(cls, value: str) -> str:
        if any(character not in "0123456789abcdef" for character in value.lower()):
            raise ValueError("artifact_evidence_digest must be a hex SHA-256")
        return value.lower()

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


def bind_replay_evidence(
    binding: ReplayEvidenceRecordBinding,
    *,
    record: object,
    artifact_digests: Mapping[str, str],
) -> ReplayBindingVerdict:
    """Check every identity axis of ``binding`` against the record under test.

    ``artifact_digests`` maps an artifact id to the digest the caller's manifest
    states; a binding whose artifact is absent, or whose digest disagrees, is not
    this record's evidence.  The state is independent of the checks: a build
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

    digest = artifact_digests.get(binding.artifact_id)
    if digest is None:
        failures.append(ReplayBindingRefusal.ARTIFACT_ID_MISMATCH)
    elif digest.lower() != binding.artifact_evidence_digest:
        failures.append(ReplayBindingRefusal.ARTIFACT_DIGEST_MISMATCH)

    return ReplayBindingVerdict(
        state=replay_binding_state(binding.schema_version),
        failures=tuple(failures),
    )
