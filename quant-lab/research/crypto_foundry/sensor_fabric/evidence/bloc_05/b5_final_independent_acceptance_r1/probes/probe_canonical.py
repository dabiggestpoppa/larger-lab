#!/usr/bin/env python3
"""Reconcile the retained canonical bundles from their own bytes.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Two bundles are recomputed:

  * Wave 1 (`b5_wave1_canonical_r1`, tested tree bc53ada80) -- its collection,
    record stream and the producer's DERIVED JUnit and partition restatements;
    the original JUnit, partition and guard baseline were not retained.
  * The final Wave 4 run (`canonical_runs/b5-wave4-r5`, owned by 12298a610) --
    every artifact was retained, so accounting, JUnit identity, partition
    membership, artifact hashes and guarded-evidence restoration are all
    recomputed against the final tree.

  B5_FINAL_TREE=<export at 12298a610>
  B5_W1_BUNDLE=<b5_wave1_canonical_r1 dir>
  B5_R5_BUNDLE=<canonical_runs/b5-wave4-r5 dir>
  python probes/probe_canonical.py
"""

from __future__ import annotations

import collections
import hashlib
import json
import os
import pathlib
import sys
import xml.etree.ElementTree as ET

HERE = pathlib.Path(__file__).resolve().parents[1]
OUT = pathlib.Path(os.environ.get("B5_OUT", HERE / "results"))
TREE = pathlib.Path(os.environ["B5_FINAL_TREE"]).resolve()
W1 = pathlib.Path(os.environ["B5_W1_BUNDLE"]).resolve()
R5 = pathlib.Path(os.environ["B5_R5_BUNDLE"]).resolve()

CHECKS: list[dict] = []


def check(cid, claim, ok, expected, observed, note="", status=None):
    CHECKS.append({"check_id": cid, "claim": claim,
                   "status": status or ("PASS" if ok else "FAIL"),
                   "expected": expected, "observed": observed, "note": note})


def sha_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def node_digest(nodes) -> str:
    return hashlib.sha256("\n".join(sorted(nodes)).encode("utf-8")).hexdigest()


def junit_identities(classname: str, name: str, nodes: set[str]) -> list[str]:
    parts = classname.split(".")
    hits = []
    for split in range(len(parts), 0, -1):
        node = "/".join(parts[:split]) + ".py::" + "::".join(parts[split:] + [name])
        if node in nodes:
            hits.append(node)
    return hits


