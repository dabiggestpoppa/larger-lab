#!/usr/bin/env python3
"""Independent reconciliation of the published Wave 4 canonical bundle.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Recomputes the universe, digest, partition, outcomes, JUnit identities, artifact
hashes and guarded restoration from the bytes committed at the publication, and
checks which commit the bundle actually measured.

  B5_W4_RAW=<checkout of b9bb1dd7>/.../canonical_runs/b5-wave4-r1
  B5_W4_TREE=<same checkout>/.../evidence   (for the guard baseline)
  python probes/probe_w4_canonical.py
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
TREE = pathlib.Path(os.environ["B5_W4_TREE"]).resolve()

CHECKS: list[dict] = []
FINDINGS: list[dict] = []


def check(cid, claim, passed, expected, observed, note=""):
    CHECKS.append({"check_id": cid, "claim": claim,
                   "status": "PASS" if passed else "FAIL",
                   "expected": expected, "observed": observed, "note": note})
    return passed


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
               (RAW / "results_0.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    root = ET.parse(RAW / "junit_0.xml").getroot()

    nodes = list(collection["nodes"])
    digest = node_digest(nodes)
    check("W4C-01", "the collection count and digest recompute from the node list",
          digest == collection["digest"] and collection["count"] == len(nodes),
          "digest equals the recorded digest",
          {"count": len(nodes), "digest": digest})
    check("W4C-02", "collection exited 0 with no duplicate, malformed or error node",
          collection["exit_code"] == 0 and not collection["duplicates"]
          and collection["malformed_count"] == 0 and not collection["collection_errors"],
          0, {"exit": collection["exit_code"], "malformed": collection["malformed_count"]})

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
    check("W4C-03", "the stream carries one session_end sentinel over the whole universe",
          len(sentinel) == 1 and sentinel[0]["nodes"] == len(nodes)
          and sentinel[0]["reports"] == len(plain),
          "1 sentinel", {"sentinel": len(sentinel),
                         "nodes": sentinel[0].get("nodes") if sentinel else None,
                         "reports": sentinel[0].get("reports") if sentinel else None})
    check("W4C-04", "the run's exit status recomputes to the recorded RED verdict",
          sentinel[0]["exitstatus"] == 1, 1, sentinel[0]["exitstatus"],
          "the published Wave 4 bundle is a RED run")
    check("W4C-05", "stream totals recompute to the recorded 5360 / 2 / 0 / 11",
          counted == {"passed": 5360, "failed": 2, "errored": 0, "skipped": 11},
          {"passed": 5360, "failed": 2, "errored": 0, "skipped": 11}, counted)
    check("W4C-06", "the bundle's own verdict block agrees with the recomputation",
          evidence["verdict"]["counts"] == counted
          and evidence["verdict"]["test_outcome"] == "RED"
          and evidence["verdict"]["reconciliation"]["recomputed_counts"] == counted,
          counted, evidence["verdict"]["counts"],
          "the producer published the RED outcome rather than a green headline")
    check("W4C-07", "every collected node executed and nothing else did",
          executed == set(nodes) and len(calls) == len(set(calls)),
          "0 missing / 0 extra / 0 duplicate calls",
          {"missing": len(set(nodes) - executed), "extra": len(executed - set(nodes)),
           "duplicate_calls": len(calls) - len(set(calls))})

    failures = [r for r in plain if r.get("outcome") == "failed"]
    failure_nodes = sorted(r["nodeid"] for r in failures)
    check("W4C-08", "exactly two failures are recorded and both are named",
          len(failures) == 2, 2, failure_nodes)

    cases = list(root.iter("testcase"))
    node_set = set(nodes)
    mapped, unresolved, ambiguous = [], [], []
    for case in cases:
        hits = junit_identities(case.get("classname", ""), case.get("name", ""), node_set)
        (mapped if len(hits) == 1 else unresolved if not hits else ambiguous).append(
            hits[0] if len(hits) == 1 else {"classname": case.get("classname"),
                                           "name": case.get("name"), "hits": hits})
    junit_failed = sum(1 for case in cases for child in case
                       if child.tag in ("failure", "error"))
    junit_skipped = sum(1 for case in cases for child in case if child.tag == "skipped")
    check("W4C-09", "JUnit carries one case per collected node with 2 failures and 11 skips",
          len(cases) == len(nodes) and junit_failed == 2 and junit_skipped == 11,
          {"cases": len(nodes), "failures": 2, "skipped": 11},
          {"cases": len(cases), "failures": junit_failed, "skipped": junit_skipped})
    check("W4C-10", "every JUnit case maps to exactly one collected node, bijectively",
          not unresolved and not ambiguous and len(mapped) == len(set(mapped))
          and set(mapped) == node_set,
          "bijection", {"mapped": len(mapped), "unresolved": len(unresolved),
                        "ambiguous": len(ambiguous)})
    suite = root.find(".//testsuite")
    check("W4C-11", "the JUnit suite totals match the stream",
          suite.get("tests") == str(len(nodes)) and suite.get("failures") == "2"
          and suite.get("errors") == "0" and suite.get("skipped") == "11",
          "tests / failures=2 / errors=0 / skipped=11",
          {k: suite.get(k) for k in ("tests", "failures", "errors", "skipped")})

    check("W4C-12", "the partition intended exactly the collected universe",
          partition["intended_count"] == len(nodes)
          and set(partition["intended_nodes"]) == node_set,
          len(nodes), partition["intended_count"])
    parts = evidence["execution"]["partitions"]
    part = parts[0]
    check("W4C-13", "the executed partition covers the universe with 0 missing and 0 extra",
          len(parts) == 1 and len(part["executed_nodes"]) == len(nodes)
          and set(part["executed_nodes"]) == node_set and set(part["outcomes"]) == node_set,
          "1 partition / identical set",
          {"partitions": len(parts), "executed": len(part["executed_nodes"])})
    check("W4C-14", "the partition's JUnit hash, bytes and case count match the retained file",
          part["junit_sha256"] == sha256_file(RAW / "junit_0.xml")
          and part["junit_bytes"] == (RAW / "junit_0.xml").stat().st_size
          and part["junit_case_count"] == len(cases),
          "hash / bytes / cases agree",
          {"hash": part["junit_sha256"][:16], "bytes": part["junit_bytes"]})

    # This bundle records no bundle-wide artifact hash table; the only recorded
    # artifact hashes are the partition's JUnit metrics and the anchor digest.
    hashes = evidence.get("artifact_hashes") or {}
    observed = {
        "junit_sha256": sha256_file(RAW / "junit_0.xml"),
        "partition_manifest_sha256": sha256_file(RAW / "partition_0.json"),
        "guard_baseline_sha256": sha256_file(RAW / "guard_baseline.json"),
        "collection_anchor_sha256": sha256_file(RAW / "collection.json"),
        "evidence_bundle_sha256": sha256_file(RAW / "evidence.json"),
        "records_sha256": sha256_file(RAW / "results_0.jsonl"),
    }
    recorded = dict(hashes)
    recorded.setdefault("junit_sha256", part.get("junit_sha256"))
    mismatched = {k: {"recorded": recorded.get(k), "observed": v}
                  for k, v in observed.items()
                  if k in recorded and recorded[k] != v}
    check("W4C-15", "every artifact hash the bundle records re-derives from the bytes",
          not mismatched, "all recorded hashes match",
          mismatched or {"recorded": sorted(recorded), "matching": len(
              [k for k in recorded if k in observed])})
    FINDINGS.append({
        "id": "W4C-F1", "severity": "minor",
        "statement": "The Wave 4 bundle records no bundle-wide artifact hash table.",
        "observed": {"artifact_hashes_key": bool(hashes),
                     "recorded_hashes": sorted(recorded),
                     "computed": observed},
        "consequence": "Unlike the Wave 3 package, these bytes carry no self-committing hash "
                       "list. The hashes are computed here and published in this record, but a "
                       "consumer of the bundle alone cannot detect a substituted artifact.",
    })

    absent = [rel for rel in guard if not (TREE / rel).is_file()]
    drifted = [rel for rel in guard if (TREE / rel).is_file()
               and sha256_file(TREE / rel) != guard[rel]]
    check("W4C-16", "every guarded evidence file exists at the published tree",
          not absent, f"{len(guard)} present", absent[:5] or f"{len(guard)} present")
    check("W4C-17", "every guarded evidence file still hashes to its pre-run baseline",
          not drifted, f"{len(guard)}/{len(guard)} equal",
          drifted[:8] or f"{len(guard)}/{len(guard)} equal")
    restoration = evidence["restoration"]
    restored = set(restoration.get("paths") or [])
    check("W4C-18", "the restoration block names its paths and claims verified",
          restoration.get("attempted") is True and restoration.get("verified") is True
          and not restoration.get("failed") and bool(restored),
          "attempted / verified / paths named",
          {"attempted": restoration.get("attempted"),
           "verified": restoration.get("verified"),
           "paths": len(restored), "failed": restoration.get("failed")})
    check("W4C-19", "every restored path is covered by the guard baseline",
          restored <= set(guard), "subset of the baseline",
          sorted(restored - set(guard))[:5])

    ownership = evidence["ownership"]
    check("W4C-20", "the bundle names the commit it measured",
          bool(re.match(r"^[0-9a-f]{40}$", ownership.get("commit", ""))),
          "a 40-character commit", ownership.get("commit"))

    run_counts = collections.Counter(
        re.sub(r"::.*$", "", node).split("/")[-1] for node in node_set)
    check("W4C-21", "the four new Wave 4 suites are inside the measured universe",
          all(run_counts[name] >= 1 for name in (
              "test_b5_wave4_bindings.py", "test_b5_wave4_book_sequence.py",
              "test_b5_wave4_golden_chain.py", "test_b5_wave4_query_exclusions.py")),
          "all four present", {name: run_counts[name] for name in (
              "test_b5_wave4_bindings.py", "test_b5_wave4_book_sequence.py",
              "test_b5_wave4_golden_chain.py", "test_b5_wave4_query_exclusions.py")})

    passed = sum(1 for row in CHECKS if row["status"] == "PASS")
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "1 Wave 4 published canonical reconciliation",
        "bundle": {"raw_dir": str(RAW), "run_id": evidence["run_id"],
                   "started_at": evidence["started_at"],
                   "finished_at": evidence["finished_at"],
                   "measured_commit": ownership.get("commit"),
                   "branch": ownership.get("branch"),
                   "worktree": ownership.get("worktree")},
        "accounting": {
            "collected": len(nodes),
            "executed": len(executed),
            "passed": counted["passed"],
            "failed": counted["failed"],
            "errored": counted["errored"],
            "skipped": counted["skipped"],
            "collection_digest": digest,
            "junit_cases": len(cases),
            "junit_identity_bijection": set(mapped) == node_set,
            "partition_intended": partition["intended_count"],
            "guard_files": len(guard),
            "guard_drift": drifted,
            "restored_paths": len(restored),
            "exit_status": sentinel[0]["exitstatus"],
            "test_outcome": evidence["verdict"]["test_outcome"],
            "failure_nodes": failure_nodes,
        },
        "artifact_hashes": {"recorded": hashes, "observed": observed},
        "checks_total": len(CHECKS), "checks_passed": passed,
        "checks_failed": len(CHECKS) - passed,
        "checks": CHECKS,
        "findings": FINDINGS,
        "limitations": [
            "Reconciliation is a recomputation over one retained run, not a second execution "
            "of the suite.",
            "The bundle was produced in the producer's worktree; its registered-worktree list "
            "includes this audit worktree, so host independence is not established.",
        ],
    }
    (OUT / "02_wave4_canonical.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"Wave 4 canonical: {passed}/{len(CHECKS)}; collected {len(nodes)}; "
          f"outcomes {counted}; digest {digest[:16]}")
    for row in CHECKS:
        if row["status"] != "PASS":
            print(f"  FAIL {row['check_id']}: {row['claim']} -- {row['observed']}")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
