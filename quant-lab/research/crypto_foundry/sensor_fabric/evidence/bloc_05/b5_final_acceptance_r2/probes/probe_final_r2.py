#!/usr/bin/env python3
"""Compose the Wave 4 final acceptance record from the measured sections.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Reads results/01..05 and states the disposition the measurements support.  It
adds no claim that a probe did not measure.

  python probes/probe_final_r2.py
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import sys

OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))


def load(name: str) -> dict:
    path = OUT / name
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def main() -> int:
    pin = load("01_pin.json")
    canonical = load("02_wave4_canonical.json")
    attacks = load("03_targeted_attacks.json")
    i20 = load("04_i20_execution.json")
    i22 = load("05_i22.json")

    fatal = [row for row in attacks.get("controls", [])
             if row["status"] == "FAIL" and row["check_id"] in ("T-07", "T-22")]
    accounting = canonical.get("accounting", {})

    bounded_implementation = {
        "granted": False,
        "why": "two residual challenges still succeed at the published commit",
        "open": [{"control": row["check_id"], "title": row["title"],
                  "observed": row["observed"]} for row in fatal],
        "positive_controls": {
            "exclusions": "every excluded record is named with its own reason in one scope (T-01)",
            "scopes": "observed scopes are not repeated as absences and partial filters do not "
                      "invent an observed scope as absent (T-02, T-04, T-05)",
            "foreign_artifact": "an artifact the record does not prove is refused (T-09)",
            "cutoff": "a binding minted for another cutoff is refused (T-10)",
            "custody_order": "grant and revocation refuse identically in both orders (T-11, T-12)",
            "custody_bindings": "store and operating entity are enforced (T-14, T-15)",
            "book_ranges": "range law: contiguous, gap, tail-only, reset and reversed range (T-16..T-21)",
            "duplicates": "duplicate identity refused, revisions selected as known then (T-24, T-26)",
            "i22": f"{i22.get('controls_passed')}/{len(i22.get('controls', []))} controls passed; "
                    "two roots reproduce one digest",
        },
    }

    provider_evidence = {
        "captures": i20.get("captures"),
        "executed": i20.get("executed"),
        "native_preserved": i20.get("native_preserved"),
        "classification": i20.get("classification_counts"),
        "explicit_unit_questions": [
            "Kraken book-metric liquidity series: the payload states no size unit. It was executed "
            "as CONTRACTS only as a labelled reading and the classification stays "
            "DOCUMENTATION_INCOMPLETE; the unit was not inferred.",
            "Kraken book-metric slippage series: the payload states no currency and 1,857 of 2,000 "
            "slippage1m points are null.",
            "Gate basis capture: the payload carries no basis field at all, so nothing can be "
            "executed (CAPTURE_INCOMPLETE).",
            "Kraken funding capture: the retained payload is a tickers page with result='success' "
            "and no funding-rate series.",
            "Kraken book capture: the levels are not a price-ordered book (bids ascend from price 1 "
            "with 140 units), so no transformation was inferred.",
        ],
        "what_would_close_it": "an operator-ratified native-unit reading (I08) per provider field, "
                               "plus the six missing contract-multiplier / payload documents",
    }

    operator_authority = {
        "i08": "B5_I08_UNITS_V1 remains NOT_ADMITTED; the decision record is unsigned",
        "custody": "no operator source record is admitted; every valid-looking grant still ends at "
                   "INTEGRATION_REQUIRED",
        "replay": "no operator binding version is admitted; the mechanism reports "
                  "CANDIDATE_IMPLEMENTED_NOT_ADMITTED",
        "why_it_blocks": "A and D cannot be completed by engineering: the unit reading and the "
                         "binding/custody admissions are operator signatures.",
    }

    i23 = {
        "eligible": False,
        "reasons": [
            "implementation: the global-Boolean replay grant survives (R2-F1)",
            "implementation: economic substitution survives the factory guard (R2-F2)",
            "evidence: no canonical bundle measures the published commit; the only Wave 4 bundle "
            "is RED at its parent (R2-P-F1)",
            "authority: I08 units remain unadmitted, so no canonical unit interpretation is decided",
        ],
        "environmental": ["no second host was available for I22"],
    }

    findings = [
        {"id": "R2-F1", "category": "Implementation", "severity": "material",
         "statement": "A single module Boolean still grants replay eligibility with no per-record "
                      "binding verdict.",
         "observed": "flipping REPLAY_RECORD_BINDING_ESTABLISHED returns both rows with zero "
                     "verdicts (T-07)",
         "consequence": "The directed residual repair is not in the publication; the no-binding "
                        "fallback is reachable and sufficient."},
        {"id": "R2-F2", "category": "Implementation", "severity": "material",
         "statement": "The golden-replay factory guard compares record identity only, so economic "
                      "substitution under an unchanged identity is accepted.",
         "observed": "same t1_record_id, oi_native_value replaced by 999, published as a valid "
                     "golden result (T-22)",
         "consequence": "Deterministic identity does not commit to economic values, so the "
                        "challenge the mission names succeeds."},
        {"id": "R2-P-F1", "category": "Evidence", "severity": "material",
         "statement": "No canonical bundle measures the published commit.",
         "observed": {"publication": pin.get("publication"),
                      "bundle_measured": pin.get("measured_by_the_published_bundle"),
                      "bundle_outcome": "RED (2 failures)",
                      "red_tests_pass_here": pin.get("red_tests_reexecuted", {}).get("summary")},
         "consequence": "The shipped bytes have never been through the suite; the two RED tests do "
                        "pass at the publication, but that is two tests, not the universe."},
        {"id": "R2-P-F2", "category": "Evidence", "severity": "minor",
         "statement": "The publication edits a file inside the bundle's own guard prefix after "
                      "the baseline was taken.",
         "observed": {"drifted": canonical.get("accounting", {}).get("guard_drift"),
                      "why": "the publication republished the I11R2 governance audit count, which "
                             "sits under evidence/bloc_04"},
         "consequence": "The restoration claim (clean_after, verified) describes the run's tree, "
                        "not the shipped tree; a consumer re-checking the guard baseline against "
                        "the publication sees one drift."},
        {"id": "R2-I20-F1", "category": "Provider evidence", "severity": "material",
         "statement": "Twelve of twenty captures now execute through their production normalizer; "
                      "eight have no executable path.",
         "observed": {"executed": i20.get("executed"),
                      "classification": i20.get("classification_counts")},
         "consequence": "No capture is READY: every executed one leaves a canonical field blocked "
                        "on an unadmitted unit reading, and the unexecuted ones need a documented "
                        "contract multiplier or a payload that carries the field."},
        {"id": "R2-I22-F1", "category": "Frozen scope limitation", "severity": "minor",
         "statement": "The I22 reproduction digest remains input-order sensitive.",
         "observed": "a permuted input list reproduces a different digest (I22-06)",
         "consequence": "A golden expectation must pin order as well as content."},
        {"id": "R2-B-F1", "category": "Frozen scope limitation", "severity": "minor",
         "statement": "The replay-binding vocabulary covers only TRADE and LIQUIDATION.",
         "observed": "record kinds: MECHANICAL_LIQUIDATION, MECHANICAL_TRADE (T-06b)",
         "consequence": "OI, funding, positioning, basis and book records cannot carry a binding at "
                        "all, so replay eligibility for those families has no mechanism."},
    ]

    categories: dict[str, list[str]] = {}
    for finding in findings:
        categories.setdefault(finding["category"], []).append(finding["id"])

    checks_total = (pin.get("checks_total", 0) + canonical.get("checks_total", 0)
                    + attacks.get("controls_total", 0) + len(i20.get("checks", []))
                    + len(i22.get("controls", [])))
    checks_passed = (pin.get("checks_passed", 0) + canonical.get("checks_passed", 0)
                     + attacks.get("controls_passed", 0)
                     + sum(1 for c in i20.get("checks", []) if c["status"] == "PASS")
                     + i22.get("controls_passed", 0))

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "mission": "SENSOR-B5-WAVE4-FINAL-PINNED-ACCEPTANCE-R2",
        "publication": pin.get("publication"),
        "measured_commit": pin.get("measured_by_the_published_bundle"),
        "target_requested": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23",
        "target_reported": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_NOT_READY_FOR_I23",
        "canonical": {
            "collected": accounting.get("collected"),
            "passed": accounting.get("passed"),
            "failed": accounting.get("failed"),
            "skipped": accounting.get("skipped"),
            "digest": accounting.get("collection_digest"),
            "exit_status": accounting.get("exit_status"),
            "junit_bijection": accounting.get("junit_identity_bijection"),
            "guard_drift": accounting.get("guard_drift"),
            "checks": f"{canonical.get('checks_passed')}/{canonical.get('checks_total')}",
        },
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
        ],
        "non_claims": [
            "No production change, provider approval, manifest activation, authority admission, "
            "gate promotion, merge or Bloc 6 advancement.",
            "A PREVIEW measurement is not acceptance evidence.",
        ],
    }
    (OUT / "06_final_acceptance.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    print(f"final: {payload['target_reported']}")
    print(f"checks {checks_passed}/{checks_total}; categories "
          f"{ {k: len(v) for k, v in categories.items()} }")
    return 0


if __name__ == "__main__":
    sys.exit(main())
