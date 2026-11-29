#!/usr/bin/env python3
"""Reconcile the final canonical bundle and publish a complete hash inventory.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

The producer executed ``b5-wave4-r5`` at ``12298a610``.  This probe recomputes
the universe, digest, partition, outcomes, JUnit identities, artifact hashes,
restoration and guarded baseline from the retained bytes.  It does not execute
the suite again: the run is the producer's canonical execution, reconciled here.

  B5_W4_RAW=<.../b5-wave4-r5> B5_W4_TREE=<pin at FINAL> \
    python probes/probe_canonical_r5.py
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

RAW = pathlib.Path(os.environ["B5_W4_RAW"]).resolve()
TREE = pathlib.Path(os.environ["B5_W4_TREE"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
FINAL = "12298a610d8490f1f5272c8806015faec37c3af2"
SKIPPED_EXPECTED = 11
REGRESSIONS = [
    "test_only_the_authorized_paths_were_added_since_the_i05_base",
    "test_only_the_i10_authorized_prefixes_carry_tracked_changes",
    "test_the_accepting_branch_requires_the_record_binding_contract",
    "test_the_accept_row_requires_every_prerequisite",
    "test_f1_the_unresolved_binding_guard_is_executable_and_off",
    "test_removing_rebinding_lets_swapped_bytes_through",
    "test_removing_the_replay_gate_lets_a_blocked_record_through",
    "test_d_two_offline_replays_produce_one_digest",
]
PROTECTED_PREFIX = "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
PROTECTED = [
    "BLOC_04_I03R1_ATOMIC_ORDER.json",
    "BLOC_04_I03R1_NAMESPACE_DURABILITY.json",
    "BLOC_04_I04R1_POINTER_SCHEMA.json",
    "BLOC_04_I04R1_PROVENANCE_MATRIX.json",
    "BLOC_04_I04R2_USABLE_PROVENANCE_MATRIX.json",
    "BLOC_04_I04_CATALOG_SCHEMAS.json",
    "BLOC_04_I04_MANIFEST_CONCURRENCY.json",
    "BLOC_04_I15R1_TOCTOU_MATRIX.json",
    "BLOC_04_I15_MANIFEST_SCAN_MATRIX.json",
    "BLOC_04_I15_RESOURCE_BOUNDS_MATRIX.json",
    "BLOC_04_I15_SECRET_SAFETY_MATRIX.json",
]

CHECKS: list[dict] = []
FINDINGS: list[dict] = []


def check(cid, claim, expected, observed, ok, note=""):
    CHECKS.append({"check_id": cid, "claim": claim, "expected": expected,
                   "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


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


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    evidence = json.loads((RAW / "evidence.json").read_text(encoding="utf-8"))
    collection = json.loads((RAW / "collection.json").read_text(encoding="utf-8"))
    partition = json.loads((RAW / "partition_0.json").read_text(encoding="utf-8"))
    guard = json.loads((RAW / "guard_baseline.json").read_text(encoding="utf-8"))
    reports = [json.loads(line) for line in
               (RAW / "results_0.jsonl").read_text(encoding="utf-8").splitlines()
               if line.strip()]
    root = ET.parse(RAW / "junit_0.xml").getroot()

    nodes = list(collection["nodes"])
    node_set = set(nodes)
    digest = node_digest(nodes)
    check("C5-01", "the collection count and digest recompute from the node list",
          {"count": len(nodes), "digest": collection["digest"]},
          {"count": collection["count"], "digest": digest},
          digest == collection["digest"] and collection["count"] == len(nodes))
    check("C5-02", "collection exited 0 with no duplicate, malformed or error node",
          0, {"exit": collection["exit_code"], "duplicates": len(collection["duplicates"]),
              "malformed": collection["malformed_count"],
              "errors": len(collection["collection_errors"])},
          collection["exit_code"] == 0 and not collection["duplicates"]
          and collection["malformed_count"] == 0 and not collection["collection_errors"])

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
    check("C5-03", "one session_end sentinel covers the whole universe",
          "1 sentinel / nodes / reports",
          {"sentinel": len(sentinel),
           "nodes": sentinel[0].get("nodes") if sentinel else None,
           "reports": sentinel[0].get("reports") if sentinel else None},
          len(sentinel) == 1 and sentinel[0]["nodes"] == len(nodes)
          and sentinel[0]["reports"] == len(plain))
    check("C5-04", "the run exited 0",
          0, sentinel[0]["exitstatus"] if sentinel else None,
          bool(sentinel) and sentinel[0]["exitstatus"] == 0)
    check("C5-05", "stream totals recompute to a green universe",
          {"passed": len(nodes) - SKIPPED_EXPECTED, "failed": 0, "errored": 0,
           "skipped": SKIPPED_EXPECTED}, counted,
          counted == {"passed": len(nodes) - SKIPPED_EXPECTED, "failed": 0,
                      "errored": 0, "skipped": SKIPPED_EXPECTED})
    check("C5-06", "the bundle's own verdict agrees with the recomputation",
          "GREEN and identical counts",
          evidence["verdict"]["counts"],
          evidence["verdict"]["counts"] == counted
          and evidence["verdict"]["test_outcome"] == "GREEN"
          and evidence["verdict"]["reconciliation"]["recomputed_counts"] == counted
          and evidence["verdict"]["disposition"] == "COMPLETE"
          and evidence["verdict"]["assurance"] == "ANCHORED_COMPLETE")
    check("C5-07", "every collected node executed and nothing else did",
          "0 missing / 0 extra / 0 duplicate calls",
          {"missing": len(node_set - executed), "extra": len(executed - node_set),
           "duplicate_calls": len(calls) - len(set(calls))},
          executed == node_set and len(calls) == len(set(calls)))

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
    check("C5-08", "JUnit carries one case per collected node with its skips",
          {"cases": len(nodes), "failures": 0, "skipped": SKIPPED_EXPECTED},
          {"cases": len(cases), "failures": junit_failed, "skipped": junit_skipped},
          len(cases) == len(nodes) and junit_failed == 0
          and junit_skipped == SKIPPED_EXPECTED)
    check("C5-09", "every JUnit case maps to one collected node, bijectively",
          "bijection", {"mapped": len(mapped), "unresolved": len(unresolved),
                        "ambiguous": len(ambiguous)},
          not unresolved and not ambiguous and len(mapped) == len(set(mapped))
          and set(mapped) == node_set)
    suite = root.find(".//testsuite")
    check("C5-10", "the JUnit suite totals match the stream",
          {"tests": len(nodes), "failures": 0, "errors": 0, "skipped": SKIPPED_EXPECTED},
          {key: suite.get(key) for key in ("tests", "failures", "errors", "skipped")},
          suite.get("tests") == str(len(nodes)) and suite.get("failures") == "0"
          and suite.get("errors") == "0" and suite.get("skipped") == str(SKIPPED_EXPECTED))

    check("C5-11", "the partition intended exactly the collected universe",
          len(nodes), partition["intended_count"],
          partition["intended_count"] == len(nodes)
          and set(partition["intended_nodes"]) == node_set)
    parts = evidence["execution"]["partitions"]
    part = parts[0]
    check("C5-12", "the executed partition covers the universe with no gap",
          "1 partition / identical set",
          {"partitions": len(parts), "executed": len(part["executed_nodes"])},
          len(parts) == 1 and len(part["executed_nodes"]) == len(nodes)
          and set(part["executed_nodes"]) == node_set and set(part["outcomes"]) == node_set)
    check("C5-13", "the partition's JUnit hash, bytes and case count match",
          "hash / bytes / cases agree",
          {"hash": part["junit_sha256"][:16], "bytes": part["junit_bytes"]},
          part["junit_sha256"] == sha256_file(RAW / "junit_0.xml")
          and part["junit_bytes"] == (RAW / "junit_0.xml").stat().st_size
          and part["junit_case_count"] == len(cases))

    artifacts = {
        "junit_0.xml": sha256_file(RAW / "junit_0.xml"),
        "partition_0.json": sha256_file(RAW / "partition_0.json"),
        "guard_baseline.json": sha256_file(RAW / "guard_baseline.json"),
        "collection.json": sha256_file(RAW / "collection.json"),
        "evidence.json": sha256_file(RAW / "evidence.json"),
        "results_0.jsonl": sha256_file(RAW / "results_0.jsonl"),
    }
    recorded = dict(evidence.get("artifact_hashes") or {})
    recorded.setdefault("junit_sha256", part.get("junit_sha256"))
    mismatched = {key: {"recorded": recorded.get(key), "observed": value}
                  for key, value in artifacts.items()
                  if key in recorded and recorded[key] != value}
    check("C5-14", "every artifact hash the bundle records re-derives",
          "all recorded hashes match", mismatched or {"recorded": sorted(recorded)},
          not mismatched)
    if not evidence.get("artifact_hashes"):
        FINDINGS.append({
            "id": "R5-W4C-F1", "severity": "minor",
            "statement": "The final bundle still records no bundle-wide artifact hash table.",
            "observed": {"artifact_hashes_key": False, "computed": artifacts},
            "consequence": "A consumer of the bundle alone cannot detect a substituted "
                           "artifact; this audit publishes the complete inventory instead.",
        })

    absent = [rel for rel in guard if not (TREE / rel).is_file()]
    drifted = [rel for rel in guard if (TREE / rel).is_file()
               and sha256_file(TREE / rel) != guard[rel]]
    check("C5-15", "every guarded evidence file exists at the final tree",
          f"{len(guard)} present", absent[:5] or f"{len(guard)} present", not absent)
    check("C5-16", "the guarded baseline describes the final tree with zero drift",
          "0 drifted files", {"drift": len(drifted), "files": drifted[:12]},
          not drifted,
          "the eleven protected files were restored before the run, so this is the accepted "
          "baseline rather than the repair's rewrite")
    restoration = evidence["restoration"]
    restored = set(restoration.get("paths") or [])
    check("C5-17", "the restoration block names its paths and claims verified",
          {"attempted": True, "verified": True, "paths": 11, "failed": []},
          {"attempted": restoration.get("attempted"), "verified": restoration.get("verified"),
           "paths": len(restored), "failed": restoration.get("failed")},
          restoration.get("attempted") is True and restoration.get("verified") is True
          and not restoration.get("failed") and len(restored) == 11 and restored)
    check("C5-18", "every restored path is covered by the guard baseline",
          "subset of the baseline", sorted(restored - set(guard))[:5],
          restored <= set(guard))
    check("C5-19", "the bundle names the final candidate and a clean tree",
          {"commit": FINAL, "clean_after": True},
          {"commit": evidence.get("ownership", {}).get("commit"),
           "tree": evidence.get("tree"), "interrupted": evidence.get("interrupted")},
          evidence.get("ownership", {}).get("commit") == FINAL
          and evidence.get("tree", {}).get("clean_after") is True
          and evidence.get("interrupted") is False)

    run_counts = collections.Counter(
        re.sub(r"::.*$", "", node).split("/")[-1] for node in node_set)
    wave4 = ("test_b5_wave4_bindings.py", "test_b5_wave4_book_sequence.py",
             "test_b5_wave4_golden_chain.py", "test_b5_wave4_query_exclusions.py")
    check("C5-20", "the four Wave 4 suites are inside the measured universe",
          "all four present", {item: run_counts[item] for item in wave4},
          all(run_counts[item] >= 1 for item in wave4))

    regression_nodes = {}
    for node in node_set:
        name = node.rsplit("::", 1)[-1]
        if name in REGRESSIONS:
            regression_nodes[name] = node
    failed_nodes = sorted({row["nodeid"] for row in plain
                           if row.get("outcome") == "failed" and row.get("when") == "call"})
    passed_nodes = {row["nodeid"] for row in plain
                    if row.get("outcome") == "passed" and row.get("when") == "call"}
    check("C5-21", "all eight R3 regressions are in the final universe and pass",
          "8/8 present and passed",
          {"present": sorted(regression_nodes), "missing": sorted(set(REGRESSIONS) - set(regression_nodes)),
           "not_passed": sorted(set(regression_nodes.values()) - passed_nodes)},
          len(regression_nodes) == 8 and not failed_nodes
          and set(regression_nodes.values()) <= passed_nodes)
    check("C5-22", "the final run is not the historical RED result",
          "GREEN / 0 failed / not 5,390 RED",
          {"commit": evidence.get("ownership", {}).get("commit"),
           "outcome": evidence["verdict"]["test_outcome"],
           "collected": len(nodes), "failed": len(failed_nodes)},
          evidence.get("ownership", {}).get("commit") == FINAL
          and evidence["verdict"]["test_outcome"] == "GREEN" and not failed_nodes)
    check("C5-23", "the accounting closes to the collected universe",
          f"passed + skipped == {len(nodes)}",
          counted["passed"] + counted["skipped"], counted["passed"] + counted["skipped"] == len(nodes))

    # -- complete artifact inventory ----------------------------------------
    inventory = {
        "canonical_bundle": {f"b5-wave4-r5/{name}": digest for name, digest in artifacts.items()},
        "protected_baseline": {
            f"{PROTECTED_PREFIX}{name}": sha256_file(TREE / PROTECTED_PREFIX / name)
            for name in PROTECTED},
        "candidate_delta": {},
    }
    for rel in ("quant-lab/src/crypto_sensor_fabric/normalization/consumer/models.py",
                "quant-lab/src/crypto_sensor_fabric/normalization/consumer/policy.py",
                "quant-lab/src/crypto_sensor_fabric/normalization/query/golden_replay.py",
                "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_p3_consumer_policy.py",
                "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_p3_consumer_rebinding.py",
                "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_p3_consumer_security.py",
                "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_wave4_golden_chain.py"):
        inventory["candidate_delta"][rel] = sha256_file(TREE / rel)

    inventory_payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "5 complete artifact SHA256 inventory",
        "candidate": FINAL,
        "canonical_bundle": "b5-wave4-r5",
        "collection_digest": digest,
        "artifacts": inventory,
        "bundle_self_recorded": bool(evidence.get("artifact_hashes")),
        "note": "the bundle records no artifact_hashes table; every hash below is computed by "
                "this audit over the retained bytes and the pinned tree",
    }
    (OUT / "05_artifact_inventory.json").write_text(
        json.dumps(inventory_payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    check("C5-24", "a complete artifact inventory is published",
          "6 bundle artifacts + 11 protected files + 7 changed candidate files",
          {"bundle": len(inventory["canonical_bundle"]),
           "protected": len(inventory["protected_baseline"]),
           "candidate_delta": len(inventory["candidate_delta"])},
          len(inventory["canonical_bundle"]) == 6
          and len(inventory["protected_baseline"]) == 11
          and len(inventory["candidate_delta"]) == 7)

    passed = sum(1 for row in CHECKS if row["status"] == "PASS")
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "5 final canonical reconciliation",
        "candidate": FINAL,
        "bundle": {
            "raw_dir": str(RAW), "run_id": evidence.get("run_id"),
            "started_at": evidence.get("started_at"),
            "finished_at": evidence.get("finished_at"),
            "measured_commit": evidence.get("ownership", {}).get("commit"),
            "worktree": evidence.get("ownership", {}).get("worktree"),
        },
        "accounting": {
            "collected": len(nodes), "executed": len(executed),
            "passed": counted["passed"], "failed": counted["failed"],
            "errored": counted["errored"], "skipped": counted["skipped"],
            "collection_digest": digest, "junit_cases": len(cases),
            "junit_identity_bijection": set(mapped) == node_set,
            "partition_intended": partition["intended_count"],
            "guard_files": len(guard), "guard_drift": drifted,
            "restored_paths": len(restored), "exit_status": sentinel[0]["exitstatus"],
            "test_outcome": evidence["verdict"]["test_outcome"],
            "duration_seconds": int((__import__("datetime").datetime.fromisoformat(
                evidence["finished_at"].replace("Z", "+00:00"))
                - __import__("datetime").datetime.fromisoformat(
                    evidence["started_at"].replace("Z", "+00:00"))).total_seconds()),
            "failed_nodes": failed_nodes,
        },
        "artifact_hashes": {"recorded": recorded, "observed": artifacts},
        "checks": CHECKS,
        "checks_passed": passed,
        "checks_failed": len(CHECKS) - passed,
        "checks_total": len(CHECKS),
        "findings": FINDINGS,
        "limitations": [
            "This is a recomputation over retained bytes, not a second execution of the suite.",
            "The run was produced in the producer's worktree; host independence is not "
            "established.",
        ],
    }
    (OUT / "06_canonical.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    for row in CHECKS:
        if row["status"] != "PASS":
            print("FAIL", row["check_id"], str(row["observed"])[:220])
    print(f"canonical: {passed}/{len(CHECKS)}; "
          f"{counted['passed']} passed / {counted['failed']} failed / {counted['skipped']} skipped "
          f"of {len(nodes)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
