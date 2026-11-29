#!/usr/bin/env python3
"""Compose the final pinned acceptance record from the measured sections.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Reads results/01..05 and states only what the measurements support.  The
shipped authority constants are re-read from the repair tree, not assumed.

  B5_WAVE2_LAB=<repair worktree>/quant-lab python probes/probe_final_r3.py
"""

from __future__ import annotations

import json
import os
import pathlib
import sys

OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
LAB = pathlib.Path(os.environ["B5_WAVE2_LAB"]).resolve()
sys.path.insert(0, str(LAB / "src"))

from crypto_sensor_fabric.normalization.consumer import policy, replay_binding  # noqa: E402


def load(name: str) -> dict:
    path = OUT / name
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def main() -> int:
    pin = load("01_pin.json")
    canonical = load("02_wave4_canonical.json")
    attacks = load("03_targeted_attacks.json")
    repair_attacks = load("03b_repair_reattack.json")
    regression = load("03b_repair_tests.json")
    i20 = load("04_i20_execution.json")
    i22 = load("05_i22.json")

    accounting = canonical.get("accepted", {}).get("accounting", {})
    repair_run = canonical.get("repair_run", {})
    repair_accounting = repair_run.get("accounting", {})
    failed_controls = [row["check_id"] for row in attacks.get("controls", [])
                       if row["status"] != "PASS"]
    residual_controls = [row for row in repair_attacks.get("controls", [])
                         if row["check_id"] in ("R-02", "R-09", "R-10")]
    failed_repair_controls = [row["check_id"] for row in repair_attacks.get("controls", [])
                              if row["status"] != "PASS"]
    regressions = regression.get("controls", [])

    accepted_at_publication = {
        "commit": pin.get("publication"),
        "canonical": {"collected": accounting.get("collected"),
                      "passed": accounting.get("passed"),
                      "failed": accounting.get("failed"),
                      "skipped": accounting.get("skipped"),
                      "digest": accounting.get("collection_digest"),
                      "outcome": accounting.get("test_outcome")},
        "residuals_open_at_publication": ["R2-F1 the Boolean replay grant",
                                          "R2-F2 economic substitution"],
    }

    repair = {
        "commit": pin.get("residual_repair"),
        "residual_controls": [{k: row[k] for k in ("check_id", "title", "observed")}
                              for row in residual_controls],
        "residuals_closed": bool(residual_controls)
        and all(row["status"] == "PASS" for row in residual_controls),
        "regression_controls": regressions,
        "regressions": regression.get("findings", []),
        "canonical_measurement": {
            "bundle_at_repair": repair_run.get("bundle", {}).get("run_id"),
            "outcome": repair_accounting.get("test_outcome"),
            "collected": repair_accounting.get("collected"),
            "passed": repair_accounting.get("passed"),
            "failed": repair_accounting.get("failed"),
            "skipped": repair_accounting.get("skipped"),
            "digest": repair_accounting.get("collection_digest"),
            "failed_nodes": repair_accounting.get("failed_nodes"),
        },
        "guard_drift_at_repair": accounting.get("guard_drift"),
    }

    bounded_implementation = {
        "granted": False,
        "why": "the publication still carries the two residual defects, and the repair that "
               "closes them is RED in its own canonical run",
        "open": [
            {"control": "R2-F1", "title": "Boolean replay grant at the publication",
             "status": "open at the publication; closed in the repair, which is RED"},
            {"control": "R2-F2", "title": "economic substitution at the publication",
             "status": "open at the publication; closed in the repair, which is RED"},
            {"control": "R3-F1", "title": "eight previously-green tests fail at the repair",
             "observed": [row.get("observed") for row in regressions
                          if row.get("check_id") == "RT-01"]},
            {"control": "R3-P-F1", "title": "the repair's canonical run is RED",
             "observed": repair["canonical_measurement"]},
        ],
        "positive_controls": {
            "published_counterexamples": f"{attacks.get('controls_passed')}/"
                                        f"{attacks.get('controls_total')}",
            "failed_controls": failed_controls,
            "repair_reattack": f"{repair_attacks.get('controls_passed')}/"
                               f"{repair_attacks.get('controls_total')}",
            "failed_repair_controls": failed_repair_controls,
            "exclusions_scopes_custody_book": "the Wave 3/4 exclusions, scopes, custody order, "
                                              "store/entity bindings and the range-aware book law "
                                              "are unchanged by the repair and were re-executed "
                                              "in the 28-control targeted pass at the repair tree",
            "i22": f"{i22.get('controls_passed')}/{len(i22.get('controls', []))} controls passed",
        },
    }

    provider_evidence = {
        "captures": i20.get("captures"),
        "executed": i20.get("executed"),
        "native_preserved": i20.get("native_preserved"),
        "classification": i20.get("classification_counts"),
        "ready_for_operator_review": 0,
        "explicit_unit_questions": [
            "Kraken book-metric liquidity series: the payload states no size unit. It was "
            "executed as CONTRACTS only as a labelled reading; the classification stays "
            "DOCUMENTATION_INCOMPLETE and the unit was not inferred.",
            "Kraken book-metric slippage series: the payload states no currency and 1,857 of "
            "2,000 slippage1m points are null; semantic equivalence stays CORROBORATION_ONLY.",
            "Gate basis capture: the payload carries no basis field, so nothing is executable "
            "(CAPTURE_INCOMPLETE).",
            "Kraken funding capture: a tickers page with result='success' and no funding series.",
            "Kraken book capture: the levels are not a price-ordered book; no transformation "
            "was inferred.",
            "Six captures need a documented contract multiplier or a payload that carries the "
            "learned field before any normalizer applies.",
        ],
        "what_would_close_it": "an operator-ratified native-unit reading (I08) per provider field, "
                               "plus the missing contract-multiplier and payload documents",
    }

    operator_authority = {
        "i08": "B5_I08_UNITS_V1 remains NOT_ADMITTED; the decision record is unsigned",
        "shipped_replay_admission_set": sorted(replay_binding.OPERATOR_ADMITTED_BINDING_VERSIONS),
        "shipped_replay_flag": policy.REPLAY_RECORD_BINDING_ESTABLISHED,
        "bindable_record_kinds": sorted(replay_binding._RECORD_KINDS),
        "custody": "no operator source record is admitted; a well-formed grant still ends at "
                   "INTEGRATION_REQUIRED",
        "why_it_blocks": "the unit reading and the binding/custody admissions are operator "
                         "signatures; engineering cannot close them",
    }

    i23 = {
        "eligible": False,
        "reasons": [
            "implementation: the published baseline still carries R2-F1 and R2-F2",
            "implementation: the repair that closes them is RED on eight previously-green tests "
            "(R3-F1)",
            "evidence: the repair's canonical run is RED - 5,371 passed and eight failures in a "
            "5,390-node universe (R3-P-F1)",
            "evidence: the accepted Wave 4 bundle records no bundle-wide artifact hash table "
            "(R3-W4C-F1)",
            "authority: I08 units remain unadmitted, so no canonical unit interpretation is decided",
        ],
        "environmental": ["no second host was available for I22"],
    }

    findings = [
        {"id": "R3-F1", "category": "Implementation", "severity": "material",
         "statement": "The residual repair is RED: eight previously-green tests fail at it.",
         "observed": regressions[0].get("observed") if regressions else None,
         "consequence": "The repair closes both named residuals but breaks the Wave 3 golden "
                        "replay contract, two consumer acceptance contracts, two mutation "
                        "controls and the I05/I10 scope audits, so it cannot become the accepted "
                        "implementation baseline."},
        {"id": "R3-P-F1", "category": "Evidence", "severity": "material",
         "statement": "The repair's canonical run is RED: eight failures in 5,390 nodes.",
         "observed": repair["canonical_measurement"],
         "consequence": "The repair is measured, and the measurement refuses it: the failure is "
                        "a property of the published repair commit, not missing evidence."},
        {"id": "R3-P-F2", "category": "Evidence", "severity": "material",
         "statement": "The repair rewrites eleven guarded Bloc 4 evidence files.",
         "observed": {"guard_drift": accounting.get("guard_drift"),
                      "scope_audits": "I05 and I10 refuse the change"},
         "consequence": "The Wave 4 baseline was taken over those paths; the repair is an "
                        "unreviewed second rewrite of guarded evidence inside a Bloc 5 change."},
        {"id": "R2-I20-F1", "category": "Provider evidence", "severity": "material",
         "statement": "Twelve of twenty captures execute through a production normalizer; eight "
                      "have no executable path.",
         "observed": {"executed": i20.get("executed"),
                      "classification": i20.get("classification_counts")},
         "consequence": "No capture is READY: every executed one leaves a canonical field blocked "
                        "on an unadmitted unit reading."},
        {"id": "R3-I22-F1", "category": "Frozen scope limitation", "severity": "minor",
         "statement": "The replay digest remains input-order sensitive.",
         "observed": "a permuted input list produces a different replay digest although the "
                     "generated content digest is order-invariant",
         "consequence": "A golden expectation must pin order as well as content."},
        {"id": "R3-B-F1", "category": "Frozen scope limitation", "severity": "minor",
         "statement": "The replay-binding vocabulary still covers only TRADE and LIQUIDATION.",
         "observed": {"record_kinds": operator_authority["bindable_record_kinds"]},
         "consequence": "OI, funding, positioning, basis and book records cannot carry a binding "
                        "at all; the positive controls had to map a family locally to construct "
                        "one."},
        {"id": "R3-W4C-F1", "category": "Evidence", "severity": "minor",
         "statement": "The accepted Wave 4 bundle records no bundle-wide artifact hash table.",
         "observed": "artifact_hashes is empty; this audit publishes the computed hashes",
         "consequence": "A consumer of the bundle alone cannot detect a substituted artifact."},
    ]

    categories: dict[str, list[str]] = {}
    for finding in findings:
        categories.setdefault(finding["category"], []).append(finding["id"])

    def counts(section: dict, key: str) -> tuple[int, int]:
        if key == "pin" or key == "canonical":
            return section.get("checks_passed", 0), section.get("checks_total", 0)
        if key == "i20":
            rows = section.get("checks", [])
            return sum(1 for row in rows if row["status"] == "PASS"), len(rows)
        rows = section.get("controls", [])
        return (sum(1 for row in rows if row["status"] == "PASS"), len(rows))

    sections = [("pin", pin), ("canonical", canonical), ("attacks", attacks),
                ("repair_attacks", repair_attacks), ("regression", regression),
                ("i20", i20), ("i22", i22)]
    checks_passed = sum(counts(section, key)[0] for key, section in sections)
    checks_total = sum(counts(section, key)[1] for key, section in sections)

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "mission": "SENSOR-B5-WAVE4-FINAL-PINNED-ACCEPTANCE-R2",
        "publication": pin.get("publication"),
        "canonical_package_commit": pin.get("canonical_package_commit"),
        "residual_repair": pin.get("residual_repair"),
        "target_requested": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23",
        "target_reported": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_NOT_READY_FOR_I23",
        "publication_baseline": accepted_at_publication,
        "repair": repair,
        "A_bounded_implementation_acceptance": bounded_implementation,
        "B_remaining_provider_evidence": provider_evidence,
        "C_remaining_operator_authority": operator_authority,
        "D_i23_certification": i23,
        "findings": findings,
        "categories": categories,
        "checks": {"total": checks_total, "passed": checks_passed},
        "limitations": [
            "Wave 1's JUnit, partition manifest and guard baseline remain unavailable; that "
            "historic limitation is preserved and was not re-investigated.",
            "The Wave 3 reconciliation is accepted and was not repeated.",
            "One host only: I22 cross-host reproduction is not demonstrated.",
            "The bundle reconciliation recomputes retained bytes; it is not a second execution "
            "of the suite.",
        ],
        "non_claims": [
            "No production change, provider approval, manifest activation, authority admission, "
            "gate promotion, merge or Bloc 6 advancement.",
            "No fixture is ratified; every capture remains NOT_REVIEWED for operator purposes.",
        ],
    }
    (OUT / "06_final_acceptance.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    print("final:", payload["target_reported"])
    print(f"checks {checks_passed}/{checks_total}; categories "
          f"{ {key: len(value) for key, value in categories.items()} }")
    return 0


if __name__ == "__main__":
    sys.exit(main())
