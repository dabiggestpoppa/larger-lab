"""SENSOR-B5-I16 — verified evidence resolution for the T1 lineage chain.

Wave 1 established the *shape* of the chain and a deterministic identity from an
identity key.  It could prove that a record NAMES its references; it could not
prove that the named references RESOLVE.  A nonempty string is not evidence, and
the frozen law (``bloc_05/05`` §2, ``bloc_05/06`` §1 G6) is about resolution:

    T1 record -> T0B raw projection -> AcquisitionRecord -> T0A EvidenceBlob SHA256

This module is the second half of I16: it walks that chain against the accepted
Bloc 4 storage interfaces, recomputes the evidence digest from the DECODED
source bytes, and refuses with a specific cause at the first link that does not
hold.

**Two states, never one.**  ``EvidenceState.STRUCTURAL_ONLY`` means the record
names a whole chain and nothing has been resolved (Wave 1's position).
``EvidenceState.VERIFIED`` means every link resolved against storage, every blob
digest recomputed, and every provider/venue/instrument/revision/version
agreement checked.  ``EvidenceState.REFUSED`` carries the exact
:class:`LineageRefusal`.  Collapsing these into one boolean is what lets a
syntactic pass masquerade as verified evidence, so they stay separate.

**The assembly path.**  :func:`assemble_lineage` is the only place a
``t1_record_id`` is minted for a record that also carries a verified chain: a
refused chain yields no id, so a record cannot enter a generation by naming
references that do not resolve.  The id itself is still derived from the frozen
identity key (:func:`compute_record_identity`), never from a value, a clock or a
process.

**No custody, no replay binding.**  Nothing here authenticates a provider, opens
the approval manifest or establishes the deferred replay-evidence binding.  A
verified chain proves the evidence is the evidence; it does not make the
provider authorized.  ``REPLAY_RECORD_BINDING_ESTABLISHED`` stays where Wave 1
left it (``sensors/verification.py``, ``False``).

**Gate discipline.**  :func:`lineage_gate_disposition` is the honest gate: it
lists every blocker and closes only when there are none.  Synthetic-only
evidence and an unapproved provider set are blockers by construction, so I16
cannot close ``LINEAGE_GATE`` by passing its own tests.

Hashing lives here, in ``normalization/lineage/``, and never in
``normalization/sensors/``: the sensor tree is contractually hash-free.  No
network, no wall clock, no filesystem write, no id generation from execution
state: evidence in, verdict out.
"""

from __future__ import annotations

import hashlib
from enum import Enum
from typing import Iterable, Iterator, Protocol, runtime_checkable

from pydantic import ConfigDict, model_validator

from ...contracts.enums import SensorFamily
from ...storage import AcquisitionRecord, EvidenceBlob
from ..enums import LineageState, NormalizationStatus
from ..models import NormalizationModelBase, OpaqueIdentifier, T1BaseEnvelope
from . import (
    GenerationDescriptor,
    IncompleteLineageError,
    T1IdentityKey,
    assert_lineage_complete,
    generation_fingerprint,
)

__all__ = [
    "EvidenceState",
    "LineageEvidenceSource",
    "LineageGateBlocker",
    "LineageGateDisposition",
    "LineageRefusal",
    "LineageResolutionRefused",
    "ProjectionEvidence",
    "VerifiedLineage",
    "assemble_lineage",
    "compute_record_identity",
    "lineage_gate_disposition",
    "require_assembled_record",
    "require_verified_lineage",
    "resolve_lineage",
    "structural_lineage_verdict",
    "validate_evidence_digest",
]

#: Version of the resolution contract.  A change to WHAT is proven is a new
#: version, never a silent reinterpretation of an existing verdict.
RESOLUTION_SCHEMA_VERSION = "b5-i16-lineage-resolution-1"

#: Statuses that assert a canonical economic claim.  Only these require the
#: registry/methodology versions the generation publishes; a native-only or
#: blocked row has no derivation to attribute.
_CANONICAL_STATUSES = frozenset(
    {NormalizationStatus.NORMALIZED, NormalizationStatus.PARTIALLY_NORMALIZED}
)

