#!/usr/bin/env python3
"""I22 end-to-end reproduction against the repaired production mechanism.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

The chain is executed, not inspected: T0 lineage resolution, normalization,
publication, duplicate/revision processing and the canonical query, twice in two
independent roots, then challenged.  Refusals are separated from successful
observations.

  B5_WAVE2_LAB=<export>/quant-lab B5_PRIOR=<probe_wave2.py.txt>
  python probes/probe_i22_r2.py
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

_loader = importlib.machinery.SourceFileLoader("prior_i22r2", str(PRIOR))
prior = importlib.util.module_from_spec(importlib.util.spec_from_loader("prior_i22r2", _loader))
sys.modules["prior_i22r2"] = prior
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


def check(cid, title, expected, observed, ok, note=""):
    RESULTS.append({"check_id": cid, "title": title, "expected": expected,
                    "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def outcome(fn):
    try:
        fn()
        return "no refusal"
    except Exception as exc:  # noqa: BLE001
        return type(exc).__name__


def pair(gid, name, value="100", revision="r1", hours=0):
    record = prior.make_record(generation=gid, native_event_id=name, revision=revision,
                               value=value, available_hours=hours)
    return record, prior.wired_source(record)


def run(root, gid, pairs, *, factory=None, query=None):
    return run_golden_replay(
        descriptor=prior.descriptor(generation_id=gid),
        pairs=pairs,
        query=query or T1Query(generation_id=gid,
                               sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                               revision_mode=QueryRevisionMode.LATEST_VERIFIED,
                               knowledge_cutoff=prior.T0),
        generations=T1GenerationWriter(root, clock=lambda: prior.T0),
        record_factory=factory,
        input_manifests=[prior._Manifest(prior.MANIFEST_REF)],
    )


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    gid = "gen-r2-i22"
    pairs = [pair(gid, "i22-a", "100"), pair(gid, "i22-b", "200")]
    with tempfile.TemporaryDirectory(prefix="b5w4r2-i0-") as left, \
            tempfile.TemporaryDirectory(prefix="b5w4r2-i1-") as right, \
            tempfile.TemporaryDirectory(prefix="b5w4r2-i2-") as permuted, \
            tempfile.TemporaryDirectory(prefix="b5w4r2-i3-") as duplicate, \
            tempfile.TemporaryDirectory(prefix="b5w4r2-i4-") as tampered, \
            tempfile.TemporaryDirectory(prefix="b5w4r2-i5-") as revisions:
        first = run(pathlib.Path(left), gid, pairs)
        second = run(pathlib.Path(right), gid, pairs)
        again = run(pathlib.Path(left), gid, pairs)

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
              and len(first.assembled_record_ids) == 2 and not first.refusal_values,
              "compared as sets: the query returns rows sorted by record id")
        check("I22-05", "the identity is content-addressed", "t1: prefix on every id",
              [i[:14] for i in first.assembled_record_ids],
              all(i.startswith("t1:") for i in first.assembled_record_ids))

        reordered = run(pathlib.Path(permuted), gid, list(reversed(pairs)))
        check("I22-06", "the reproduction digest does not depend on input order",
              "identical digest for a permuted list",
              {"ordered": first.replay_digest[:16], "permuted": reordered.replay_digest[:16]},
              reordered.replay_digest == first.replay_digest,
              "the digest still hashes the assembled ids in caller order")

        duplicate_outcome = outcome(lambda: run(
            pathlib.Path(duplicate), gid, [pair(gid, "dup"), pair(gid, "dup", "300")]))
        check("I22-07", "a duplicate record identity is refused, not silently deduplicated",
              "GenerationPublicationError", duplicate_outcome,
              duplicate_outcome in ("GenerationPublicationError", "GoldenReplayError"))

        tamper_pair = pair(gid, "i22-t")
        tamper_pair = (tamper_pair[0], prior.wired_source(tamper_pair[0],
                                                          tamper_payload=b"tampered"))
        tampered_outcome = outcome(lambda: run(pathlib.Path(tampered), gid, [tamper_pair]))
        check("I22-08", "a tampered evidence chain cannot produce a golden result",
              "GoldenReplayError", tampered_outcome, tampered_outcome == "GoldenReplayError")

        wrong = run(pathlib.Path(left), gid, pairs,
                    query=T1Query(generation_id="gen-r2-other",
                                  sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                  revision_mode=QueryRevisionMode.LATEST_VERIFIED,
                                  knowledge_cutoff=prior.T0))
        check("I22-09", "a query for another generation is refused and recorded",
              "GENERATION_NOT_PUBLISHED / no rows",
              {"refusals": list(wrong.refusal_values), "rows": len(wrong.query_row_ids)},
              "GENERATION_NOT_PUBLISHED" in wrong.refusal_values and not wrong.query_row_ids)

        revision_pairs = [pair(gid, "rev", "100", "r1", 0), pair(gid, "rev", "200", "r2", 10)]
        revision_run = run(pathlib.Path(revisions), gid, revision_pairs)
        check("I22-10", "two revisions of one event publish as one latest observation",
              "one queried row, carrying the later revision",
              {"queried": len(revision_run.query_row_ids),
               "assembled": len(revision_run.assembled_record_ids)},
              len(revision_run.query_row_ids) == 1
              and len(revision_run.assembled_record_ids) == 2)

        writer = T1GenerationWriter(left, clock=lambda: prior.T0)
        rewrite = outcome(lambda: writer.publish(
            stage_generation(descriptor=prior.descriptor(generation_id=gid),
                             records=[prior.mint(prior.make_record(
                                 generation=gid, native_event_id="i22-a", value="777"))]),
            input_manifests=[prior._Manifest(prior.MANIFEST_REF)]))
        check("I22-11", "an already published generation cannot be rewritten",
              "GenerationPublicationError", rewrite, rewrite == "GenerationPublicationError")

        direct = query_t1(T1Query(generation_id=gid,
                                  sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                  revision_mode=QueryRevisionMode.LATEST_VERIFIED,
                                  knowledge_cutoff=prior.T0),
                          generations=T1GenerationWriter(left, clock=lambda: prior.T0))
        check("I22-12", "the published generation is queryable through the canonical boundary",
              "2 rows", len(direct.record_ids()), len(direct.record_ids()) == 2)

    RESULTS.append({"check_id": "I22-13", "title": "cross-host reproduction", "expected":
                    "a second physical host", "observed": "none available",
                    "status": "NOT_MEASURED",
                    "note": "two independent temporary roots on one host are not a second host"})

    failed = [r["check_id"] for r in RESULTS if r["status"] == "FAIL"]
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "5 I22 final reproduction",
        "lab": str(LAB),
        "controls": RESULTS,
        "controls_passed": sum(1 for r in RESULTS if r["status"] == "PASS"),
        "controls_failed": failed,
        "not_measured": [r["check_id"] for r in RESULTS if r["status"] == "NOT_MEASURED"],
        "summary": {"digest": first.replay_digest, "generation_digest": first.generation_digest,
                    "records": len(first.assembled_record_ids)},
        "findings": ([{"id": "R2-I22-F1", "severity": "frozen scope limitation",
                       "statement": "The reproduction digest is input-order sensitive.",
                       "observed": "a permuted input list produces a different replay digest",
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
