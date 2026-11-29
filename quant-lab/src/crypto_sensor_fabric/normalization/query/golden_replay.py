"""I22 CANDIDATE - one offline, checksum-pinned T0 -> T1 golden replay.

The replay is the whole chain, not a query over pre-built rows: retained T0
evidence is decoded and projected, each envelope is assembled against the real
evidence source (I16), the assembled set is staged and published as one
generation (I18), the generation is verified, duplicates and revisions are
measured (I17), and the canonical boundary answers one query over it (I19).  The
result is a single digest over the input evidence, the native projection, the
record identities, the generation digest, the returned rows, the typed exclusions
and absences, the authority states and the refusals -- so a reproduction either
matches or names what moved.

Three outcome classes stay distinct and are labelled in the evidence:
``SYNTHETIC`` (fixtures), ``PARTIAL_PROVIDER`` (real provider evidence without a
ratified corpus) and ``RATIFIED_GOLDEN`` (a ratified golden corpus).  Only a
``RATIFIED_GOLDEN`` outcome could support ``GOLDEN_T0_T1_GATE``; this module never
claims one on its own.

No network, no wall clock, no random ids.  Every digest is over data the caller
supplied, so this module cannot manufacture a golden result: it can only report
what the frozen chain produced.
"""

from __future__ import annotations

import hashlib
import json
from typing import Callable, Iterable, Mapping

from pydantic import ConfigDict

from ..duplicates import group_duplicates, registration_for, select_as_known_then
from ..duplicates.enums import DedupeStrength
from ..lineage import GenerationDescriptor, assemble_lineage
from ..models import NormalizationModelBase, OpaqueIdentifier
from ..generation import T1GenerationWriter, stage_generation
from .models import T1Query
from .boundary import query_t1

__all__ = [
    "GOLDEN_REPLAY_VERSION",
    "GOLDEN_OUTCOME_CLASSES",
    "GoldenReplayError",
    "GoldenReplayEvidence",
    "run_golden_replay",
]

GOLDEN_REPLAY_VERSION = "b5-i22-golden-replay-3"

#: The three outcome classes.  They are not interchangeable, and only the third
#: can ever be evidence for the golden gate.
GOLDEN_OUTCOME_CLASSES = ("SYNTHETIC", "PARTIAL_PROVIDER", "RATIFIED_GOLDEN")


class GoldenReplayError(RuntimeError):
    """The chain refused before a golden result could exist."""

    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