#: Every registry/methodology version a canonical claim must name.  The
#: generation publishes four of them; the contract-terms version is cited by the
#: record and has no generation counterpart, so it is required but not compared.
_CANONICAL_VERSION_FIELDS = (
    "identity_registry_version",
    "contract_terms_version",
    "semantic_registry_version",
    "methodology_registry_version",
    "time_semantics_version",
)


class _StrEnum(str, Enum):
    """Deterministic string-valued enum base (values equal member names)."""

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.value


class EvidenceState(_StrEnum):
    """How far the chain has actually been proven (never a single boolean).

    ``STRUCTURAL_ONLY`` is a syntactic pass: the record names every link.
    ``VERIFIED`` is a resolution pass: every link resolved and every digest was
    recomputed.  ``REFUSED`` means the walk stopped, and the accompanying
    :class:`LineageRefusal` names the link that stopped it.
    """

    STRUCTURAL_ONLY = "STRUCTURAL_ONLY"
    VERIFIED = "VERIFIED"
    REFUSED = "REFUSED"


class LineageRefusal(_StrEnum):
    """The first link at which verified resolution stopped (fail-closed).

    Membership is deliberately specific: "lineage broken" as one generic answer
    would erase which evidence failed and make a repair impossible to target.
    """

    #: The record cannot even name its chain (Wave 1 structural law).
    STRUCTURALLY_INCOMPLETE = "STRUCTURALLY_INCOMPLETE"
    #: No durable native event/snapshot identity, so no identity key exists.
    NATIVE_IDENTITY_MISSING = "NATIVE_IDENTITY_MISSING"
    #: The cited raw projection does not resolve in storage.
    RAW_PROJECTION_UNRESOLVED = "RAW_PROJECTION_UNRESOLVED"
    #: A projection names an acquisition the record does not cite.
    PROJECTION_ACQUISITION_MISMATCH = "PROJECTION_ACQUISITION_MISMATCH"
    #: A projection names a blob the record does not cite.
    PROJECTION_BLOB_MISMATCH = "PROJECTION_BLOB_MISMATCH"
    #: The cited acquisition does not resolve in the catalog.
    ACQUISITION_UNRESOLVED = "ACQUISITION_UNRESOLVED"
    #: The acquisition's evidence blob is not one the record cites.
    ACQUISITION_BLOB_MISMATCH = "ACQUISITION_BLOB_MISMATCH"
    #: The acquisition is recorded as an explicit failure: present, not usable.
    ACQUISITION_NOT_USABLE = "ACQUISITION_NOT_USABLE"
    #: The cited blob has no metadata row.
    BLOB_UNRESOLVED = "BLOB_UNRESOLVED"
    #: A blob hash is not SHA-256 hexadecimal at all.
    EVIDENCE_DIGEST_INVALID = "EVIDENCE_DIGEST_INVALID"
    #: The DECODED source bytes do not hash to the cited digest.
    EVIDENCE_CONTENT_MISMATCH = "EVIDENCE_CONTENT_MISMATCH"
    #: The source cannot produce the source-revision identity at all.
    SOURCE_REVISION_UNRESOLVED = "SOURCE_REVISION_UNRESOLVED"
    #: The acquisition belongs to a different source revision than the record.
    SOURCE_REVISION_MISMATCH = "SOURCE_REVISION_MISMATCH"
    #: Provider disagreement between record, projection or acquisition.
    PROVIDER_MISMATCH = "PROVIDER_MISMATCH"
    #: Venue disagreement between record, projection or acquisition.
    VENUE_MISMATCH = "VENUE_MISMATCH"
    #: Sensor-family disagreement between record, projection or acquisition.
    SENSOR_FAMILY_MISMATCH = "SENSOR_FAMILY_MISMATCH"
    #: Native-instrument disagreement between record, projection or acquisition.
    INSTRUMENT_MISMATCH = "INSTRUMENT_MISMATCH"
    #: The record's code version is not the generation's code commit.
    CODE_VERSION_MISMATCH = "CODE_VERSION_MISMATCH"
    #: The record's config version is not the assembly's config version.
    CONFIG_VERSION_MISMATCH = "CONFIG_VERSION_MISMATCH"
    #: A registry version the record carries contradicts its generation.
    REGISTRY_VERSION_MISMATCH = "REGISTRY_VERSION_MISMATCH"
    #: The record's methodology version contradicts its generation.
    METHODOLOGY_VERSION_MISMATCH = "METHODOLOGY_VERSION_MISMATCH"
    #: The record's normalization generation is not the generation presented.
    GENERATION_MISMATCH = "GENERATION_MISMATCH"
    #: Two acquisitions claim one source revision with different evidence.
    CONTRADICTORY_EVIDENCE = "CONTRADICTORY_EVIDENCE"


