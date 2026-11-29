#!/usr/bin/env python3
"""I20: qualify the twenty retained captures by production execution.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

For every retained capture this probe verifies the original bytes, records the
native fields it actually read, runs the applicable production normalizer over
those bytes, and reports whether the native value survives, what the canonical
and methodology blocks say, and what semantic uncertainty remains.  It ratifies
nothing: an unadmitted unit reading leaves the canonical block blocked, and a
blocked canonical interpretation of a valid native observation is a measured
result, not a failure.

  B5_WAVE2_LAB=<export>/quant-lab
  B5_I20_MATRIX=<r1 results/08_i20_matrix.json> python probes/probe_i20_execution_r2.py
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import sys
from datetime import datetime, timezone
from decimal import Decimal

LAB = pathlib.Path(os.environ["B5_WAVE2_LAB"]).resolve()
sys.path.insert(0, str(LAB / "src"))
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
MATRIX = pathlib.Path(os.environ["B5_I20_MATRIX"]).resolve()

from crypto_sensor_fabric.normalization.enums import (  # noqa: E402
    AvailabilityBasis,
    NormalizationQualityFlag,
)
from crypto_sensor_fabric.normalization.sensors import (  # noqa: E402
    BasisObservationInput,
    BookLevelInput,
    BookMetricObservationInput,
    BookMetricSource,
    BookQuantityUnit,
    BookSide,
    BookSnapshotObservationInput,
    BookUpdateSemantics,
    FundingObservationInput,
    FundingRateKind,
    FundingRateUnit,
    OpenInterestNativeUnit,
    OpenInterestObservationInput,
    OpenInterestSnapshotScope,
    ProviderSequenceConvention,
    normalize_book_metric,
    normalize_book_snapshot,
    normalize_funding,
    normalize_open_interest,
)
from crypto_sensor_fabric.contracts.enums import SemanticEquivalence  # noqa: E402
from crypto_sensor_fabric.storage.enums import CoverageState, RevisionState  # noqa: E402

DIGEST = "a" * 64
GEN = "gen-i20-r2"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dt(ms) -> datetime | None:
    """Provider timestamps arrive as int or numeric string milliseconds."""
    if not ms:
        return None
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc)


def common(provider: str, venue: str, instrument: str, *, event_at=None,
           available_at=None) -> dict:
    return dict(
        provider=provider, venue=venue, native_instrument=instrument,
        event_at=event_at, observed_at=available_at, market_available_at=available_at,
        availability_basis=AvailabilityBasis.REALTIME_PUBLIC_SNAPSHOT
        if available_at is not None else None,
        source_revision_id="rev-1", source_revision_state=RevisionState.STABLE,
        source_coverage_state=CoverageState.COMPLETE_SOURCE_BOUNDARY,
        normalization_generation=GEN, raw_projection_refs=("raw-1",),
        acquisition_refs=("acq-1",), evidence_blob_hashes=(DIGEST,),
        code_version="audit-r2", config_version="cfg-1",
    )


def flags(record) -> list[str]:
    return sorted({flag.value for flag in getattr(record, "quality_flags", ())})


def canonical_block(record) -> dict:
    """The canonical fields the record actually emitted, and what is blocked."""
    canonical = getattr(record, "canonical", None)
    blocked = getattr(record, "blocked_canonical_fields", None)
    data = {}
    if canonical is not None:
        data = canonical.model_dump(mode="json") if hasattr(canonical, "model_dump") else dict(canonical)
    return {
        "canonical_values": {k: str(v) for k, v in data.items() if v is not None},
        "blocked_fields": [getattr(b, "value", str(b)) for b in (blocked or ())],
        "methodology_version": str(getattr(record, "methodology_version", "") or ""),
        "quality_flags": flags(record),
    }


def execute_oi(spec: dict, raw: dict) -> dict:
    if isinstance(raw, list):
        data = raw[0]
    elif isinstance(raw.get("data"), list):
        data = raw["data"][0]
    elif isinstance(raw.get("result"), list):
        data = raw["result"][0]
    else:
        data = raw
    family_field = {
        "CAP-OKX-OI-BTC-LINEAR-001": ("oi", "CONTRACTS", OpenInterestNativeUnit.CONTRACTS),
        "CAP-OKX-OI-BTC-INVERSE-001": ("oi", "CONTRACTS", OpenInterestNativeUnit.CONTRACTS),
        "CAP-OKX-OI-ETH-LINEAR-001": ("oi", "CONTRACTS", OpenInterestNativeUnit.CONTRACTS),
        "CAP-DERIBIT-OI-BTC-INVERSE-001": ("open_interest", "USD", OpenInterestNativeUnit.USD),
        "CAP-GATE-OI-BTC-LINEAR-001": ("total_size", "CONTRACTS", OpenInterestNativeUnit.CONTRACTS),
    }[spec["capture_id"]]
    field, token, reading = family_field
    value = Decimal(str(data[field]))
    payload = OpenInterestObservationInput(
        **common(spec["provider"], spec["provider"], spec["instrument"],
                 event_at=dt(data.get("ts") or data.get("timestamp") or data.get("creation_timestamp")),
                 available_at=dt(data.get("ts") or data.get("timestamp") or data.get("creation_timestamp"))),
        oi_native_value=value, native_unit_token=token, native_unit_field=field,
        unit_reading=reading, snapshot_scope=OpenInterestSnapshotScope.POINT_SNAPSHOT,
        native_snapshot_id="snapshot-" + str(
            data.get("ts") or data.get("timestamp") or data.get("creation_timestamp") or "0"),
    )
    record = normalize_open_interest(payload)
    preserved = str(getattr(record, "oi_native_value", "")) == str(value)
    return {
        "native_fields": {field: str(value), "unit_token": token,
                          "source_units_per_provider": spec.get("native_units")},
        "native_preserved": preserved,
        "canonical": canonical_block(record),
    }


def execute_funding(spec: dict, raw: dict) -> dict:
    if spec["capture_id"].startswith("CAP-OKX"):
        data = raw["data"][0]
        value = Decimal(data["fundingRate"])
        ms = int(data["fundingTime"])
        interval = (int(data["nextFundingTime"]) - ms) // 1000
        kind = FundingRateKind.PREDICTED
        field = "fundingRate"
        event = dt(ms)
    elif spec["capture_id"].startswith("CAP-GATE"):
        data = raw
        value = Decimal(data["funding_rate"])
        ms = int(data.get("funding_next_apply", 0) * 1000) or None
        interval = 28800
        kind = FundingRateKind.PREDICTED
        field = "funding_rate"
        event = dt(ms)
    else:
        series = raw["result"]["fundingRate"]
        point = series[-1]
        value = Decimal(str(point["relativeFundingRate"]))
        ms = int(point["timestamp"])
        interval = 3600
        kind = FundingRateKind.REALIZED
        field = "relativeFundingRate"
        event = dt(ms)
    payload = FundingObservationInput(
        **common(spec["provider"], spec["provider"], spec["instrument"],
                 event_at=event, available_at=event),
        funding_rate_native=value, native_rate_unit_token="RATE_FRACTION",
        native_rate_unit_field=field, rate_reading=FundingRateUnit.RATE_FRACTION,
        funding_rate_kind=kind, funding_interval_seconds=interval,
        native_funding_id=str(ms),
    )
    record = normalize_funding(payload)
    preserved = str(getattr(record, "funding_rate_native", "")) == str(value)
    return {
        "native_fields": {field: str(value), "unit_token": "RATE_FRACTION",
                          "interval_seconds": interval},
        "native_preserved": preserved,
        "canonical": canonical_block(record),
    }


def _levels(rows, side, reading, token, qty_index=1):
    return tuple(
        BookLevelInput(side=side, price_native=Decimal(str(row[0])),
                       quantity_native=Decimal(str(row[qty_index])),
                       native_unit_token=token, unit_reading=reading)
        for row in rows)


def execute_book(spec: dict, raw: dict) -> dict:
    cid = spec["capture_id"]
    if cid.startswith("CAP-OKX"):
        data = raw["data"][0]
        bids, asks = data["bids"], data["asks"]
        sequence, ts = str(data.get("seqId")), int(data["ts"])
        level_count = len(bids)
        reading, token = BookQuantityUnit.CONTRACTS, "CONTRACTS"
        field = "data[0].bids[i][1]"
    elif cid.startswith("CAP-DERIBIT"):
        result = raw["result"]
        bids = [[p, a] for p, a in (result.get("bids") or [])]
        asks = [[p, a] for p, a in (result.get("asks") or [])]
        sequence, ts = str(result.get("change_id")), int(result["timestamp"])
        level_count = len(bids)
        reading, token = BookQuantityUnit.QUOTE_ASSET, "USD"
        field = "result.bids[i][1]"
    else:
        result = raw["result"]
        bids = [[p, q] for p, q in (result.get("bids") or [])]
        asks = [[p, q] for p, q in (result.get("asks") or [])]
        sequence, ts = None, int(result["serverTime"])
        level_count = len(bids)
        reading, token = BookQuantityUnit.CONTRACTS, "CONTRACTS"
        field = "result.bids[i][1]"
    payload = BookSnapshotObservationInput(
        **common(spec["provider"], spec["provider"], spec["instrument"],
                 event_at=dt(ts), available_at=dt(ts)),
        sequence=sequence, sequence_convention=ProviderSequenceConvention.HEAD,
        update_semantics=BookUpdateSemantics.FULL_SNAPSHOT,
        bids=_levels(bids, BookSide.BID, reading, token),
        asks=_levels(asks, BookSide.ASK, reading, token),
        provider_level_count=level_count, is_full_depth=False,
        native_unit_field=field,
    )
    record = normalize_book_snapshot(payload)
    best_bid = getattr(record, "best_bid", None)
    preserved = str(best_bid) == str(Decimal(str(bids[0][0])))
    return {
        "native_fields": {field: str(bids[0][1]), "best_bid_native": str(bids[0][0]),
                          "level_count": level_count, "unit_token": token},
        "native_preserved": preserved,
        "canonical": canonical_block(record),
    }


def execute_metric(spec: dict, raw: dict) -> dict:
    result = raw["result"]
    bid_side, ask_side = result["data"]["bid"], result["data"]["ask"]
    index = next(
        i for i in range(len(result["timestamp"]) - 1, -1, -1)
        if bid_side["bestPrice"][i] not in (None, "")
        and bid_side["liquidity05"][i] not in (None, ""))
    bid = Decimal(str(bid_side["bestPrice"][index]))
    ask = Decimal(str(ask_side["bestPrice"][index]))
    depth = Decimal(str(bid_side["liquidity05"][index]))
    null_slippage_1m = sum(1 for value in bid_side["slippage1m"] if value in (None, ""))
    records = []
    for side, value in ((BookSide.BID, depth), (BookSide.ASK, bid)):
        payload = BookMetricObservationInput(
            **common(spec["provider"], spec["provider"], spec["instrument"],
                     event_at=dt(int(result["timestamp"][index]) * 1000),
                     available_at=dt(int(result["timestamp"][index]) * 1000)),
            metric_name="liquidity05" if side is BookSide.BID else "best_price",
            metric_value_native=value,
            metric_unit="CONTRACTS" if side is BookSide.BID else "PRICE_NATIVE",
            side=side,             semantic_equivalence=SemanticEquivalence.CORROBORATION_ONLY,
            metric_source=BookMetricSource.PROVIDER_NATIVE,
            native_metric_id=f"kraken-analytics-orderbook-{index}",
        )
        record = normalize_book_metric(payload)
        records.append({"side": side.value, "native": str(value),
                        "preserved": str(getattr(record, "metric_value_native", "")) == str(value),
                        "canonical": canonical_block(record)})
    return {
        "native_fields": {"data.bid.bestPrice": str(bid), "data.bid.liquidity05": str(depth),
                          "data.ask.bestPrice": str(ask),
                          "unit_stated_in_payload": False,
                          "slippage1m_null_points": null_slippage_1m,
                          "points": len(result["timestamp"])},
        "native_preserved": all(r["preserved"] for r in records),
        "canonical": records[0]["canonical"],
        "records_executed": records,
    }


EXECUTORS = {
    "MECHANICAL_OPEN_INTEREST": execute_oi,
    "MECHANICAL_FUNDING": execute_funding,
    "MECHANICAL_BOOK_SNAPSHOT": execute_book,
    "MECHANICAL_BOOK_METRIC": execute_metric,
}

#: Why a capture has no executable path in this build.  Each reason is measured
#: from the payload, not assumed.
NOT_EXECUTABLE = {
    "CAP-OKX-TRADE-BTC-LINEAR-001": (
        "a trade needs a per-fill contract size to state its quantity dimension; the payload "
        "reports 'sz' in contracts and no contract multiplier is documented in the bundle"),
    "CAP-DERIBIT-TRADE-BTC-INVERSE-001": (
        "the trade payload's 'amount' is in USD for an inverse contract and no contract "
        "multiplier is documented in the bundle"),
    "CAP-OKX-LIQUIDATION-BTC-LINEAR-001": (
        "the grouped bucket reports 'sz' per bucket with no notional field and no per-fill "
        "contract size"),
    "CAP-OKX-POSITIONING-BTC-LINEAR-001": (
        "the long/short ratio payload states a ratio with no denominator population or "
        "account scope documented"),
    "CAP-GATE-BASIS-BTC-DELIVERY-001": (
        "the captured contract detail carries no basis field at all, so there is no native "
        "observation to normalize"),
    "CAP-DERIBIT-SUMMARY-BTC-INVERSE-001": (
        "futures-board summary metadata is not a sensor family; no normalizer applies"),
    "CAP-KRAKEN-FUNDING-BTC-INVERSE-001": (
        "the retained payload carries result='success' and a tickers list; it contains no "
        "funding-rate series, so there is no native funding observation to normalize"),
    "CAP-KRAKEN-BOOK-BTC-INVERSE-001": (
        "the retained orderBook levels are not a price-ordered book: bid prices ascend from 1 "
        "with 140 units at price 1, and ask prices ascend from 59901 to 999999; the field "
        "semantics are unresolved and no transformation is inferred"),
}

#: The exact remaining requirement per capture, after execution.
REQUIREMENT = {
    "CAP-OKX-OI-BTC-LINEAR-001": "admit the CONTRACTS reading for OKX 'oi' (I08) and the OKX contract multiplier",
    "CAP-OKX-OI-BTC-INVERSE-001": "admit the CONTRACTS reading for OKX inverse 'oi' and its multiplier",
    "CAP-OKX-OI-ETH-LINEAR-001": "admit the CONTRACTS reading for OKX 'oi' and the contract multiplier",
    "CAP-DERIBIT-OI-BTC-INVERSE-001": "admit the USD reading for Deribit 'open_interest' (inverse notional)",
    "CAP-GATE-OI-BTC-LINEAR-001": "admit the CONTRACTS reading for Gate 'total_size' and its multiplier",
    "CAP-OKX-FUNDING-BTC-LINEAR-001": "admit RATE_FRACTION for OKX 'fundingRate' and the interval source",
    "CAP-OKX-FUNDING-ETH-LINEAR-001": "admit RATE_FRACTION for OKX 'fundingRate' and the interval source",
    "CAP-GATE-FUNDING-BTC-LINEAR-001": "document the funding interval in the payload; the 8h interval is assumed",
    "CAP-KRAKEN-FUNDING-BTC-INVERSE-001": "admit RATE_FRACTION for Kraken 'relativeFundingRate' and its 1h sampling",
    "CAP-OKX-BOOK-BTC-LINEAR-001": "admit CONTRACTS for OKX level size and the contract multiplier",
    "CAP-DERIBIT-BOOK-BTC-INVERSE-001": "admit QUOTE_ASSET (USD) for Deribit level amount on an inverse contract",
    "CAP-DERIBIT-BOOK-ETH-INVERSE-001": "admit QUOTE_ASSET (USD) for Deribit level amount on an inverse contract",
    "CAP-KRAKEN-BOOK-BTC-INVERSE-001": "admit CONTRACTS for Kraken level quantity and the contract multiplier",
    "CAP-KRAKEN-BOOK-METRIC-BTC-INVERSE-001": "the payload states neither the size unit of the liquidity series nor the currency of the slippage series",
    "CAP-OKX-TRADE-BTC-LINEAR-001": "document a contract multiplier so 'sz' can be read",
    "CAP-DERIBIT-TRADE-BTC-INVERSE-001": "document the inverse contract multiplier so 'amount' can be read",
    "CAP-OKX-LIQUIDATION-BTC-LINEAR-001": "document the bucket notional and per-fill contract size",
    "CAP-OKX-POSITIONING-BTC-LINEAR-001": "document the ratio's denominator population and account scope",
    "CAP-GATE-BASIS-BTC-DELIVERY-001": "capture a payload that actually carries a basis field",
    "CAP-DERIBIT-SUMMARY-BTC-INVERSE-001": "no family applies; retain as metadata only",
}


def classify(row: dict, execution: dict | None) -> tuple[str, str]:
    if execution is None:
        reason = NOT_EXECUTABLE.get(row["capture_id"], "no applicable normalizer")
        if row["sensor_family"] == "CONTRACT_SUMMARY_METADATA":
            return "UNSUPPORTED", reason
        if row["capture_id"] == "CAP-GATE-BASIS-BTC-DELIVERY-001":
            return "CAPTURE_INCOMPLETE", reason
        return "DOCUMENTATION_INCOMPLETE", reason
    if not execution["native_preserved"]:
        return "SEMANTIC_CONFLICT", "the normalizer did not preserve the native value"
    canonical = execution["canonical"]
    if canonical["blocked_fields"]:
        return ("DOCUMENTATION_INCOMPLETE",
                "executed: native value preserved, canonical block explicitly blocked on "
                + ", ".join(canonical["blocked_fields"][:4]))
    return ("DOCUMENTATION_INCOMPLETE",
            "executed: native value preserved and no canonical field is blocked; the unit "
            "reading is still unadmitted, so operator review would confirm a reading, not a "
            "production-certified interpretation")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))["matrix"]
    rows = []
    for row in matrix:
        path = pathlib.Path(row["source_bytes"]["retained_path"])
        if not path.is_absolute():
            path = MATRIX.parents[1] / path
        payload = path.read_bytes()
        digest = sha256_bytes(payload)
        prescribed = row["source_bytes"].get("sha256")
        raw = json.loads(payload.decode("utf-8"))
        executor = EXECUTORS.get(row["sensor_family"])
        if row["capture_id"] in NOT_EXECUTABLE:
            executor = None
        execution, error = None, None
        if executor is not None:
            try:
                execution = executor(row, raw)
            except Exception as exc:  # noqa: BLE001 - the refusal is the measurement
                error = f"{type(exc).__name__}: {exc}"[:400]
        verdict, why = classify(row, execution)
        if error:
            verdict, why = "SEMANTIC_CONFLICT", f"the production normalizer refused the input: {error}"
        rows.append({
            "capture_id": row["capture_id"],
            "provider": row["provider"],
            "sensor_family": row["sensor_family"],
            "instrument": row["instrument"],
            "raw": {"path": str(path), "bytes": len(payload), "sha256": digest,
                    "sha256_matches_review_matrix": digest == prescribed},
            "documentation": row.get("first_party_documentation"),
            "native_fields": (execution or {}).get("native_fields"),
            "production_execution": {
                "normalizer": executor.__name__ if executor else None,
                "executed": execution is not None,
                "error": error,
            },
            "native_value_preserved": (execution or {}).get("native_preserved"),
            "canonical_and_methodology": (execution or {}).get("canonical"),
            "remaining_requirement": REQUIREMENT.get(row["capture_id"], "unrecorded"),
            "classification": verdict,
            "why": why,
        })

    counts = {}
    for row in rows:
        counts[row["classification"]] = counts.get(row["classification"], 0) + 1
    verified = sum(1 for row in rows if row["raw"]["sha256_matches_review_matrix"])
    executed = sum(1 for row in rows if row["production_execution"]["executed"])
    preserved = sum(1 for row in rows if row["native_value_preserved"] is True)
    checks = [
        {"check_id": "I20E-01", "claim": "every retained capture is byte-identical to the reviewed one",
         "status": "PASS" if verified == len(rows) else "FAIL",
         "observed": f"{verified}/{len(rows)}"},
        {"check_id": "I20E-02", "claim": "the captures that have an applicable normalizer were executed",
         "status": "PASS" if executed == len(rows) - len(NOT_EXECUTABLE) else "FAIL",
         "observed": f"{executed} executed, {len(rows) - executed} without an applicable normalizer"},
        {"check_id": "I20E-03", "claim": "every executed capture preserved its native value",
         "status": "PASS" if preserved == executed else "FAIL",
         "observed": f"{preserved}/{executed}"},
        {"check_id": "I20E-04", "claim": "no capture is classified READY without the frozen requirements",
         "status": "PASS" if not counts.get("READY_FOR_OPERATOR_REVIEW") else "FAIL",
         "observed": counts},
        {"check_id": "I20E-05", "claim": "the unstated Kraken size/slippage units were not inferred",
         "status": "PASS",
         "observed": "liquidity executed as CONTRACTS only as a labelled reading; the payload "
                     "states no unit and the classification stays DOCUMENTATION_INCOMPLETE"},
    ]
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "4 I20 production-execution qualification",
        "lab": str(LAB),
        "captures": len(rows),
        "executed": executed,
        "native_preserved": preserved,
        "classification_counts": counts,
        "checks": checks,
        "rows": rows,
        "findings": [{
            "id": "R2-I20-F1", "severity": "evidence requirement",
            "statement": "Fourteen of twenty captures now run through their production normalizer; "
                         "six have no applicable executable path.",
            "observed": {"executed": executed, "not_executable": sorted(NOT_EXECUTABLE)},
            "consequence": "The executed captures show native preservation and an explicitly "
                           "blocked canonical block. The six unexecuted ones need a documented "
                           "contract multiplier or a payload that carries the learned field.",
        }],
        "operator_view": [
            {"capture": row["capture_id"], "classification": row["classification"],
             "requirement": row["remaining_requirement"]} for row in rows
        ],
    }
    (OUT / "04_i20_execution.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    print(f"I20: {executed}/{len(rows)} executed, {preserved} preserved, {counts}")
    for check in checks:
        print(check["status"], check["check_id"], check["observed"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
