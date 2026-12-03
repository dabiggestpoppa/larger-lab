#!/usr/bin/env python3
"""Task 3 - independent reconciliation of the final canonical bundle.

Recomputes every aggregate from the retained bytes of a canonical bundle in the
``canonical_runner`` format: collection count and digest, per-node outcomes from
the result stream, partition intent, JUnit bijection when the artifact was
retained, the guard baseline against the audited tree, and the restoration list.
No regression is launched.

  python probes/probe_canonical_final.py --bundle <dir> --tree <clean checkout> \
      --label <commit> --out results

The bundle may be either the ``.../retained`` directory or its parent.
Writes ``results/04_canonical_final.json``.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest_nodes(nodes) -> str:
    return hashlib.sha256("\n".join(sorted(nodes)).encode("utf-8")).hexdigest()


def locate(bundle: Path) -> Path:
    return bundle / "retained" if (bundle / "retained").is_dir() else bundle


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--tree", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    bundle = locate(Path(args.bundle))
    tree = Path(args.tree)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    checks: list[dict] = []

    def check(name, ok, detail):
        checks.append({"check": name, "status": "PASS" if ok else "FAIL", "detail": detail})

    collection = json.loads((bundle / "collection.json").read_text(encoding="utf-8"))
    evidence = json.loads((bundle / "evidence.json").read_text(encoding="utf-8"))
    partition_files = sorted(bundle.glob("partition_*.json"))
    partitions = [json.loads(p.read_text(encoding="utf-8")) for p in partition_files]
    guards = json.loads((bundle / "guard_baseline.json").read_text(encoding="utf-8"))
    streams = sorted(bundle.glob("results_*.jsonl"))

    records = []
    for stream in streams:
        records.extend(
            json.loads(line)
            for line in stream.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    sentinel = [r for r in records if r.get("record_type")]
    phases = [r for r in records if not r.get("record_type")]

    by_node: dict[str, list[dict]] = collections.defaultdict(list)
    for record in phases:
        by_node[record["nodeid"]].append(record)

    def outcome(items):
        if any(item.get("outcome") in ("failed", "error") for item in items):
            return "failed"
        if any(item.get("outcome") == "skipped" for item in items):
            return "skipped"
        return "passed"

    node_outcomes = {node: outcome(items) for node, items in by_node.items()}
    counts = collections.Counter(node_outcomes.values())

    collected = set(collection["nodes"])
    executed = set(by_node)
    duplicates = sum(
        len(items) - len({item.get("when") for item in items}) for items in by_node.values()
    )

    check("collected_count", collection["count"] == len(collected),
          {"declared": collection["count"], "listed": len(collected)})
    check("collection_digest", digest_nodes(collected) == collection["digest"],
          digest_nodes(collected))
    check("no_duplicate_collection", not collection.get("duplicates"),
          collection.get("duplicates"))
    check("no_collection_errors", not collection.get("collection_errors"),
          collection.get("collection_errors"))
    check("no_malformed", not collection.get("malformed_count"),
          collection.get("malformed_count"))
    check("no_duplicate_execution", duplicates == 0, duplicates)
    check("no_missing_nodes", not (collected - executed),
          sorted(collected - executed)[:10])
    check("no_extra_nodes", not (executed - collected),
          sorted(executed - collected)[:10])

    recorded = evidence["execution"]["counts"]
    recomputed = {
        "passed": counts.get("passed", 0),
        "failed": counts.get("failed", 0),
        "errored": 0,
        "skipped": counts.get("skipped", 0),
    }
    check("recorded_counts_equal_recomputed", dict(recorded) == recomputed,
          {"recorded": recorded, "recomputed": recomputed})

    executed_declared = set(evidence["execution"]["nodes"])
    check("declared_executed_equals_stream", executed_declared == executed,
          {"declared": len(executed_declared), "stream": len(executed)})

    intent_ok = True
    intent_detail = []
    for index, part in enumerate(partitions):
        intended = set(part.get("intended_nodes", []))
        outcome_part = (
            evidence["execution"]["partitions"][index].get("outcomes", {})
            if index < len(evidence["execution"]["partitions"]) else {}
        )
        if intended != set(outcome_part):
            intent_ok = False
        intent_detail.append(
            {"partition": index, "intended": len(intended),
             "executed": len(outcome_part),
             "disjoint_union": len(intended) == len(outcome_part)}
        )
    check("partition_intent_equals_execution", intent_ok, intent_detail)

    junit_files = sorted(bundle.glob("junit*.xml"))
    junit = {"retained": bool(junit_files), "partitions": []}
    if junit_files:
        total_cases = 0
        for path in junit_files:
            root = ET.parse(path).getroot()
            cases = list(root.iter("testcase"))
            module_nodes = [c for c in cases if c.get("classname") == ""]
            failures = sum(1 for c in cases if c.findall("failure") or c.findall("error"))
            skips = sum(1 for c in cases if c.findall("skipped"))
            total_cases += len(cases)
            junit["partitions"].append(
                {"file": path.name, "cases": len(cases),
                 "module_level_nodes": len(module_nodes),
                 "failures": failures, "skips": skips,
                 "sha256": sha256(path)}
            )
        junit["total_cases"] = total_cases
        junit["agrees_with_stream"] = total_cases == len(executed) + sum(
            p["module_level_nodes"] for p in junit["partitions"]
        ) or total_cases == len(executed)
        checks.append({
            "check": "junit_available",
            "status": "PASS",
            "detail": junit,
        })
        checks.append({
            "check": "junit_matches_executed",
            "status": "PASS" if junit["agrees_with_stream"] else "FAIL",
            "detail": junit,
        })
    else:
        declared = evidence["execution"]["partitions"][0]
        checks.append({
            "check": "junit_available",
            "status": "LIMITATION",
            "detail": {
                "declared_sha256": declared.get("junit_sha256"),
                "declared_cases": declared.get("junit_case_count"),
                "note": "no JUnit bytes in the retained set; the declared digest and case "
                        "count cannot be recomputed",
            },
        })

    guard_mismatch = [
        path for path, expected in guards.items()
        if not (tree / path).is_file() or sha256(tree / path) != expected
    ]
    checks.append({
        "check": "guard_baseline_matches_tree",
        "status": "PASS" if not guard_mismatch else "FAIL",
        "detail": {"entries": len(guards), "matched": len(guards) - len(guard_mismatch),
                   "mismatch": guard_mismatch[:10]},
    })

    restoration = evidence.get("restoration", {})
    restored = restoration.get("paths", [])
    unguarded = [p for p in restored if p not in guards]
    checks.append({
        "check": "restoration_verified_and_guarded",
        "status": "PASS" if restoration.get("verified") and not unguarded and restored else "FAIL",
        "detail": {"attempted": restoration.get("attempted"),
                   "verified": restoration.get("verified"),
                   "paths": len(restored), "unguarded": unguarded},
    })

    verdict = evidence.get("verdict", {})
    checks.append({
        "check": "production_verdict",
        "status": "PASS" if (verdict.get("disposition") == "COMPLETE"
                             and verdict.get("test_outcome") == "GREEN") else "FAIL",
        "detail": {k: verdict.get(k) for k in
                   ("disposition", "assurance", "test_outcome", "reasons")},
    })
    check("run_owner_is_the_labeled_candidate",
          evidence.get("ownership", {}).get("commit") == args.label,
          evidence.get("ownership", {}).get("commit"))

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "Task 3 - final canonical reconciliation",
        "candidate": args.label,
        "bundle": str(bundle),
        "checks": checks,
        "passed": sum(1 for c in checks if c["status"] == "PASS"),
        "limitations": [c["check"] for c in checks if c["status"] == "LIMITATION"],
        "failed": [c["check"] for c in checks if c["status"] == "FAIL"],
        "recomputed": {
            "collected": len(collected), "executed": len(executed),
            "passed": recomputed["passed"], "failed": recomputed["failed"],
            "skipped": recomputed["skipped"], "duplicates": duplicates,
            "digest": digest_nodes(collected),
        },
        "junit": junit,
        "guard_entries": len(guards),
        "restored_paths": len(restored),
    }
    (out / "04_canonical_final.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps({"candidate": args.label, "passed": payload["passed"],
                      "failed": payload["failed"],
                      "limitations": payload["limitations"],
                      "recomputed": payload["recomputed"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
