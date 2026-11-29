#!/usr/bin/env python3
"""Assemble the golden fixture review matrix from measured result files."""

from __future__ import annotations

import json
import os
import pathlib

PRIOR = pathlib.Path(os.environ["B5_PRIOR_FINDINGS"]).resolve()
W2 = pathlib.Path(os.environ["B5_W2_RESULT"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))

prior = json.loads(PRIOR.read_text(encoding="utf-8"))
w2 = json.loads(W2.read_text(encoding="utf-8"))
w3 = json.loads((OUT / "06_wave3_controls.json").read_text(encoding="utf-8"))
_mut_paths = [OUT / "repair_9aaeedbe5" / "05_w2_mutation_controls.json",
              OUT / "05_w2_mutation_controls.json"]
mut = json.loads(next(p for p in _mut_paths if p.is_file()).read_text(encoding="utf-8"))
i20 = json.loads((OUT / "07_i20_capture_r3.json").read_text(encoding="utf-8"))
reattack = json.loads((OUT / "04_w2_reattack.json").read_text(encoding="utf-8"))
repair_dir = OUT / "repair_9aaeedbe5"
repair = (json.loads((repair_dir / "04_w2_reattack.json").read_text(encoding="utf-8"))
          if (repair_dir / "04_w2_reattack.json").is_file() else None)
repair_w3 = (json.loads((repair_dir / "06_wave3_controls.json").read_text(encoding="utf-8"))
             if (repair_dir / "06_wave3_controls.json").is_file() else None)

payload = {
    "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
    "target": "B5_WAVE2_TARGETED_ACCEPTANCE_AND_WAVE3_VERIFICATION_PROGRESS",
    "corpus": {
        "total": prior["counts"]["fixtures_total"],
        "executed_passed": prior["counts"]["fixtures_executed_passed"],
        "executed_failed": prior["counts"]["fixtures_executed_failed"],
        "adaptation_required": prior["counts"]["fixtures_adaptation_required"],
        "unsupported_family": prior["counts"]["fixtures_unsupported_family"],
        "assertions": f"{prior['counts']['assertions_passed']}/{prior['counts']['assertions_executed']}",
        "classification_taxonomy": prior["classification_taxonomy"],
        "prior_findings": [
            {"id": row.get("id"), "title": row.get("title")} for row in prior["findings"]
        ],
    },
    "wave2": {
        "controls": w2["checks_total"], "passed": w2["checks_passed"],
        "failed": w2["checks_failed"],
        "defects": {"W2-F1": "OPEN_NO_REPAIR_PUBLISHED", "W2-F2": "OPEN_NO_REPAIR_PUBLISHED",
                    "W2-F3": "OPEN_NO_REPAIR_PUBLISHED", "W2-F4": "OPEN_NO_REPAIR_PUBLISHED"},
        "targeted_reattack": {
            "controls": reattack["controls_total"], "passed": reattack["controls_passed"],
            "failed": reattack["controls_failed"], "repair_published": False,
        },
        "published_repair": ({
            "pinned_sha": repair["pinned_repair"],
            "controls": repair["controls_total"], "passed": repair["controls_passed"],
            "failed": repair["controls_failed"],
            "defects": {k: v["status"] for k, v in repair["defects"].items()},
            "wave3_controls": repair_w3["controls_total"] if repair_w3 else None,
            "wave3_passed": repair_w3["controls_passed"] if repair_w3 else None,
        } if repair else None),
        "mutation_controls": {
            "total": len(mut["mutations"]),
            "detected": sum(1 for m in mut["mutations"] if m["detected"]),
            "all_detected": mut["all_detected"],
        },
    },
    "wave3": {
        "controls": w3["controls_total"], "passed": w3["controls_passed"],
        "failed": w3["controls_failed"], "readiness": w3["readiness"],
    },
    "i20": {
        "prior_captures": i20["prior_captures"].get("records"),
        "prior_all_preserved": i20["prior_captures"].get("all_preserved"),
        "new_attempts": i20["attempts"], "new_captured": i20["captured"],
        "families": i20["coverage"],
        "tier_a_ratified": False,
        "fixtures_promoted": 0,
    },
    "totals": {
        "independent_controls_this_round": (
            (repair["controls_total"] if repair else reattack["controls_total"])
            + (repair_w3["controls_total"] if repair_w3 else w3["controls_total"])
            + len(mut["mutations"])),
        "independent_controls_passed": (
            (repair["controls_passed"] if repair else reattack["controls_passed"])
            + (repair_w3["controls_passed"] if repair_w3 else w3["controls_passed"])
            + sum(1 for m in mut["mutations"] if m["detected"])),
        "defects_open": ["W2-F3-RESIDUAL", "W3-I14-RANGE", "W3-REPLAY-BINDING", "W3-I22"],
        "defects_closed_this_round": ["W1-CANONICAL-RECONCILIATION", "W1-ONE-NODE-DIFFERENCE",
                                      "W2-F1", "W2-F2", "W2-F4"],
    },
}
(OUT / "08_golden_fixture_matrix.json").write_text(
    json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
print("matrix written")
