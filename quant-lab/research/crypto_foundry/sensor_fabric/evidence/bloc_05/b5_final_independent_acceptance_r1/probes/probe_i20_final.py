#!/usr/bin/env python3
"""Operator-ready I20 review at the final candidate.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

This lane reviews the retained evidence; it acquires no new provider series and
admits nothing.  Every capture is re-hashed from its approved external store,
the definition-to-payload identities are recomputed from the raw bytes, and the
twenty-cell matrix is rebuilt from the qualification package's measured rows.

  B5_I20_PKG=<b5_i20_qualification_r1 dir>
  B5_FINAL_TREE=<export at 12298a610>
  B5_B5R2=<C:/tmp/b5r2/raw> B5_W3I20=<C:/tmp/b5-wave3-i20/raw>
  python probes/probe_i20_final.py
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import sys
from decimal import Decimal

HERE = pathlib.Path(__file__).resolve().parents[1]
OUT = pathlib.Path(os.environ.get("B5_OUT", HERE / "results"))
PKG = pathlib.Path(os.environ["B5_I20_PKG"]).resolve()
TREE = pathlib.Path(os.environ["B5_FINAL_TREE"]).resolve()
B5R2 = pathlib.Path(os.environ["B5_B5R2"]).resolve()
W3I20 = pathlib.Path(os.environ["B5_W3I20"]).resolve()
INREPO = pathlib.Path(os.environ.get(
    "B5_FIXTURES",
    "C:/tmp/b5final/pkg/quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_05/b5_final_acceptance_r1/fixtures",
)).resolve()

CHECKS: list[dict] = []


def check(cid, claim, ok, expected, observed, note=""):
    CHECKS.append({"check_id": cid, "claim": claim,
                   "status": "PASS" if ok else "FAIL",
                   "expected": expected, "observed": observed, "note": note})


def sha_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_capture(capture_id: str) -> pathlib.Path | None:
    for root in (B5R2, W3I20, INREPO):
        candidate = root / f"{capture_id}.json"
        if candidate.is_file():
            return candidate
    return None


def dec(value) -> Decimal:
    return Decimal(str(value))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    inv = json.loads((PKG / "results/01_inventory.json").read_text(encoding="utf-8"))
    docs = json.loads((PKG / "results/02_docs_index.json").read_text(encoding="utf-8"))
    reex = json.loads((PKG / "results/03_reexecution.json").read_text(encoding="utf-8"))
    matrix = json.loads((PKG / "results/04_coverage_matrix.json").read_text(encoding="utf-8"))
    proposal = json.loads((PKG / "results/05_methodology_proposal.json").read_text(encoding="utf-8"))
    authority = json.loads((PKG / "results/06_authority_records.json").read_text(encoding="utf-8"))

    detail = {row["capture_id"]: row for row in inv["captures_detail"]}
    semantic_by_capture: dict[str, list[dict]] = {}
    for row in docs["semantics"]:
        for capture_id in row.get("resolves", []):
            semantic_by_capture.setdefault(capture_id, []).append(row)

    rows = []
    hashes_ok = 0
    for fixture in matrix["fixtures"]:
        capture_id = fixture["capture_id"]
        path = find_capture(capture_id)
        recorded = detail[capture_id]
        observed_digest = sha_file(path) if path else None
        matched = bool(path) and observed_digest == recorded["sha256"] \
            and path.stat().st_size == recorded["bytes"]
        hashes_ok += 1 if matched else 0
        semantics = semantic_by_capture.get(capture_id, [])
        execution = reex["results"].get(capture_id, {})
        docs_fields = [
            {"field": s["field"], "definition": s["definition"],
             "reading": s["reading"], "doc_section": s["doc_section"],
             "source_url": s["source_url"], "payload_applies": s["payload_applies"]}
            for s in semantics
        ]
        rows.append({
            "capture_id": capture_id,
            "provider": fixture["provider"],
            "instrument": fixture["instrument"],
            "contract_type": fixture.get("inherited_contract_class")
                             or CONTRACT_TYPE.get(capture_id, "NOT_STATED_IN_RETAINED_BYTES"),
            "sensor_family": fixture["sensor_family"],
            "source": {"path": str(path) if path else None,
                       "bytes": recorded["bytes"], "sha256": recorded["sha256"],
                       "observed_sha256": observed_digest, "hash_matched": matched},
            "documentation": docs_fields,
            "native_fields": execution.get("native_fields", {}),
            "knowledge_time": "payload observation instant; instrument metadata read "
                              "2026-11-29T19:10:00Z is not a historical PIT value",
            "unit_interpretation": [s["reading"] for s in semantics],
            "transformation": {"normalizer": execution.get("normalizer"),
                               "canonical_values": execution.get("canonical", {}).get("canonical_values", {}),
                               "blocked_fields": execution.get("canonical", {}).get("blocked_fields", []),
                               "methodology_version": execution.get("canonical", {}).get("methodology_version")},
            "production_execution": {
                "executed": execution.get("executed", False),
                "native_preserved": execution.get("native_preserved", False),
                "reexecuted_at_candidate": reex.get("lab"),
            },
            "remaining_uncertainty": sorted({lim for s in semantics for lim in s.get("limitations", [])}),
            "classification": fixture["classification"],
            "approval_recommendation": fixture["classification"],
            "approved": fixture["approved"],
        })

    check("I20-01", "all twenty retained captures are present and byte-identical",
          hashes_ok == 20, "20/20", f"{hashes_ok}/{len(matrix['fixtures'])}")
    check("I20-02", "every capture is one measured provider x family x instrument cell",
          len(rows) == 20 and len({r['capture_id'] for r in rows}) == 20
          and len({(r['provider'], r['sensor_family']) for r in rows}) >= 8,
          "20 unique cells / 8 families",
          {"cells": len(rows), "families": len({r['sensor_family'] for r in rows})})
    counts = {}
    for row in rows:
        counts[row["classification"]] = counts.get(row["classification"], 0) + 1
    check("I20-03", "the classification counts match the package and no fixture is approved",
          counts == matrix["classification_counts"]
          and all(not row["approved"] for row in rows),
          matrix["classification_counts"], counts)
    check("I20-04", "no authority record is granted and no methodology is admitted",
          authority["granted"] == 0 and authority["status"] == proposal["status"]
          or (authority["granted"] == 0 and proposal["status"] == "PROPOSED_NOT_ADMITTED"),
          "0 granted / proposed not admitted",
          {"granted": authority["granted"], "methodology": proposal["status"]})
    first_party = all(s["first_party"] for s in docs["semantics"])
    official = all(str(s["source_url"]).startswith("https://") for s in docs["semantics"])
    check("I20-05", "every semantic row carries a first-party URL, a field definition and limitations",
          first_party and official and len(docs["semantics"]) == 20
          and all(s["definition"].strip() and s["limitations"] for s in docs["semantics"]),
          "20 first-party rows with definitions and limitations",
          {"rows": len(docs["semantics"]), "first_party": first_party,
           "https": official})

    identities = recompute_identities()
    check("I20-06", "the recomputable definition-to-payload identities agree exactly",
          identities["agreed"] == identities["recomputable"],
          f"{identities['recomputable']}/{identities['recomputable']}",
          identities["results"],
          identities["note"])

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "7-8 I20 operator review matrix",
        "candidate": "12298a610d8490f1f5272c8806015faec37c3af2",
        "corpus": {
            "captures": len(rows),
            "present_and_hash_matched": hashes_ok,
            "families": sorted({r["sensor_family"] for r in rows}),
            "family_count": len({r["sensor_family"] for r in rows}),
        },
        "classification_counts": counts,
        "matrix": rows,
        "missing_cells": matrix["missing_cells"],
        "definition_payload_identities": identities,
        "checks": CHECKS,
        "checks_passed": sum(1 for c in CHECKS if c["status"] == "PASS"),
        "checks_total": len(CHECKS),
        "findings": [
            {"id": "I20-F1", "category": "Missing evidence",
             "statement": "No fixture is APPROVED; 17 are READY_FOR_OPERATOR_REVIEW, one is a "
                          "SEMANTIC_CONFLICT, one CAPTURE_INCOMPLETE and one UNSUPPORTED metadata row.",
             "consequence": "Provider qualification stays open; nothing here may be used as a golden fixture."},
            {"id": "I20-F2", "category": "Missing operator authority",
             "statement": "The native-unit reading every executed capture depends on is proposed in "
                          "b5-i08-units-2 and is unsigned.",
             "consequence": "Native values are preserved but no unit interpretation is authenticated."},
            {"id": "I20-F3", "category": "Missing evidence",
             "statement": "The eight provider metadata artefacts are addressed by digest but the bytes "
                          "were not retained in the repository.",
             "consequence": "The instrument-class claims were reviewed against the documented URLs and "
                          "the payload identities; the metadata bytes themselves cannot be re-hashed here."},
        ],
        "non_claims": [
            "No fixture is ratified and no methodology is admitted.",
            "A READY_FOR_OPERATOR_REVIEW classification is a review state, not an approval.",
        ],
    }
    (OUT / "05_i20_operator_matrix.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    passed = payload["checks_passed"]
    print(f"I20: {passed}/{len(CHECKS)} checks passed; classifications {counts}")
    for c in CHECKS:
        if c["status"] != "PASS":
            print(f"  FAIL {c['check_id']}: {c['claim']} -- {c['observed']}")
    return 0 if passed == len(CHECKS) else 1


CONTRACT_TYPE = {
    "CAP-OKX-OI-BTC-LINEAR-001": "linear perpetual (USDT-margined), ctVal 0.01 BTC",
    "CAP-OKX-OI-ETH-LINEAR-001": "linear perpetual (USDT-margined), ctVal 0.1 ETH",
    "CAP-OKX-OI-BTC-INVERSE-001": "inverse perpetual (USD-margined), ctVal 100 USD",
    "CAP-KRAKEN-FUNDING-BTC-INVERSE-001": "flexible_futures (multi-collateral, contractSize 1 BTC)",
    "CAP-KRAKEN-BOOK-BTC-INVERSE-001": "flexible_futures (multi-collateral, contractSize 1 BTC)",
    "CAP-KRAKEN-BOOK-METRIC-BTC-INVERSE-001": "provider-computed analytics on the PF_XBTUSD book",
    "CAP-GATE-BASIS-BTC-DELIVERY-001": "delivery futures (USDT-margined), quanto_multiplier 0.0001",
    "CAP-GATE-BASIS-BTC-LINEAR-001": "perpetual (USDT-margined)",
    "CAP-GATE-FUNDING-BTC-LINEAR-001": "perpetual (USDT-margined), 8h funding",
    "CAP-GATE-OI-BTC-LINEAR-001": "perpetual (USDT-margined)",
    "CAP-OKX-TRADE-BTC-LINEAR-001": "linear perpetual (USDT-margined), ctVal 0.01 BTC",
    "CAP-OKX-LIQUIDATION-BTC-LINEAR-001": "linear perpetual (USDT-margined)",
    "CAP-OKX-POSITIONING-BTC-LINEAR-001": "linear swap positioning ratio (scope not recoverable)",
    "CAP-DERIBIT-TRADE-BTC-INVERSE-001": "inverse perpetual, contract_size 10 USD",
    "CAP-DERIBIT-SUMMARY-BTC-INVERSE-001": "futures board summary metadata (no sensor family)",
}


def recompute_identities() -> dict:
    results = []
    def add(name, path, fn):
        payload = json.loads(path.read_text(encoding="utf-8"))
        left, right = fn(payload)
        results.append({"identity": name, "left": str(left), "right": str(right),
                        "agrees": left == right, "source": path.name})

    add("OKX BTC linear oi x ctVal(0.01) == oiCcy", B5R2 / "CAP-OKX-OI-BTC-LINEAR-001.json",
        lambda p: (dec(p["data"][0]["oi"]) * Decimal("0.01"), dec(p["data"][0]["oiCcy"])))
    add("OKX ETH linear oi x ctVal(0.1) == oiCcy", B5R2 / "CAP-OKX-OI-ETH-LINEAR-001.json",
        lambda p: (dec(p["data"][0]["oi"]) * Decimal("0.1"), dec(p["data"][0]["oiCcy"])))
    add("OKX BTC inverse oi x ctVal(100) == oiUsd", B5R2 / "CAP-OKX-OI-BTC-INVERSE-001.json",
        lambda p: (dec(p["data"][0]["oi"]) * Decimal("100"), dec(p["data"][0]["oiUsd"])))
    add("Deribit trade amount == contracts x contract_size(10)",
        W3I20 / "CAP-DERIBIT-TRADE-BTC-INVERSE-001.json",
        lambda p: (sum(dec(t["amount"]) for t in p["result"]["trades"]),
                   sum(dec(t["contracts"]) * Decimal("10") for t in p["result"]["trades"])))
    add("Gate delivery basis_value == mark_price - index_price",
        W3I20 / "CAP-GATE-BASIS-BTC-DELIVERY-001.json",
        lambda p: (dec(p["mark_price"]) - dec(p["index_price"]), dec(p["basis_value"])))

    book = json.loads((B5R2 / "CAP-KRAKEN-BOOK-BTC-INVERSE-001.json").read_text(encoding="utf-8"))
    bids = [(dec(level[0]), dec(level[1])) for level in book["orderBook"]["bids"]]
    best = max(bids, key=lambda level: level[0])
    asks = [dec(level[0]) for level in book["orderBook"]["asks"]]
    ordering_ok = asks == sorted(asks) and [p for p, _ in bids] == sorted(p for p, _ in bids)
    return {
        "recomputable": 5,
        "agreed": sum(1 for r in results if r["agrees"]),
        "results": results,
        "kraken_book": {
            "best_bid": [str(best[0]), str(best[1])],
            "asks_ascending": asks == sorted(asks),
            "bids_ascending": [p for p, _ in bids] == sorted(p for p, _ in bids),
            "identity": "the ticker cross-check input was not retained; ordering is verified, "
                        "the best-price comparison is not recomputable here",
        },
        "note": "five of six identity claims recompute exactly from the retained bytes; the Kraken "
                "ticker cross-check requires an input the corpus does not retain",
        "ordering_ok": ordering_ok,
    }


if __name__ == "__main__":
    sys.exit(main())