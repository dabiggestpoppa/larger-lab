#!/usr/bin/env python3
"""Reconcile both published Wave 4 canonical bundles from their raw bytes.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

* ``b5-wave4-r2`` - the accepted GREEN run at the publication (5,373 nodes);
* ``b5-wave4-r3`` - the producer's run at the residual repair (5,390 nodes),
  which is RED on the eight nodes this audit reproduces.

Each bundle's universe, digest, partition, outcomes, JUnit identities, artifact
hashes and restoration are recomputed.  Both guard baselines are checked against
the repair tree, so the accepted baseline's drift is measured rather than
assumed.

  B5_W4_RAW=<.../b5-wave4-r2> B5_W4_TREE=<repair worktree>
  B5_W4R3_RAW=<.../b5-wave4-r3> python probes/probe_w4_canonical.py
"""

from __future__ import annotations

import collections
import hashlib
import json
import os
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
RAW = pathlib.Path(os.environ["B5_W4_RAW"]).resolve()
REPAIR_RAW = pathlib.Path(os.environ.get("B5_W4R3_RAW", RAW.parent / "b5-wave4-r3")).resolve()
TREE = pathlib.Path(os.environ["B5_W4_TREE"]).resolve()

CHECKS: list[dict] = []
FINDINGS: list[dict] = []


def check(cid, claim, passed, expected, observed, note=""):
    CHECKS.append({"check_id": cid, "claim": claim,
                   "status": "PASS" if passed else "FAIL",
                   "expected": expected, "observed": observed, "note": note})


def sha256_file(path: pathlib.Path) -> str:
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


