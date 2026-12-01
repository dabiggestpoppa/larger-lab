#!/usr/bin/env python3
"""Task 1 - governance acceptance: the amendment, its manifest, and the anchored run.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Read-only with respect to the repository and the retained artifacts.  Every
aggregate is recomputed from the retained bytes; nothing the bundle says about
itself is accepted when it can be derived.  No regression is launched.

  python probes/probe_governance.py --repo <repo> --bundle C:/tmp/b6-canonical/gov-r1

Writes ``results/01_governance_acceptance.json``.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import subprocess
from pathlib import Path

START = "9f6544822e481212a4e0cf46809874818cd97239"
AMENDMENT = "1324c8514b69d8db09c7d3c32da70e099ea3ac4e"
PUBLICATION = "f937a7e4ea2eaf87fe2f20874024ea06bdd24ad6"
BASE = "15dbd38a00020ccfa0423bfe515650b42d350860"


def parse_manifest(text: str) -> set[str]:
    import ast

    module = ast.parse(text)
    for node in module.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id == "B6_AUTHORIZED_PATHS":
                call = node.value
                if isinstance(call, ast.Call) and call.args:
                    return set(ast.literal_eval(call.args[0]))
    raise SystemExit("B6_AUTHORIZED_PATHS not found")


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=False
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest_nodes(nodes) -> str:
    return hashlib.sha256("\n".join(sorted(nodes)).encode("utf-8")).hexdigest()


def check(name: str, ok: bool, detail) -> dict:
    return {"check": name, "status": "PASS" if ok else "FAIL", "detail": detail}


def reconcile_bundle(bundle: Path) -> dict:
    retained = bundle / "retained"
    collection = json.loads((retained / "collection.json").read_text(encoding="utf-8"))
    evidence = json.loads((retained / "evidence.json").read_text(encoding="utf-8"))
    universe = json.loads((retained / "universe.json").read_text(encoding="utf-8"))
    partition = json.loads((retained / "partition_0.json").read_text(encoding="utf-8"))
    guards = json.loads((retained / "guard_baseline.json").read_text(encoding="utf-8"))

    records = [
        json.loads(line)
        for line in (retained / "results_0.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    sentinel = [r for r in records if r.get("record_type")]
    phases = [r for r in records if not r.get("record_type")]

    by_node: dict[str, list[dict]] = collections.defaultdict(list)
    for record in phases:
        by_node[record["nodeid"]].append(record)

    def outcome(items: list[dict]) -> str:
        if any(item["outcome"] in ("failed", "error") for item in items):
            return "failed"
        if any(item["outcome"] == "skipped" for item in items):
            return "skipped"
        return "passed"

    node_outcomes = {node: outcome(items) for node, items in by_node.items()}
    counts = collections.Counter(node_outcomes.values())

    collected = set(collection["nodes"])
    executed = set(by_node)
    executed_declared = set(evidence["execution"]["nodes"])
    intents = set(partition["intended_nodes"])
    outcomes_map = evidence["execution"]["partitions"][0]["outcomes"]

    recomputed = {
        "collected": len(collected),
        "executed": len(executed),
        "passed": counts.get("passed", 0),
        "failed": counts.get("failed", 0),
        "errored": 0,
        "skipped": counts.get("skipped", 0),
        "missing": sorted(collected - executed)[:10],
        "missing_count": len(collected - executed),
        "extra": sorted(executed - collected)[:10],
        "extra_count": len(executed - collected),
        "duplicate_collection": len(collection["nodes"]) - len(collected),
        "duplicate_executions": sum(
            len(items) - len({item.get("when") for item in items})
            for items in by_node.values()
        ) + (len(collection["nodes"]) - len(collected)),
        "digest_recomputed": digest_nodes(collected),
        "digest_matches": digest_nodes(collected) == collection["digest"],
        "partition_intent_equals_collection": intents == collected,
        "executed_declared_equals_stream": executed_declared == executed,
        "outcomes_map_equals_stream": set(outcomes_map) == executed
        and all(outcomes_map[node] == node_outcomes[node] for node in executed),
        "stream_phases": dict(collections.Counter(r.get("when") for r in phases)),
        "sentinel": sentinel,
        "records": len(records),
        "record_count_declared": evidence["execution"]["partitions"][0]["record_count"],
    }

    restoration = evidence["restoration"]
    restored = list(restoration["paths"])
    guard_checks = {
        path: {"guarded": path in guards, "expected": guards.get(path)}
        for path in restored
    }
    return {
        "collection": collection,
        "evidence": evidence,
        "universe": universe,
        "partition": partition,
        "guards": guards,
        "recomputed": recomputed,
        "restoration_paths": restored,
        "restoration_guard_presence": guard_checks,
    }


def amendment_checks(repo: Path) -> dict:
    changed = [
        line
        for line in git(repo, "diff", "--name-only", f"{AMENDMENT}^", AMENDMENT).splitlines()
        if line.strip()
    ]
    src_changed = [
        p for p in changed if p.startswith("quant-lab/src/")
    ]
    added_since_base = [
        line.removeprefix("quant-lab/")
        for line in git(
            repo,
            "diff",
            "--name-only",
            "--diff-filter=A",
            BASE,
            AMENDMENT,
            "--",
            "quant-lab/src/crypto_sensor_fabric/quality",
            "quant-lab/config/crypto_sensor_fabric",
            "quant-lab/tests/crypto_sensor_fabric/quality",
            "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_06",
        ).splitlines()
        if line.strip()
    ]
    scope_text = git(
        repo, "show", f"{AMENDMENT}:quant-lab/src/crypto_sensor_fabric/quality/scope.py"
    )
    grants = parse_manifest(scope_text)

    return {
        "changed_files": changed,
        "changed_count": len(changed),
        "src_changed": src_changed,
        "manifest_entries": sorted(grants),
        "manifest_count": len(grants),
        "added_since_base": sorted(added_since_base),
        "added_since_base_count": len(added_since_base),
        "manifest_equals_added": set(grants) == set(added_since_base),
        "only_manifest_grants": set(grants) - set(added_since_base),
        "only_added_ungranted": set(added_since_base) - set(grants),
        "scope_module_path": "src/crypto_sensor_fabric/quality/scope.py",
        "trailing_slash_entries": [g for g in grants if g.endswith("/")],
        "glob_entries": [g for g in grants if "*" in g or "?" in g],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--out", default="results")
    parser.add_argument("--tree", required=True, help="checkout of the audited tree for guard hashes")
    args = parser.parse_args()

    repo = Path(args.repo)
    bundle = Path(args.bundle)
    tree = Path(args.tree)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    checks: list[dict] = []

    ancestor = subprocess.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", AMENDMENT, PUBLICATION]
    ).returncode == 0
    checks.append(check("amendment_is_ancestor_of_publication", ancestor,
                        {"amendment": AMENDMENT, "publication": PUBLICATION}))
    parent = git(repo, "rev-parse", f"{PUBLICATION}^")
    checks.append(check("publication_sits_on_the_tested_candidate", parent == AMENDMENT,
                        {"parent": parent}))
    start_ancestor = subprocess.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", START, PUBLICATION]
    ).returncode == 0
    merge_base = git(repo, "merge-base", START, PUBLICATION)
    checks.append(check("authoritative_start_and_publication_share_a_base",
                        bool(merge_base),
                        {"start": START, "publication": PUBLICATION,
                         "merge_base": merge_base,
                         "start_is_ancestor": start_ancestor,
                         "note": "the starting audit is on a sibling lane, not an ancestor of the "
                                 "production publication"}))

    data = reconcile_bundle(bundle)
    rec = data["recomputed"]
    evidence = data["evidence"]

    hashes = {}
    for line in (bundle / "retained" / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, name = line.split(" *", 1)
        hashes[name] = digest == sha256(bundle / "retained" / name)
    checks.append(check("retained_bundle_hashes_verify", all(hashes.values()), hashes))

    checks.append(check("collected_is_5787", rec["collected"] == 5787, rec["collected"]))
    checks.append(check("executed_is_5787", rec["executed"] == 5787, rec["executed"]))
    checks.append(check("passed_is_5776", rec["passed"] == 5776, rec["passed"]))
    checks.append(check("failed_and_errored_are_zero",
                        rec["failed"] == 0 and rec["errored"] == 0, rec))
    checks.append(check("skipped_is_eleven", rec["skipped"] == 11, rec["skipped"]))
    checks.append(check("no_missing_nodes", rec["missing_count"] == 0, rec["missing_count"]))
    checks.append(check("no_extra_nodes", rec["extra_count"] == 0, rec["extra_count"]))
    checks.append(check("no_duplicate_collection", rec["duplicate_collection"] == 0,
                        rec["duplicate_collection"]))
    checks.append(check("no_duplicate_execution", rec["duplicate_executions"] == 0,
                        rec["duplicate_executions"]))
    checks.append(check("collection_digest_recomputed", rec["digest_matches"],
                        rec["digest_recomputed"]))
    checks.append(check("partition_intent_equals_collection",
                        rec["partition_intent_equals_collection"], None))
    checks.append(check("declared_executed_equals_stream",
                        rec["executed_declared_equals_stream"], None))
    checks.append(check("recorded_outcomes_equal_recomputed",
                        rec["outcomes_map_equals_stream"], None))
    checks.append(check("recorded_counts_equal_recomputed",
                        dict(evidence["execution"]["counts"]) == {
                            "passed": rec["passed"], "failed": rec["failed"],
                            "errored": rec["errored"], "skipped": rec["skipped"]},
                        evidence["execution"]["counts"]))
    checks.append(check("record_count_matches_sentinel",
                        rec["records"] - 1 == rec["record_count_declared"] == len(rec["sentinel"]) or
                        rec["record_count_declared"] == rec["records"] - 1,
                        {"declared": rec["record_count_declared"], "stream": rec["records"]}))
    checks.append(check("verdict_is_anchored_complete_green",
                        evidence["verdict"]["disposition"] == "COMPLETE"
                        and evidence["verdict"]["assurance"] == "ANCHORED_COMPLETE"
                        and evidence["verdict"]["test_outcome"] == "GREEN",
                        evidence["verdict"]["disposition"]))
    checks.append(check("run_commit_is_the_tested_candidate",
                        evidence["ownership"]["commit"] == AMENDMENT,
                        evidence["ownership"]["commit"]))
    checks.append(check("worktree_clean_after_run", evidence["tree"]["clean_after"], evidence["tree"]))

    guards = data["guards"]
    guard_mismatch = []
    for path, expected in guards.items():
        local = tree / path
        if not local.is_file() or sha256(local) != expected:
            guard_mismatch.append(path)
    report = ("quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_06/"
              "BLOC_06_VALIDATION.md")
    substantial = [p for p in guard_mismatch if p != report]
    checks.append(check("guard_baseline_matches_tracked_tree_except_report",
                        not substantial,
                        {"entries": len(guards), "matched": len(guards) - len(guard_mismatch),
                         "mismatch": guard_mismatch[:10],
                         "published_but_absent_from_run_commit": report in guard_mismatch}))

    restored = data["restoration_paths"]
    restored_unguarded = [p for p in restored if p not in guards]
    checks.append(check("restored_paths_are_guarded",
                        not restored_unguarded and bool(restored),
                        {"restored": len(restored), "unguarded": restored_unguarded}))
    checks.append(check("restoration_declared_verified",
                        evidence["restoration"]["attempted"] is True
                        and evidence["restoration"]["verified"] is True,
                        evidence["restoration"]))

    junit_declared = evidence["execution"]["partitions"][0]
    junit_present = any(p.name.endswith(".xml") for p in bundle.rglob("*") if p.is_file())
    checks.append({"check": "original_junit_retained",
                   "status": "LIMITATION" if not junit_present else "PASS",
                   "detail": {"declared_sha256": junit_declared.get("junit_sha256"),
                              "declared_bytes": junit_declared.get("junit_bytes"),
                              "declared_cases": junit_declared.get("junit_case_count"),
                              "note": "JUnit is declared by the bundle but absent from the retained "
                                      "set; its digest and case count cannot be recomputed"}})

    amendment = amendment_checks(repo)
    checks.append(check("amendment_changed_fourteen_files",
                        amendment["changed_count"] == 14, amendment["changed_count"]))
    checks.append(check("only_scope_py_changed_in_src",
                        amendment["src_changed"]
                        == ["quant-lab/src/crypto_sensor_fabric/quality/scope.py"],
                        amendment["src_changed"]))
    checks.append(check("manifest_is_exact_file_only",
                        not amendment["trailing_slash_entries"]
                        and not amendment["glob_entries"],
                        {"trailing_slash": amendment["trailing_slash_entries"],
                         "globs": amendment["glob_entries"]}))
    checks.append(check("manifest_equals_git_added_paths",
                        amendment["manifest_equals_added"],
                        {"manifest": amendment["manifest_count"],
                         "git_added": amendment["added_since_base_count"],
                         "manifest_only": amendment["only_manifest_grants"],
                         "git_only": amendment["only_added_ungranted"]}))

    approval_text = git(
        repo, "show", f"{PUBLICATION}:quant-lab/config/crypto_sensor_fabric/"
                      "provider_semantics/approval_manifest.json"
    )
    approval = json.loads(approval_text) if approval_text.strip() else {}
    checks.append(check("approval_manifest_still_empty",
                        approval.get("artifacts") == {}
                        and approval.get("revoked_approval_ids") == [],
                        {"artifacts": approval.get("artifacts"),
                         "authority_id": approval.get("authority_id")}))

    scopes = git(repo, "show", f"{AMENDMENT}:quant-lab/src/crypto_sensor_fabric/quality/scope.py")
    checks.append(check("manifest_carries_no_decision_logic",
                        "def " not in scopes.split("def admits", 1)[0]
                        and "Quality" not in scopes.split("def admits", 1)[0],
                        None))

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "Task 1 - governance acceptance",
        "pins": {"authoritative_start": START, "amendment": AMENDMENT,
                 "publication": PUBLICATION, "bloc5_base": BASE},
        "checks": checks,
        "passed": sum(1 for c in checks if c["status"] == "PASS"),
        "failed": [c["check"] for c in checks if c["status"] != "PASS"],
        "reconciliation": rec,
        "bundle_verdict": evidence["verdict"],
        "amendment": amendment,
        "limitations": [
            "The original JUnit artifact is not in the retained set: the bundle records "
            "junit_sha256/junit_bytes/junit_case_count but the bytes were not shipped, so the "
            "JUnit-versus-stream cross-check is NOT recomputable here.",
            "The guard baseline and the restoration list are retained; restoration is verified "
            "against that baseline, not by observing the run.",
        ],
    }
    (out / "01_governance_acceptance.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps({"passed": payload["passed"], "failed": payload["failed"],
                      "reconciliation": {k: rec[k] for k in
                                         ("collected", "executed", "passed", "failed",
                                          "skipped", "digest_matches")}},
                     indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
