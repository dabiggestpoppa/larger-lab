"""I22 CANDIDATE - one offline, checksum-pinned T0 -> T1 golden replay.

The replay is the whole chain, not a query over pre-built rows: each envelope is
assembled against the real evidence source (I16), the assembled set is staged and
published as one generation (I18), and the canonical boundary answers one query
over it (I19).  The result is a single digest over the record ids, the generation
digest, the returned rows, the typed absences and the refusals -- so a
reproduction either matches byte for byte or names what moved.

No network, no wall clock, no random ids.  The evidence digest is over data the
caller supplied, so this module cannot manufacture a golden result: it can only
report what the frozen chain produced.
"""

from __future__ import annotations

import hashlib
import json
from typing import Callable, Iterable

from pydantic import ConfigDict

from ..lineage import GenerationDescriptor, assemble_lineage
from ..models import NormalizationModelBase, OpaqueIdentifier
from ..generation import T1GenerationWriter, stage_generation
from .models import T1Query
from .boundary import query_t1

__all__ = [
    "GOLDEN_REPLAY_VERSION",
    "GoldenReplayError",
    "GoldenReplayEvidence",
    "run_golden_replay",
]

GOLDEN_REPLAY_VERSION = "b5-i22-golden-replay-1"


class GoldenReplayError(RuntimeError):
    """The chain refused before a golden result could exist."""

    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


class GoldenReplayEvidence(NormalizationModelBase):
    """What one end-to-end replay measured, bound into a single digest."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: OpaqueIdentifier = GOLDEN_REPLAY_VERSION
    generation_id: OpaqueIdentifier
    generation_digest: OpaqueIdentifier
    assembled_record_ids: tuple[OpaqueIdentifier, ...]
    query_row_ids: tuple[OpaqueIdentifier, ...]
    absence_reasons: tuple[OpaqueIdentifier, ...]
    refusal_values: tuple[OpaqueIdentifier, ...]
    replay_digest: OpaqueIdentifier


def _canonical_digest(payload: object) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def run_golden_replay(
    *,
    descriptor: GenerationDescriptor,
    pairs: Iterable[tuple[object, object]],
    query: T1Query,
    generations: T1GenerationWriter,
    record_factory: Callable[[object], object] | None = None,
    input_manifests: Iterable[object] = (),
) -> GoldenReplayEvidence:
    """Assemble, publish and query ONE deterministic offline slice.

    ``pairs`` are ``(envelope, evidence source)`` tuples.  A pair whose lineage
    does not resolve is a refusal, never a skipped row: a golden slice with a
    silently missing record would reproduce a different universe.

    ``record_factory`` turns the assembled envelope into the family record the
    boundary parses (the same merge the per-family normalizer performs).  It is
    applied AFTER assembly, so the lineage verdict is always the chain's.
    """
    assembled = []
    for index, (envelope, source) in enumerate(pairs):
        stamped, verdict = assemble_lineage(
            envelope, generation=descriptor, source=source
        )
        if stamped is None:
            refusal = getattr(verdict, "refusal", None)
            raise GoldenReplayError(
                f"envelope {index} did not assemble: {refusal}"
            )
        if record_factory is not None:
            stamped = record_factory(stamped)
        assembled.append(stamped)

    if not assembled:
        raise GoldenReplayError("a golden replay needs at least one assembled row")

    staged = stage_generation(descriptor=descriptor, records=assembled)
    receipt = generations.publish(staged, input_manifests=input_manifests)
    if receipt.generation_id != descriptor.generation_id:
        raise GoldenReplayError("the published generation id changed")

    result = query_t1(query, generations=generations)
    record_ids = tuple(row.t1_record_id or "" for row in assembled)
    payload = {
        "schema_version": GOLDEN_REPLAY_VERSION,
        "generation_id": receipt.generation_id,
        "generation_digest": receipt.content_digest,
        "assembled_record_ids": list(record_ids),
        "query_row_ids": list(result.record_ids()),
        "absence_reasons": [
            absence.reason for absence in result.absences
        ],
        "refusal_values": [refusal.value for refusal in result.refusals],
    }
    return GoldenReplayEvidence(
        generation_id=receipt.generation_id,
        generation_digest=receipt.content_digest,
        assembled_record_ids=record_ids,
        query_row_ids=result.record_ids(),
        absence_reasons=tuple(absence.reason for absence in result.absences),
        refusal_values=tuple(refusal.value for refusal in result.refusals),
        replay_digest=_canonical_digest(payload),
    )
