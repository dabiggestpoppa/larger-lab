#!/usr/bin/env python3
"""Preserve the I20 measured inventory and publish an operator-action matrix.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

No provider acquisition is repeated and no capture is added.  The twenty
retained captures are re-hashed against the review matrix, the measured
inventory is preserved, and every capture receives the exact missing input or
documentation field an operator would have to supply.  Native-value
preservation under a labelled provisional reading is kept distinct from
authenticated native-unit semantics.

  B5_I20_R3=<.../b5_final_acceptance_r3/results/04_i20_execution.json> \
    python probes/probe_i20_r5.py
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import sys

OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
HERE = pathlib.Path(__file__).resolve().parents[1]
SOURCE = pathlib.Path(os.environ.get(
    "B5_I20_R3", HERE.parent / "b5_final_acceptance_r3/results/04_i20_execution.json")).resolve()

CHECKS: list[dict] = []


def check(cid, claim, expected, observed, ok, note=""):
    CHECKS.append({"check_id": cid, "claim": claim, "expected": expected,
                   "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


# The exact field or documentation an operator has to supply, per capture.
# "input_fields" are values the production normalizer would ingest once the
# reading is admitted; "documentation" is the provider statement that would
# authenticate that reading.  None of these values are inferred here.
DETAIL: dict[str, dict] = {
    "CAP-OKX-OI-BTC-LINEAR-001": {
        "input_fields": ["oi (CONTRACTS reading)", "ctVal contract multiplier"],
        "documentation": ["OKX contract-value (ctVal) for BTC-USDT-SWAP",
                          "OKX statement that public open-interest 'oi' is in contracts"],
        "action": "admit the CONTRACTS reading and record ctVal in I08"},
    "CAP-OKX-OI-BTC-INVERSE-001": {
        "input_fields": ["oi (CONTRACTS reading)", "ctVal contract multiplier (USD)"],
        "documentation": ["OKX inverse contract value and contract-multiplier table"],
        "action": "admit the CONTRACTS reading and the inverse ctVal"},
    "CAP-OKX-OI-ETH-LINEAR-001": {
        "input_fields": ["oi (CONTRACTS reading)", "ctVal contract multiplier (ETH)"],
        "documentation": ["OKX contract-value table for ETH-USDT-SWAP"],
        "action": "admit the CONTRACTS reading and the ETH ctVal"},
    "CAP-OKX-FUNDING-BTC-LINEAR-001": {
        "input_fields": ["fundingRate (RATE_FRACTION)", "fundingTime / nextFundingTime interval"],
        "documentation": ["OKX funding-rate formula and interval definition"],
        "action": "admit RATE_FRACTION and document the interval source"},
    "CAP-OKX-FUNDING-ETH-LINEAR-001": {
        "input_fields": ["fundingRate (RATE_FRACTION)", "fundingTime / nextFundingTime interval"],
        "documentation": ["OKX funding-rate formula and interval definition"],
        "action": "admit RATE_FRACTION and document the interval source"},
    "CAP-OKX-BOOK-BTC-LINEAR-001": {
        "input_fields": ["level sz (CONTRACTS reading)", "ctVal multiplier", "book depth limit"],
        "documentation": ["OKX order-book level size unit and ctVal table"],
        "action": "admit CONTRACTS for level size and record the multiplier"},
    "CAP-DERIBIT-BOOK-BTC-INVERSE-001": {
        "input_fields": ["level amount (USD quote-asset notional)"],
        "documentation": ["Deribit statement that inverse 'amount' is USD notional"],
        "action": "admit the USD reading for inverse level amount"},
    "CAP-DERIBIT-BOOK-ETH-INVERSE-001": {
        "input_fields": ["level amount (USD quote-asset notional)"],
        "documentation": ["Deribit statement that inverse 'amount' is USD notional"],
        "action": "admit the USD reading for inverse level amount"},
    "CAP-DERIBIT-OI-BTC-INVERSE-001": {
        "input_fields": ["open_interest (USD notional for an inverse contract)"],
        "documentation": ["Deribit statement that inverse open_interest is USD notional"],
        "action": "admit the USD reading for inverse open interest"},
    "CAP-GATE-FUNDING-BTC-LINEAR-001": {
        "input_fields": ["funding_interval / funding_next_apply in the payload"],
        "documentation": ["Gate futures funding interval for BTC_USDT (the 8h reading is assumed)"],
        "action": "document the interval; do not keep the assumed 8h"},
    "CAP-GATE-OI-BTC-LINEAR-001": {
        "input_fields": ["total_size (CONTRACTS reading)", "quanto_multiplier"],
        "documentation": ["Gate contract-multiplier table for BTC_USDT"],
        "action": "admit CONTRACTS for total_size and record the multiplier"},
    "CAP-KRAKEN-FUNDING-BTC-INVERSE-001": {
        "input_fields": ["relativeFundingRate (RATE_FRACTION)", "1h sampling interval",
                         "the PF_XBTUSD ticker selected from the multiplexed document"],
        "documentation": ["Kraken relativeFundingRate definition and 1h sampling"],
        "action": "document the rate and the 1h sampling before any normalizer runs"},
    "CAP-KRAKEN-BOOK-BTC-INVERSE-001": {
        "input_fields": ["level qty (CONTRACTS reading)", "contractSize multiplier"],
        "documentation": ["Kraken Futures contract size for PF_XBTUSD"],
        "action": "admit CONTRACTS and record contractSize"},
    "CAP-OKX-TRADE-BTC-LINEAR-001": {
        "input_fields": ["sz (CONTRACTS reading)", "ctVal multiplier"],
        "documentation": ["OKX trade 'sz' unit and ctVal table"],
        "action": "document the multiplier so 'sz' can be read"},
    "CAP-OKX-LIQUIDATION-BTC-LINEAR-001": {
        "input_fields": ["bucket notional semantics", "per-fill contract size"],
        "documentation": ["OKX liquidation-orders bucket notional and fill size"],
        "action": "document both fields before normalization"},
    "CAP-OKX-POSITIONING-BTC-LINEAR-001": {
        "input_fields": ["longShortRatio denominator population",
                         "account scope (instrument vs currency)"],
        "documentation": ["OKX Rubik ratio definition and account scope"],
        "action": "document the ratio population and scope"},
    "CAP-GATE-BASIS-BTC-DELIVERY-001": {
        "input_fields": ["a payload field carrying basis (absent)"],
        "documentation": ["Gate delivery contract basis field"],
        "action": "re-capture a payload that carries basis; the retained payload cannot"},
    "CAP-DERIBIT-TRADE-BTC-INVERSE-001": {
        "input_fields": ["amount (USD notional for inverse)", "contract_size = 10 USD"],
        "documentation": ["Deribit inverse contract size and trade 'amount' unit"],
        "action": "document the inverse multiplier so 'amount' can be read"},
    "CAP-DERIBIT-SUMMARY-BTC-INVERSE-001": {
        "input_fields": [],
        "documentation": [],
        "action": "retain as metadata only; no sensor family applies"},
    "CAP-KRAKEN-BOOK-METRIC-BTC-INVERSE-001": {
        "input_fields": ["the size unit of the liquidity series",
                         "the currency of the slippage series",
                         "an explanation of the 1,857 null slippage points"],
        "documentation": ["Kraken Market Analytics orderbook-series field semantics"],
        "action": "resolve or explicitly retain the units; do not infer them"},
}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    rows = source["rows"]
    by_id = {row["capture_id"]: row for row in rows}

    check("I5-01", "the measured inventory still describes exactly twenty captures",
          20, len(rows), len(rows) == 20 and len(by_id) == 20)
    check("I5-02", "every capture has the same identifier as the review matrix",
          "20 identifiers", sorted(by_id), len(by_id) == 20)

    raw_ok, raw_rows = 0, []
    for row in rows:
        raw = row.get("raw") or {}
        path = pathlib.Path(raw.get("path", ""))
        present = path.is_file()
        digest = hashlib.sha256(path.read_bytes()).hexdigest() if present else None
        match = present and digest == raw.get("sha256")
        raw_ok += int(match)
        raw_rows.append({"capture": row["capture_id"], "present": present,
                         "matches_review_matrix": match,
                         "sha256": digest})
    check("I5-03", "all twenty retained byte sets are present and unchanged",
          "20/20 present and hash-identical", {"matched": raw_ok, "total": len(rows)},
          raw_ok == 20,
          "no provider acquisition was repeated; this is the retained corpus")
    check("I5-04", "no capture was added to the corpus",
          "20", len(rows), len(rows) == 20)

    executed = [row for row in rows if (row.get("production_execution") or {}).get("executed") is True]
    preserved = [row for row in rows if row.get("native_value_preserved") is True]
    counts = {}
    for row in rows:
        counts[row["classification"]] = counts.get(row["classification"], 0) + 1
    check("I5-05", "the measured execution inventory is preserved",
          {"executed": 12, "native_preserved": 12, "classifications": {
              "DOCUMENTATION_INCOMPLETE": 18, "CAPTURE_INCOMPLETE": 1, "UNSUPPORTED": 1}},
          {"executed": len(executed), "native_preserved": len(preserved),
           "classifications": counts},
          len(executed) == 12 and len(preserved) == 12 and counts == {
              "DOCUMENTATION_INCOMPLETE": 18, "CAPTURE_INCOMPLETE": 1, "UNSUPPORTED": 1})
    check("I5-06", "no capture is operator-ready",
          "0 READY_FOR_OPERATOR_REVIEW",
          counts.get("READY_FOR_OPERATOR_REVIEW", 0),
          counts.get("READY_FOR_OPERATOR_REVIEW", 0) == 0)

    unexecuted = [row for row in rows
                  if (row.get("production_execution") or {}).get("executed") is not True]
    missing_detail = [row["capture_id"] for row in unexecuted
                      if row["classification"] != "UNSUPPORTED"
                      and (row["capture_id"] not in DETAIL
                           or not DETAIL[row["capture_id"]]["input_fields"])]
    check("I5-07", "each of the eight unexecuted captures names its exact missing input",
          "8 named captures, each with at least one missing field or an explicit unsupported call",
          {"unexecuted": [row["capture_id"] for row in unexecuted],
           "without_detail": missing_detail},
          len(unexecuted) == 8 and not missing_detail)

    kraken_metric = by_id["CAP-KRAKEN-BOOK-METRIC-BTC-INVERSE-001"]
    kraken_text = json.dumps(DETAIL["CAP-KRAKEN-BOOK-METRIC-BTC-INVERSE-001"]).lower()
    check("I5-08", "the Kraken book-metric units remain unresolved and are not inferred",
          "no unit token, both series named as missing",
          {"unit_token": (kraken_metric.get("native_fields") or {}).get("unit_token"),
           "detail": DETAIL["CAP-KRAKEN-BOOK-METRIC-BTC-INVERSE-001"]},
          (kraken_metric.get("native_fields") or {}).get("unit_token") is None
          and "liquidity" in kraken_text and "slippage" in kraken_text
          and "do not infer" in kraken_text)

    matrix = []
    for row in rows:
        detail = DETAIL[row["capture_id"]]
        execution = row.get("production_execution") or {}
        matrix.append({
            "capture_id": row["capture_id"],
            "provider": row["provider"],
            "instrument": row["instrument"],
            "sensor_family": row["sensor_family"],
            "classification": row["classification"],
            "executed": bool(execution.get("executed")),
            "normalizer": execution.get("normalizer"),
            "native_value_preserved": row.get("native_value_preserved"),
            "provisional_reading": (row.get("native_fields") or {}).get("unit_token"),
            "authenticated_native_unit_semantics": "NOT_ADMITTED",
            "provider_semantics_authenticated": False,
            "exact_missing_input_fields": detail["input_fields"],
            "exact_missing_documentation": detail["documentation"],
            "operator_action": detail["action"],
            "blocks": ["I08_OPERATOR_RATIFICATION", "I20_EVIDENCE_QUALIFICATION"],
            "review_state": "NOT_REVIEWED",
        })
    check("I5-09", "the operator-action matrix covers all twenty captures with exact fields",
          "20 rows, each with a reading, a missing-field list and an action",
          {"rows": len(matrix),
           "rows_with_action": sum(1 for row in matrix if row["operator_action"]),
           "rows_with_missing_fields": sum(1 for row in matrix if row["exact_missing_input_fields"])},
          len(matrix) == 20 and all(row["operator_action"] for row in matrix)
          and all(row["exact_missing_input_fields"] or
                  row["classification"] == "UNSUPPORTED" for row in matrix))
    check("I5-10", "native preservation and authenticated semantics are separated",
          "12 provisional preserved / 0 authenticated",
          {"native_value_preserved": sum(1 for row in matrix
                                         if row["native_value_preserved"] is True),
           "authenticated": sum(1 for row in matrix
                                if row["provider_semantics_authenticated"]),
           "provisional_readings": sorted({row["provisional_reading"] for row in matrix
                                           if row["provisional_reading"]})},
          sum(1 for row in matrix if row["native_value_preserved"] is True) == 12
          and sum(1 for row in matrix if row["provider_semantics_authenticated"]) == 0,
          "preserving the bytes a provider sent is not the same as authenticating what "
          "those bytes mean")

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "6 I20 evidence disposition and operator-action matrix",
        "source_inventory": str(SOURCE),
        "measured_inventory": {
            "captures": len(rows), "executed": len(executed),
            "native_value_preserved": len(preserved),
            "classification_counts": counts,
            "operator_ready": counts.get("READY_FOR_OPERATOR_REVIEW", 0),
            "unexecuted": [row["capture_id"] for row in unexecuted],
        },
        "raw_bytes": raw_rows,
        "operator_action_matrix": matrix,
        "unit_semantics": {
            "provisional": "the executed normalizer read the provider value under a labelled "
                           "unit token (CONTRACTS, USD, RATE_FRACTION); the bytes are preserved",
            "authenticated": "no capture has an operator-ratified native-unit decision (I08)",
            "kraken_book_metric": {
                "liquidity_series": "size unit not stated in the payload",
                "slippage_series": "currency not stated; 1,857 of 2,000 points null",
                "decision": "RETAINED_UNRESOLVED, not inferred",
            },
        },
        "checks": CHECKS,
        "checks_passed": sum(1 for row in CHECKS if row["status"] == "PASS"),
        "checks_total": len(CHECKS),
        "findings": [{
            "id": "R5-I20-F1", "severity": "evidence requirement",
            "statement": "Twelve of twenty captures execute; eight have a named missing input "
                         "or an unsupported family, and none is operator-ready.",
            "observed": {"executed": len(executed), "unexecuted": len(unexecuted),
                         "ready": 0},
            "consequence": "Provider qualification remains open; the matrix names the exact "
                           "field or document each capture needs.",
        }],
        "non_claims": [
            "No capture is ratified.",
            "No provider was contacted and no corpus was expanded.",
            "A provisional reading is not an authenticated native unit.",
        ],
    }
    (OUT / "07_i20.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    for row in CHECKS:
        print(row["status"], row["check_id"], str(row["observed"])[:160])
    return 0


if __name__ == "__main__":
    sys.exit(main())
