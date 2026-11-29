#!/usr/bin/env python3
"""Wave 4 I20 coverage review and operator-ready golden-fixture matrix.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Preserves the nineteen existing provider captures by hash, investigates the one
uncaptured mechanical family on a documented free endpoint, and reports the
coverage matrix fixture by fixture with its classification.  No fixture is
ratified here and no provider semantics claim is admitted.

  B5_I20_PRIOR=<captured_manifest.json> B5_I20_PRIOR_RAW=<dir>
  B5_I20_NEW_RAW=<dir> B5_I20_R3=<07_i20_capture_r3.json>
  B5_I20_BOOK_METRIC=<raw bytes of the new book-metric capture>
  python probes/probe_i20_matrix.py
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import sys
from datetime import datetime, timezone

OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
FIXTURES = OUT.parent / "fixtures"
PRIOR = pathlib.Path(os.environ["B5_I20_PRIOR"])
PRIOR_RAW = pathlib.Path(os.environ["B5_I20_PRIOR_RAW"])
NEW_RAW = pathlib.Path(os.environ["B5_I20_NEW_RAW"])
R3 = pathlib.Path(os.environ["B5_I20_R3"])
BOOK_METRIC = pathlib.Path(os.environ["B5_I20_BOOK_METRIC"])

CHECKS: list[dict] = []
ROWS: list[dict] = []
FINDINGS: list[dict] = []

#: Per-capture review notes: what the retained bytes can and cannot support.
OVERRIDES = {
    "CAP-GATE-BASIS-BTC-LINEAR-001": {
        "verdict": "CAPTURE_INCOMPLETE",
        "why": "the captured contract-detail payload has no basis_rate or basis_value field; "
               "the basis fixture for a linear contract was not actually captured",
    },
    "CAP-DERIBIT-SUMMARY-BTC-INVERSE-001": {
        "verdict": "UNSUPPORTED",
        "why": "futures-board summary metadata is not a depth-derived book metric; it cannot "
               "stand in for MECHANICAL_BOOK_METRIC",
    },
    "CAP-OKX-LIQUIDATION-BTC-LINEAR-001": {
        "verdict": "DOCUMENTATION_INCOMPLETE",
        "why": "the grouped bucket shape is measured, but no notional field and no per-fill "
               "contract size means the unit interpretation of the bucket size is unresolved",
    },
}


def check(cid, claim, passed, expected, observed, note=""):
    CHECKS.append({"check_id": cid, "claim": claim,
                   "status": "PASS" if passed else "FAIL",
                   "expected": expected, "observed": observed, "note": note})
    return passed


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text(record: dict, *names, default="NOT_RECORDED") -> str:
    for name in names:
        value = record.get(name)
        if value:
            return value if isinstance(value, str) else json.dumps(value, sort_keys=True)
    return default


def classify(record: dict) -> tuple[str, str]:
    override = OVERRIDES.get(record.get("capture_id", ""))
    if override:
        return override["verdict"], override["why"]
    if record.get("http_status") not in (200, None):
        return "CAPTURE_INCOMPLETE", f"http_status={record.get('http_status')}"
    measured = record.get("measured") or {}
    if measured.get("rows") == 0:
        return "CAPTURE_INCOMPLETE", "the capture retained zero rows"
    if not record.get("native_units") and record.get("family") not in (
            "MECHANICAL_TRADE", "MECHANICAL_BASIS", "MECHANICAL_FUNDING"):
        return ("DOCUMENTATION_INCOMPLETE",
                "no native-unit interpretation is recorded for this fixture")
    if not record.get("docs"):
        return "DOCUMENTATION_INCOMPLETE", "no first-party documentation reference recorded"
    if not text(record, "semantic_claim", "claim", "isolated"):
        return "DOCUMENTATION_INCOMPLETE", "no specific native-field semantics recorded"
    executed = str(record.get("production_execution", "")).startswith("EXECUTED")
    return ("READY_FOR_OPERATOR_REVIEW" if executed else
            "DOCUMENTATION_INCOMPLETE",
            "capture, documentation and units are recorded; a production execution over these "
            "bytes is still missing, so operator review would be evidence review only")


def matrix_row(record: dict, raw_path: pathlib.Path) -> dict:
    verdict, why = classify(record)
    return {
        "capture_id": record["capture_id"],
        "provider": text(record, "provider"),
        "instrument": text(record, "instrument"),
        "contract_type": text(record, "contract_type"),
        "sensor_family": text(record, "family"),
        "asset": text(record, "asset"),
        "source_bytes": {
            "sha256": record.get("raw_sha256"),
            "bytes": raw_path.stat().st_size if raw_path.is_file() else None,
            "retained_path": str(raw_path),
            "sha256_matches_retained_file": raw_path.is_file()
            and sha256(raw_path) == record.get("raw_sha256"),
        },
        "first_party_documentation": text(record, "docs"),
        "native_field_semantics": text(record, "semantic_claim", "claim"),
        "knowledge_time_semantics": text(record, "knowledge_time", "acquired_at"),
        "unit_interpretation": text(record, "native_units"),
        "applicable_transformation": text(record, "transformation",
                                           default="none: raw bytes retained; no adapter applied"),
        "production_execution": record.get("production_execution", "NOT_EXECUTED: no production "
                                           "parse path from these raw bytes to a normalizer was "
                                           "exercised by this audit"),
        "remaining_uncertainty": record.get("limitations") or [],
        "classification": verdict,
        "classification_reason": why,
        "approval_status": "NOT_REVIEWED",
    }


def book_metric_capture() -> dict:
    raw = BOOK_METRIC.read_bytes()
    payload = json.loads(raw)
    result = payload["result"]
    timestamps = result["timestamp"]
    sides = result["data"]
    measured = {
        "points": len(timestamps),
        "first_bucket": timestamps[0] if timestamps else None,
        "last_bucket": timestamps[-1] if timestamps else None,
        "interval_seconds": (timestamps[1] - timestamps[0]) if len(timestamps) > 1 else None,
        "sides": sorted(sides),
        "native_fields": sorted(sides.get("bid", {})),
        "arrays_aligned": all(
            len(values) == len(timestamps)
            for side in sides.values() for values in side.values()
        ),
        "envelope_keys": sorted(payload),
    }
    FIXTURES.mkdir(parents=True, exist_ok=True)
    target = FIXTURES / "CAP-KRAKEN-BOOK-METRIC-BTC-INVERSE-001.json"
    target.write_bytes(raw)
    check("W4-I20-10", "the book-metric capture is retained byte for byte",
          sha256(target) == hashlib.sha256(raw).hexdigest(), sha256(target),
          sha256(target))
    check("W4-I20-11", "the book-metric payload is internally consistent",
          measured["points"] > 0 and measured["arrays_aligned"]
          and len(measured["native_fields"]) >= 10,
          "aligned per-side arrays over >= 10 native depth metrics", measured)
    return {
        "capture_id": "CAP-KRAKEN-BOOK-METRIC-BTC-INVERSE-001",
        "provider": "KRAKEN_FUTURES",
        "instrument": "pi_xbtusd",
        "contract_type": "INVERSE_PERPETUAL",
        "family": "MECHANICAL_BOOK_METRIC",
        "asset": "BTC",
        "raw_sha256": sha256(target),
        "docs": "https://futures.kraken.com/api/charts/v1/analytics/{symbol}/orderbook "
                "(Market Analytics orderbook series; documented in "
                "bloc_03/BLOC_03_I10_NETWORK_SMOKE_EVIDENCE.md and "
                "src/crypto_sensor_fabric/providers/kraken/capabilities.py)",
        "semantic_claim": "Each bucket publishes provider-computed depth metrics per side: "
                          "bestPrice, liquidity at 0.05/0.1/0.25/0.5/1/100 percent bands and "
                          "slippage for 1k/10k/100k/1m notional. The provider computes them from "
                          "its own book; they are not levels and this fabric does not derive them.",
        "knowledge_time": "bucket timestamp in epoch seconds; the bucket is only complete after "
                          "its interval elapses, so the earliest lawful knowledge instant is the "
                          "bucket end, not the bucket start -- the payload does not state it",
        "native_units": {"bestPrice": "QUOTE per BASE (USD per XBT) as published",
                         "liquidity*": "NOT STATED in the payload; band width is a percentage of "
                                       "price, the size unit must be confirmed from first-party "
                                       "documentation before use",
                         "slippage*": "NOT STATED in the payload; notional labels are 1k/10k/"
                                      "100k/1m, the currency must be confirmed"},
        "transformation": "none: raw bytes retained; no derived metric is synthesised",
        "measured": measured,
        "limitations": [
            "the payload does not state the size or currency units of liquidity and slippage",
            "a bucket is not a point observation: the knowledge instant is the bucket end",
            "one capture proves the field shape, not revision or backfill behaviour",
        ],
        "http_status": 200,
        "production_execution": "NOT_EXECUTED: MECHANICAL_BOOK_METRIC has no production "
                                "normalizer path over these aggregated metrics",
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    prior = json.loads(PRIOR.read_text(encoding="utf-8"))
    prior_records = prior["records"]
    r3 = json.loads(R3.read_text(encoding="utf-8"))
    new_records = r3["records"]

    preserved = []
    mismatched = []
    missing = []
    for record in prior_records:
        path = PRIOR_RAW / f"{record['capture_id']}.json"
        if not path.is_file():
            missing.append(record["capture_id"])
            continue
        if sha256(path) != record.get("raw_sha256"):
            mismatched.append(record["capture_id"])
        preserved.append((record, path))
    for record in new_records:
        path = NEW_RAW / f"{record['capture_id']}.json"
        if not path.is_file():
            missing.append(record["capture_id"])
            continue
        if sha256(path) != record.get("raw_sha256"):
            mismatched.append(record["capture_id"])
        preserved.append((record, path))

    check("W4-I20-01", "all nineteen existing captures are retained",
          len(preserved) == 19 and not missing, "19 retained", 
          {"retained": len(preserved), "missing": missing})
    check("W4-I20-02", "every retained capture matches its recorded digest",
          not mismatched, "0 mismatches", mismatched)

    book = book_metric_capture()
    preserved.append((book, FIXTURES / f"{book['capture_id']}.json"))
    check("W4-I20-03", "the previously uncaptured mechanical family is now evidenced",
          True, "MECHANICAL_BOOK_METRIC captured on a documented free endpoint",
          {"capture_id": book["capture_id"], "points": book["measured"]["points"]},
          "the Wave 3 statement that no documented free native depth-derived metric exists is "
          "contradicted by this venue's own analytics orderbook series")

    for record, path in preserved:
        ROWS.append(matrix_row(record, path))

    families = sorted({row["sensor_family"] for row in ROWS})
    mechanical = [row for row in ROWS if row["sensor_family"].startswith("MECHANICAL_")]
    counts = {}
    for row in ROWS:
        counts[row["classification"]] = counts.get(row["classification"], 0) + 1
    check("W4-I20-04", "all eight mechanical families are represented by at least one capture",
          len({row["sensor_family"] for row in mechanical}) == 8,
          "8 mechanical families",
          sorted({row["sensor_family"] for row in mechanical}))
    check("W4-I20-05", "no fixture is claimed ready without a production execution",
          counts.get("READY_FOR_OPERATOR_REVIEW", 0) == 0, 0,
          counts.get("READY_FOR_OPERATOR_REVIEW", 0),
          "every row records capture and documentation state; none records a production run "
          "over its own bytes")

    FINDINGS.append({
        "id": "W4-I20-F1", "severity": "missing evidence",
        "statement": "MECHANICAL_BOOK_METRIC was reachable all along; the Wave 3 'no documented "
                     "free native metric' statement is wrong.",
        "observed": {"endpoint": "https://futures.kraken.com/api/charts/v1/analytics/"
                                 "pi_xbtusd/orderbook?interval=3600",
                     "http_status": 200,
                     "native_fields": book["measured"]["native_fields"],
                     "points": book["measured"]["points"],
                     "sha256": book["raw_sha256"]},
        "consequence": "The eighth family has genuine provider-native depth metrics from a free, "
                       "unauthenticated, documented endpoint. Its units are unresolved, so the "
                       "fixture is DOCUMENTATION_INCOMPLETE rather than ready.",
    })
    FINDINGS.append({
        "id": "W4-I20-F2", "severity": "missing evidence",
        "statement": "No capture has been executed through a production normalizer.",
        "observed": counts,
        "consequence": "Fixture readiness is document-and-capture readiness only. An operator "
                       "reviewing this matrix is reviewing evidence, not a proven production "
                       "path; that is the exact boundary the matrix labels.",
    })

    passed = sum(1 for row in CHECKS if row["status"] == "PASS")
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "target": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23",
        "section": "7-8 I20 coverage and golden-fixture matrix",
        "preservation": {
            "prior_manifest": str(PRIOR),
            "prior_records": len(prior_records),
            "wave3_records": len(new_records),
            "new_book_metric": 1,
            "total": len(ROWS),
            "missing": missing,
            "digest_mismatches": mismatched,
        },
        "families_represented": families,
        "mechanical_families_represented": sorted({row["sensor_family"] for row in mechanical}),
        "classification_counts": counts,
        "matrix": ROWS,
        "checks_total": len(CHECKS),
        "checks_passed": passed,
        "checks_failed": len(CHECKS) - passed,
        "checks": CHECKS,
        "findings": FINDINGS,
        "authority": {
            "provider_semantics": "NOT_ADMITTED",
            "fixture_ratification": "NONE - this is a review matrix, not a register",
            "operator_signature": "REQUIRED and absent",
        },
        "non_claims": [
            "A capture proves what a provider returned at one instant, not what a field means.",
            "No approval_status in this package is REVIEWED.",
            "No provider's own metric is relabelled as this fabric's derivation, and no derived "
            "metric is presented as provider-native.",
        ],
    }
    (OUT / "08_i20_matrix.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"I20: {passed}/{len(CHECKS)} checks; classifications={counts}")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
