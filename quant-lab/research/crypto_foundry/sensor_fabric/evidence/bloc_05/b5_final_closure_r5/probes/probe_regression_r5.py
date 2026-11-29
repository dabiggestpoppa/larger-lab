#!/usr/bin/env python3
"""Re-execute the eight regression nodes at the final candidate.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

The R3 audit reproduced eight failures at ``14eaa8f5b``.  This probe runs only
those eight nodes and the four test modules the corrective commits amended, in
a clean detached worktree at ``12298a610``.  The rest of the Wave 4 universe is
the producer's canonical run, reconciled separately.

  B5_PIN_WT=<detached worktree at FINAL> python probes/probe_regression_r5.py
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

WT = pathlib.Path(os.environ["B5_PIN_WT"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
FINAL = "12298a610d8490f1f5272c8806015faec37c3af2"

AFFECTED = [
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_i05_scope_audit.py::"
    "test_only_the_authorized_paths_were_added_since_the_i05_base",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_i10_scope_audit.py::"
    "test_only_the_i10_authorized_prefixes_carry_tracked_changes",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_p3_consumer_policy.py::"
    "test_the_accepting_branch_requires_the_record_binding_contract",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_p3_consumer_rebinding.py::"
    "test_the_accept_row_requires_every_prerequisite",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_p3_consumer_rebinding.py::"
    "test_f1_the_unresolved_binding_guard_is_executable_and_off",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_p3_consumer_security.py::"
    "TestMutationControls::test_removing_rebinding_lets_swapped_bytes_through",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_p3_consumer_security.py::"
    "TestMutationControls::test_removing_the_replay_gate_lets_a_blocked_record_through",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_wave3_contracts.py::"
    "test_d_two_offline_replays_produce_one_digest",
]

AFFECTED_MODULES = [
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_p3_consumer_policy.py",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_p3_consumer_rebinding.py",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_p3_consumer_security.py",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_wave4_golden_chain.py",
]

CHECKS: list[dict] = []


def check(cid, claim, expected, observed, ok, note=""):
    CHECKS.append({"check_id": cid, "claim": claim, "expected": expected,
                   "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def run(nodes: list[str]) -> dict:
    with tempfile.TemporaryDirectory(prefix="b5r5-junit-") as tmp:
        xml = pathlib.Path(tmp) / "junit.xml"
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
             "--tb=line", f"--junitxml={xml}", *nodes],
            cwd=WT, capture_output=True, encoding="utf-8", errors="replace",
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, check=False)
        lines = [line for line in (completed.stdout or "").splitlines() if line.strip()]
        cases = []
        if xml.is_file():
            for case in ET.parse(xml).getroot().iter("testcase"):
                failure = next((child for child in case
                                if child.tag in ("failure", "error")), None)
                skipped = next((child for child in case if child.tag == "skipped"), None)
                cases.append({
                    "node": case.get("name"),
                    "classname": case.get("classname"),
                    "status": "SKIP" if skipped is not None else ("FAIL" if failure else "PASS"),
                    "assertion": (" ".join((failure.get("message") or "").split())[:500]
                                  if failure is not None else ""),
                })
        return {"exit": completed.returncode, "summary": lines[-1] if lines else "",
                "cases": cases, "stdout_tail": lines[-6:]}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=WT, capture_output=True,
                          encoding="utf-8", check=False).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=WT, capture_output=True,
                           encoding="utf-8", check=False).stdout.strip()
    check("RG-01", "the regression worktree is the final candidate and clean",
          {"head": FINAL, "dirty": "empty"}, {"head": head, "dirty": dirty.splitlines()[:3]},
          head == FINAL and not dirty)

    eight = run(AFFECTED)
    modules = run(AFFECTED_MODULES)
    failed = [row for row in eight["cases"] if row["status"] == "FAIL"]
    skipped = [row for row in eight["cases"] if row["status"] == "SKIP"]
    passed = [row for row in eight["cases"] if row["status"] == "PASS"]
    names = {row["node"] for row in eight["cases"]}
    check("RG-02", "all eight previously failing nodes execute and pass",
          "8 passed / 0 failed / 0 skipped",
          {"passed": len(passed), "failed": len(failed), "skipped": len(skipped),
           "exit": eight["exit"], "summary": eight["summary"]},
          len(passed) == 8 and not failed and not skipped and eight["exit"] == 0)
    expected_names = {
        "test_only_the_authorized_paths_were_added_since_the_i05_base",
        "test_only_the_i10_authorized_prefixes_carry_tracked_changes",
        "test_the_accepting_branch_requires_the_record_binding_contract",
        "test_the_accept_row_requires_every_prerequisite",
        "test_f1_the_unresolved_binding_guard_is_executable_and_off",
        "test_removing_rebinding_lets_swapped_bytes_through",
        "test_removing_the_replay_gate_lets_a_blocked_record_through",
        "test_d_two_offline_replays_produce_one_digest",
    }
    check("RG-03", "the executed identities are exactly the eight named regressions",
          sorted(expected_names), sorted(names),
          names == expected_names,
          "a renamed or silently removed control would not satisfy this")
    check("RG-04", "each pass is a real assertion path, not an entire module skip",
          "8 JUnit cases with no skipped element",
          [{"node": row["node"], "status": row["status"]} for row in eight["cases"]],
          len(eight["cases"]) == 8 and all(row["status"] == "PASS" for row in eight["cases"]))
    module_failed = [row for row in modules["cases"] if row["status"] == "FAIL"]
    check("RG-05", "the four amended modules are green in full",
          "0 failed in the four affected modules",
          {"exit": modules["exit"], "cases": len(modules["cases"]),
           "failed": len(module_failed), "summary": modules["summary"]},
          modules["exit"] == 0 and not module_failed and modules["cases"])

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "2 targeted regression closure",
        "candidate": FINAL,
        "worktree": str(WT),
        "eight_nodes": eight,
        "affected_modules": modules,
        "checks": CHECKS,
        "checks_passed": sum(1 for row in CHECKS if row["status"] == "PASS"),
        "checks_total": len(CHECKS),
        "prior_evidence_reused": {
            "preserved_positives": "28/28 measured at 14eaa8f5b for the unaffected controls",
            "wave4_suites": "75/75 measured at 14eaa8f5b; the final canonical run re-executes them",
            "why": "only the eight regressions and the four amended modules are affected by the "
                   "corrective commits; no complete Wave 4 audit is repeated",
        },
        "findings": [],
    }
    (OUT / "02_regression.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    for row in CHECKS:
        print(row["status"], row["check_id"], str(row["observed"])[:160])
    return 0


if __name__ == "__main__":
    sys.exit(main())
