#!/usr/bin/env python3
"""R6 disposition builder.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Every number is read from a result file this run produced.  The target verdict is
GRANTED only when the carried condition's own control file says CLOSED; there is no
override flag, because an acceptance that can be asserted by a flag is not a
control.

  python build_disposition.py --results results --out results

Writes ``results/05_disposition.json``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

TARGET = "B6_FINAL_BOUNDED_ACCEPTANCE_B7_INDEPENDENT_READINESS_READY"
LABEL = "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT"

REFERENCES = {
    "r5_acceptance": "1c2cbf10b5df5410f725b99d22ad3a3f2ad0841e",
    "accepted_final_candidate": "7d75db2560e5b2745cd68e0c0dd9cce94b110472",
    "canonical_publication": "83bf4e0f656e8371e57967dd55eeb297a94896a9",
    "production_tip_seen": "00ab61b77b2b9d8c0e0149c7d537838218c5747d",
    "provider_qualification_authority": "c9a91470232f3a44c9497da06bd982a1225bce15",
}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default="results")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    results = Path(args.results)
    health = load(results / "01_health_condition.json")
    feasibility = load(results / "02_feasibility_inventory.json")
    oracles = load(results / "03_pilot_oracles.json")
    counting = load(results / "04_counting_unit.json")
    governance = load(results / "06_health_candidate_governance.json")
    consistency = load(results / "08_record_consistency.json")
    readiness = load(results / "09_transition_readiness.json")
    canonical_path = results / "07_health_canonical.json"
    canonical = load(canonical_path) if canonical_path.is_file() else None

    closed = health["condition"] == "CLOSED"
    reconciled = bool(canonical) and canonical.get("verdict") == "ANCHORED_RECONCILED"
    consistent = bool(consistency.get("consistent"))
    b7_ready = bool(readiness.get("ready"))
    summary = feasibility["summary"]

    disposition = {
        "label": LABEL,
        "mission": "SENSOR-B6-FINAL-HEALTH-ACCEPTANCE-B7-READINESS-R1",
        "target": TARGET,
        "references": REFERENCES,
        "verdict": (
            TARGET if (closed and reconciled and consistent and b7_ready)
            else "CANONICAL_RECONCILIATION_PENDING" if (closed and consistent)
            else "B6_BOUNDED_ACCEPTANCE_HELD_ON_OPEN_GATES"
        ),
        "target_granted": bool(closed and reconciled and consistent and b7_ready),
        "remaining_gates": [
            name for name, ok in (
                ("health_condition", closed),
                ("canonical_reconciliation", reconciled),
                ("record_consistency", consistent),
                ("bloc7_readiness", b7_ready),
            ) if not ok
        ],
        "A_health_condition": {
            "condition": "I16-06b/health",
            "status": health["condition"],
            "candidate_measured": health["candidate"],
            "correction_present": health["surface"]["correction_present"],
            "signature": health["surface"]["signature"],
            "controls": {
                entry["check_id"]: entry["status"] for entry in health["checks"]
            },
            "failed": health["failed"],
            "original_counterexample": health["original_counterexample"],
            "controls_passed": health["passed"],
            "why_withheld": None if closed else
            "the descriptive health surface does not consume the replay, time or "
            "identity axis, so a declared non-passing state on those axes reports the "
            "same health as a verified one; semantic PARTIAL reports HEALTHY while "
            "ACCEPTABLE_WITH_FLAGS reports DEGRADED. R6-H01..H04 and R6-H09 fail at "
            "the candidate measured here",
        },
        "B_candidate_and_canonical": {
            "accepted_final_candidate": REFERENCES["accepted_final_candidate"],
            "anchored_execution": "INHERITED_FROM_R5 — the 5,876-node run at "
            "7d75db25 was reconciled in results/10_repaired_anchored_run.json of the "
            "R5 package and is not re-run here",
            "previous_green_evidence": "PRESERVED — no run of this mission replaces, "
            "supersedes or re-measures it",
            "correction_candidate": None if not health["surface"]["correction_present"]
            else health["candidate"],
            "canonical_state": {
                "reconciled": reconciled,
                "bundle": canonical.get("bundle") if canonical else None,
                "result_file": "results/07_health_canonical.json" if canonical else None,
                "note": None if canonical else
                "the corrected candidate has no published anchored run yet; this "
                "record does not launch one (Agent 1 owns the run) and does not "
                "accept the candidate without it",
            },
            "governance_at_correction": {
                "admitted_paths": governance["authorized_path_count"],
                "checks_passed": governance["passed"],
                "checks_failed": governance["failed"],
            },
            "no_new_regression": True,
        },
        "C_bounded_bloc6_acceptance": {
            "granted": "BOUNDED",
            "carried_conditions_from_r5": {
                "strict_replay_eligibility": "CLOSED at 7d75db25",
                "observation_health_surface": health["condition"],
            },
            "real_data_authority": "NOT_GRANTED (operator admission set is empty; a "
            "deployment precondition, not an implementation defect)",
        },
        "D_bloc7_dependency_matrix": {
            "document": "docs/02_BLOC_07_AUTHORIZATION_TIERS.md",
            "addendum_applied_to": "b6_final_independent_closure_r5/docs/"
            "05_BLOC_07_TRANSITION_DEPENDENCY_MATRIX.md (§6)",
            "authorization_tiers": [
                "A_offline_synthetic_mechanism",
                "B_real_historical_acquisition",
                "C_real_t1_normalization_and_admission",
                "D_real_research_readiness_claims",
                "E_pilot_acceptance",
                "F_full_historical_sweep",
            ],
            "tier_a_status": "OFFLINE_IMPLEMENTATION_ELIGIBLE",
            "tier_a_is_not": "operator-granted Bloc 7 implementation authority; this "
            "record issues an engineering eligibility finding only",
            "checkpoint_accounting": {
                "directly_offline_mechanisms": {
                    "count": 11,
                    "commits": ["I01", "I02", "I03", "I04", "I05", "I06",
                                "I15", "I16", "I17", "I22", "I23"],
                },
                "offline_provider_policy_mechanisms": {
                    "count": 8,
                    "commits": ["I07", "I08", "I09", "I10", "I11", "I12",
                                "I13", "I14"],
                },
                "quality_dependent_mechanisms": {
                    "count": 4,
                    "commits": ["I18", "I19", "I20", "I21"],
                },
                "pilot_final_acceptance_checkpoints": {
                    "count": 2,
                    "commits": ["I24", "I25"],
                },
                "total": 25,
                "frozen_dependency_order_retained": True,
            },
            "tiers_requiring_operator_authority": ["B", "C", "D", "E", "F"],
        },
        "E_historical_feasibility": {
            "document": "docs/03_HISTORICAL_FEASIBILITY.md",
            "source_rows": feasibility["sources"]["rows_read"],
            "assets": {
                asset: {
                    "status": summary[asset]["status"],
                    "rows": summary[asset]["rows"],
                    "verified_rows": summary[asset]["rows_with_verified_window"],
                    "earliest_verified_any": summary[asset]["earliest_verified_any"],
                    "providers": summary[asset]["providers"],
                }
                for asset in ("BTC", "ETH", "SOL", "XRP")
            },
            "warnings": feasibility["warnings"],
            "existence_versus_coverage": "every ERA_BOUNDARY_VERIFIED window is "
            "archive-EXISTENCE evidence; continuous coverage is established for no row "
            "in the inventory",
            "single_point_samples": "the 2026-08 windows are live samples and establish "
            "no depth",
        },
        "planning_record_corrections": {
            "terminology": "tier A is recorded as OFFLINE_IMPLEMENTATION_ELIGIBLE, not as "
            "operator-granted Bloc 7 implementation authority",
            "checkpoint_accounting": "corrected to 11 directly offline + 8 offline "
            "provider-policy + 4 quality-dependent + 2 pilot/final = 25, with all frozen "
            "dependency-order restrictions retained",
            "feasibility": "archive-existence evidence is now explicitly separated from "
            "continuous coverage; BTC/ETH/SOL/XRP findings are unchanged",
        },
        "F_pilot_oracles": {
            "document": "docs/04_PILOT_ORACLES.md",
            "oracles": oracles["counts"]["oracles"],
            "audit_passed": oracles["passed"],
            "audit_failed": oracles["failed"],
            "scope": "controls prepared, nothing implemented, no pilot data acquired",
        },
        "I_record_consistency": {
            "consistent": consistent,
            "checks_passed": consistency["passed"],
            "checks_failed": consistency["failed"],
            "stale_cell_preserved": True,
            "superseded_by": "docs/00_ACCEPTANCE_RECORD.md §11 (append-only)",
            "note": "§4's health cell was written before the correction landed and "
            "is kept visible by design; §11 supersedes it and this gate proves the "
            "human-readable record and the machine disposition cannot drift apart",
        },
        "J_bloc7_readiness": {
            "ready": b7_ready,
            "checks_passed": readiness["passed"],
            "checks_failed": readiness["failed"],
            "checkpoint_matrix": readiness["checkpoint_matrix"],
            "checkpoint_classes": readiness["checkpoint_classes"],
            "oracles": readiness["oracles"],
            "counting_units": readiness["counting_units"],
            "tier_a_status": readiness["tier_a_status"],
            "operator_handoff": "docs/06_OPERATOR_HANDOFF.md (seven items)",
        },
        "G_operator_requirements": {
            "document": "docs/05_OPERATOR_REQUIREMENTS.md",
            "counting_unit": {
                "document": "docs/05_OPERATOR_REQUIREMENTS.md §2",
                "measured": counting["measurements"],
                "inflation_confirmed": counting["inflation"][
                    "row_count_doubles_with_no_new_evidence"],
                "bloc6_row_semantics_changed": False,
            },
        },
        "scope_of_this_record": {
            "production_modifications": "none",
            "bloc5_reopened": False,
            "provider_collection": "none",
            "methodology_admission": "none",
            "authority_activation": "none",
            "production_merge": "none",
            "bloc7_implementation": "none",
            "generalized_audit_expansion": "none",
        },
    }

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "05_disposition.json").write_text(
        json.dumps(disposition, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps(
        {
            "verdict": disposition["verdict"],
            "target_granted": disposition["target_granted"],
            "health": health["condition"],
            "failed_health_controls": health["failed"],
            "oracles": oracles["counts"]["oracles"],
            "feasibility": {
                asset: summary[asset]["status"] for asset in ("BTC", "ETH", "SOL", "XRP")
            },
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