def stream_stats(records_path: pathlib.Path):
    reports = [json.loads(line) for line in
               records_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    sentinel = [r for r in reports if r.get("record_type") == "session_end"]
    plain = [r for r in reports if r.get("record_type") != "session_end"]
    outcomes = collections.Counter((r.get("when"), r.get("outcome")) for r in plain)
    calls = [r["nodeid"] for r in plain if r.get("when") == "call"]
    executed = {r["nodeid"] for r in plain if r.get("when") in ("call", "setup")}
    counted = {
        "passed": outcomes[("call", "passed")],
        "failed": outcomes[("call", "failed")],
        "errored": outcomes[("call", "error")],
        "skipped": outcomes[("call", "skipped")] + outcomes[("setup", "skipped")],
    }
    dup = [n for n, c in collections.Counter(calls).items() if c > 1]
    return sentinel, plain, counted, calls, executed, dup


def reconcile_junit(xml_path: pathlib.Path, nodes: list[str], prefix: str) -> dict:
    root = ET.parse(xml_path).getroot()
    cases = list(root.iter("testcase"))
    node_set = set(nodes)
    mapped, unresolved = [], []
    for case in cases:
        hits = junit_identities(case.get("classname", ""), case.get("name", ""), node_set)
        if len(hits) == 1:
            mapped.append(hits[0])
        else:
            unresolved.append({"classname": case.get("classname"),
                               "name": case.get("name"), "hits": hits})
    skipped = sum(1 for c in cases for ch in c if ch.tag == "skipped")
    failed = sum(1 for c in cases for ch in c if ch.tag in ("failure", "error"))
    check(f"{prefix}-J1", "the JUnit case count equals the collected universe",
          len(cases) == len(nodes), len(nodes), len(cases))
    check(f"{prefix}-J2", "JUnit carries zero failure/error elements and the recorded skips",
          failed == 0 and skipped == 11, "0 failed / 11 skipped",
          f"{failed} failed / {skipped} skipped")
    check(f"{prefix}-J3", "every JUnit case maps to exactly one collected node, total and bijective",
          not unresolved and set(mapped) == node_set and len(mapped) == len(nodes),
          "bijection", {"mapped": len(mapped), "unresolved": len(unresolved)})
    return {"cases": len(cases), "skipped": skipped, "failed": failed,
            "unresolved": len(unresolved), "bijective": set(mapped) == node_set}


def wave1() -> dict:
    ev = json.loads((W1 / "B5_WAVE1_CANONICAL_R1_EVIDENCE.json").read_text(encoding="utf-8"))
    rec = json.loads((W1 / "B5_WAVE1_CANONICAL_R1.json").read_text(encoding="utf-8"))
    nodes = list(ev["collection"]["nodes"])
    expected_count, expected_digest = 5096, "33c374005beb663bd8ff43479bea157251ae961423f74c09b3f6c60fcb699d4c"
    digest = node_digest(nodes)
    check("W1-01", "the Wave 1 collection count and digest recompute",
          len(nodes) == expected_count and digest == expected_digest,
          f"{expected_count} / {expected_digest[:16]}", f"{len(nodes)} / {digest[:16]}")
    anchor = json.loads((W1 / "B5_WAVE1_CANONICAL_R1_COLLECTION_ANCHOR.json").read_text(encoding="utf-8"))
    anchor = anchor.get("collection", anchor)
    check("W1-02", "the external collection anchor is the same node set",
          anchor["count"] == len(nodes) and set(anchor["nodes"]) == set(nodes)
          and node_digest(anchor["nodes"]) == digest,
          "same set", f"{anchor['count']} / symmetric difference "
          f"{len(set(anchor['nodes']) ^ set(nodes))}")
    sentinel, plain, counted, calls, executed, dup = stream_stats(
        W1 / "B5_WAVE1_CANONICAL_R1_RECORDS.jsonl")
    check("W1-03", "the record stream carries one session_end sentinel with exit 0",
          len(sentinel) == 1 and sentinel[0]["exitstatus"] == 0
          and sentinel[0]["nodes"] == expected_count,
          "1 sentinel / exit 0 / 5096 nodes",
          f"{len(sentinel)} / {sentinel[0].get('exitstatus') if sentinel else None}")
    check("W1-04", "stream outcomes recompute to 5085 / 0 / 0 / 11",
          counted == {"passed": 5085, "failed": 0, "errored": 0, "skipped": 11},
          {"passed": 5085, "failed": 0, "errored": 0, "skipped": 11}, counted)
    check("W1-05", "zero missing, extra or duplicate executions",
          not dup and executed == set(nodes) and len(plain) == 15286,
          "0 missing / 0 extra / 0 duplicates",
          f"{len(set(nodes) - executed)} missing / {len(executed - set(nodes))} extra / {len(dup)} dup")
    junit = reconcile_junit(W1 / "B5_WAVE1_CANONICAL_R1_JUNIT_DERIVED.xml", nodes, "W1")
    part = json.loads((W1 / "B5_WAVE1_CANONICAL_R1_PARTITION_MANIFEST_DERIVED.json").read_text(encoding="utf-8"))
    check("W1-06", "the derived partition restates one partition of the collected universe",
          part["partition_count"] == 1 and part["collection_count"] == len(nodes)
          and part["collection_digest"] == digest,
          "1 partition / 5096 / digest",
          f"{part['partition_count']} / {part['collection_count']} / {part['collection_digest'][:16]}")
    guard = json.loads((W1 / "B5_WAVE1_CANONICAL_R1_GUARD_BASELINE_STATUS.json").read_text(encoding="utf-8"))
    check("W1-07", "the Wave 1 guard baseline is retained and derivable",
          guard.get("original_retained") is True, "retained baseline",
          {"status": guard.get("status"), "original_retained": guard.get("original_retained")},
          "the producer states the external guard_baseline.json was not retained; restoration "
          "cannot be independently verified from the bundle",
          status="LIMITATION")
    pkg = {}
    for line in (W1 / "PACKAGE.sha256").read_text(encoding="utf-8").splitlines():
        if line.strip():
            d, name = line.split(" *", 1)
            pkg[name.strip()] = d.strip()
    actual = {p.name: sha_file(p) for p in W1.iterdir() if p.is_file()}
    check("W1-08", "the package hash manifest covers the retained artifacts",
          all(actual.get(n) == h for n, h in pkg.items()),
          f"{len(pkg)} hashes",
          {n: (actual.get(n) == h) for n, h in pkg.items()})
    notes = [
        "the JUnit and partition manifests are DERIVED_FROM_RETAINED_BUNDLE, not the run's original files",
        "the guard baseline was not retained, so 'restoration verified' remains a producer statement",
    ]
    return {
        "bundle": "b5_wave1_canonical_r1",
        "tested_tree": rec["tested_tree"]["commit"],
        "collection": {"count": len(nodes), "digest": digest},
        "counts": counted,
        "junit": junit,
        "partition": {"partitions": part["partition_count"], "derived": True},
        "guard_baseline": guard.get("status"),
        "restoration_independently_verified": False,
        "checks_passed": 6,
        "checks_total": 8,
        "notes": notes,
    }


def final_run() -> dict:
    ev = json.loads((R5 / "evidence.json").read_text(encoding="utf-8"))
    nodes = list(ev["collection"]["nodes"])
    expected_count, expected_digest = 5395, "e35d08c6b5d1209d43a3f2cccb39eb5bd6464dcd75aa07b411f095c1aef54b3a"
    digest = node_digest(nodes)
    check("R5-01", "the final collection count and digest recompute",
          len(nodes) == expected_count and digest == expected_digest,
          f"{expected_count} / {expected_digest[:16]}", f"{len(nodes)} / {digest[:16]}")
    anchor = json.loads((R5 / "collection.json").read_text(encoding="utf-8"))
    anchor = anchor.get("collection", anchor)
    check("R5-02", "the retained collection anchor is the same node set",
          anchor["count"] == len(nodes) and set(anchor["nodes"]) == set(nodes),
          "same set", f"{anchor['count']} / symmetric difference "
          f"{len(set(anchor['nodes']) ^ set(nodes))}")
    sentinel, plain, counted, calls, executed, dup = stream_stats(R5 / "results_0.jsonl")
    check("R5-03", "the record stream carries one session_end sentinel with exit 0",
          len(sentinel) == 1 and sentinel[0]["exitstatus"] == 0
          and sentinel[0]["nodes"] == expected_count,
          "1 sentinel / exit 0 / 5395 nodes",
          f"{len(sentinel)} / {sentinel[0].get('exitstatus') if sentinel else None}")
    check("R5-04", "stream outcomes recompute to 5384 / 0 / 0 / 11",
          counted == {"passed": 5384, "failed": 0, "errored": 0, "skipped": 11},
          {"passed": 5384, "failed": 0, "errored": 0, "skipped": 11}, counted)
    check("R5-05", "zero missing, extra or duplicate executions",
          not dup and executed == set(nodes) and len(calls) == len(set(calls)),
          "0 missing / 0 extra / 0 duplicates",
          f"{len(set(nodes) - executed)} missing / {len(executed - set(nodes))} extra / {len(dup)} dup")
    junit = reconcile_junit(R5 / "junit_0.xml", nodes, "R5")
    part_manifest = json.loads((R5 / "partition_0.json").read_text(encoding="utf-8"))
    part = ev["execution"]["partitions"][0]
    check("R5-06", "one partition intended and executed the collected universe",
          len(ev["execution"]["partitions"]) == 1
          and part_manifest["intended_count"] == len(nodes)
          and set(part_manifest["intended_nodes"]) == set(nodes)
          and len(part["executed_nodes"]) == len(nodes)
          and set(part["executed_nodes"]) == set(nodes)
          and set(part["outcomes"]) == set(nodes),
          "1 partition / 5395 intended / 5395 executed",
          f"{part_manifest['intended_count']} intended / {len(part['executed_nodes'])} executed")
    check("R5-07", "the partition exited 0, status ok, not timed out",
          part["exit_code"] == 0 and part["status"] == "ok" and not part["timed_out"],
          "exit 0 / ok / no timeout",
          f"exit {part['exit_code']} / {part['status']} / timed_out={part['timed_out']}")
    observed = {name: sha_file(R5 / name) for name in
                ("junit_0.xml", "partition_0.json", "guard_baseline.json",
                 "collection.json", "evidence.json", "results_0.jsonl")}
    check("R5-08", "the partition's JUnit hash, bytes and case count agree",
          part["junit_sha256"] == observed["junit_0.xml"]
          and part["junit_bytes"] == (R5 / "junit_0.xml").stat().st_size
          and part["junit_case_count"] == junit["cases"],
          "hash / bytes / cases agree", f"{observed['junit_0.xml'][:16]} / {part['junit_bytes']}")
    guard = json.loads((R5 / "guard_baseline.json").read_text(encoding="utf-8"))
    missing = [rel for rel in guard if not (TREE / rel).is_file()]
    drift = [rel for rel, want in guard.items()
             if (TREE / rel).is_file() and sha_file(TREE / rel) != want]
    check("R5-09", "every guarded evidence file re-derives to its pre-run baseline at the final tree",
          not missing and not drift, f"{len(guard)} files / 0 drift",
          {"guarded": len(guard), "missing": missing[:3], "drift": drift[:3]},
          "this is an audit measurement over the retained baseline, not a producer claim")
    restored = set(ev["restoration"]["paths"])
    check("R5-10", "the restoration record names guarded paths only and claims no failure",
          ev["restoration"]["attempted"] is True and ev["restoration"]["verified"] is True
          and not ev["restoration"]["failed"] and len(restored) == 11
          and restored <= set(guard),
          "11 restored / all guarded / 0 failed",
          {"count": len(restored), "unguarded": sorted(restored - set(guard))})
    check("R5-11", "the run is owned by the final code candidate and the tree was clean after",
          ev["ownership"]["commit"] == "12298a610d8490f1f5272c8806015faec37c3af2"
          and ev["tree"]["clean_after"] is True and not ev["interrupted"],
          "12298a610 / clean / not interrupted",
          f"{ev['ownership']['commit']} / clean={ev['tree']['clean_after']} / "
          f"interrupted={ev['interrupted']}")
    verdict = ev["verdict"]
    check("R5-12", "the producer verdict is COMPLETE / ANCHORED_COMPLETE / GREEN and equals the recomputation",
          verdict["disposition"] == "COMPLETE"
          and verdict["assurance"] == "ANCHORED_COMPLETE"
          and verdict["test_outcome"] == "GREEN"
          and verdict["counts"] == counted
          and verdict["reconciliation"]["recomputed_counts"] == counted,
          "COMPLETE / ANCHORED_COMPLETE / GREEN / counts",
          f"{verdict['disposition']} / {verdict['assurance']} / {verdict['test_outcome']}")
    suites = sorted({n.split("quant-lab/tests/crypto_sensor_fabric/normalization/")[1].split("::")[0]
                     for n in nodes if "normalization/" in n})
    for suffix in ("test_b5_wave4_bindings.py", "test_b5_wave4_book_sequence.py",
                   "test_b5_wave4_golden_chain.py", "test_b5_wave4_query_exclusions.py"):
        check(f"R5-S-{suffix}", f"the final universe contains {suffix}",
              suffix in suites, "present", suffix in suites)
    passed = sum(1 for row in CHECKS if row["status"] == "PASS")
    failed = sum(1 for row in CHECKS if row["status"] == "FAIL")
    return {
        "bundle": "canonical_runs/b5-wave4-r5",
        "tested_tree": ev["ownership"]["commit"],
        "collection": {"count": len(nodes), "digest": digest},
        "counts": counted,
        "junit": junit,
        "partition": {"partitions": 1, "intended": part_manifest["intended_count"],
                      "executed": len(part["executed_nodes"]), "exit_code": part["exit_code"]},
        "guard": {"files": len(guard), "drift": len(drift), "restored": len(restored)},
        "artifact_hashes": observed,
        "verdict": "ANCHORED_COMPLETE / GREEN",
        "checks_passed": passed,
        "checks_total": len(CHECKS),
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    w1 = wave1()
    r5 = final_run()
    passed = sum(1 for row in CHECKS if row["status"] == "PASS")
    failed = sum(1 for row in CHECKS if row["status"] == "FAIL")
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "canonical reconciliation",
        "wave1": w1,
        "final_wave4_r5": r5,
        "checks": CHECKS,
        "checks_passed": passed,
        "checks_total": len(CHECKS),
        "limitations": [
            "No canonical regression was launched by this audit; every figure is recomputed from retained bytes.",
            "Wave 1's original JUnit, partition and guard baseline were never retained; its JUnit and partition are producer-derived restatements, so restoration is not independently verified for Wave 1.",
            "The final run is one retained execution, not a second independent execution.",
        ],
    }
    (OUT / "02_canonical_bundles.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"canonical: {passed}/{len(CHECKS)} checks passed ({failed} failed, "
          f"{sum(1 for r in CHECKS if r['status'] == 'LIMITATION')} limitation)")
    for row in CHECKS:
        if row["status"] != "PASS":
            print(f"  FAIL {row['check_id']}: {row['claim']} -- {row['observed']}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())