class LineageResolutionRefused(ValueError):
    """Raised when a caller requires a VERIFIED chain and it was refused."""


@runtime_checkable
class ProjectionEvidence(Protocol):
    """The raw-projection facts the chain walk needs (Bloc 4 T0B projection).

    Structural, not nominal: the accepted projection catalog record plus its
    committed lineage manifest satisfy it.  The five identity fields are the
    ones ``ProjectionCatalogRecord`` already carries; the two reference tuples
    are the committed per-projection lineage this checkpoint resolves.
    """

    projection_ref: str
    provider: str
    venue: str
    sensor_family: SensorFamily
    native_instrument: str
    acquisition_refs: tuple[str, ...]
    evidence_blob_hashes: tuple[str, ...]

    def content_digest(self) -> str: ...  # pragma: no cover - protocol


@runtime_checkable
class LineageEvidenceSource(Protocol):
    """The Bloc 4 evidence interfaces I16 resolves against.

    Deliberately the accepted repository surfaces — projection catalog,
    acquisition catalog, blob metadata catalog and the physical blob read — so
    this checkpoint adds a VERDICT, not a second storage implementation.
    """

    def get_projection(self, projection_ref: str) -> ProjectionEvidence | None: ...

    def get_acquisition(self, acquisition_ref: str) -> AcquisitionRecord | None: ...

    def get_blob(self, blob_sha256: str) -> EvidenceBlob | None: ...

    def iter_blob(self, blob_sha256: str) -> Iterator[bytes]: ...


