#!/usr/bin/env python3
"""I22 end-to-end reproduction against the repaired production mechanism.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

T0 resolution, normalization, publication, duplicate/revision processing and the
canonical query are executed twice in independent roots.  Refusals are separated
from successful observations, and the repaired generation-targeting check is
measured directly (a query for another generation raises rather than returning a
result the replay would silently accept).

  B5_WAVE2_LAB=<repair worktree>/quant-lab B5_PRIOR=<probe_wave2.py.txt>
  python probes/probe_i22_r3.py
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import pathlib
import sys
import tempfile

LAB = pathlib.Path(os.environ["B5_WAVE2_LAB"]).resolve()
sys.path.insert(0, str(LAB / "src"))
PRIOR = pathlib.Path(os.environ["B5_PRIOR"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))

_loader = importlib.machinery.SourceFileLoader("prior_r3i", str(PRIOR))
prior = importlib.util.module_from_spec(importlib.util.spec_from_loader("prior_r3i", _loader))
sys.modules["prior_r3i"] = prior
_loader.exec_module(prior)

from crypto_sensor_fabric.contracts.enums import SensorFamily  # noqa: E402
from crypto_sensor_fabric.normalization.generation import (  # noqa: E402
    T1GenerationWriter,
    stage_generation,
)
from crypto_sensor_fabric.normalization.query import (  # noqa: E402
    QueryRevisionMode,
    T1Query,
    query_t1,
)
from crypto_sensor_fabric.normalization.query.golden_replay import (  # noqa: E402
    GOLDEN_REPLAY_VERSION,
    GoldenReplayError,
    run_golden_replay,
)

RESULTS: list[dict] = []
GID = "gen-r3-i22"


def check(cid, title, expected, observed, ok, note=""):
    RESULTS.append({"check_id": cid, "title": title, "expected": expected,
                    "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def outcome(fn):
    try:
        fn()
        return "no refusal"
    except Exception as exc:  # noqa: BLE001
        return type(exc).__name__ + ":" + str(exc)[:160]


def pair(name, value="100", revision="r1", hours=0):
    record = prior.make_record(generation=GID, native_event_id=name, revision=revision,
                               value=value, available_hours=hours)
    return record, prior.wired_source(record)


def run(root, pairs, *, factory=None, query=None):
    return run_golden_replay(
        descriptor=prior.descriptor(generation_id=GID),
        pairs=pairs,
        query=query or T1Query(generation_id=GID,
                               sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                               revision_mode=QueryRevisionMode.LATEST_VERIFIED,
                               knowledge_cutoff=prior.T0),
        generations=T1GenerationWriter(root, clock=lambda: prior.T0),
        record_factory=factory,
        input_manifests=[prior._Manifest(prior.MANIFEST_REF)])


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pairs = [pair("i22-a", "100"), pair("i22-b", "200")]
    with tempfile.TemporaryDirectory(prefix="b5r3-i0-") as left, \
            tempfile.TemporaryDirectory(prefix="b5r3-i1-") as right, \
            tempfile.TemporaryDirectory(prefix="b5r3-i2-") as permuted, \
            tempfile.TemporaryDirectory(prefix="b5r3-i3-") as duplicate, \
            tempfile.TemporaryDirectory(prefix="b5r3-i4-") as tampered, \
            tempfile.TemporaryDirectory(prefix="b5r3-i5-") as revisions:
        first = run(pathlib.Path(left), pairs)
        second = run(pathlib.Path(right), pairs)
        again = run(pathlib.Path(left), pairs)

        check("I22-01", "the I22 surface names its version",
              "a b5-i22-golden-replay version", GOLDEN_REPLAY_VERSION,
              str(GOLDEN_REPLAY_VERSION).startswith("b5-i22-golden-replay-"))
        check("I22-02", "two independent roots reproduce one digest",
              "identical replay and generation digest",
              {"left": first.replay_digest[:16], "right": second.replay_digest[:16]},
              first.replay_digest == second.replay_digest
              and first.generation_digest == second.generation_digest)
        check("I22-03", "a repeated run in the same root is deterministic",
              "identical digest", again.replay_digest[:16],
              again.replay_digest == first.replay_digest)
        check("I22-04", "T0 resolution, normalization, publication and query all contribute",
              "assembled ids == queried ids, no refusals, two rows",
              {"assembled": len(first.assembled_record_ids),
               "queried": len(first.query_row_ids),
               "refusals": list(first.refusal_values)},
              set(first.assembled_record_ids) == set(first.query_row_ids)
              and len(first.assembled_record_ids) == 2 and not first.refusal_values)
        check("I22-05", "the identity is content-addressed", "t1: prefix on every id",
              [i[:14] for i in first.assembled_record_ids],
              all(i.startswith("t1:") for i in first.assembled_record_ids))

        reordered = run(pathlib.Path(permuted), list(reversed(pairs)))
        check("I22-06", "the reproduction digest does not depend on input order",
              "identical digest for a permuted list",
              {"ordered": first.replay_digest[:16], "permuted": reordered.replay_digest[:16],
               "flag": reordered.input_order_invariant},
              reordered.replay_digest == first.replay_digest,
              "the generated content digest is order-invariant but the replay digest still "
              "hashes the assembled ids in caller order")

        duplicate_outcome = outcome(lambda: run(
            pathlib.Path(duplicate), [pair("dup"), pair("dup", "300")]))
        check("I22-07", "a duplicate record identity is refused, not silently deduplicated",
              "GenerationPublicationError or GoldenReplayError", duplicate_outcome,
              duplicate_outcome.startswith("GenerationPublicationError"))

        tamper = pair("i22-t")
        tamper = (tamper[0], prior.wired_source(tamper[0], tamper_payload=b"tampered"))
        tampered_outcome = outcome(lambda: run(pathlib.Path(tampered), [tamper]))
        check("I22-08", "a tampered evidence chain cannot produce a golden result",
              "GoldenReplayError", tampered_outcome,
              tampered_outcome.startswith("GoldenReplayError"))

        other = T1Query(generation_id="gen-r3-other",
                        sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                        revision_mode=QueryRevisionMode.LATEST_VERIFIED,
                        knowledge_cutoff=prior.T0)
        wrong = outcome(lambda: run(pathlib.Path(left), pairs, query=other))
        wrong_again = outcome(lambda: run(pathlib.Path(left), pairs, query=other))
        check("I22-09", "a query for another generation is refused before evidence exists",
              "GoldenReplayError naming the different generation, twice",
              {"first": wrong[:80], "second": wrong_again[:80]},
              wrong.startswith("GoldenReplayError") and "different generation" in wrong
              and wrong_again == wrong,
              "the repair raises instead of returning a result the replay would accept")

        revision_pairs = [pair("rev", "100", "r1", 0), pair("rev", "200", "r2", 10)]
        revision_run = run(pathlib.Path(revisions), revision_pairs)
        check("I22-10", "two revisions of one event publish as one latest observation",
              "one queried row, two assembled records",
              {"queried": len(revision_run.query_row_ids),
               "assembled": len(revision_run.assembled_record_ids)},
              len(revision_run.query_row_ids) == 1
              and len(revision_run.assembled_record_ids) == 2)

        writer = T1GenerationWriter(left, clock=lambda: prior.T0)
        rewrite = outcome(lambda: writer.publish(
            stage_generation(descriptor=prior.descriptor(generation_id=GID),
                             records=[prior.mint(prior.make_record(
                                 generation=GID, native_event_id="i22-a", value="777"))]),
            input_manifests=[prior._Manifest(prior.MANIFEST_REF)]))
        check("I22-11", "an already published generation cannot be rewritten",
              "GenerationPublicationError", rewrite,
              rewrite.startswith("GenerationPublicationError"))

        direct = query_t1(T1Query(generation_id=GID,
                                  sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                  revision_mode=QueryRevisionMode.LATEST_VERIFIED,
                                  knowledge_cutoff=prior.T0),
                          generations=T1GenerationWriter(left, clock=lambda: prior.T0))
        check("I22-12", "the published generation is queryable through the canonical boundary",
              "2 rows", len(direct.record_ids()), len(direct.record_ids()) == 2)

        check("I22-13", "the query answered the generation the replay reproduced",
              "targeting flag true and the digest is the published one",
              {"targets": first.query_targets_reproduced_generation,
               "generation_digest": first.generation_digest[:16],
               "verified": first.generation_verified},
              first.query_targets_reproduced_generation is True
              and first.generation_verified is True)
        check("I22-14", "duplicate and revision processing actually ran on the replicated set",
              "2 duplicate groups, 2 revision groups, named classes and states",
              {"duplicate_groups": first.duplicate_group_count,
               "classes": list(first.duplicate_classes),
               "revision_groups": first.revision_groups,
               "selection_states": list(first.revision_selection_states)},
              first.duplicate_group_count == 2 and first.revision_groups == 2
              and bool(first.duplicate_classes) and bool(first.revision_selection_states))

    # The chain from RETAINED BYTES: decode -> production normalizer -> assembly ->
    # publication -> query, with the native projection measured.
    with tempfile.TemporaryDirectory(prefix="b5r3-i6-") as bytesroot:
        payloads = [(f"t0:{tag}", json.dumps({"tag": tag, "value": value}).encode("utf-8"))
                    for tag, value in (("b1", "100"), ("b2", "200"))]

        def normalizer(decoded):
            return prior.make_record(generation=GID, native_event_id=decoded["tag"],
                                     value=decoded["value"])

        source = prior.wired_source(normalizer({"tag": "b1", "value": "100"}))
        from_bytes = run_golden_replay(
            descriptor=prior.descriptor(generation_id=GID), pairs=[],
            query=T1Query(generation_id=GID,
                          sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                          revision_mode=QueryRevisionMode.LATEST_VERIFIED,
                          knowledge_cutoff=prior.T0),
            generations=T1GenerationWriter(pathlib.Path(bytesroot), clock=lambda: prior.T0),
            input_manifests=[prior._Manifest(prior.MANIFEST_REF)],
            t0_evidence=payloads, t0_source=source, decode=json.loads,
            normalizer=normalizer,
            project=lambda decoded: {"value": decoded["value"]},
            project_record=lambda record: {"value": str(record.oi_native_value)})
        check("I22-15", "retained T0 bytes resolve, normalize, publish and query",
              "2 rows, native values preserved, input and projection digests present",
              {"assembled": len(from_bytes.assembled_record_ids),
               "queried": len(from_bytes.query_row_ids),
               "preserved": from_bytes.native_values_preserved,
               "input_digest": bool(from_bytes.input_evidence_digest),
               "projection_digest": bool(from_bytes.native_projection_digest)},
              len(from_bytes.assembled_record_ids) == 2
              and set(from_bytes.assembled_record_ids) == set(from_bytes.query_row_ids)
              and from_bytes.native_values_preserved is True
              and from_bytes.input_evidence_digest is not None
              and from_bytes.native_projection_digest is not None
              and from_bytes.generation_verified is True)

    RESULTS.append({"check_id": "I22-16", "title": "cross-host reproduction",
                    "expected": "a second physical host", "observed": "none available",
                    "status": "NOT_MEASURED",
                    "note": "two independent temporary roots on one host are not a second host"})

    failed = [r["check_id"] for r in RESULTS if r["status"] == "FAIL"]
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "5 I22 final reproduction",
        "publication": os.environ.get("B5_PUBLICATION",
                                      "14eaa8f5b4a7b46b1ceb0188cada5d1cec408ea9"),
        "lab": str(LAB),
        "controls": RESULTS,
        "controls_passed": sum(1 for r in RESULTS if r["status"] == "PASS"),
        "controls_failed": failed,
        "not_measured": [r["check_id"] for r in RESULTS if r["status"] == "NOT_MEASURED"],
        "summary": {"digest": first.replay_digest, "generation_digest": first.generation_digest,
                    "records": len(first.assembled_record_ids),
                    "targets_reproduced_generation": first.query_targets_reproduced_generation},
        "findings": ([{"id": "R3-I22-F1", "severity": "frozen scope limitation",
                       "statement": "The replay digest remains input-order sensitive.",
                       "observed": "a permuted input list produces a different replay digest "
                                   "although input_order_invariant is "
                                   f"{reordered.input_order_invariant}",
                       "consequence": "A golden expectation must pin order as well as content."}]
                     if "I22-06" in failed else []),
        "limitations": ["No second host was available; cross-host reproducibility is not "
                        "demonstrated."],
    }
    (OUT / "05_i22.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    print(f"I22: {payload['controls_passed']}/{len(RESULTS)} passed; failing {failed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