class GoldenReplayEvidence(NormalizationModelBase):
    """What one end-to-end replay measured, bound into a single digest."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: OpaqueIdentifier = GOLDEN_REPLAY_VERSION
    outcome_class: OpaqueIdentifier = "SYNTHETIC"
    generation_id: OpaqueIdentifier
    generation_digest: OpaqueIdentifier
    generation_verified: bool
    input_evidence_digest: OpaqueIdentifier | None = None
    native_projection_digest: OpaqueIdentifier | None = None
    native_values_preserved: bool | None = None
    envelope_preserved: bool = True
    duplicate_group_count: int = 0
    duplicate_classes: tuple[OpaqueIdentifier, ...] = ()
    revision_selection_states: tuple[OpaqueIdentifier, ...] = ()
    assembled_record_ids: tuple[OpaqueIdentifier, ...]
    identity_digests: tuple[OpaqueIdentifier, ...] = ()
    duplicate_candidate_ids: tuple[OpaqueIdentifier, ...] = ()
    revision_groups: int = 0
    query_targets_reproduced_generation: bool
    query_row_ids: tuple[OpaqueIdentifier, ...]
    absence_reasons: tuple[OpaqueIdentifier, ...]
    exclusion_summary: tuple[OpaqueIdentifier, ...] = ()
    authority_states: tuple[OpaqueIdentifier, ...] = ()
    refusal_values: tuple[OpaqueIdentifier, ...]
    input_order_invariant: bool
    replay_digest: OpaqueIdentifier


def _canonical_digest(payload: object) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _bytes_digest(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _field_digest(value: object) -> str:
    """Digest of one field's canonical form, for exact preservation checks."""
    encoded = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def run_golden_replay(
    *,
    descriptor: GenerationDescriptor,
    pairs: Iterable[tuple[object, object]],
    query: T1Query,
    generations: T1GenerationWriter,
    record_factory: Callable[[object], object] | None = None,
    family_evidence: Mapping[str, Mapping[str, object]] | None = None,
    input_manifests: Iterable[object] = (),
    t0_evidence: Iterable[tuple[str, bytes]] = (),
    t0_source: object = None,
    decode: Callable[[bytes], Mapping] | None = None,
    normalizer: Callable[[Mapping], object] | None = None,
    project: Callable[[Mapping], Mapping] | None = None,
    project_record: Callable[[object], Mapping] | None = None,
    outcome_class: str = "SYNTHETIC",
) -> GoldenReplayEvidence:
    """Assemble, publish, verify and query ONE deterministic offline slice.

    ``pairs`` are ``(envelope, evidence source)`` tuples, optionally produced
    from ``t0_evidence`` by ``decode`` and ``normalizer``.  ``project`` and
    ``project_record`` measure native-value preservation: the projection taken
    from the raw evidence must equal the projection taken from the normalized
    record.  ``record_factory`` is applied AFTER assembly, so the lineage verdict
    is always the chain's and a factory cannot substitute an envelope the chain
    already validated: every validated field is compared before and after, not
    only the identity, because the deterministic identity deliberately excludes
    economic values.  Fields the factory adds for its family model are checked
    against ``family_evidence`` (independently derived native values, keyed by
    record id), so a legitimate adaptation is verified rather than assumed.
    """
    if outcome_class not in GOLDEN_OUTCOME_CLASSES:
        raise GoldenReplayError(f"unknown outcome class {outcome_class!r}")

    evidence_digests: list[str] = []
    # The projection travels with the evidence it came from, never in a parallel
    # list: a projection that is merely positionally related to a record stops
    # being related the moment anything is reordered (I22-06).
    entries: list[tuple[object, object, object | None]] = [
        (envelope, source, None) for envelope, source in pairs
    ]
    for reference, payload in t0_evidence:
        if decode is None or normalizer is None:
            raise GoldenReplayError(
                "t0_evidence needs a decoder and a normalizer; raw bytes are "
                "never interpreted implicitly"
            )
        evidence_digests.append(f"{reference}:{_bytes_digest(payload)}")
        decoded = decode(payload)
        projection = project(decoded) if project is not None else None
        entries.append((normalizer(decoded), t0_source, projection))

    assembled = []
    for index, (envelope, source, _projection) in enumerate(entries):
        stamped, verdict = assemble_lineage(
            envelope, generation=descriptor, source=source
        )
        if stamped is None:
            refusal = getattr(verdict, "refusal", None)
            raise GoldenReplayError(f"envelope {index} did not assemble: {refusal}")
        assembled.append(stamped)

    if not assembled:
        raise GoldenReplayError("a golden replay needs at least one assembled row")

    # A record factory may reshape the record for the boundary's family model,
    # but it may not change WHICH record the chain validated, nor WHAT the chain
    # validated about it.  Identity alone is not enough: the deterministic
    # identity excludes economic values, so a factory could keep the id and
    # rewrite a price (Wave 4 R2).
    fabricated = [record.model_dump(mode="json") for record in assembled]
    built_records = [
        record_factory(record) if record_factory is not None else record
        for record in assembled
    ]
    for index, (before, after) in enumerate(zip(fabricated, built_records)):
        after_dump = (
            after.model_dump(mode="json")
            if hasattr(after, "model_dump")
            else dict(getattr(after, "__dict__", {}))
        )
        if "t1_record_id" in after_dump and after_dump[
            "t1_record_id"
        ] != before.get("t1_record_id"):
            raise GoldenReplayError(
                "the record factory substituted a different record identity; a "
                "factory may reshape a record, never replace it"
            )
        for field_name, expected in before.items():
            if field_name not in after_dump:
                raise GoldenReplayError(
                    f"record {index}: the factory dropped the validated field "
                    f"{field_name!r}; a reshaped record must carry every field "
                    "the chain verified"
                )
            if _field_digest(after_dump[field_name]) != _field_digest(expected):
                # Lineage, provider, source revision, timestamps and the native
                # values all live here, so changing any of them is caught even
                # though the identity would be unchanged.
                raise GoldenReplayError(
                    f"record {index}: the factory changed the validated field "
                    f"{field_name!r}; the identity may be preserved while the "
                    "economic or lineage content is rewritten, so content must "
                    "be preserved too"
                )
        introduced = {
            name: value
            for name, value in after_dump.items()
            if name not in before and value not in (None, "", [], {}, ())
        }
        if introduced:
            expected_native = None
            if family_evidence is not None:
                record_id = before.get("t1_record_id") or ""
                expected_native = family_evidence.get(record_id) or family_evidence.get(
                    "*"
                )
            if expected_native is None:
                raise GoldenReplayError(
                    f"record {index}: the factory introduced the family fields "
                    f"{sorted(introduced)} with no independently derived native "
                    "evidence; a family adaptation is verified, not trusted"
                )
            unverified = sorted(
                name for name in introduced if name not in expected_native
            )
            if unverified:
                raise GoldenReplayError(
                    f"record {index}: native evidence does not cover the family "
                    f"fields {unverified}"
                )
            disagreements = sorted(
                name
                for name, value in introduced.items()
                if _field_digest(value) != _field_digest(expected_native[name])
            )
            if disagreements:
                raise GoldenReplayError(
                    f"record {index}: the family fields {disagreements} disagree "
                    "with the independently derived native evidence"
                )

    record_ids = [record.t1_record_id or "" for record in built_records]
    if len(set(record_ids)) != len(record_ids):
        raise GoldenReplayError(
            "the replay assembled two rows with one identity; a generation is a "
            "set of distinct rows, so nothing downstream could tell them apart"
        )
    projected = [
        (record_ids[index], entry[2])
        for index, entry in enumerate(entries)
        if entry[2] is not None
    ]

    if project_record is not None and projected:
        by_id = dict(zip(record_ids, built_records))
        preserved = [
            _canonical_digest(project_record(by_id[record_id]))
            == _canonical_digest(projection)
            for record_id, projection in projected
        ]
        native_values_preserved: bool | None = all(preserved)
    else:
        native_values_preserved = None

    staged = stage_generation(descriptor=descriptor, records=built_records)
    # Input-order invariance: the generation's own content digest must not depend
    # on the order the records arrived in.
    reversed_stage = stage_generation(
        descriptor=descriptor, records=list(reversed(built_records))
    )
    generation_order_invariant = (
        staged.record.content_digest == reversed_stage.record.content_digest
    )

    receipt = generations.publish(staged, input_manifests=input_manifests)
    if receipt.generation_id != descriptor.generation_id:
        raise GoldenReplayError("the published generation id changed")
    integrity = generations.verify(receipt.generation_id)

    # Duplicate and revision handling is EXECUTED on the replicated records, not
    # summarized from their flags: the production engine groups them and the
    # production selector resolves each identity at the cut-off.
    try:
        registrations = [
            registration_for(
                record, dedupe_strength=DedupeStrength.HARD_PROVIDER_ID
            )
            for record in built_records
        ]
        grouping = group_duplicates(registrations)
        duplicate_group_count = len(grouping.groups)
        duplicate_classes = tuple(
            sorted({group.duplicate_class.value for group in grouping.groups})
        )
        contradictions = sorted(
            group.group_key
            for group in grouping.groups
            if group.conflict.value == "CONTRADICTORY_VALUE"
        )
        if contradictions:
            # Two acquisitions of one identity disagree about the value.  The
            # taxonomy forbids resolving that silently, and a replay that picks
            # one would be inventing an observation.
            raise GoldenReplayError(
                "the replicated records contain contradictory duplicates: "
                f"{contradictions}"
            )
        selection_states: tuple[str, ...] = ()
        selection_cutoff = query.knowledge_cutoff
        if selection_cutoff is None:
            known = [
                record.market_available_at
                for record in built_records
                if record.market_available_at is not None
            ]
            selection_cutoff = max(known) if known else None
        if selection_cutoff is not None:
            selection_states = tuple(
                sorted(
                    {
                        entry.state.value
                        for entry in select_as_known_then(
                            grouping, cutoff=selection_cutoff
                        ).entries
                    }
                )
            )
    except ValueError as error:
        raise GoldenReplayError(
            "the duplicate/revision engine refused the replicated records: "
            f"{error}"
        ) from error

    result = query_t1(query, generations=generations)

    if (
        result.generation_id != receipt.generation_id
        or result.generation_digest != receipt.content_digest
    ):
        raise GoldenReplayError(
            "the query answered against a different generation than the one "
            "reproduced: a replay that does not bind its own generation proves "
            "nothing about it"
        )

    exclusion_summary = tuple(
        f"{entry.reason}:{entry.provider}/{entry.venue}/"
        f"{entry.native_instrument or ''}:{entry.record_count}"
        for entry in result.record_exclusions
    )
    authority_states = tuple(
        sorted(
            {
                *(f"replay_binding:{summary.state}" for summary in result.replay_binding_verdicts),
                *(("integration:" + result.integration_state,) if result.integration_state else ()),
            }
        )
    )
    def _payload(
        records: list[object], projections: list[tuple[str, object]]
    ) -> dict:
        """The replay evidence, canonicalised so order cannot enter the digest.

        Every unordered collection is sorted, and a projection is recorded
        together with the id of the record it belongs to, so permuting the input
        cannot move a projection onto another record.
        """
        groups: dict[str, set[str]] = {}
        ids: list[str] = []
        duplicates: set[str] = set()
        for record in records:
            record_id = record.t1_record_id or ""
            ids.append(record_id)
            groups.setdefault(
                str(getattr(record, "native_event_id", record_id)), set()
            ).add(record.source_revision_id or "")
            if "DUPLICATE_CANDIDATE" in {
                getattr(flag, "value", flag)
                for flag in (getattr(record, "quality_flags", ()) or ())
            }:
                duplicates.add(record_id)
        return {
            "schema_version": GOLDEN_REPLAY_VERSION,
            "outcome_class": outcome_class,
            "generation_id": receipt.generation_id,
            "generation_digest": receipt.content_digest,
            "generation_verified": integrity.verified,
            "input_evidence_digest": (
                _canonical_digest(sorted(evidence_digests))
                if evidence_digests
                else None
            ),
            "native_projection_digest": (
                _canonical_digest(
                    sorted(
                        (record_id, _canonical_digest(projection))
                        for record_id, projection in projections
                    )
                )
                if projections
                else None
            ),
            "native_values_preserved": native_values_preserved,
            "envelope_preserved": True,
            "duplicate_group_count": duplicate_group_count,
            "duplicate_classes": list(duplicate_classes),
            "revision_selection_states": list(selection_states),
            "assembled_record_ids": sorted(ids),
            "identity_digests": sorted(
                k + ":" + ",".join(sorted(v)) for k, v in groups.items()
            ),
            "duplicate_candidate_ids": sorted(duplicates),
            "revision_groups": len(groups),
            "query_targets_reproduced_generation": True,
            "query_row_ids": sorted(result.record_ids()),
            "absence_reasons": [absence.reason for absence in result.absences],
            "exclusion_summary": list(exclusion_summary),
            "authority_states": list(authority_states),
            "refusal_values": [refusal.value for refusal in result.refusals],
        }

    payload = _payload(built_records, projected)
    permuted = _payload(
        list(reversed(built_records)), list(reversed(projected))
    )
    # The declared invariance now describes the WHOLE reproduction evidence: the
    # digest is recomputed from a permuted replication and must not move.  The
    # previous version compared only the generation writer's digest while the
    # replay digest itself changed (I22-06).
    order_invariant = (
        generation_order_invariant
        and _canonical_digest(payload) == _canonical_digest(permuted)
    )
    payload["input_order_invariant"] = order_invariant

    return GoldenReplayEvidence(
        outcome_class=outcome_class,
        generation_id=receipt.generation_id,
        generation_digest=receipt.content_digest,
        generation_verified=integrity.verified,
        input_evidence_digest=payload["input_evidence_digest"],
        native_projection_digest=payload["native_projection_digest"],
        native_values_preserved=native_values_preserved,
        envelope_preserved=True,
        duplicate_group_count=duplicate_group_count,
        duplicate_classes=duplicate_classes,
        revision_selection_states=selection_states,
        assembled_record_ids=tuple(payload["assembled_record_ids"]),
        identity_digests=tuple(payload["identity_digests"]),
        duplicate_candidate_ids=tuple(payload["duplicate_candidate_ids"]),
        revision_groups=payload["revision_groups"],
        query_targets_reproduced_generation=payload[
            "query_targets_reproduced_generation"
        ],
        query_row_ids=tuple(payload["query_row_ids"]),
        absence_reasons=tuple(absence.reason for absence in result.absences),
        exclusion_summary=exclusion_summary,
        authority_states=authority_states,
        refusal_values=tuple(refusal.value for refusal in result.refusals),
        input_order_invariant=order_invariant,
        replay_digest=_canonical_digest(payload),
    )