class VerifiedLineage(NormalizationModelBase):
    """The resolution verdict for one record's chain, with its whole evidence.

    ``evidence_state`` is the answer; ``refusal`` says why when the answer is
    REFUSED.  The ref lists echo exactly what was resolved so a later audit can
    re-walk the same chain without trusting this verdict.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    resolution_schema_version: OpaqueIdentifier = RESOLUTION_SCHEMA_VERSION
    structural_state: LineageState
    evidence_state: EvidenceState
    refusal: LineageRefusal | None = None
    refusal_detail: str | None = None
    t1_record_id: OpaqueIdentifier | None = None
    generation_id: OpaqueIdentifier
    generation_fingerprint: OpaqueIdentifier
    provider: OpaqueIdentifier
    venue: OpaqueIdentifier
    native_instrument: OpaqueIdentifier
    sensor_family: SensorFamily
    source_revision_id: OpaqueIdentifier | None = None
    code_version: OpaqueIdentifier | None = None
    config_version: OpaqueIdentifier | None = None
    raw_projection_refs: tuple[OpaqueIdentifier, ...] = ()
    acquisition_refs: tuple[OpaqueIdentifier, ...] = ()
    evidence_blob_hashes: tuple[OpaqueIdentifier, ...] = ()
    verified_blob_hashes: tuple[OpaqueIdentifier, ...] = ()

    @model_validator(mode="after")
    def _verdict_law(self) -> VerifiedLineage:
        if self.evidence_state is EvidenceState.REFUSED:
            if self.refusal is None:
                raise ValueError("a REFUSED verdict must name its refusal")
            if self.t1_record_id is not None:
                raise ValueError(
                    "a REFUSED lineage cannot carry a t1_record_id: the assembly "
                    "path mints an identity only from a verified chain"
                )
        elif self.refusal is not None:
            raise ValueError(
                f"evidence_state={self.evidence_state.value} contradicts a refusal"
            )
        if self.evidence_state is EvidenceState.VERIFIED:
            if set(self.verified_blob_hashes) != set(self.evidence_blob_hashes):
                raise ValueError(
                    "a VERIFIED verdict must have recomputed every cited blob digest"
                )
            if self.structural_state is not LineageState.LINEAGE_COMPLETE:
                raise ValueError(
                    "a VERIFIED verdict requires structural LINEAGE_COMPLETE"
                )
        if self.evidence_state is EvidenceState.STRUCTURAL_ONLY:
            if self.verified_blob_hashes:
                raise ValueError(
                    "STRUCTURAL_ONLY means nothing was resolved, so no blob can be "
                    "reported verified"
                )
        return self

    @property
    def verified(self) -> bool:
        return self.evidence_state is EvidenceState.VERIFIED


def _verdict(
    record: T1BaseEnvelope,
    generation: GenerationDescriptor,
    *,
    structural_state: LineageState,
    evidence_state: EvidenceState,
    refusal: LineageRefusal | None = None,
    detail: str | None = None,
    verified_blob_hashes: tuple[str, ...] = (),
    source_revision_id: str | None = None,
    t1_record_id: str | None = None,
) -> VerifiedLineage:
    return VerifiedLineage(
        structural_state=structural_state,
        evidence_state=evidence_state,
        refusal=refusal,
        refusal_detail=detail,
        t1_record_id=t1_record_id,
        generation_id=generation.generation_id,
        generation_fingerprint=generation_fingerprint(generation),
        provider=record.provider,
        venue=record.venue,
        native_instrument=record.native_instrument,
        sensor_family=record.sensor_family,
        source_revision_id=source_revision_id,
        code_version=record.lineage.code_version,
        config_version=record.lineage.config_version,
        raw_projection_refs=record.lineage.raw_projection_refs,
        acquisition_refs=record.lineage.acquisition_refs,
        evidence_blob_hashes=record.lineage.evidence_blob_hashes,
        verified_blob_hashes=verified_blob_hashes,
    )


def compute_record_identity(
    record: T1BaseEnvelope, *, generation_id: str
) -> T1IdentityKey:
    """Derive the frozen identity key for a record.  No clock, no value, no host.

    ``native_event_id`` is the durable native event/snapshot identity and is
    required: without it a record has no reproducible identity at all, which is
    refused rather than patched with a synthetic id.
    """
    from . import compute_t1_record_id  # local import: single public definition

    if record.native_event_id is None:
        raise LineageResolutionRefused(
            f"{LineageRefusal.NATIVE_IDENTITY_MISSING.value}: a T1 record without a "
            "durable native event/snapshot identity has no reproducible identity "
            "(bloc_05/05 section 4)"
        )
    key = T1IdentityKey(
        sensor_family=record.sensor_family,
        provider=record.provider,
        venue=record.venue,
        contract_instance_id=record.contract_instance_id,
        native_identity_id=record.native_event_id,
        native_sequence_id=record.native_sequence_id,
        source_revision_id=record.source_revision_id,
        normalization_generation=generation_id,
    )
    # Derive once here so a caller cannot build a key the id law would reject.
    compute_t1_record_id(key)
    return key


def resolve_lineage(
    record: T1BaseEnvelope,
    *,
    generation: GenerationDescriptor,
    source: LineageEvidenceSource,
    expected_config_version: str | None = None,
) -> VerifiedLineage:
    """Walk the whole chain and return a typed verdict.  Never raises on refusal.

    Order is the chain itself, so the verdict names the FIRST broken link:
    structural completeness, generation/version agreement, projections,
    acquisitions, blobs and digests, then contradiction.
    """
    try:
        assert_lineage_complete(record)
    except IncompleteLineageError as exc:
        return _verdict(
            record,
            generation,
            structural_state=LineageState.LINEAGE_BROKEN,
            evidence_state=EvidenceState.REFUSED,
            refusal=LineageRefusal.STRUCTURALLY_INCOMPLETE,
            detail=str(exc),
        )

    def refused(reason: LineageRefusal, detail: str) -> VerifiedLineage:
        return _verdict(
            record,
            generation,
            structural_state=LineageState.LINEAGE_COMPLETE,
            evidence_state=EvidenceState.REFUSED,
            refusal=reason,
            detail=detail,
        )

    # -- generation and version identity -----------------------------------
    if record.normalization_generation != generation.generation_id:
        return refused(
            LineageRefusal.GENERATION_MISMATCH,
            f"record generation {record.normalization_generation!r} != "
            f"generation {generation.generation_id!r}",
        )
    if record.lineage.code_version != generation.code_commit:
        return refused(
            LineageRefusal.CODE_VERSION_MISMATCH,
            f"record code_version {record.lineage.code_version!r} != generation "
            f"code_commit {generation.code_commit!r}",
        )
    if (
        expected_config_version is not None
        and record.lineage.config_version != expected_config_version
    ):
        return refused(
            LineageRefusal.CONFIG_VERSION_MISMATCH,
            f"record config_version {record.lineage.config_version!r} != assembly "
            f"config version {expected_config_version!r}",
        )

    canonical = record.normalization_status in _CANONICAL_STATUSES
    if canonical:
        absent = [
            field_name
            for field_name in _CANONICAL_VERSION_FIELDS
            if getattr(record.versions, field_name) is None
        ]
        if absent:
            return refused(
                LineageRefusal.REGISTRY_VERSION_MISMATCH,
                f"a canonical row must carry {', '.join(absent)} "
                "(bloc_05/01 section 15)",
            )
    # Only the versions the generation itself publishes are COMPARED.  The
    # contract-terms version is a record-level citation with no generation
    # counterpart, so it is required for a canonical row but never guessed at.
    version_pairs = (
        ("identity_registry_version", generation.identity_registry_version),
        ("semantic_registry_version", generation.semantic_registry_version),
        ("methodology_registry_version", generation.methodology_registry_version),
        ("time_semantics_version", generation.time_semantics_version),
    )
    for field_name, expected in version_pairs:
        carried = getattr(record.versions, field_name)
        if carried is None:
            continue
        if carried != expected:
            if field_name == "methodology_registry_version":
                return refused(
                    LineageRefusal.METHODOLOGY_VERSION_MISMATCH,
                    f"{field_name} {carried!r} != generation {expected!r}",
                )
            return refused(
                LineageRefusal.REGISTRY_VERSION_MISMATCH,
                f"{field_name} {carried!r} != generation {expected!r}",
            )

    # -- projections -------------------------------------------------------
    projection_acquisitions: set[str] = set()
    projection_blobs: set[str] = set()
    for projection_ref in record.lineage.raw_projection_refs:
        projection = source.get_projection(projection_ref)
        if projection is None:
            return refused(
                LineageRefusal.RAW_PROJECTION_UNRESOLVED,
                f"raw projection {projection_ref!r} does not resolve",
            )
        if projection.provider != record.provider:
            return refused(
                LineageRefusal.PROVIDER_MISMATCH,
                f"projection {projection_ref!r} provider {projection.provider!r} != "
                f"record provider {record.provider!r}",
            )
        if projection.venue != record.venue:
            return refused(
                LineageRefusal.VENUE_MISMATCH,
                f"projection {projection_ref!r} venue {projection.venue!r} != "
                f"record venue {record.venue!r}",
            )
        if projection.sensor_family is not record.sensor_family:
            return refused(
                LineageRefusal.SENSOR_FAMILY_MISMATCH,
                f"projection {projection_ref!r} family "
                f"{projection.sensor_family.value} != record family "
                f"{record.sensor_family.value}",
            )
        if projection.native_instrument != record.native_instrument:
            return refused(
                LineageRefusal.INSTRUMENT_MISMATCH,
                f"projection {projection_ref!r} instrument "
                f"{projection.native_instrument!r} != record instrument "
                f"{record.native_instrument!r}",
            )
        for acquisition_ref in projection.acquisition_refs:
            if acquisition_ref not in record.lineage.acquisition_refs:
                return refused(
                    LineageRefusal.PROJECTION_ACQUISITION_MISMATCH,
                    f"projection {projection_ref!r} cites acquisition "
                    f"{acquisition_ref!r} that the record does not",
                )
            projection_acquisitions.add(acquisition_ref)
        for blob_hash in projection.evidence_blob_hashes:
            if blob_hash not in record.lineage.evidence_blob_hashes:
                return refused(
                    LineageRefusal.PROJECTION_BLOB_MISMATCH,
                    f"projection {projection_ref!r} cites blob {blob_hash!r} that "
                    "the record does not",
                )
            projection_blobs.add(blob_hash)

    # -- acquisitions ------------------------------------------------------
    blobs_by_revision: dict[str, set[str]] = {}
    for acquisition_ref in record.lineage.acquisition_refs:
        acquisition = source.get_acquisition(acquisition_ref)
        if acquisition is None:
            return refused(
                LineageRefusal.ACQUISITION_UNRESOLVED,
                f"acquisition {acquisition_ref!r} does not resolve",
            )
        if acquisition.failure_ref is not None:
            return refused(
                LineageRefusal.ACQUISITION_NOT_USABLE,
                f"acquisition {acquisition_ref!r} records failure "
                f"{acquisition.failure_ref!r}: present evidence is not usable "
                "evidence",
            )
        if acquisition.provider_id != record.provider:
            return refused(
                LineageRefusal.PROVIDER_MISMATCH,
                f"acquisition {acquisition_ref!r} provider "
                f"{acquisition.provider_id!r} != record provider {record.provider!r}",
            )
        if acquisition.venue != record.venue:
            return refused(
                LineageRefusal.VENUE_MISMATCH,
                f"acquisition {acquisition_ref!r} venue {acquisition.venue!r} != "
                f"record venue {record.venue!r}",
            )
        if acquisition.sensor_family is not record.sensor_family:
            return refused(
                LineageRefusal.SENSOR_FAMILY_MISMATCH,
                f"acquisition {acquisition_ref!r} family "
                f"{acquisition.sensor_family.value} != record family "
                f"{record.sensor_family.value}",
            )
        if acquisition.native_instrument != record.native_instrument:
            return refused(
                LineageRefusal.INSTRUMENT_MISMATCH,
                f"acquisition {acquisition_ref!r} instrument "
                f"{acquisition.native_instrument!r} != record instrument "
                f"{record.native_instrument!r}",
            )
        if (
            acquisition.blob_sha256 is None
            or acquisition.blob_sha256 not in record.lineage.evidence_blob_hashes
        ):
            return refused(
                LineageRefusal.ACQUISITION_BLOB_MISMATCH,
                f"acquisition {acquisition_ref!r} evidence blob "
                f"{acquisition.blob_sha256!r} is not one the record cites",
            )
        revision_of_acquisition = getattr(source, "get_source_revision", None)
        if revision_of_acquisition is None:
            return refused(
                LineageRefusal.SOURCE_REVISION_UNRESOLVED,
                "the evidence source cannot produce a source-revision identity, so "
                "'source_revision_id' would be an unverified string",
            )
        observed_revision = revision_of_acquisition(acquisition_ref)
        if observed_revision is None:
            return refused(
                LineageRefusal.SOURCE_REVISION_UNRESOLVED,
                f"acquisition {acquisition_ref!r} has no source-revision identity",
            )
        if observed_revision != record.source_revision_id:
            return refused(
                LineageRefusal.SOURCE_REVISION_MISMATCH,
                f"acquisition {acquisition_ref!r} revision {observed_revision!r} != "
                f"record revision {record.source_revision_id!r}",
            )
        blobs_by_revision.setdefault(observed_revision, set()).add(
            acquisition.blob_sha256
        )

    # -- blobs and digests -------------------------------------------------
    verified: list[str] = []
    for blob_hash in record.lineage.evidence_blob_hashes:
        try:
            validate_evidence_digest(blob_hash)
        except ValueError as exc:
            return refused(LineageRefusal.EVIDENCE_DIGEST_INVALID, str(exc))
        blob = source.get_blob(blob_hash)
        if blob is None:
            return refused(
                LineageRefusal.BLOB_UNRESOLVED,
                f"evidence blob {blob_hash!r} has no metadata row",
            )
        if blob.blob_sha256 != blob_hash:
            return refused(
                LineageRefusal.EVIDENCE_DIGEST_INVALID,
                f"blob metadata row returned digest {blob.blob_sha256!r} for "
                f"requested {blob_hash!r}",
            )
        recomputed = _digest_stream(source.iter_blob(blob_hash))
        if recomputed != blob_hash:
            return refused(
                LineageRefusal.EVIDENCE_CONTENT_MISMATCH,
                f"decoded evidence bytes hash to {recomputed!r}, not the cited "
                f"{blob_hash!r}",
            )
        verified.append(blob_hash)

    # -- contradiction -----------------------------------------------------
    contradictory = sorted(
        revision for revision, digests in blobs_by_revision.items() if len(digests) > 1
    )
    if contradictory:
        return refused(
            LineageRefusal.CONTRADICTORY_EVIDENCE,
            "source revision(s) "
            f"{contradictory} are claimed by more than one evidence payload: one "
            "revision is one byte stream, and a changed payload is a new revision "
            "(bloc_05/05 section 9)",
        )

    return _verdict(
        record,
        generation,
        structural_state=LineageState.LINEAGE_COMPLETE,
        evidence_state=EvidenceState.VERIFIED,
        verified_blob_hashes=tuple(verified),
        source_revision_id=record.source_revision_id,
    )


def validate_evidence_digest(value: str) -> str:
    """SHA-256 hexadecimal, lowercase, exactly 64 characters.

    The base envelope already refuses a malformed hash, so this is a second wall
    rather than the first.  It stays public and tested because "the digest is a
    digest" is a claim the resolution pass makes, not an assumption it borrows.
    """
    if len(value) != 64 or any(char not in "0123456789abcdef" for char in value):
        raise ValueError(f"{value!r} is not a lowercase SHA-256 hex digest")
    return value


def _digest_stream(chunks: Iterable[bytes]) -> str:
    """Recompute a SHA-256 over DECODED source bytes, already chunked by storage."""
    digest = hashlib.sha256()
    for chunk in chunks:
        if not isinstance(chunk, (bytes, bytearray)):  # pragma: no cover - defensive
            raise TypeError(f"evidence chunks must be bytes, got {type(chunk)!r}")
        digest.update(chunk)
    return digest.hexdigest()


def assemble_lineage(
    record: T1BaseEnvelope,
    *,
    generation: GenerationDescriptor,
    source: LineageEvidenceSource,
    expected_config_version: str | None = None,
) -> tuple[T1BaseEnvelope | None, VerifiedLineage]:
    """The record-assembly path: mint an id only over VERIFIED lineage.

    Returns ``(record_with_id, verdict)``.  A refused chain yields ``None`` for
    the record, because a chain that does not resolve cannot produce a record
    that enters a generation — there is no "publish anyway" branch, and the
    verdict carries the exact cause instead of a generic failure.
    """
    verdict = resolve_lineage(
        record,
        generation=generation,
        source=source,
        expected_config_version=expected_config_version,
    )
    if not verdict.verified:
        return None, verdict
    key = compute_record_identity(record, generation_id=generation.generation_id)
    from . import compute_t1_record_id

    record_id = compute_t1_record_id(key)
    stamped = record.model_copy(update={"t1_record_id": record_id})
    return stamped, verdict.model_copy(update={"t1_record_id": record_id})


def structural_lineage_verdict(
    record: T1BaseEnvelope, *, generation: GenerationDescriptor
) -> VerifiedLineage:
    """What can be claimed with NO evidence source at all: names, not resolution.

    This is Wave 1's honest position.  It exists so the difference between
    "names a whole chain" and "every link resolved" is a value a caller can
    record, and so the lineage gate can count records that were never resolved
    instead of quietly treating them as verified.
    """
    try:
        assert_lineage_complete(record)
    except IncompleteLineageError as exc:
        return _verdict(
            record,
            generation,
            structural_state=LineageState.LINEAGE_BROKEN,
            evidence_state=EvidenceState.REFUSED,
            refusal=LineageRefusal.STRUCTURALLY_INCOMPLETE,
            detail=str(exc),
        )
    return _verdict(
        record,
        generation,
        structural_state=LineageState.LINEAGE_COMPLETE,
        evidence_state=EvidenceState.STRUCTURAL_ONLY,
        source_revision_id=record.source_revision_id,
    )


def require_verified_lineage(
    record: T1BaseEnvelope,
    *,
    generation: GenerationDescriptor,
    source: LineageEvidenceSource,
    expected_config_version: str | None = None,
) -> VerifiedLineage:
    """:func:`resolve_lineage`, but a refusal raises instead of returning."""
    verdict = resolve_lineage(
        record,
        generation=generation,
        source=source,
        expected_config_version=expected_config_version,
    )
    if not verdict.verified:
        raise LineageResolutionRefused(
            f"{verdict.refusal.value if verdict.refusal else 'REFUSED'}: "
            f"{verdict.refusal_detail or 'lineage did not verify'}"
        )
    return verdict


def require_assembled_record(
    record: T1BaseEnvelope,
    *,
    generation: GenerationDescriptor,
    source: LineageEvidenceSource,
    expected_config_version: str | None = None,
) -> T1BaseEnvelope:
    """:func:`assemble_lineage`, but a refused chain raises."""
    stamped, verdict = assemble_lineage(
        record,
        generation=generation,
        source=source,
        expected_config_version=expected_config_version,
    )
    if stamped is None:
        raise LineageResolutionRefused(
            f"{verdict.refusal.value if verdict.refusal else 'REFUSED'}: "
            f"{verdict.refusal_detail or 'lineage did not verify'}"
        )
    return stamped


# ---------------------------------------------------------------------------
# Gate disposition
# ---------------------------------------------------------------------------


class LineageGateBlocker(_StrEnum):
    """Why ``LINEAGE_GATE`` may not close (each is a distinct obligation)."""

    #: A frozen required sensor family has no accepted normalizer.
    MISSING_SENSOR_FAMILIES = "MISSING_SENSOR_FAMILIES"
    #: No record was offered at all: an empty evidence set proves nothing.
    NO_RECORDS = "NO_RECORDS"
    #: At least one offered record's chain did not verify.
    UNVERIFIED_RECORDS = "UNVERIFIED_RECORDS"
    #: Evidence resolved, but none of it is approved provider evidence (I20).
    NO_APPROVED_PROVIDER_EVIDENCE = "NO_APPROVED_PROVIDER_EVIDENCE"
    #: The duplicate/revision engine (I17) is not present, so revisions are
    #: undistinguished evidence rather than a resolved history.
    DUPLICATE_REVISION_ENGINE_ABSENT = "DUPLICATE_REVISION_ENGINE_ABSENT"
    #: The deferred replay-evidence binding contract is not established.
    REPLAY_BINDING_DEFERRED = "REPLAY_BINDING_DEFERRED"


class LineageGateDisposition(NormalizationModelBase):
    """The gate's actual state, with every remaining obligation enumerated."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    state: OpaqueIdentifier
    closed: bool
    blockers: tuple[LineageGateBlocker, ...]
    covered_families: tuple[OpaqueIdentifier, ...]
    missing_families: tuple[OpaqueIdentifier, ...]
    verified_records: int
    refused_records: int
    structural_only_records: int


