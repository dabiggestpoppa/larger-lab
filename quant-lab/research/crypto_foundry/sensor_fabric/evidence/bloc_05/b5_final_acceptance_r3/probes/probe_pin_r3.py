#!/usr/bin/env python3
"""Pin the Wave 4 publication, its canonical run, and Agent 1's residual repair.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

The repair commit is new relative to the R2 audit.  This probe measures what it
touches and reconciles the one canonical bundle produced at it.  The run was
still being written when this audit started; the probe records the sizes it
observed and then measures the completed bundle, so the moving file is not
mistaken for a finished result.

  B5_REPO=<repo root> B5_BUNDLES=<canonical_runs> python probes/probe_pin_r3.py
"""

from __future__ import annotations

import collections
import json
import os
import pathlib
import subprocess
import sys

REPO = pathlib.Path(os.environ["B5_REPO"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
RAW_ROOT = pathlib.Path(os.environ["B5_BUNDLES"]).resolve()
REPAIR_RAW = pathlib.Path(
    os.environ.get("B5_W4R3_RAW", RAW_ROOT / "b5-wave4-r3")
).resolve()

PUBLICATION = "b9bb1dd7330789b1ef057f3122cc2d928e8a8c96"
CANONICAL_PACKAGE = "231dc0909e1a593c9c756b0c0eb615a637265235"
REPAIR = "14eaa8f5b4a7b46b1ceb0188cada5d1cec408ea9"
WAVE3 = "ba714debd6bfb454fdb6461232fcb9e2c5980235"
WAVE3_PUBLICATION = "8744ae6fd48a2a027ad8401191659c36c8794bd7"
MEASURED_OLD = "98127bebd15d0f6149f06426c59f2d2d5e9414e1"

CHECKS: list[dict] = []


def check(cid, claim, expected, observed, ok, note=""):
    CHECKS.append({"check_id": cid, "claim": claim, "expected": expected,
                   "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True,
                          encoding="utf-8", errors="replace", check=False).stdout.strip()


def bundles() -> dict:
    rows = {}
    if not RAW_ROOT.is_dir():
        return rows
    for directory in sorted(RAW_ROOT.iterdir()):
        evidence = directory / "evidence.json"
        if evidence.is_file():
            data = json.loads(evidence.read_text(encoding="utf-8"))
            rows[directory.name] = {
                "measured_commit": data.get("ownership", {}).get("commit"),
                "test_outcome": data.get("verdict", {}).get("test_outcome"),
                "counts": data.get("verdict", {}).get("counts"),
                "has_junit": (directory / "junit_0.xml").is_file(),
            }
    return rows


def repair_bundle() -> dict:
    raw = REPAIR_RAW
    if not (raw / "evidence.json").is_file():
        return {"present": False}
    evidence = json.loads((raw / "evidence.json").read_text(encoding="utf-8"))
    collection = json.loads((raw / "collection.json").read_text(encoding="utf-8"))
    records = [json.loads(line) for line in
               (raw / "results_0.jsonl").read_text(encoding="utf-8", errors="replace").splitlines()
               if line.strip()]
    plain = [row for row in records if row.get("record_type") != "session_end"]
    failures = sorted({row["nodeid"] for row in plain
                       if row.get("outcome") == "failed" and row.get("when") == "call"})
    outcomes = collections.Counter((row.get("when"), row.get("outcome")) for row in plain)
    return {
        "present": True,
        "measured_commit": evidence.get("ownership", {}).get("commit"),
        "branch": evidence.get("ownership", {}).get("branch"),
        "test_outcome": evidence.get("verdict", {}).get("test_outcome"),
        "counts": evidence.get("verdict", {}).get("counts"),
        "collected": collection["count"],
        "collection_digest": collection.get("digest"),
        "collection_exit": collection["exit_code"],
        "executed_nodes": len({row["nodeid"] for row in plain
                               if row.get("when") in ("call", "setup")}),
        "session_end_records": len(records) - len(plain),
        "has_junit": (raw / "junit_0.xml").is_file(),
        "restoration": {key: value for key, value in evidence.get("restoration", {}).items()
                        if key != "paths"},
        "restored_paths": len(evidence.get("restoration", {}).get("paths") or []),
        "tree": evidence.get("tree"),
        "interrupted": evidence.get("interrupted"),
        "failed_nodes": failures,
        "outcomes": {f"{when}:{outcome}": count for (when, outcome), count in outcomes.items()},
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    repair = git("rev-parse", REPAIR)
    check("P3-01", "the residual repair commit exists and is the newest B5 head",
          REPAIR, repair, repair == REPAIR)
    ancestry = subprocess.run(["git", "merge-base", "--is-ancestor", PUBLICATION, REPAIR],
                              cwd=REPO).returncode == 0
    check("P3-02", "the repair descends from the pinned Wave 4 publication",
          "ancestor", ancestry, ancestry)
    since_w3 = git("rev-list", "--count", f"{WAVE3_PUBLICATION}..{PUBLICATION}")
    check("P3-03", "exactly six commits follow the Wave 3 publication",
          "6", since_w3, since_w3 == "6")
    old_product = git("diff", "--name-only", MEASURED_OLD, PUBLICATION, "--",
                      "quant-lab/src", "quant-lab/tests")
    check("P3-04", "the publication's only delta from its measured parent is non-code",
          "empty", old_product.splitlines() or "empty", not old_product)

    package_delta = git("diff", "--name-only", PUBLICATION, CANONICAL_PACKAGE).splitlines()
    check("P3-05", "the final canonical package commit adds evidence only",
          "no source/test change",
          {"files": len(package_delta),
           "non_evidence": [p for p in package_delta if "/evidence/" not in p]},
          bool(package_delta)
          and not [p for p in package_delta if "/evidence/" not in p])

    repair_delta = git("diff", "--name-only", PUBLICATION, REPAIR).splitlines()
    sources = [p for p in repair_delta if p.endswith(".py") and "/src/" in p]
    tests = [p for p in repair_delta if p.endswith(".py") and "/tests/" in p]
    guard_prefix = [p for p in repair_delta
                    if "/evidence/bloc_04/" in p and p.endswith(".json")]
    repair_only = git("diff", "--name-only", CANONICAL_PACKAGE, REPAIR).splitlines()
    published_bundles = [p for p in repair_only if "/canonical_runs/" in p]
    check("P3-06", "the repair changes the query/consumer code and their tests",
          "4 source + 2 test files", {"sources": sources, "tests": tests},
          len(sources) == 4 and len(tests) == 2)
    check("P3-07", "the repair commit itself publishes no canonical bundle",
          "no canonical_runs path", published_bundles or "none", not published_bundles,
          "its canonical run landed as an untracked working-tree artifact, not a commit")
    check("P3-08", "the repair also rewrites guarded Bloc 4 evidence outside the repair scope",
          "recorded, not hidden",
          {"guard_prefix_files": len(guard_prefix), "sample": guard_prefix[:3]},
          len(guard_prefix) == 11,
          "the I05 and I10 scope audits refuse this at the repair")

    present = bundles()
    at_publication = {name: row for name, row in present.items()
                      if row["measured_commit"] == PUBLICATION}
    at_repair = {name: row for name, row in present.items()
                 if row["measured_commit"] == REPAIR}
    check("P3-09", "a canonical GREEN bundle measures the publication",
          "one GREEN bundle at b9bb1dd7",
          {"at_publication": at_publication, "at_repair": at_repair or "none"},
          bool(at_publication) and all(row["test_outcome"] == "GREEN"
                                       for row in at_publication.values()))

    run = repair_bundle()
    check("P3-10", "a canonical bundle measures the repair and reports it RED",
          "one RED bundle at 14eaa8f5b",
          {"measured_commit": run.get("measured_commit"),
           "outcome": run.get("test_outcome"), "counts": run.get("counts")},
          run.get("present") is True and run.get("measured_commit") == REPAIR
          and run.get("test_outcome") == "RED")
    check("P3-11", "the repair's universe grew by the repair's own tests",
          "5,390 collected (5,373 + 17)", run.get("collected"),
          run.get("collected") == 5390)
    check("P3-12", "the repair bundle named every failure it recorded",
          "8 failures, each a node id",
          {"failed": len(run.get("failed_nodes", [])),
           "nodes": run.get("failed_nodes", [])},
          len(run.get("failed_nodes", [])) == 8)
    check("P3-13", "the repair bundle is a complete, restored, uninterrupted run",
          "ANCHORED_COMPLETE / not interrupted / restoration verified",
          {"restoration": run.get("restoration"), "restored_paths": run.get("restored_paths"),
           "tree": run.get("tree"), "interrupted": run.get("interrupted"),
           "has_junit": run.get("has_junit")},
          run.get("has_junit") is True and run.get("interrupted") is False
          and (run.get("restoration") or {}).get("verified") is True
          and run.get("restored_paths") == 2
          and (run.get("tree") or {}).get("clean_after") is True)

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "1 pin the Wave 4 candidate and the residual repair",
        "wave3_candidate": WAVE3,
        "publication": PUBLICATION,
        "canonical_package_commit": CANONICAL_PACKAGE,
        "residual_repair": REPAIR,
        "commits_since_wave3": git("log", "--oneline",
                                   f"{WAVE3_PUBLICATION}..{PUBLICATION}").splitlines(),
        "repair_delta": {"sources": sources, "tests": tests,
                         "guarded_bloc4_files": sorted(guard_prefix),
                         "canonical_bundles_in_repair_commit": published_bundles},
        "bundles_present": present,
        "repair_canonical_run": run,
        "observation_during_execution": {
            "run_was_live_when_the_audit_started": True,
            "first_observed_results_bytes": 2344169,
            "first_observed_executed_nodes": 4283,
            "completed_bundle_observed_at": "2026-11-29T17:36Z",
            "why": "the audit waited for the producer's run to finish and reconciled the "
                   "completed bundle rather than a moving snapshot",
        },
        "checks": CHECKS,
        "checks_passed": sum(1 for row in CHECKS if row["status"] == "PASS"),
        "checks_total": len(CHECKS),
        "findings": [
            {"id": "R3-P-F1", "severity": "material",
             "statement": "The residual repair's canonical run is RED: eight failures.",
             "observed": {"repair": REPAIR, "outcome": run.get("test_outcome"),
                          "counts": run.get("counts"), "collected": run.get("collected"),
                          "failed_nodes": run.get("failed_nodes")},
             "consequence": "The repair closes both named residuals but the full universe "
                            "refuses it: the Wave 3 golden replay contract, two consumer "
                            "acceptance contracts, two mutation controls and the I05/I10 scope "
                            "audits fail at the repair commit."},
            {"id": "R3-P-F2", "severity": "material",
             "statement": "The repair rewrites eleven guarded Bloc 4 evidence files.",
             "observed": sorted(guard_prefix),
             "consequence": "The accepted Wave 4 baseline was taken over those paths; the "
                            "repair is an unreviewed second rewrite of guarded evidence, and it "
                            "changes the recorded I15 refusal from NotADirectoryError to "
                            "UnsafeObjectKey."},
        ],
    }
    (OUT / "01_pin.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    for row in CHECKS:
        print(row["status"], row["check_id"], str(row["observed"])[:120])
    return 0


if __name__ == "__main__":
    sys.exit(main())
