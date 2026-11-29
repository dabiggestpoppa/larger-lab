#!/usr/bin/env python3
"""Execute the independent Bloc 6 oracle for checkpoints I01-I08.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

  python oracle/run_oracle.py            # writes results/oracle_results.json

What this measures: that the frozen Bloc 6 contract for I01-I08 is executable,
unambiguous and fail-closed on independently built fixtures.

What this does NOT measure: any candidate implementation.  No Bloc 6
implementation branch exists at the time of writing, so there is nothing to
compare against; ``verify_candidate.py`` reports that absence instead of
inventing agreement.
"""

from __future__ import annotations

import json
import pathlib
import platform
import sys

LANE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LANE))

from oracle import checks  # noqa: E402

CHECKPOINT_TITLES = {
    "SENSOR-B6-I01": "enums / core models / operating modes",
    "SENSOR-B6-I02": "observation expectation + freshness engine",
    "SENSOR-B6-I03": "layered gap detection + missingness mapping",
    "SENSOR-B6-I04": "provider / feed / observation health evaluators",
    "SENSOR-B6-I05": "source dependency graph + independence collapse",
    "SENSOR-B6-I06": "semantic comparability eligibility engine",
    "SENSOR-B6-I07": "quorum policies + redundancy classes",
    "SENSOR-B6-I08": "disagreement diagnostics + conflict classification",
}

#: Checkpoints the mission asked to prioritise but that this lane does NOT cover,
#: stated so an absence is never read as a pass.
NOT_COVERED_BY_THIS_ORACLE = {}

#: Controls for the later checkpoints exist only as acceptance criteria until an
#: implementation is published; they are listed in docs/LATER_CONTROLS.md and are
#: NOT claimed as measured here.
LATER_CONTROLS_PREPARED = [
    "SENSOR-B6-I09 reconciliation eligibility without T2 economics",
    "SENSOR-B6-I10 scoped quarantine",
    "SENSOR-B6-I11 non-compensatory quality gates",
    "SENSOR-B6-I12 operating-mode monotonicity",
    "SENSOR-B6-I13 failover identity preservation",
    "SENSOR-B6-I14 recovery hysteresis",
    "SENSOR-B6-I15 policy and generation version binding",
    "SENSOR-B6-I18 deterministic reporting",
    "SENSOR-B6-I19 offline adversarial and determinism suite",
]


def main() -> int:
    results = checks.run()
    by_checkpoint: dict[str, dict] = {}
    for item in results:
        bucket = by_checkpoint.setdefault(
            item["checkpoint"],
            {
                "title": CHECKPOINT_TITLES.get(item["checkpoint"], "unmapped"),
                "controls": [],
                "passed": 0,
                "failed": 0,
            },
        )
        bucket["controls"].append(item)
        bucket["passed" if item["status"] == "PASS" else "failed"] += 1

    summary = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "6 Bloc 6 rolling independent mechanism verification",
        "state": "MECHANISM_ORACLE_EXECUTED",
        "implementation_under_test": None,
        "implementation_state": "NO_IMPLEMENTATION_BRANCH_PUBLISHED",
        "implementation_note": (
            "agent/crypto-sensor-fabric-b6-master-r1 does not exist locally or on origin as of "
            "2026-11-29; no candidate claim is made or implied by these results"
        ),
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "network_used": False,
            "production_imports": False,
            "agent1_test_helpers_used": False,
        },
        "fixtures": {
            "origin": "independently constructed in oracle/fixtures.py",
            "doctrine": "synthetic, deterministic, fictional venues, no admitted provider required",
        },
        "checkpoints": by_checkpoint,
        "not_covered": NOT_COVERED_BY_THIS_ORACLE,
        "later_controls_prepared_not_executed": LATER_CONTROLS_PREPARED,
        "totals": {
            "controls": len(results),
            "passed": sum(1 for item in results if item["status"] == "PASS"),
            "failed": sum(1 for item in results if item["status"] == "FAIL"),
        },
        "gates_mechanically_earnable_here": [
            "G2 explicit missingness + valid zero (mechanism)",
            "G3 independence-aware redundancy",
            "G7 no blind majority vote",
            "G8 deterministic degraded modes",
            "G9 non-compensatory mode floors (mechanism side)",
            "G10 scope awareness",
            "G12 versioned decisions",
        ],
        "gates_not_earnable_here": [
            "G1 provider/sensor separation (I04 not built in this pass)",
            "G4 semantic comparability on real providers (needs SEM/UNIT)",
            "G5 PIT preservation on admitted replay (needs REPLAY)",
            "G6 failover provenance (I13 not reached)",
            "G11 T2 boundary (I09 not reached)",
        ],
        "exit_code": 1 if any(item["status"] != "PASS" for item in results) else 0,
    }

    out = LANE / "results" / "oracle_results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "controls": summary["totals"]["controls"],
                "passed": summary["totals"]["passed"],
                "failed": summary["totals"]["failed"],
                "out": str(out),
            },
            indent=2,
        )
    )
    return summary["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
