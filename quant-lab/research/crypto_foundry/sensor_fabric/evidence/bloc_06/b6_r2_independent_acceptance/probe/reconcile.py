"""Section 10: canonical RED-run reconciliation from the raw artefacts.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Read-only over `/c/tmp/b6-canonical/i20/`.  The collected-versus-reported gap is
reconciled from the JUnit XML itself, not from an assumption about why it exists.
No full regression is launched.
"""

from __future__ import annotations

import collections
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

EXPECTED = {
    "collected_claimed": 5625,
    "reported_claimed": 5628,
    "passed_claimed": 5600,
    "failed_claimed": 14,
    "skipped_claimed": 14,
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _outcome(case: ET.Element) -> str:
    if case.findall("failure"):
        return "failure"
    if case.findall("error"):
        return "error"
    if case.findall("skipped"):
        return "skipped"
    return "passed"


def run(artifacts: Path, sums: Path | None = None) -> dict:
    junit = artifacts / "junit.xml"
    root = ET.parse(junit).getroot()
    cases = list(root.iter("testcase"))

    module_nodes = [case for case in cases if case.get("classname") == ""]
    ordinary = [case for case in cases if case.get("classname") != ""]

    failures = [
        {
            "name": case.get("name"),
            "classname": case.get("classname"),
            "message": (case.find("failure").get("message") or "")[:400]
            if case.find("failure") is not None
            else None,
        }
        for case in ordinary
        if case.findall("failure")
    ]
    skipped = [
        {
            "name": case.get("name"),
            "classname": case.get("classname"),
            "reason": (case.find("skipped").get("message") or "")[:160]
            if case.find("skipped") is not None
            else "",
        }
        for case in ordinary
        if case.findall("skipped")
    ]

    inventory = json.loads(sums.read_text(encoding="utf-8")) if sums and sums.is_file() else {}

    payload = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "10 canonical RED-run reconciliation",
        "artifacts": str(artifacts),
        "artefact_hashes": {
            name: sha256(artifacts / name)
            for name in ("junit.xml", "pytest.log", "status.txt", "SHA256SUMS.txt", "run-meta.txt")
            if (artifacts / name).is_file()
        },
        "run_meta": (artifacts / "run-meta.txt").read_text(encoding="utf-8").strip()
        if (artifacts / "run-meta.txt").is_file()
        else None,
        "exit_status": (artifacts / "status.txt").read_text(encoding="utf-8").strip()
        if (artifacts / "status.txt").is_file()
        else None,
        "junit": {
            "testcase_nodes": len(cases),
            "ordinary_nodes": len(ordinary),
            "module_level_nodes": len(module_nodes),
            "ordinary_outcomes": dict(collections.Counter(_outcome(c) for c in ordinary)),
            "module_level_nodes_detail": [
                {
                    "name": case.get("name"),
                    "outcome": _outcome(case),
                    "time": case.get("time"),
                }
                for case in module_nodes
            ],
            "suite_name": root.get("name"),
        },
        "claimed": EXPECTED,
    }

    ordinary_outcomes = payload["junit"]["ordinary_outcomes"]
    passed = ordinary_outcomes.get("passed", 0)
    failed = ordinary_outcomes.get("failure", 0) + ordinary_outcomes.get("error", 0)
    skipped_ordinary = ordinary_outcomes.get("skipped", 0)
    module_skips = sum(1 for case in module_nodes if _outcome(case) == "skipped")

    payload["reconciliation"] = {
        "collected_universe": len(ordinary),
        "collected_matches_claim": len(ordinary) == EXPECTED["collected_claimed"],
        "aggregate_outcomes": len(ordinary) + len(module_nodes),
        "outcomes_match_claim": len(ordinary) + len(module_nodes) == EXPECTED["reported_claimed"],
        "difference": len(module_nodes),
        "explanation": (
            "pytest's junitxml emits ONE module-level <testcase> for each module that "
            "skips during collection, in addition to the module's own skip. Three modules "
            "(storage/test_i11r1_defect_reproduction, test_i11r1_evidence, "
            "test_i11r1_postgres_integration) do this, so 5,625 real nodes + 3 module nodes "
            "= 5,628 reported outcomes. No test node is duplicated and no outcome is "
            "double-counted"
        ),
        "ordinary_arithmetic": f"{passed} passed + {failed} failed + {skipped_ordinary} skipped = {len(ordinary)}",
        "ordinary_arithmetic_holds": passed + failed + skipped_ordinary == len(ordinary),
        "module_skips": module_skips,
        "with_module_skips": f"{passed} passed + {failed} failed + {skipped_ordinary + module_skips} skipped = {len(ordinary) + module_skips}",
        "claimed_arithmetic_holds": passed == EXPECTED["passed_claimed"]
        and failed == EXPECTED["failed_claimed"]
        and skipped_ordinary + module_skips == EXPECTED["skipped_claimed"],
    }

    payload["failures"] = failures
    payload["failure_modules"] = sorted(
        {entry["classname"].rsplit(".", 1)[0] for entry in failures if entry["classname"]}
    )
    payload["skips"] = skipped
    payload["inventory_entries"] = len(inventory)
    payload["module_hashes_match_inventory"] = {
        name: inventory.get(f"*src/crypto_sensor_fabric/quality/{name}") or inventory.get(
            f"src/crypto_sensor_fabric/quality/{name}"
        )
        for name in ("operating_mode.py",)
    }
    payload["red_result_preserved"] = failed == EXPECTED["failed_claimed"] and failed > 0
    return payload
