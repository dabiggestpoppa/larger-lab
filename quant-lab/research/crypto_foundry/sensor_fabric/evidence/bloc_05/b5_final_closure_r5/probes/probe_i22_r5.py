#!/usr/bin/env python3
"""I22 final reproduction at the canonicalised replay surface.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

The R3 audit measured I22-06 failing: a permuted input list produced a different
replay digest although the generation content digest was invariant.  The final
candidate claims to canonicalise the whole replay payload and to carry each
native projection with the record it belongs to.  This probe re-runs the
original permutation counterexample and the economic-substitution and
wrong-generation counterexamples on the same surface.

  B5_WAVE2_LAB=<FINAL worktree>/quant-lab B5_PRIOR=<probe_wave2.py.txt>
  python probes/probe_i22_r5.py
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import pathlib
import sys
import tempfile
from decimal import Decimal

LAB = pathlib.Path(os.environ["B5_WAVE2_LAB"]).resolve()
sys.path.insert(0, str(LAB / "src"))
PRIOR = pathlib.Path(os.environ["B5_PRIOR"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
FINAL = "12298a610d8490f1f5272c8806015faec37c3af2"

_loader = importlib.machinery.SourceFileLoader("prior_r5i", str(PRIOR))
prior = importlib.util.module_from_spec(importlib.util.spec_from_loader("prior_r5i", _loader))
sys.modules["prior_r5i"] = prior
_loader.exec_module(prior)

from crypto_sensor_fabric.contracts.enums import SensorFamily  # noqa: E402
from crypto_sensor_fabric.normalization.generation import (  # noqa: E402
    T1GenerationWriter,
    stage_generation,
)
from crypto_sensor_fabric.normalization.models import NativeQuantity  # noqa: E402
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
GID = "gen-r5-i22"


def check(cid, title, expected, observed, ok, note=""):
    RESULTS.append({"check_id": cid, "title": title, "expected": expected,
                    "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def outcome(fn):
    try:
        fn()
        return "no refusal"
    except Exception as exc:  # noqa: BLE001 - the refusal is the measurement
        return type(exc).__name__ + ":" + str(exc)[:200]


def pair(name, value="100", revision="r1", hours=0):
    record = prior.make_record(generation=GID, native_event_id=name, revision=revision,
                               value=value, available_hours=hours)
    return record, prior.wired_source(record)


def query(generation_id=GID):
    return T1Query(generation_id=generation_id,
                   sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                   revision_mode=QueryRevisionMode.LATEST_VERIFIED,
                   knowledge_cutoff=prior.T0)


def run(root, pairs, *, factory=None, t0_evidence=(), decode=None, normalizer=None,
        project=None, project_record=None, q=None):
    return run_golden_replay(
        descriptor=prior.descriptor(generation_id=GID),
        pairs=pairs,
        query=q or query(),
        generations=T1GenerationWriter(root, clock=lambda: prior.T0),
        record_factory=factory,
        input_manifests=[prior._Manifest(prior.MANIFEST_REF)],
        t0_evidence=t0_evidence, t0_source=prior.wired_source(
            prior.make_record(generation=GID, native_event_id="template")) if t0_evidence else None,
        decode=decode, normalizer=normalizer, project=project,
        project_record=project_record)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pairs = [pair("i22-a", "100"), pair("i22-b", "200")]
    with tempfile.TemporaryDirectory(prefix="b5r5-i0-") as left, \
            tempfile.TemporaryDirectory(prefix="b5r5-i1-") as right, \
            tempfile.TemporaryDirectory(prefix="b5r5-i2-") as permuted, \
            tempfile.TemporaryDirectory(prefix="b5r5-i3-") as duplicate, \
            tempfile.TemporaryDirectory(prefix="b5r5-i4-") as tampered, \
            tempfile.TemporaryDirectory(prefix="b5r5-i5-") as revisions, \
            tempfile.TemporaryDirectory(prefix="b5r5-i6-") as econ_value, \
            tempfile.TemporaryDirectory(prefix="b5r5-i7-") as econ_quantity:
        first = run(pathlib.Path(left), pairs)
        second = run(pathlib.Path(right), pairs)
        again = run(pathlib.Path(left), pairs)

        check("I22-01", "the I22 surface names its version",
              "a b5-i22-golden-replay version", GOLDEN_REPLAY_VERSION,
              str(GOLDEN_REPLAY_VERSION).startswith("b5-i22-golden-replay-"),
              "the final candidate advances the schema to -3 rather than reinterpreting -2")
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
        check("I22-06", "the complete replay digest is invariant under input permutation",
              "identical full digest, identical ids, flag true",
              {"ordered": first.replay_digest, "permuted": reordered.replay_digest,
               "ordered_ids": list(first.assembled_record_ids),
               "permuted_ids": list(reordered.assembled_record_ids),
               "flag": reordered.input_order_invariant},
              reordered.replay_digest == first.replay_digest
              and set(reordered.assembled_record_ids) == set(first.assembled_record_ids)
              and set(reordered.query_row_ids) == set(first.query_row_ids)
              and reordered.input_order_invariant is True,
              "the previous surface hashed the assembled ids in caller order")

        duplicate_outcome = outcome(lambda: run(
            pathlib.Path(duplicate), [pair("dup"), pair("dup", "300")]))
        check("I22-07", "a duplicate record identity is refused, not silently deduplicated",
              "a typed refusal before publication",
              duplicate_outcome,
              duplicate_outcome.startswith("GenerationPublicationError")
              or (duplicate_outcome.startswith("GoldenReplayError")
                  and ("one identity" in duplicate_outcome
                       or "DUPLICATE" in duplicate_outcome)),
              "the final surface names the duplicate identity directly; the refusal class is "
              "recorded rather than required to stay the older one")

        tamper = pair("i22-t")
        tamper = (tamper[0], prior.wired_source(tamper[0], tamper_payload=b"tampered"))
        tampered_outcome = outcome(lambda: run(pathlib.Path(tampered), [tamper]))
        check("I22-08", "a tampered evidence chain cannot produce a golden result",
              "GoldenReplayError", tampered_outcome,
              tampered_outcome.startswith("GoldenReplayError"))

        wrong = outcome(lambda: run(pathlib.Path(left), pairs, q=query("gen-r5-other")))
        wrong_again = outcome(lambda: run(pathlib.Path(left), pairs, q=query("gen-r5-other")))
        check("I22-09", "a query for another generation is refused before evidence exists",
              "GoldenReplayError naming the different generation, twice",
              {"first": wrong[:110], "second": wrong_again[:110]},
              wrong.startswith("GoldenReplayError") and "different generation" in wrong
              and wrong_again == wrong)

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

        direct = query_t1(query(), generations=T1GenerationWriter(left, clock=lambda: prior.T0))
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

        # -- economic substitution: same record id, altered value/quantity ---
        def keep_identity_change_value(stamped):
            return stamped.model_copy(update={"oi_native_value": Decimal("999")})

        def keep_identity_change_quantity(stamped):
            return stamped.model_copy(update={
                "native_values": (NativeQuantity(native_field_name="oi",
                                                 native_value=Decimal("999")),)})

        value_outcome = outcome(lambda: run(
            pathlib.Path(econ_value), pairs, factory=keep_identity_change_value))
        check("I22-17", "the same record id with an altered economic value is refused",
              "GoldenReplayError, never a published golden result",
              value_outcome, value_outcome.startswith("GoldenReplayError"),
              "identity and lineage are unchanged by construction")
        quantity_outcome = outcome(lambda: run(
            pathlib.Path(econ_quantity), pairs, factory=keep_identity_change_quantity))
        check("I22-18", "the same record id with an altered native quantity is refused",
              "GoldenReplayError", quantity_outcome,
              quantity_outcome.startswith("GoldenReplayError"))

    # -- record-to-evidence association under permutation -------------------
    with tempfile.TemporaryDirectory(prefix="b5r5-b0-") as assoc_a, \
            tempfile.TemporaryDirectory(prefix="b5r5-b1-") as assoc_b:
        payloads = [(f"t0:{tag}", json.dumps({"tag": tag, "value": value}).encode("utf-8"))
                    for tag, value in (("b1", "100"), ("b2", "200"))]

        def normalizer(decoded):
            return prior.make_record(generation=GID, native_event_id=decoded["tag"],
                                     value=decoded["value"])

        def association_run(root, t0_order, pair_order):
            return run(
                pathlib.Path(root), pair_order, t0_evidence=t0_order,
                decode=json.loads, normalizer=normalizer,
                project=lambda decoded: {"value": decoded["value"]},
                project_record=lambda record: {"value": str(record.oi_native_value)})

        forward = association_run(assoc_a, payloads, pairs)
        reverse = association_run(assoc_b, list(reversed(payloads)), list(reversed(pairs)))
        check("I22-19", "each native projection stays with the record it came from",
              "identical projection digest, preserved values, identical full digest",
              {"forward": forward.native_projection_digest,
               "reverse": reverse.native_projection_digest,
               "forward_preserved": forward.native_values_preserved,
               "reverse_preserved": reverse.native_values_preserved,
               "forward_digest": forward.replay_digest[:16],
               "reverse_digest": reverse.replay_digest[:16]},
              forward.native_projection_digest == reverse.native_projection_digest
              and forward.replay_digest == reverse.replay_digest
              and forward.native_values_preserved is True
              and reverse.native_values_preserved is True,
              "the previous surface carried projections in a parallel list; a permutation "
              "could move one onto another record")

        preserved = forward.native_values_preserved
        check("I22-20", "the retained-bytes chain still preserves native values",
              "4 assembled (2 pairs + 2 T0), 4 queried, projection digest present",
              {"assembled": len(forward.assembled_record_ids),
               "queried": len(forward.query_row_ids),
               "preserved": preserved,
               "projection_digest": bool(forward.native_projection_digest)},
              len(forward.assembled_record_ids) == 4
              and set(forward.assembled_record_ids) == set(forward.query_row_ids)
              and preserved is True and forward.native_projection_digest is not None,
              "this run carries both direct pairs and T0 evidence; the pure T0 shape is "
              "measured separately in probe_i22_r3's I22-15 control")

    RESULTS.append({"check_id": "I22-16", "title": "cross-host reproduction",
                    "expected": "a second physical host", "observed": "none available",
                    "status": "NOT_MEASURED",
                    "note": "two independent temporary roots on one host are not a second host"})

    failed = [r["check_id"] for r in RESULTS if r["status"] == "FAIL"]
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "4 I22 determinism closure",
        "candidate": FINAL,
        "lab": str(LAB),
        "controls": RESULTS,
        "controls_passed": sum(1 for r in RESULTS if r["status"] == "PASS"),
        "controls_failed": failed,
        "not_measured": [r["check_id"] for r in RESULTS if r["status"] == "NOT_MEASURED"],
        "summary": {"digest": first.replay_digest,
                    "generation_digest": first.generation_digest,
                    "records": len(first.assembled_record_ids),
                    "targets_reproduced_generation": first.query_targets_reproduced_generation},
        "findings": ([{
            "id": "R5-I22-F1", "severity": "material",
            "statement": "The replay digest is input-order sensitive at the final candidate.",
            "observed": {"ordered": first.replay_digest, "permuted": reordered.replay_digest},
            "consequence": "A golden expectation would have to pin caller order.",
        }] if "I22-06" in failed else []),
        "limitations": ["No second host was available; cross-host reproducibility is not "
                        "demonstrated."],
    }
    (OUT / "04_i22.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    print(f"I22: {payload['controls_passed']}/{len(RESULTS)}; failing {failed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
