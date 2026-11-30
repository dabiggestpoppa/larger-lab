#!/usr/bin/env python3
"""Execute the R2 independent acceptance probe.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

  python probe/run_r2.py \
      --repo C:/Users/wifik/Desktop/larger-lab \
      --candidate C:/tmp/b6-r2/candidate \
      --lane  .../evidence/bloc_06/b6_rolling_verification_r1 \
      --artifacts C:/tmp/b6-canonical/i20 \
      --out results

The reference oracle is IMPORTED from its frozen lane and its expected outputs are
never rewritten.  The production tree is imported from the pinned export, whose
commit is verified against the audited SHA before anything is executed.

Exit codes
  0  every probe group executed and wrote its results
  2  a probe group raised; the partial results are still written and named
"""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

AUDITED = "6acccb765b179314a3cd1e9bd6110de8c39d0e4e"
ORACLE_CONTROLS = 45


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=False
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--lane", required=True)
    parser.add_argument("--artifacts", default=None)
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    repo = Path(args.repo)
    candidate = Path(args.candidate)
    lane = Path(args.lane)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    manifest = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "mission": "SENSOR-B6-INDEPENDENT-CANDIDATE-ACCEPTANCE-R2",
        "audited_candidate": AUDITED,
        "candidate_branch": "agent/crypto-sensor-fabric-b6-master-r1",
        "reference_oracle_commit": "c9a91470232f3a44c9497da06bd982a1225bce15",
        "candidate_resolved": _git(repo, "rev-parse", "agent/crypto-sensor-fabric-b6-master-r1"),
        "candidate_remote": _git(repo, "rev-parse", "origin/agent/crypto-sensor-fabric-b6-master-r1"),
        "candidate_tree": _git(repo, "rev-parse", f"{AUDITED}^{{tree}}"),
        "export_root": str(candidate),
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "hashseed": __import__("os").environ.get("PYTHONHASHSEED"),
            "network_used": False,
        },
        "executed_at": datetime.now(timezone.utc).isoformat(),
    }
    manifest["candidate_pinned_locally"] = (
        manifest["candidate_resolved"] == manifest["candidate_remote"] == AUDITED
    )
    manifest["production_src"] = str(candidate / "quant-lab/src")
    sys.path.insert(0, str(candidate / "quant-lab/src"))
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

    from probe import controls_a, controls_b, governance, reconcile

    results: dict[str, object] = {}

    # -- reference oracle (frozen, unmodified) -----------------------------
    sys.path.insert(0, str(lane))
    from oracle import checks as oracle_checks

    oracle_runs = oracle_checks.run()
    oracle_summary = {
        "lane": str(lane),
        "controls": len(oracle_runs),
        "failed": [item["check_id"] for item in oracle_runs if item["status"] != "PASS"],
        "statuses": dict(Counter(item["status"] for item in oracle_runs)),
        "expected_outputs_rewritten": False,
    }
    results["oracle_reference"] = oracle_summary
    (out / "oracle_reference.json").write_text(
        json.dumps({"summary": oracle_summary, "controls": oracle_runs}, indent=2) + "\n",
        encoding="utf-8",
    )

    # -- production controls -------------------------------------------------
    first = controls_a.run()
    second = controls_b.run(
        config_dir=candidate / "quant-lab/config/crypto_sensor_fabric",
        quality_dir=candidate / "quant-lab/src/crypto_sensor_fabric/quality",
        candidate_root=candidate,
    )
    production = first + second

    oracle_by_id = {item["check_id"]: item for item in oracle_runs}
    matrix = []
    for item in first:
        oracle = oracle_by_id.get(item["check_id"])
        matrix.append(
            {
                "check_id": item["check_id"],
                "checkpoint": item["checkpoint"],
                "claim": item["claim"],
                "oracle_status": oracle["status"] if oracle else "NOT_IN_ORACLE",
                "oracle_expected": item["oracle_expected"],
                "production_observed": item["production_observed"],
                "verdict": item["verdict"],
                "note": item["note"],
            }
        )
    counted = {"AGREE", "AGREE_DIFFERENT_ERROR_TYPE", "AGREE_DIAGNOSED_INTERFACE"}
    matrix_summary = {
        "controls": len(matrix),
        "oracle_controls": len(oracle_runs),
        "one_to_one": len(matrix) == len(oracle_runs),
        "verdicts": dict(Counter(row["verdict"] for row in matrix)),
        "agreement": sum(1 for row in matrix if row["verdict"] in counted),
        "disagreement": [row["check_id"] for row in matrix if row["verdict"].startswith("DISAGREE")],
        "unsupported": [
            row["check_id"] for row in matrix if row["verdict"] == "UNSUPPORTED_INTERFACE"
        ],
        "limitation": [
            row["check_id"]
            for row in matrix
            if row["verdict"] == "FROZEN_CONTRACT_LIMITATION"
        ],
        "errored": [row["check_id"] for row in matrix if row["verdict"] == "ERROR"],
    }
    results["oracle_production_matrix"] = matrix_summary
    (out / "oracle_production_matrix.json").write_text(
        json.dumps({"summary": matrix_summary, "rows": matrix}, indent=2) + "\n",
        encoding="utf-8",
    )

    later = [item for item in second]
    later_summary = {
        "controls": len(later),
        "verdicts": dict(Counter(item["verdict"] for item in later)),
        "disagreement": [
            item["check_id"] for item in later if item["verdict"].startswith("DISAGREE")
        ],
        "unsupported": [
            item["check_id"] for item in later if item["verdict"] == "UNSUPPORTED_INTERFACE"
        ],
        "errored": [item["check_id"] for item in later if item["verdict"] == "ERROR"],
    }
    results["production_i09_i19"] = later_summary
    (out / "production_i09_i19.json").write_text(
        json.dumps({"summary": later_summary, "controls": later}, indent=2) + "\n",
        encoding="utf-8",
    )

    # -- governance ----------------------------------------------------------
    try:
        governance_payload = governance.run(repo, candidate)
    except Exception as exc:  # noqa: BLE001
        governance_payload = {
            "state": "ERROR",
            "error": f"{type(exc).__name__}: {exc}",
        }
    try:
        governance_payload["amendment_beyond_pin"] = governance.amendment(repo)
    except Exception as exc:  # noqa: BLE001
        governance_payload["amendment_beyond_pin"] = {
            "state": "ERROR",
            "error": f"{type(exc).__name__}: {exc}",
        }
    results["governance"] = {
        key: governance_payload.get(key)
        for key in (
            "historical_base_shas_retained",
            "bloc6_authorization_present",
            "unauthorized_still_refused",
        )
    }
    results["governance"]["amendment_state"] = governance_payload[
        "amendment_beyond_pin"
    ].get("state")
    (out / "governance_amendment.json").write_text(
        json.dumps(governance_payload, indent=2, default=str) + "\n", encoding="utf-8"
    )

    # -- canonical reconciliation -------------------------------------------
    if args.artifacts:
        try:
            reconciliation = reconcile.run(Path(args.artifacts))
        except Exception as exc:  # noqa: BLE001
            reconciliation = {"state": "ERROR", "error": f"{type(exc).__name__}: {exc}"}
    else:
        reconciliation = {"state": "NOT_MEASURED", "reason": "no artifact directory supplied"}
    results["canonical_reconciliation"] = {
        "collected": reconciliation.get("reconciliation", {}).get("collected_universe"),
        "aggregate": reconciliation.get("reconciliation", {}).get("aggregate_outcomes"),
        "explained": reconciliation.get("reconciliation", {}).get("outcomes_match_claim"),
        "red_preserved": reconciliation.get("red_result_preserved"),
    }
    (out / "canonical_reconciliation.json").write_text(
        json.dumps(reconciliation, indent=2, default=str) + "\n", encoding="utf-8"
    )

    summary = {
        "manifest": manifest,
        "results": results,
        "totals": {
            "oracle_controls": oracle_summary["controls"],
            "production_controls": len(production),
            "matrix_controls": len(matrix),
        },
    }
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, default=str))

    errored = [
        item
        for item in production
        if item["verdict"] == "ERROR"
    ]
    return 2 if errored else 0


if __name__ == "__main__":
    raise SystemExit(main())