def lineage_gate_disposition(
    *,
    covered_families: Iterable[SensorFamily | str],
    verifications: Iterable[VerifiedLineage] = (),
    duplicate_engine_present: bool = False,
    approved_provider_evidence: bool = False,
) -> LineageGateDisposition:
    """Decide the gate from evidence, never from a caller's assertion.

    Every argument is measured here: families from the normalizer set, record
    counts from the verdicts themselves.  ``approved_provider_evidence`` is the
    caller's only claim, and it is one-way — passing ``True`` removes one
    blocker but cannot close a gate whose other obligations are unmet, and the
    Wave 1/2 evidence sets carry no approved provider evidence at all.
    """
    from . import missing_sensor_families

    covered = tuple(
        member.value if isinstance(member, SensorFamily) else str(member)
        for member in covered_families
    )
    missing = missing_sensor_families(covered)
    verdicts = tuple(verifications)
    verified = sum(1 for verdict in verdicts if verdict.verified)
    refused = sum(
        1 for verdict in verdicts if verdict.evidence_state is EvidenceState.REFUSED
    )
    structural_only = sum(
        1
        for verdict in verdicts
        if verdict.evidence_state is EvidenceState.STRUCTURAL_ONLY
    )

    blockers: list[LineageGateBlocker] = []
    if missing:
        blockers.append(LineageGateBlocker.MISSING_SENSOR_FAMILIES)
    if not verdicts:
        blockers.append(LineageGateBlocker.NO_RECORDS)
    if refused or structural_only:
        blockers.append(LineageGateBlocker.UNVERIFIED_RECORDS)
    if not approved_provider_evidence:
        blockers.append(LineageGateBlocker.NO_APPROVED_PROVIDER_EVIDENCE)
    if not duplicate_engine_present:
        blockers.append(LineageGateBlocker.DUPLICATE_REVISION_ENGINE_ABSENT)
    blockers.append(LineageGateBlocker.REPLAY_BINDING_DEFERRED)

    closed = not blockers
    return LineageGateDisposition(
        state="CLOSED" if closed else "NOT_CLOSED",
        closed=closed,
        blockers=tuple(blockers),
        covered_families=covered,
        missing_families=missing,
        verified_records=verified,
        refused_records=refused,
        structural_only_records=structural_only,
    )
