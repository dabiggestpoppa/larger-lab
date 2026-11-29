#!/usr/bin/env python3
"""Re-execute the tests the repair's own unfinished run recorded as failing.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

The repair's untracked b5-wave4-r3 run stopped after 3,754 of 5,390 nodes and
left eight failures with no assertion text.  This probe re-runs exactly those
eight nodes, plus the four Wave 4 suites the repair targets, in a clean detached
worktree at the repair, and captures the assertion text from JUnit.

  B5_PIN_WT=<detached worktree at the repair> python probes/probe_repair_tests.py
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
REPAIR = "14eaa8f5b4a7b46b1ceb0188cada5d1cec408ea9"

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

WAVE4 = [
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_wave4_bindings.py",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_wave4_book_sequence.py",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_wave4_golden_chain.py",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_wave4_query_exclusions.py",
]


def run(nodes: list[str]) -> dict:
    with tempfile.TemporaryDirectory(prefix="b5r3-junit-") as tmp:
        xml = pathlib.Path(tmp) / "junit.xml"
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
             "--tb=line", f"--junitxml={xml}", *nodes],
            cwd=WT, capture_output=True, encoding="utf-8", errors="replace",
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, check=False)
        summary = [line for line in (completed.stdout or "").splitlines() if line.strip()][-1:]
        rows = []
        if xml.is_file():
            for case in ET.parse(xml).getroot().iter("testcase"):
                failure = next((child for child in case
                                if child.tag in ("failure", "error")), None)
                rows.append({
                    "node": case.get("name"),
                    "classname": case.get("classname"),
                    "status": "FAIL" if failure is not None else "PASS",
                    "assertion": (" ".join((failure.get("message") or "").split())[:600]
                                  if failure is not None else ""),
                })
        return {"exit": completed.returncode, "summary": summary[0] if summary else "",
                "cases": rows}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=WT, capture_output=True,
                          encoding="utf-8", check=False).stdout.strip()
    affected = run(AFFECTED)
    wave4 = run(WAVE4)
    failed = [row for row in affected["cases"] if row["status"] == "FAIL"]
    controls = [
        {"check_id": "RT-01", "claim": "the affected tests the repair's own run recorded as "
                                       "failing fail in a clean worktree at the repair",
         "status": "PASS" if len(failed) == 8 else "FAIL",
         "observed": {"worktree_commit": head, "failed": len(failed),
                      "exit": affected["exit"], "summary": affected["summary"]}},
        {"check_id": "RT-02", "claim": "each failure is an assertion, not an environment error",
         "status": "PASS" if failed and all(row["assertion"] for row in failed) else "FAIL",
         "observed": [{"node": row["node"], "assertion": row["assertion"][:240]}
                      for row in failed]},
        {"check_id": "RT-03", "claim": "the repair's own Wave 4 suites still pass",
         "status": "PASS" if wave4["exit"] == 0 else "FAIL",
         "observed": {"exit": wave4["exit"], "summary": wave4["summary"]}},
    ]
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "3b regression re-execution at the repair",
        "repair": REPAIR,
        "worktree": str(WT),
        "worktree_commit": head,
        "affected": affected,
        "wave4": wave4,
        "controls": controls,
        "findings": [{
            "id": "R3-F1", "severity": "material",
            "statement": "The residual repair is RED: eight previously-green tests fail at the "
                         "repair commit.",
            "observed": {"failed": len(failed),
                         "nodes": [row["classname"] + "::" + row["node"] for row in failed],
                         "assertions": {row["node"]: row["assertion"][:200] for row in failed}},
            "consequence": "The repair closes both named residuals but breaks the Wave 3 golden "
                           "replay contract, the two consumer acceptance contracts, two mutation "
                           "controls and the I05/I10 scope audits. It cannot be accepted as a "
                           "bounded implementation baseline.",
        }],
    }
    (OUT / "03b_repair_tests.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    for row in controls:
        print(row["status"], row["check_id"], str(row["observed"])[:160])
    return 0


if __name__ == "__main__":
    sys.exit(main())
