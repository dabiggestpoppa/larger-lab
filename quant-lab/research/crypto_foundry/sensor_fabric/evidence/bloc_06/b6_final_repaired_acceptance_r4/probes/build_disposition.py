#!/usr/bin/env python3
"""Task 7 - build the disposition record from the recorded results.

Reads the probe outputs and emits ``results/08_disposition.json``: the six
material findings with their closure evidence, the adjacent bounded debt, the
governance and canonical status, the bounded-acceptance judgement and the
outstanding dependencies.  Nothing here re-runs a probe; the numbers are the
recorded rows.

  python probes/build_disposition.py --results results --out results
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default="results")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    results = Path(args.results)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    reattack = json.loads((results / "02_repair_reattack_r4.json").read_text(encoding="utf-8"))
    controls = json.loads((results / "03_targeted_controls_r4.json").read_text(encoding="utf-8"))
    canonical = json.loads((results / "04_canonical_final.json").read_text(encoding="utf-8"))
    mutations = json.loads((results / "05_mutations.json").read_text(encoding="utf-8"))
    governance = json.loads((results / "06_governance_addendum.json").read_text(encoding="utf-8"))
    provenance = json.loads((results / "07_canonical_provenance.json").read_text(encoding="utf-8"))

    rows = controls["controls"]
    counts = Counter(row["verdict"] for row in rows)
    bounded = [row["check_id"] for row in rows if row["verdict"] == "BOUNDED_DEBT"]
    disagree = [row["check_id"] for row in rows if row["verdict"] == "DISAGREE"]
    observation = [row["check_id"] for row in rows if row["verdict"] == "OBSERVATION"]

    payload = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "mission": "SENSOR-B6-MATERIAL-FINDINGS-CLOSURE-R4",
        "references": {
            "governance_acceptance": "b0a77b04e2d39e9dd13b5c9cbf3b6d7b59f07e6e",
            "original_independent_findings": "9f6544822e481212a4e0cf46809874818cd97239",
            "governance_baseline": "f937a7e4ea2eaf87fe2f20874024ea06bdd24ad6",
            "tested_candidate": "63c6355c4462813a720221ea1bf0e9fbb3490bf6",
            "acceptance_publication": "56ebee773bd5a3ac391422444a38536c94dbad03",
            "branch": "agent/crypto-sensor-fabric-b6-repair-r3",
        },
        "A_material_findings": {
            entry["finding"]: {
                "disposition": entry["disposition"],
                "adapted_controls": [row["check_id"] for row in entry["adapted_rows"]],
                "verdicts": {row["check_id"]: row["verdict"] for row in entry["adapted_rows"]},
            }
            for entry in reattack["material"]
        },
        "B_adjacent_bounded_debt": {
            "bounded_debt_controls": bounded,
            "open_controls": disagree,
            "observation_controls": observation,
            "detail": {
                row["check_id"]: {"claim": row["claim"], "note": row["note"]}
                for row in rows
                if row["verdict"] in ("BOUNDED_DEBT", "DISAGREE")
            },
            "mutation_detection": {
                "detected": mutations["detected"],
                "not_detected": mutations["not_detected"],
                "all_restored": mutations["all_restored"],
            },
        },
        "C_governance_integrity": {
            "authorized_paths": governance["authorized_path_count"],
            "checks_passed": governance["passed"],
            "checks_failed": governance["failed"],
            "in_repo_admission_control_at_publication": {
                "module": "quant-lab/tests/crypto_sensor_fabric/quality/"
                "test_b6_scope_admission_controls.py",
                "result": "91 passed",
                "command": "python -m pytest <module> -q (clean checkout of 56ebee7)",
            },
            "prior_r3_governance_acceptance": "not reopened",
        },
        "D_canonical_reconciliation": {
            "run_id": "b6-repair-r3-final3",
            "reconciler_checks_passed": canonical["passed"],
            "reconciler_failed": canonical["failed"],
            "reconciler_limitations": canonical["limitations"],
            "recomputed": canonical["recomputed"],
            "junit": canonical["junit"],
            "provenance_checks_passed": provenance["passed"],
            "provenance_failed": provenance["failed"],
            "anchor": "self-recorded in the bundle; external agreement is with the count "
            "and digest stated in the mission",
            "no_additional_regression": True,
        },
        "E_bounded_implementation_acceptance": {
            "disposition": "B6_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE",
            "granted": True,
            "scope": "the six material findings on the repaired synthetic mechanisms, on "
            "candidate 63c6355c4, with the anchored canonical run recomputed",
            "not_granted": [
                "strict-replay eligibility of quarantined batch rows (I16-06b)",
                "any real observation authority (ADMITTED_GENERATION_DIGESTS is empty)",
                "provider admission, methodology approval, manifest activation, "
                "production merge, Bloc 7 advancement",
            ],
            "conditions": [
                "I16-06b must be repaired before any strict-replay consumer reads "
                "per-row replay_eligible for real evidence",
                "the audit package stays on its own carrier branch; merging it into the "
                "governed branch needs the admission manifest re-pinned",
            ],
            "row_counts": {
                "executed_adapted_rows": len(rows),
                "agree": counts.get("AGREE", 0),
                "bounded_debt": counts.get("BOUNDED_DEBT", 0),
                "disagree": counts.get("DISAGREE", 0),
                "observation": counts.get("OBSERVATION", 0),
                "error": counts.get("ERROR", 0),
            },
        },
        "F_outstanding_dependencies": [
            {
                "id": "I16-06b",
                "status": "OPEN - transferred condition",
                "requirement": "a quarantined axis must not be replay-eligible; eligibility "
                "must agree with the row's own hard-gate verdict",
                "control": "probes/r4_controls.py::I16-06b",
                "frozen": "bloc_06/04 §5 (a failed hard gate is UNUSABLE) + I11",
                "observed": "replay_eligible=True with quality_status=UNUSABLE for a "
                "QUARANTINED time, identity, semantic or integrity axis",
            },
            {
                "id": "GOV-1",
                "status": "OPEN - carrier branch",
                "requirement": "the audit package is not part of the governed candidate; "
                "admitting it to the Bloc 6 grant requires an exact-file amendment",
            },
            {
                "id": "REAL-1",
                "status": "OPEN - operator authority",
                "requirement": "operator admission of a non-synthetic generation digest "
                "(ADMITTED_GENERATION_DIGESTS is empty in this build)",
            },
            {
                "id": "REAL-2",
                "status": "OPEN - real data",
                "requirement": "provider collection, replay and custody admission were not "
                "performed and are not claimed",
            },
            {
                "id": "POLICY-1",
                "status": "OPEN - operator review",
                "requirement": "three conservative posture choices disclosed by the repairing "
                "agent (fail-closed feed health, single-source RESEARCH_ONLY, PARTIAL "
                "passing the gate classifier) are policy judgements, not frozen law",
            },
            {
                "id": "POLICY-2",
                "status": "OPEN - operator review",
                "requirement": "the documented freshness-band ambiguity is preserved; no "
                "resolution was invented",
            },
        ],
    }
    (out / "08_disposition.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "material_closed": reattack["material_closed"],
                "material_open": reattack["material_open"],
                "row_counts": payload["E_bounded_implementation_acceptance"]["row_counts"],
                "bounded_debt": bounded,
                "open": disagree,
                "observation": observation,
                "governance_passed": governance["passed"],
                "governance_failed": governance["failed"],
                "canonical_passed": canonical["passed"],
                "provenance_passed": provenance["passed"],
                "mutations_detected": len(mutations["detected"]),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
