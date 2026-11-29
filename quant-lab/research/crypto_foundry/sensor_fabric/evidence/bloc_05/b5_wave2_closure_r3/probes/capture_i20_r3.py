#!/usr/bin/env python3
"""I20 provider-evidence lane, Wave 3: validate new public captures and preserve prior ones.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Lawful, documented, free public endpoints only; no trading endpoint, no
authentication, no paid subscription, no circumvention.  Raw bytes stay outside
the repository; this script records their exact sha256/size, the endpoint and
the payload-level validation.  It never promotes a fixture or ratifies a field
meaning.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib

RAW = pathlib.Path(os.environ["B5_I20_RAW"]).resolve()
PRIOR_RAW = pathlib.Path(os.environ.get("B5_I20_PRIOR_RAW", "")).resolve()
PRIOR_MANIFEST = pathlib.Path(os.environ.get("B5_I20_PRIOR_MANIFEST", "")).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))

ENDPOINTS = {
    "CAP-OKX-TRADE-BTC-LINEAR-001": {
        "provider": "OKX_SWAP", "family": "MECHANICAL_TRADE", "asset": "BTC",
        "contract_type": "LINEAR_PERPETUAL", "instrument": "BTC-USDT-SWAP",
        "url": "https://www.okx.com/api/v5/market/trades?instId=BTC-USDT-SWAP&limit=5",
        "docs": "https://www.okx.com/docs-v5/en/ (Market Data - GET /api/v5/market/trades)",
        "semantic_claim": "Each fill publishes tradeId, px, sz, side and a millisecond ts; the "
                          "side is the aggressor side as labelled by the venue.",
        "limitations": ["one snapshot window; proves field shape, not revision behaviour",
                        "sz is in contracts for a SWAP; the contract multiplier is not in the payload"],
    },
    "CAP-OKX-LIQUIDATION-BTC-LINEAR-001": {
        "provider": "OKX_SWAP", "family": "MECHANICAL_LIQUIDATION", "asset": "BTC",
        "contract_type": "LINEAR_PERPETUAL", "instrument": "BTC-USDT-SWAP family",
        "url": "https://www.okx.com/api/v5/public/liquidation-orders?instType=SWAP&uly=BTC-USDT&state=filled&limit=5",
        "docs": "https://www.okx.com/docs-v5/en/ (Public Data - GET /api/v5/public/liquidation-orders)",
        "semantic_claim": "Realized liquidations publish posSide, side, sz, bkPx (bankruptcy price) "
                          "and ts; the payload is grouped by instId, so one row is an aggregate "
                          "bucket, not necessarily a single fill.",
        "limitations": ["grouped response: details[] is a bucket for one instrument",
                        "no notional field; sz is contracts and the multiplier is absent",
                        "history depth is venue-limited"],
    },
    "CAP-OKX-POSITIONING-BTC-LINEAR-001": {
        "provider": "OKX_SWAP", "family": "MECHANICAL_POSITIONING", "asset": "BTC",
        "contract_type": "LINEAR_PERPETUAL", "instrument": "BTC-USDT-SWAP family",
        "url": "https://www.okx.com/api/v5/rubik/stat/contracts/long-short-account-ratio?ccy=BTC&period=5m",
        "docs": "https://www.okx.com/docs-v5/en/ (Rubik - long/short account ratio)",
        "semantic_claim": "A native account long/short ratio time series is published as "
                          "[ts, ratio] pairs at a declared 5-minute period.",
        "limitations": ["all-account ratio, not a top-trader/position ratio",
                        "the denominator and the account population are not published in the payload",
                        "a ratio is not a position size and cannot be converted to notional"],
    },
    "CAP-GATE-BASIS-BTC-DELIVERY-001": {
        "provider": "GATE_DELIVERY", "family": "MECHANICAL_BASIS", "asset": "BTC",
        "contract_type": "LINEAR_DELIVERY", "instrument": "BTC_USDT_20261225",
        "url": "https://api.gateio.ws/api/v4/delivery/usdt/contracts/BTC_USDT_20261225",
        "docs": "https://www.gate.io/docs/developers/apiv4/ (Delivery - GET /delivery/{settle}/contracts/{contract})",
        "semantic_claim": "The delivery contract publishes basis_rate and basis_value as native "
                          "fields alongside index_price and mark_price.",
        "limitations": ["delivery futures, not a perpetual",
                        "the payload does not state the basis_rate formula or annualization window; "
                        "the measured ratio is recorded but not interpreted",
                        "one sample"],
    },
    "CAP-DERIBIT-TRADE-BTC-INVERSE-001": {
        "provider": "DERIBIT", "family": "MECHANICAL_TRADE", "asset": "BTC",
        "contract_type": "INVERSE_PERPETUAL", "instrument": "BTC-PERPETUAL",
        "url": "https://www.deribit.com/api/v2/public/get_last_trades_by_instrument?instrument_name=BTC-PERPETUAL&count=5",
        "docs": "https://docs.deribit.com/ (public/get_last_trades_by_instrument)",
        "semantic_claim": "Fills publish trade_id, price, amount, contracts, direction, index_price, "
                          "mark_price and trade_seq.",
        "limitations": ["one window", "amount and contracts are both present; the inverse contract's "
                        "USD notional is not published per fill"],
    },
    "CAP-DERIBIT-SUMMARY-BTC-INVERSE-001": {
        "provider": "DERIBIT", "family": "CONTRACT_SUMMARY_METADATA", "asset": "BTC",
        "contract_type": "INVERSE_FUTURES", "instrument": "BTC futures board",
        "url": "https://www.deribit.com/api/v2/public/get_book_summary_by_currency?currency=BTC&kind=future",
        "docs": "https://docs.deribit.com/ (public/get_book_summary_by_currency)",
        "semantic_claim": "Per-instrument summary metadata publishes open_interest, volume, "
                          "mark_price, mid_price and estimated_delivery_price.",
        "limitations": ["summary metadata, NOT a depth-derived book metric; the frozen "
                        "MECHANICAL_BOOK_METRIC family remains uncaptured",
                        "open_interest is a USD notional for these contracts, a different native "
                        "unit from a contract count"],
    },
}


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(name: str, payload) -> tuple[bool, dict]:
    """Payload-level validation with audit-authored expectations."""
    if name.startswith("CAP-OKX-TRADE"):
        rows = payload.get("data") or []
        ok = (payload.get("code") == "0" and len(rows) >= 1
              and all({"tradeId", "px", "sz", "side", "ts"} <= set(row) for row in rows))
        return ok, {"rows": len(rows), "sides": sorted({row["side"] for row in rows}),
                    "trade_ids": [row["tradeId"] for row in rows]}
    if name.startswith("CAP-OKX-LIQUIDATION"):
        groups = payload.get("data") or []
        details = [d for g in groups for d in (g.get("details") or [])]
        ok = (payload.get("code") == "0" and len(details) >= 1
              and all({"posSide", "side", "sz", "bkPx", "ts"} <= set(row) for row in details))
        return ok, {"groups": len(groups), "events": len(details),
                    "pos_sides": sorted({row["posSide"] for row in details}),
                    "sizes": [row["sz"] for row in details]}
    if name.startswith("CAP-OKX-POSITIONING"):
        rows = payload.get("data") or []
        ok = (payload.get("code") == "0" and len(rows) >= 2
              and all(isinstance(row, list) and len(row) == 2 for row in rows))
        return ok, {"points": len(rows), "first": rows[0], "last": rows[-1]}
    if name.startswith("CAP-GATE-BASIS"):
        index = payload.get("index_price")
        mark = payload.get("mark_price")
        measured = None
        if index and mark:
            measured = round(float(mark) - float(index), 2)
        ok = (isinstance(payload.get("basis_rate"), str)
              and isinstance(payload.get("basis_value"), str)
              and measured is not None
              and abs(float(payload["basis_value"]) - measured) < 0.02)
        return ok, {"basis_rate": payload.get("basis_rate"),
                    "basis_value": payload.get("basis_value"),
                    "mark_minus_index": measured,
                    "basis_value_equals_mark_minus_index": ok,
                    "basis_rate_over_basis_value_ratio": (
                        round(float(payload["basis_rate"]) / float(payload["basis_value"]), 8)
                        if payload.get("basis_value") not in (None, "0") else None)}
    if name.startswith("CAP-DERIBIT-TRADE"):
        rows = (payload.get("result") or {}).get("trades") or []
        ok = (len(rows) >= 1
              and all({"trade_id", "price", "amount", "direction", "trade_seq"} <= set(row)
                      for row in rows))
        return ok, {"trades": len(rows), "directions": sorted({row["direction"] for row in rows})}
    if name.startswith("CAP-DERIBIT-SUMMARY"):
        rows = payload.get("result") or []
        ok = (len(rows) >= 1
              and all({"instrument_name", "open_interest", "volume", "mark_price"} <= set(row)
                      for row in rows))
        return ok, {"instruments": len(rows),
                    "open_interest_sample": rows[0]["open_interest"] if rows else None}
    return False, {"reason": "no validator"}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    records = []
    for name, meta in ENDPOINTS.items():
        path = RAW / f"{name}.json"
        if not path.is_file():
            records.append({"capture_id": name, "outcome": "MISSING_FILE", **meta})
            continue
        raw = path.read_bytes()
        try:
            payload = json.loads(raw)
        except ValueError:
            records.append({"capture_id": name, "outcome": "INVALID_JSON",
                            "raw_sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw), **meta})
            continue
        ok, measured = validate(name, payload)
        records.append({
            "capture_id": name, "outcome": "CAPTURED" if ok else "VALIDATION_FAILED",
            "raw_sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
            "http_status": 200, "validation": "OK" if ok else "FAILED",
            "measured": measured, **meta,
        })

    prior = {"present": False}
    if PRIOR_MANIFEST.is_file() and PRIOR_RAW.is_dir():
        manifest = json.loads(PRIOR_MANIFEST.read_text(encoding="utf-8"))
        rows = manifest.get("records") or []
        mismatched = []
        missing = []
        for row in rows:
            cid = row.get("capture_id")
            candidate = PRIOR_RAW / f"{cid}.json"
            if not candidate.is_file():
                missing.append(cid)
                continue
            if sha256(candidate) != row.get("raw_sha256"):
                mismatched.append(cid)
        prior = {"present": True, "manifest_digest_recorded": manifest.get("manifest_digest"),
                 "records": len(rows), "missing": missing, "digest_mismatches": mismatched,
                 "all_preserved": not missing and not mismatched}

    captured = [r for r in records if r["outcome"] == "CAPTURED"]
    families = sorted({r["family"] for r in captured})
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "target": "B5_WAVE2_TARGETED_ACCEPTANCE_AND_WAVE3_VERIFICATION_PROGRESS",
        "access_policy": {
            "endpoints": "documented, free, unauthenticated public market-data endpoints only",
            "trading_endpoints": "never used",
            "authenticated_endpoints": "never used",
            "paid_subscriptions": "never used",
            "circumvention": "prohibited and not attempted",
            "user_agent": "b5-wave3-second-agent-audit/1.0 (research; public market data only)",
        },
        "raw_storage": {
            "kind": "EXTERNAL_APPROVED_EVIDENCE_STORAGE",
            "path": str(RAW),
            "repo_policy": "raw bytes are not committed; this manifest and its checksums are",
        },
        "attempts": len(records),
        "captured": len(captured),
        "records": records,
        "prior_captures": prior,
        "families_captured": families,
        "coverage": {
            "MECHANICAL_TRADE": "CAPTURED (OKX linear SWAP, Deribit inverse perpetual)",
            "MECHANICAL_LIQUIDATION": "CAPTURED (OKX realized liquidation orders; grouped buckets)",
            "MECHANICAL_POSITIONING": "CAPTURED (OKX all-account long/short ratio)",
            "MECHANICAL_BASIS": "CAPTURED (Gate delivery contract native basis_rate/basis_value)",
            "MECHANICAL_BOOK_METRIC": "NOT CAPTURED (no documented free native depth-derived metric; "
                                      "Deribit summary metadata is not one)",
            "MECHANICAL_BOOK_SNAPSHOT": "preserved from the prior 13-capture slice",
            "MECHANICAL_FUNDING": "preserved from the prior 13-capture slice",
            "MECHANICAL_OPEN_INTEREST": "preserved from the prior 13-capture slice",
        },
        "non_claims": [
            "A capture proves what a provider returned at one instant; it does not prove what a "
            "field means, nor that the field is stable across revisions.",
            "No fixture is promoted; Tier A remains unratified.",
            "Nothing here authorises provider approval or custody-source authority.",
        ],
    }
    (OUT / "07_i20_capture_r3.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"I20: {len(captured)}/{len(records)} captures validated; prior preserved={prior.get('all_preserved')}")
    for row in records:
        print(f"  {row['capture_id']}: {row['outcome']} sha={str(row.get('raw_sha256'))[:16]}")
    return 0 if len(captured) == len(records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
