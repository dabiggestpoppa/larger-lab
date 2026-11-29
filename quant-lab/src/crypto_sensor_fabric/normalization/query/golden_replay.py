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

GOLDEN_REPLAY_VERSION = "b5-i22-golden-replay-2"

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


def run_golden_replay(
    *,
    descriptor: GenerationDescriptor,
    pairs: Iterable[tuple[object, object]],
    query: T1Query,
    generations: T1GenerationWriter,
    record_factory: Callable[[object], object] | None = None,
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
    already validated: the assembled identities are compared before and after.
    """
    if outcome_class not in GOLDEN_OUTCOME_CLASSES:
        raise GoldenReplayError(f"unknown outcome class {outcome_class!r}")

    evidence_digests: list[str] = []
    native_pairs: list[object] = []
    built: list[tuple[object, object]] = []
    for reference, payload in t0_evidence:
        if decode is None or normalizer is None:
            raise GoldenReplayError(
                "t0_evidence needs a decoder and a normalizer; raw bytes are "
                "never interpreted implicitly"
            )
        evidence_digests.append(f"{reference}:{_bytes_digest(payload)}")
        decoded = decode(payload)
        if project is not None:
            native_pairs.append(project(decoded))
        built.append((normalizer(decoded), t0_source))
    pairs = list(pairs) + built

    assembled = []
    for index, (envelope, source) in enumerate(pairs):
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
    # but it may not change WHICH record the chain validated.
    fabricated = [
        record.model_dump()
        for record in assembled
    ]
    built_records = [
        record_factory(record) if record_factory is not None else record
        for record in assembled
    ]
    for before, after in zip(fabricated, built_records):
        if hasattr(after, "t1_record_id") and after.t1_record_id != before.get(
            "t1_record_id"
        ):
            raise GoldenReplayError(
                "the record factory substituted a different record identity; a "
                "factory may reshape a record, never replace it"
            )

    if project_record is not None and native_pairs:
        preserved = [
            _canonical_digest(project_record(record)) == _canonical_digest(expected)
            for record, expected in zip(built_records, native_pairs)
        ]
        native_values_preserved: bool | None = all(preserved) and len(
            preserved
        ) == len(native_pairs)
    else:
        native_values_preserved = None

    staged = stage_generation(descriptor=descriptor, records=built_records)
    # Input-order invariance: the generation's own content digest must not depend
    # on the order the records arrived in.
    reversed_stage = stage_generation(
        descriptor=descriptor, records=list(reversed(built_records))
    )
    order_invariant = (
        staged.record.content_digest == reversed_stage.record.content_digest
    )

    receipt = generations.publish(staged, input_manifests=input_manifests)
    if receipt.generation_id != descriptor.generation_id:
        raise GoldenReplayError("the published generation id changed")
    integrity = generations.verify(receipt.generation_id)

    result = query_t1(query, generations=generations)
    record_ids = tuple(record.t1_record_id or "" for record in built_records)
    duplicate_ids = tuple(
        sorted(
            {
                record.t1_record_id or ""
                for record in built_records
                if "DUPLICATE_CANDIDATE"
                in {
                    getattr(flag, "value", flag)
                    for flag in (getattr(record, "quality_flags", ()) or ())
                }
            }
        )
    )
    identity_groups: dict[str, set[str]] = {}
    for record in built_records:
        identity_groups.setdefault(
            str(getattr(record, "native_event_id", record.t1_record_id)), set()
        ).add(record.source_revision_id or "")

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
    payload = {
        "schema_version": GOLDEN_REPLAY_VERSION,
        "outcome_class": outcome_class,
        "generation_id": receipt.generation_id,
        "generation_digest": receipt.content_digest,
        "generation_verified": integrity.verified,
        "input_evidence_digest": (
            _canonical_digest(sorted(evidence_digests)) if evidence_digests else None
        ),
        "native_projection_digest": (
            _canonical_digest(native_pairs) if native_pairs else None
        ),
        "native_values_preserved": native_values_preserved,
        "assembled_record_ids": list(record_ids),
        "identity_digests": sorted(
            k + ":" + ",".join(sorted(v)) for k, v in identity_groups.items()
        ),
        "duplicate_candidate_ids": list(duplicate_ids),
        "revision_groups": len(identity_groups),
        "query_targets_reproduced_generation": (
            result.generation_id == receipt.generation_id
            and result.generation_digest == receipt.content_digest
        ),
        "query_row_ids": list(result.record_ids()),
        "absence_reasons": [absence.reason for absence in result.absences],
        "exclusion_summary": list(exclusion_summary),
        "authority_states": list(authority_states),
        "refusal_values": [refusal.value for refusal in result.refusals],
        "input_order_invariant": order_invariant,
    }
    return GoldenReplayEvidence(
        outcome_class=outcome_class,
        generation_id=receipt.generation_id,
        generation_digest=receipt.content_digest,
        generation_verified=integrity.verified,
        input_evidence_digest=payload["input_evidence_digest"],
        native_projection_digest=payload["native_projection_digest"],
        native_values_preserved=native_values_preserved,
        assembled_record_ids=record_ids,
        identity_digests=tuple(payload["identity_digests"]),
        duplicate_candidate_ids=duplicate_ids,
        revision_groups=len(identity_groups),
        query_targets_reproduced_generation=payload[
            "query_targets_reproduced_generation"
        ],
        query_row_ids=result.record_ids(),
        absence_reasons=tuple(absence.reason for absence in result.absences),
        exclusion_summary=exclusion_summary,
        authority_states=authority_states,
        refusal_values=tuple(refusal.value for refusal in result.refusals),
        input_order_invariant=order_invariant,
        replay_digest=_canonical_digest(payload),
    )
