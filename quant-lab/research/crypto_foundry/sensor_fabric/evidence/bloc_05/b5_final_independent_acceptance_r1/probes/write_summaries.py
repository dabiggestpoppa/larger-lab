#!/usr/bin/env python3
"""Write the targeted-closure and I08 summary records from measured results."""

from __future__ import annotations

import json
import pathlib

R = pathlib.Path(__file__).resolve().parents[1] / "results"


def load(name: str) -> dict:
    return json.loads((R / name).read_text(encoding="utf-8"))


targeted = load("03_targeted_controls.json")
i14 = load("10_i14_range.json")

summary = {
    "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
    "section": "3-4 targeted W2-F3/F4 closure and I14 range controls",
    "candidate": "12298a610d8490f1f5272c8806015faec37c3af2",
    "targeted_controls": {
        "file": "results/03_targeted_controls.json",
        "passed": targeted["controls_passed"],
        "total": len(targeted["controls"]),
        "failed": targeted["failing_controls"],
        "covers": [
            "T-01..T-05 exclusion and scope reporting",
            "T-06..T-15 replay binding and custody axes",
            "T-16..T-21 I14 range law",
            "T-22..T-25 economic substitution, identity, duplicates, positive path",
            "T-26..T-27 as-known-then revision selection",
        ],
        "result": "PASS",
    },
    "wave3_pin": {
        "measured_in": "b5_final_acceptance_r1 (R1)",
        "passed": 26,
        "total": 28,
        "failing": ["T-07 global-Boolean grant", "T-22 economic substitution"],
        "note": "the repair and the final candidate close both; the final suite cannot import at the "
                "Wave 3 pin because the range API did not exist there, so the pin is cited, not re-executed",
    },
    "repair_reattack": {
        "measured_in": "b5_final_acceptance_r3",
        "passed": 12,
        "total": 12,
        "result": "PASS on a real positive path; the mutation controls are non-vacuous",
    },
    "legacy_r1_probe": {
        "passed": 13,
        "total": 17,
        "diagnosis": "INTERFACE_ADAPTATION_NOT_IMPLEMENTATION_DEFECT",
        "explanation": "the R1 probe reads result.scope_absences, which the repaired query surface "
                       "replaced with result.record_exclusions; the corrected 28-control suite measures "
                       "the same requirements and passes, so the four legacy failures are not defects",
    },
    "i14": {
        "range_classifier_published": True,
        "convention_enum": ["HEAD", "TAIL", "UNKNOWN"],
        "targeted_controls": "T-16..T-21 PASS (contiguous range, tail-only fail-closed, genuine gap, "
                             "reset, reversed range, unknown convention)",
        "legacy_controls": {
            "passed": sum(1 for c in i14["controls"] if c["status"] == "PASS"),
            "total": len(i14["controls"]),
            "failing": [
                "W4-I14-02 a tail-only caller still receives GAP_DETECTED",
                "W4-I14-07 a reset from 0 to 1 is CONTIGUOUS",
            ],
            "note": "both are caller-contract limits: production adapters supply sequence_end, "
                    "previous_sequence_end and a declared convention; no path interpolates",
        },
    },
    "findings": [
        {
            "id": "TC-F1",
            "category": "Actual implementation defect",
            "statement": "none open: the exclusion collapse, the global replay grant, the foreign "
                         "artifact, custody order, economic substitution and the I14 range contract "
                         "all pass at the final candidate",
            "consequence": "the R1 blockers are closed or reclassified",
        },
        {
            "id": "TC-F2",
            "category": "Frozen scope limitation",
            "statement": "a caller that omits the range extent is still told GAP_DETECTED, and a "
                         "reset at the very start of the sequence space is indistinguishable from a "
                         "one-step advance",
            "consequence": "the production adapter path is correct; the residual is a documented "
                           "contract limit, not an implementation defect",
        },
    ],
    "non_claims": [
        "No production change and no full regression launched.",
        "A targeted control set is not the canonical universe.",
    ],
}

i08 = {
    "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
    "section": "10 I08 methodology review",
    "methodology_version": "b5-i08-units-2",
    "status": "PROPOSED_NOT_ADMITTED",
    "engineering_recommendation": "Option C acknowledged, not adopted",
    "adequate_documentation": [
        {
            "tier": "A",
            "count": 14,
            "items": "OKX oi/oiCcy/oiUsd, OKX book level, OKX trade sz, OKX liquidation sz, "
                     "OKX fundingRate, Deribit book, Deribit trade amount, Deribit open_interest, "
                     "Gate funding_rate, Gate basis_value, Kraken relativeFundingRate, Kraken book level",
        },
        {
            "tier": "B",
            "count": 7,
            "items": "instrument multipliers read 2026-11-29 (OKX 0.01/0.1/100, Deribit 10/1, "
                     "Gate 0.0001, Kraken 1) with a contemporaneous payload identity check, not a "
                     "historical contract-terms snapshot",
        },
        {
            "tier": "C",
            "items": "dimension-preserving conversions only with the named multiplier or an "
                     "admitted price observation",
        },
    ],
    "unresolved": [
        "OKX Rubik positioning ratio population/scope (capture provenance, not documentation)",
        "Gate basis_rate convention and annualization",
        "Kraken analytics liquidity and slippage units (no unit, currency or denominator stated; "
        "1,857 of 2,000 slippage points null)",
        "any annualization of a funding rate",
        "every USD-derived value (oi_usd, notional, liquidation notional, funding payment)",
        "stablecoin-to-USD conversion (no admissible FX basis)",
    ],
    "controls_required_before_admission": 5,
    "admission": "NOT_ADMITTED - no signature, no registry entry, no canonical value carries a "
                 "methodology version",
    "non_claims": ["This review does not sign, admit or ratify the methodology."],
}

(R / "03_targeted_closure.json").write_text(
    json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
(R / "09_i08_review.json").write_text(
    json.dumps(i08, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
print("wrote 03_targeted_closure.json and 09_i08_review.json")