def reconcile(name: str, raw: pathlib.Path, expected: dict) -> dict:
    evidence = json.loads((raw / "evidence.json").read_text(encoding="utf-8"))
    collection = json.loads((raw / "collection.json").read_text(encoding="utf-8"))
    partition = json.loads((raw / "partition_0.json").read_text(encoding="utf-8"))
    guard = json.loads((raw / "guard_baseline.json").read_text(encoding="utf-8"))
    reports = [json.loads(line) for line in
               (raw / "results_0.jsonl").read_text(encoding="utf-8").splitlines()
               if line.strip()]
    root = ET.parse(raw / "junit_0.xml").getroot()
    cid = expected["prefix"]

    nodes = list(collection["nodes"])
    node_set = set(nodes)
    digest = node_digest(nodes)
    check(f"{cid}-01", f"{name}: the collection count and digest recompute from the node list",
          digest == collection["digest"] and collection["count"] == len(nodes),
          "digest equals the recorded digest", {"count": len(nodes), "digest": digest})
    check(f"{cid}-02", f"{name}: collection exited 0 with no duplicate, malformed or error node",
          collection["exit_code"] == 0 and not collection["duplicates"]
          and collection["malformed_count"] == 0 and not collection["collection_errors"],
          0, {"exit": collection["exit_code"], "malformed": collection["malformed_count"]})

    sentinel = [row for row in reports if row.get("record_type") == "session_end"]
    plain = [row for row in reports if row.get("record_type") != "session_end"]
    outcomes = collections.Counter((row.get("when"), row.get("outcome")) for row in plain)
    calls = [row["nodeid"] for row in plain if row.get("when") == "call"]
    executed = {row["nodeid"] for row in plain if row.get("when") in ("call", "setup")}
    counted = {
        "passed": outcomes[("call", "passed")],
        "failed": outcomes[("call", "failed")],
        "errored": outcomes[("call", "error")],
        "skipped": outcomes[("call", "skipped")] + outcomes[("setup", "skipped")],
    }
    check(f"{cid}-03", f"{name}: one session_end sentinel covers the whole universe",
          len(sentinel) == 1 and sentinel[0]["nodes"] == len(nodes)
          and sentinel[0]["reports"] == len(plain),
          "1 sentinel", {"sentinel": len(sentinel),
                         "nodes": sentinel[0].get("nodes") if sentinel else None,
                         "reports": sentinel[0].get("reports") if sentinel else None})
    check(f"{cid}-04", f"{name}: the run's exit status matches its recorded verdict",
          bool(sentinel) and sentinel[0]["exitstatus"] == expected["exit"],
          expected["exit"], sentinel[0]["exitstatus"] if sentinel else None)
    check(f"{cid}-05", f"{name}: stream totals recompute to the recorded counts",
          counted == expected["counts"], expected["counts"], counted)
    check(f"{cid}-06", f"{name}: the bundle's own verdict agrees with the recomputation",
          evidence["verdict"]["counts"] == counted
          and evidence["verdict"]["test_outcome"] == expected["outcome"]
          and evidence["verdict"]["reconciliation"]["recomputed_counts"] == counted,
          counted, evidence["verdict"]["counts"])
    check(f"{cid}-07", f"{name}: every collected node executed and nothing else did",
          executed == node_set and len(calls) == len(set(calls)),
          "0 missing / 0 extra / 0 duplicate calls",
          {"missing": len(node_set - executed), "extra": len(executed - node_set),
           "duplicate_calls": len(calls) - len(set(calls))})

    cases = list(root.iter("testcase"))
    mapped, unresolved, ambiguous = [], [], []
    for case in cases:
        hits = junit_identities(case.get("classname", ""), case.get("name", ""), node_set)
        if len(hits) == 1:
            mapped.append(hits[0])
        elif not hits:
            unresolved.append(case.get("name"))
        else:
            ambiguous.append({"name": case.get("name"), "hits": hits})
    junit_failed = sum(1 for case in cases for child in case
                       if child.tag in ("failure", "error"))
    junit_skipped = sum(1 for case in cases for child in case if child.tag == "skipped")
    check(f"{cid}-08", f"{name}: JUnit carries one case per node with its failures and skips",
          len(cases) == len(nodes) and junit_failed == expected["counts"]["failed"]
          and junit_skipped == expected["counts"]["skipped"],
          {"cases": len(nodes), "failures": expected["counts"]["failed"],
           "skipped": expected["counts"]["skipped"]},
          {"cases": len(cases), "failures": junit_failed, "skipped": junit_skipped})
    check(f"{cid}-09", f"{name}: every JUnit case maps to one collected node, bijectively",
          not unresolved and not ambiguous and len(mapped) == len(set(mapped))
          and set(mapped) == node_set,
          "bijection", {"mapped": len(mapped), "unresolved": len(unresolved),
                        "ambiguous": len(ambiguous)})
    suite = root.find(".//testsuite")
    check(f"{cid}-10", f"{name}: the JUnit suite totals match the stream",
          suite.get("tests") == str(len(nodes))
          and suite.get("failures") == str(expected["counts"]["failed"])
          and suite.get("errors") == str(expected["counts"]["errored"])
          and suite.get("skipped") == str(expected["counts"]["skipped"]),
          f"tests / failures={expected['counts']['failed']} / skipped="
          f"{expected['counts']['skipped']}",
          {key: suite.get(key) for key in ("tests", "failures", "errors", "skipped")})

    check(f"{cid}-11", f"{name}: the partition intended exactly the collected universe",
          partition["intended_count"] == len(nodes)
          and set(partition["intended_nodes"]) == node_set,
          len(nodes), partition["intended_count"])
    parts = evidence["execution"]["partitions"]
    part = parts[0]
    check(f"{cid}-12", f"{name}: the executed partition covers the universe with no gap",
          len(parts) == 1 and len(part["executed_nodes"]) == len(nodes)
          and set(part["executed_nodes"]) == node_set and set(part["outcomes"]) == node_set,
          "1 partition / identical set",
          {"partitions": len(parts), "executed": len(part["executed_nodes"])})
    check(f"{cid}-13", f"{name}: the partition's JUnit hash, bytes and case count match",
          part["junit_sha256"] == sha256_file(raw / "junit_0.xml")
          and part["junit_bytes"] == (raw / "junit_0.xml").stat().st_size
          and part["junit_case_count"] == len(cases),
          "hash / bytes / cases agree",
          {"hash": part["junit_sha256"][:16], "bytes": part["junit_bytes"]})

    hashes = evidence.get("artifact_hashes") or {}
    observed_hashes = {
        "junit_sha256": sha256_file(raw / "junit_0.xml"),
        "partition_manifest_sha256": sha256_file(raw / "partition_0.json"),
        "guard_baseline_sha256": sha256_file(raw / "guard_baseline.json"),
        "collection_anchor_sha256": sha256_file(raw / "collection.json"),
        "evidence_bundle_sha256": sha256_file(raw / "evidence.json"),
        "records_sha256": sha256_file(raw / "results_0.jsonl"),
    }
    recorded = dict(hashes)
    recorded.setdefault("junit_sha256", part.get("junit_sha256"))
    mismatched = {key: {"recorded": recorded.get(key), "observed": value}
                  for key, value in observed_hashes.items()
                  if key in recorded and recorded[key] != value}
    check(f"{cid}-14", f"{name}: every artifact hash the bundle records re-derives",
          not mismatched, "all recorded hashes match",
          mismatched or {"recorded": sorted(recorded),
                         "matching": len([key for key in recorded if key in observed_hashes])})

    absent = [rel for rel in guard if not (TREE / rel).is_file()]
    drifted = [rel for rel in guard if (TREE / rel).is_file()
               and sha256_file(TREE / rel) != guard[rel]]
    check(f"{cid}-15", f"{name}: every guarded evidence file exists at the tree checked",
          not absent, f"{len(guard)} present", absent[:5] or f"{len(guard)} present")
    check(f"{cid}-16", f"{name}: the guarded baseline describes the tree checked",
          set(drifted) == set(expected["expected_guard_drift"]),
          f"drift == {len(expected['expected_guard_drift'])} named files",
          {"drift": len(drifted), "files": drifted[:12]},
          expected.get("guard_note", ""))
    restoration = evidence["restoration"]
    restored = set(restoration.get("paths") or [])
    check(f"{cid}-17", f"{name}: the restoration block names its paths and claims verified",
          restoration.get("attempted") is True and restoration.get("verified") is True
          and not restoration.get("failed") and bool(restored),
          "attempted / verified / paths named",
          {"attempted": restoration.get("attempted"),
           "verified": restoration.get("verified"),
           "paths": len(restored), "failed": restoration.get("failed")})
    check(f"{cid}-18", f"{name}: every restored path is covered by the guard baseline",
          restored <= set(guard), "subset of the baseline",
          sorted(restored - set(guard))[:5])
    check(f"{cid}-19", f"{name}: the bundle names a commit and a clean tree",
          bool(re.match(r"^[0-9a-f]{40}$", evidence.get("ownership", {}).get("commit", "")))
          and evidence.get("tree", {}).get("clean_after") is True,
          "commit + clean_after", {"commit": evidence.get("ownership", {}).get("commit"),
                                   "tree": evidence.get("tree")})

    run_counts = collections.Counter(
        re.sub(r"::.*$", "", node).split("/")[-1] for node in node_set)
    check(f"{cid}-20", f"{name}: the four Wave 4 suites are inside the measured universe",
          all(run_counts[item] >= 1 for item in (
              "test_b5_wave4_bindings.py", "test_b5_wave4_book_sequence.py",
              "test_b5_wave4_golden_chain.py", "test_b5_wave4_query_exclusions.py")),
          "all four present",
          {item: run_counts[item] for item in (
              "test_b5_wave4_bindings.py", "test_b5_wave4_book_sequence.py",
              "test_b5_wave4_golden_chain.py", "test_b5_wave4_query_exclusions.py")})

    if not hashes:
        FINDINGS.append({
            "id": f"R3-{cid}-F1", "severity": "minor",
            "statement": f"{name} records no bundle-wide artifact hash table.",
            "observed": {"run": name, "artifact_hashes_key": bool(hashes),
                         "computed": observed_hashes},
            "consequence": "A consumer of the bundle alone cannot detect a substituted "
                           "artifact; this audit recomputes and publishes the hashes.",
        })

    return {
        "bundle": {"raw_dir": str(raw), "run_id": evidence.get("run_id"),
                   "started_at": evidence.get("started_at"),
                   "finished_at": evidence.get("finished_at"),
                   "measured_commit": evidence.get("ownership", {}).get("commit"),
                   "worktree": evidence.get("ownership", {}).get("worktree")},
        "accounting": {
            "collected": len(nodes), "executed": len(executed),
            "passed": counted["passed"], "failed": counted["failed"],
            "errored": counted["errored"], "skipped": counted["skipped"],
            "collection_digest": digest, "junit_cases": len(cases),
            "junit_identity_bijection": set(mapped) == node_set,
            "partition_intended": partition["intended_count"],
            "guard_files": len(guard), "guard_drift": drifted,
            "restored_paths": len(restored),
            "exit_status": sentinel[0]["exitstatus"] if sentinel else None,
            "test_outcome": evidence["verdict"]["test_outcome"],
            "failed_nodes": sorted({row["nodeid"] for row in plain
                                    if row.get("outcome") == "failed"
                                    and row.get("when") == "call"}),
        },
        "artifact_hashes": {"recorded": hashes, "observed": observed_hashes},
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    accepted = reconcile("b5-wave4-r2", RAW, {
        "prefix": "W4C", "exit": 0,
        "counts": {"passed": 5362, "failed": 0, "errored": 0, "skipped": 11},
        "outcome": "GREEN", "expected_guard_drift": [
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
            "BLOC_04_I03R1_ATOMIC_ORDER.json",
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
            "BLOC_04_I03R1_NAMESPACE_DURABILITY.json",
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
            "BLOC_04_I04R1_POINTER_SCHEMA.json",
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
            "BLOC_04_I04R1_PROVENANCE_MATRIX.json",
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
            "BLOC_04_I04R2_USABLE_PROVENANCE_MATRIX.json",
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
            "BLOC_04_I04_CATALOG_SCHEMAS.json",
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
            "BLOC_04_I04_MANIFEST_CONCURRENCY.json",
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
            "BLOC_04_I15R1_TOCTOU_MATRIX.json",
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
            "BLOC_04_I15_MANIFEST_SCAN_MATRIX.json",
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
            "BLOC_04_I15_RESOURCE_BOUNDS_MATRIX.json",
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
            "BLOC_04_I15_SECRET_SAFETY_MATRIX.json",
        ],
        "guard_note": "checked against the repair tree: the drift is the repair's own Bloc 4 "
                      "rewrite, not a defect in the accepted run",
    })
    repair = reconcile("b5-wave4-r3", REPAIR_RAW, {
        "prefix": "W4R", "exit": 1,
        "counts": {"passed": 5371, "failed": 8, "errored": 0, "skipped": 11},
        "outcome": "RED", "expected_guard_drift": [],
        "guard_note": "checked against the repair tree the run itself measured",
    })
    passed = sum(1 for row in CHECKS if row["status"] == "PASS")
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "2 canonical reconciliation of both Wave 4 bundles",
        "accepted_bundle": "b5-wave4-r2",
        "repair_bundle": "b5-wave4-r3",
        "accepted": accepted,
        "repair_run": repair,
        "checks_total": len(CHECKS),
        "checks_passed": passed,
        "checks_failed": len(CHECKS) - passed,
        "checks": CHECKS,
        "findings": FINDINGS,
        "limitations": [
            "This is a recomputation over retained bytes, not a second execution of the suite.",
            "Both bundles were produced in the producer's worktree; host independence is not "
            "established.",
        ],
    }
    (OUT / "02_wave4_canonical.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    print(f"canonical: {passed}/{len(CHECKS)}; "
          f"accepted {accepted['accounting']['passed']}/"
          f"{accepted['accounting']['collected']}; "
          f"repair {repair['accounting']['passed']}/{repair['accounting']['collected']} "
          f"failed {repair['accounting']['failed']}")
    for row in CHECKS:
        if row["status"] != "PASS":
            print(f"  FAIL {row['check_id']}: {row['claim']} -- {str(row['observed'])[:200]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
