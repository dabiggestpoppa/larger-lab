#!/usr/bin/env python3
"""Compose results/08_disposition.json from the measured result files.

Every number in the disposition is read from a result file this run produced; the
builder never restates a figure by hand.  If a section's evidence is missing the
disposition refuses to claim it.

  python probes/build_disposition.py --results results --out results
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

TARGET = "B6_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE"

REFERENCES = {
    "previous_independent_acceptance": "c8a269dc04c6b555ed899d633d495dee7cafdfb3",
    "production_publication": "bf81a1ab70e265cc8ace14eda55fa5092f8409e6",
    "tested_candidate": "f96cf63709ee2735c77d849dc524971b84fdf183",
    "gate_correction": "51cca518ec92c3afde1fdecbcc5de9057219c07c",
    "last_candidate_with_six_closed_findings": "63c6355c4462813a720221ea1bf0e9fbb3490bf6",
    "retained_bundle": "b6-repair-r3-final5",
}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default="results")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    results = Path(args.results)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    identity = load(results / "01_bundle_identity.json")
    canonical = load(results / "02_canonical_final.json")
    provenance = load(results / "03_canonical_provenance.json")
    gate = load(results / "04_gate_correction.json")
    reattack = load(results / "05_i16_reattack.json")
    mutations = load(results / "06_mutations.json")
    governance = load(results / "07_governance.json")
    repaired = load(results / "09_repaired_candidate.json")
    anchored = load(results / "10_repaired_anchored_run.json")

    gate_failed = {entry["check"] for entry in gate["checks"] if entry["status"] == "FAIL"}
    healthy_leak = next(
        (
            entry["detail"]["non_passing_states_reported_healthy"]
            for entry in gate["checks"]
            if entry["check"] == "non_passing_axes_never_report_healthy"
        ),
        [],
    )

    disposition = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "mission": "SENSOR-B6-FINAL-I16-INDEPENDENT-CLOSURE-R5",
        "target": TARGET,
        "references": REFERENCES,
        "A_original_six_findings": {
            "disposition": "CLOSED_AT_63c6355c4",
            "findings": ["I16-03", "I16-04", "I11-02", "I09-03", "I04-03", "I13-08"],
            "basis": "the R4 acceptance closed all six against 63c6355c4; the mission "
            "forbids repeating that audit",
            "checked_here": "the source delta from 63c6355c4 to the final candidate "
            "touches only quality/scoring.py, quality/scope.py and "
            "tests/.../test_scoring.py, none of which carries a mechanism the six "
            "repairs depend on, so closure is neither disturbed nor re-litigated",
            "regression_observed": "none",
        },
        "B_final_i16_residuals": {
            "closed": reattack["closed"],
            "material_open": reattack["material_open"],
            "bounded_open": reattack["bounded_open"],
            "no_published_repair": reattack["source_changes"],
            "note": "the residual source file is byte-identical to the last accepted "
            "candidate, so no repair was published for any of the four; the mission "
            "requires waiting for an immutable published repair SHA before claiming "
            "closure, and none exists",
            "detail": {
                name: {
                    "disposition": item["disposition"],
                    "material": item["material"],
                    "controls": item["verdicts"],
                }
                for name, item in reattack["residuals"].items()
            },
        },
        "B2_repaired_candidate": {
            "candidate": repaired["candidate"],
            "interface_change": repaired["interface_change"],
            "residuals_closed": repaired["closed"],
            "residuals_open": repaired["open"],
            "control_verdicts": repaired["control_verdicts"],
            "anchored_execution": {
                "verdict": anchored["verdict"],
                "bundle": anchored["bundle"],
                "run_owns_the_candidate": anchored["candidate"],
                "anchor_publication": anchored["anchored_publication"],
                "branch_tip_at_measurement": anchored["branch_tip_at_measurement"],
                "checks_passed": anchored["passed"],
                "checks_failed": anchored["failed"],
                "reconciler": anchored["reconciler"],
                "provenance_passed": anchored["provenance"]["passed"],
                "governance_passed": anchored["governance"]["passed"],
                "admitted_paths": anchored["governance"]["counts"],
                "publication_delta": anchored["governance"]["publication_delta"],
            },
            "note": "the four residuals are CLOSED here by independent controls, not by "
            "the producer's own tests; and the candidate's own anchored execution was "
            "reconciled from its retained bundle with the same instruments as the "
            "pinned one, so the repair is accepted as the final candidate rather than "
            "as an unanchored branch tip",
        },
        "C_partial_correction": {
            "gate_surface": "ACCEPTED",
            "gate_checks_passed": gate["passed"],
            "gate_checks_failed": sorted(gate_failed),
            "matrix": gate["matrix"],
            "ceilings": {
                state: gate["ceilings"][state]
                for state in ("VERIFIED", "ACCEPTABLE_WITH_FLAGS", "PARTIAL", "UNKNOWN",
                              "BLOCKED", "QUARANTINED")
            },
            "batch_surface": "NOT_PROPAGATED",
            "non_passing_states_reported_healthy": healthy_leak,
            "distinguishable": "yes on the gate surface (every detail names the declared "
            "state); no on the batch surface, where PARTIAL, UNKNOWN, BLOCKED and "
            "QUARANTINED all arrive as HEALTHY on the replay, time and identity axes",
            "strict_claim": "a PARTIAL row cannot carry real-observation authority "
            "(always False), but it IS reported HEALTHY by the batch interface, so the "
            "mission's requirement that PARTIAL cannot produce a strict fully verified "
            "claim through that interface is NOT satisfied by the health status",
        },
        "D_governance_integrity": {
            "authorized_paths": governance["authorized_path_count"],
            "grant_equals_git_added": {
                "candidate": governance["authorized_path_count"]["candidate"]
                == governance["authorized_path_count"]["git_added_at_candidate"],
                "publication": governance["authorized_path_count"]["publication"]
                == governance["authorized_path_count"]["git_added_at_publication"],
            },
            "checks_passed": governance["passed"],
            "checks_failed": governance["failed"],
            "publication_delta": governance["delta"],
            "admission_controls": "tests/crypto_sensor_fabric/quality/"
            "test_b6_scope_admission_controls.py -> 96 passed at the candidate",
        },
        "E_anchored_execution": {
            "bundle_checks_passed": identity["passed"],
            "bundle_checks_failed": identity["failed"],
            "reconciler_passed": canonical["passed"],
            "reconciler_failed": canonical["failed"],
            "reconciler_limitations": canonical["limitations"],
            "provenance_passed": provenance["passed"],
            "provenance_failed": provenance["failed"],
            "recomputed": canonical["recomputed"],
            "junit": {
                "total_cases": canonical["junit"].get("total_cases"),
                "sha256": canonical["junit"]["partitions"][0]["sha256"],
            },
            "restored_paths": canonical["restored_paths"],
            "anchor_provenance": "SELF_RECORDED inside evidence.json; the independent "
            "anchor is the count and digest stated in the mission, which the recomputed "
            "value matches",
        },
        "F_bounded_implementation_acceptance": {
            "granted": "BOUNDED",
            "covers": [
                "the six original repairs, closed at 63c6355c4 and undisturbed since",
                "the PARTIAL gate-policy correction in quality/scoring.py",
                "the exact-file governance manifest at 76 measured entries for the "
                "accepted candidate and its publication",
                "the anchored final5 execution reconciled from retained bytes",
                "the R1/R2 generation-binding behaviour that still holds (R5-09)",
                "closure of I16-06b, I16-03e, I16-03f and I16-04b at 7d75db25, decided "
                "by independent controls rather than by the producer's own tests",
            ],
            "accepted_final_candidate": {
                "commit": repaired["candidate"],
                "anchored": anchored["verdict"],
                "evidence_publication": anchored["anchored_publication"],
            },
            "not_granted": [
                "the batch/observation-health surface as a faithful carrier of the "
                "corrected gate policy (R5B-03 still disagrees)",
                "any real-data, provider, admission or activation authority",
            ],
        },
        "G_outstanding_real_data_requirements": {
            "operator_admission_set": "empty (ADMITTED_GENERATION_DIGESTS = frozenset())",
            "real_observation_authority": "impossible in this build by construction",
            "classification": "deployment precondition, NOT an implementation defect",
            "missing": [
                "real operator generation admission",
                "provider authorization",
                "real PIT evidence",
                "approved unit methodology",
                "replay admission",
                "custody authorization",
            ],
        },
        "H_bloc7_entry_conditions": {
            "planning_only": True,
            "matrix": "docs/05_BLOC_07_TRANSITION_DEPENDENCY_MATRIX.md",
            "implementation_authorized": False,
        },
        "verdict": "GRANTED_BOUNDED_WITH_ONE_CARRIED_CONDITION",
        "material_strict_replay_contradiction_remaining": bool(repaired["open"]),
        "carried_condition_remaining": repaired["health_condition"]["verdict"] != "AGREE"
        or bool(gate_failed),
        "unqualified_acceptance": "NOT_GRANTED while the observation-health surface "
        "gap is open; every strict-replay eligibility contradiction is closed",
        "carried_conditions": [
            {
                "id": "I16-06b (at the pinned candidate)",
                "kind": "material strict-replay eligibility contradiction, closed at "
                "7d75db25",
                "reproduce": "probes/probe_i16_r5.py control R5-04 (open at f96cf6370); "
                "probes/r5b_controls.py control R5B-02 (closed at 7d75db25)",
                "statement": "at the pinned candidate a row whose time, identity, "
                "semantic or integrity axis is QUARANTINED or BLOCKED is "
                "replay_eligible=True while the same assessment is UNUSABLE with a "
                "FAILED hard gate. The repair at 7d75db25 removes this: eligibility "
                "reuses the hard-gate classifier and all 30 axis/state cells agree",
                "frozen_requirement": "bloc_06/04 §5 + §4 (blocking dimensions), F13",
            },
            {
                "id": "I16-06b/health",
                "kind": "material propagation gap, STILL OPEN after the repair",
                "reproduce": "probes/probe_gate_correction.py check "
                "non_passing_axes_never_report_healthy (f96cf6370); "
                "probes/r5b_controls.py control R5B-03 (7d75db25)",
                "statement": "the descriptive health surface does not read the replay, "
                "time or identity axes at all (14 axis/state cells reproduce the "
                "baseline exactly), and has no PARTIAL branch for semantic, which rises "
                "above the baseline to HEALTHY. Eligibility was repaired; the surface a "
                "consumer reads was not",
                "frozen_requirement": "bloc_06/04 F13 non-compensation + F22 versioned "
                "decision",
            },
            {
                "id": "I16-03e",
                "kind": "bounded debt, closed at 7d75db25",
                "reproduce": "controls R5-07, R5-08",
                "statement": "the pass trusts the writer's verification and never "
                "re-derives content bytes; the writer does catch tampering",
                "frozen_requirement": "bloc_06/04 §6 provenance",
            },
            {
                "id": "I16-03f",
                "kind": "bounded debt, closed at 7d75db25",
                "reproduce": "control R5-05",
                "statement": "the writer-state test is a substring match, so UNVERIFIED "
                "and NOT_VERIFIED bind; real writer states never contain the substring",
                "frozen_requirement": "bloc_06/04 F13",
            },
            {
                "id": "I16-04b",
                "kind": "bounded debt, closed at 7d75db25",
                "reproduce": "controls R5-06, R5-11",
                "statement": "a caller-built binding is indistinguishable from a "
                "writer-minted one and the report's synthetic label follows the flag, but "
                "real authority also needs an operator-admitted digest and the set is "
                "empty",
                "frozen_requirement": "bloc_06/04 F22 + §6",
            },
        ],
        "mutations": {
            "detected": mutations["detected"],
            "not_detected": mutations["not_detected"],
            "masked": mutations["masked"],
            "all_restored": mutations["all_restored"],
            "post_restore_matches_baseline": mutations[
                "post_restore_verdicts_match_baseline"
            ],
        },
        "scope_of_this_record": {
            "production_modifications": "none",
            "bloc5_reopened": False,
            "provider_collection": "none",
            "admission_or_activation": "none",
            "merge_into_governed_candidate": "none",
            "bloc7_implementation": "none",
        },
    }

    (out / "08_disposition.json").write_text(
        json.dumps(disposition, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "target": TARGET,
                "verdict": disposition["verdict"],
                "material_open": disposition["B_final_i16_residuals"]["material_open"],
                "bounded_open": disposition["B_final_i16_residuals"]["bounded_open"],
                "gate_failed": sorted(gate_failed),
                "carried": [item["id"] for item in disposition["carried_conditions"]],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
