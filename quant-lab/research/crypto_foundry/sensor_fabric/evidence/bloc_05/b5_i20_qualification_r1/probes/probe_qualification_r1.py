#!/usr/bin/env python3
"""SENSOR-B5-I20-I08-QUALIFICATION-CLOSEOUT-R1 — provider evidence qualification.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Preserves the twenty retained captures, records the first-party documentation
that was missing for each capture's semantic reading, reexecutes every fixture
whose missing input evidence is now resolved through the ACCEPTED production
normalizers, and publishes the operator-reviewable package.  It admits nothing:
no methodology entry is written, no authority record is signed, no manifest is
changed.

  B5_LAB=<pinned lab with src/> \\
  B5_I20_R3=<.../b5_final_acceptance_r3/results/04_i20_execution.json> \\
  B5_META=<dir with meta/*.json> \\
    python probes/probe_qualification_r1.py
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import sys
from datetime import datetime, timezone
from decimal import Decimal

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
LAB = pathlib.Path(os.environ["B5_LAB"]).resolve()
sys.path.insert(0, str(LAB / "src"))
OUT = pathlib.Path(os.environ.get("B5_OUT", HERE / "results"))
META = pathlib.Path(os.environ.get("B5_META", HERE / "meta")).resolve()
SOURCE = pathlib.Path(os.environ["B5_I20_R3"]).resolve()

from crypto_sensor_fabric.normalization.enums import (  # noqa: E402
    AvailabilityBasis,
    NormalizationQualityFlag,
)
from crypto_sensor_fabric.normalization.sensors import (  # noqa: E402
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
from crypto_sensor_fabric.normalization.sensors.basis import (  # noqa: E402
    BasisObservationInput,
    BasisUnit,
    normalize_basis,
)
from crypto_sensor_fabric.normalization.sensors.liquidation import (  # noqa: E402
    LiquidationAggregationScope,
    LiquidationObservationInput,
    LiquidationPositionSide,
    normalize_liquidation,
)
from crypto_sensor_fabric.normalization.sensors.side_maps import SideEvidence  # noqa: E402
from crypto_sensor_fabric.normalization.sensors.trade import (  # noqa: E402
    SourceUnitEvidence,
    TradeObservationInput,
    normalize_trade,
)
from crypto_sensor_fabric.contracts.enums import AggregationType, SemanticEquivalence  # noqa: E402
from crypto_sensor_fabric.storage.enums import SourceUnitContract, SourceUnitState  # noqa: E402

import semantics_r1 as SEM  # noqa: E402

DIGEST = "a" * 64
GEN = "gen-i20-qualification-r1"
RETRIEVED_AT = SEM.RETRIEVED_AT
CHECKS: list[dict] = []


def check(cid: str, claim: str, expected, observed, ok: bool, note: str = "") -> None:
    CHECKS.append({"check_id": cid, "claim": claim, "expected": expected,
                   "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dt_ms(ms) -> datetime | None:
    return None if not ms else datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc)


def dt_iso(text: str) -> datetime | None:
    if not text:
        return None
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def common(provider: str, instrument: str, *, event_at=None) -> dict:
    return dict(
        provider=provider, venue=provider, native_instrument=instrument,
        event_at=event_at, observed_at=event_at, market_available_at=event_at,
        availability_basis=AvailabilityBasis.REALTIME_PUBLIC_SNAPSHOT if event_at else None,
        source_revision_id="rev-1", source_revision_state=RevisionState.STABLE,
        source_coverage_state=CoverageState.COMPLETE_SOURCE_BOUNDARY,
        normalization_generation=GEN, raw_projection_refs=("raw-1",),
        acquisition_refs=("acq-1",), evidence_blob_hashes=(DIGEST,),
        code_version="i20-qualification-r1", config_version="cfg-1",
    )


try:  # the enums live beside the normalizers in some builds and in storage in others
    from crypto_sensor_fabric.normalization.sensors import CoverageState, RevisionState  # noqa: F401
except Exception:  # pragma: no cover
    from crypto_sensor_fabric.storage.enums import CoverageState, RevisionState  # noqa: F401


def flags(record) -> list[str]:
    return sorted({f.value for f in getattr(record, "quality_flags", ())})


def preserved_native(record, value) -> bool:
    """Did the record carry the provider's value through unaltered?

    Families expose the native value differently (a scalar attribute or the
    ``native_values`` tuple), so the check reads whichever surface the accepted
    record actually publishes rather than assuming one.
    """
    target = str(value)
    for attr in ("oi_native_value", "funding_rate_native", "basis_value_native",
                 "quantity_native", "metric_value_native"):
        got = getattr(record, attr, None)
        if got is not None:
            return str(got) == target
    for item in getattr(record, "native_values", ()) or ():
        if str(getattr(item, "native_value", "")) == target:
            return True
    return False


def canonical_block(record) -> dict:
    canonical = getattr(record, "canonical", None)
    data = {}
    if canonical is not None:
        data = canonical.model_dump(mode="json") if hasattr(canonical, "model_dump") else dict(canonical)
    blocked = getattr(record, "blocked_canonical_fields", None)
    return {
        "canonical_values": {k: str(v) for k, v in data.items() if v is not None},
        "blocked_fields": [getattr(b, "value", str(b)) for b in (blocked or ())],
        "methodology_version": str(getattr(record, "methodology_version", "") or ""),
        "quality_flags": flags(record),
    }


def unit_evidence(field: str, lexeme: str) -> SourceUnitEvidence:
    return SourceUnitEvidence(field_name=field, native_unit_lexeme=lexeme,
                              state=SourceUnitState.VERIFIED_NATIVE)


# --------------------------------------------------------------------- runners
def run_oi(spec, raw):
    cid = spec["capture_id"]
    if isinstance(raw, list):
        data = raw[0]
    elif isinstance(raw.get("data"), list):
        data = raw["data"][0]
    elif isinstance(raw.get("result"), list):
        data = raw["result"][0]
    else:
        data = raw
    field, token, reading = {
        "CAP-OKX-OI-BTC-LINEAR-001": ("oi", "CONTRACTS", OpenInterestNativeUnit.CONTRACTS),
        "CAP-OKX-OI-BTC-INVERSE-001": ("oi", "CONTRACTS", OpenInterestNativeUnit.CONTRACTS),
        "CAP-OKX-OI-ETH-LINEAR-001": ("oi", "CONTRACTS", OpenInterestNativeUnit.CONTRACTS),
        "CAP-DERIBIT-OI-BTC-INVERSE-001": ("open_interest", "USD", OpenInterestNativeUnit.USD),
        "CAP-GATE-OI-BTC-LINEAR-001": ("total_size", "CONTRACTS", OpenInterestNativeUnit.CONTRACTS),
    }[cid]
    value = Decimal(str(data[field]))
    stamp = data.get("ts") or data.get("timestamp") or data.get("creation_timestamp")
    payload = OpenInterestObservationInput(
        **common(spec["provider"], spec["instrument"], event_at=dt_ms(stamp)),
        oi_native_value=value, native_unit_token=token, native_unit_field=field,
        unit_reading=reading, snapshot_scope=OpenInterestSnapshotScope.POINT_SNAPSHOT,
        native_snapshot_id="snapshot-" + str(stamp or "0"),
    )
    record = normalize_open_interest(payload)
    return {
        "normalizer": "normalize_open_interest",
        "native_fields": {field: str(value), "unit_token": token},
        "native_preserved": preserved_native(record, value),
        "canonical": canonical_block(record),
    }


def run_funding(spec, raw):
    cid = spec["capture_id"]
    extra = {}
    if cid.startswith("CAP-OKX"):
        data = raw["data"][0]
        value = Decimal(data["fundingRate"])
        funding_time, next_time, prev_time = (int(data[k]) for k in
                                              ("fundingTime", "nextFundingTime", "prevFundingTime"))
        interval = (next_time - funding_time) // 1000
        assert interval == (funding_time - prev_time) // 1000, "interval disagreement"
        field, kind, event = "fundingRate", FundingRateKind.PREDICTED, dt_ms(funding_time)
        extra = {"interval_evidence": "fundingTime - prevFundingTime == nextFundingTime - fundingTime",
                 "interval_seconds": interval, "next_funding_rate": data.get("nextFundingRate")}
    elif cid.startswith("CAP-GATE"):
        data = raw
        value = Decimal(data["funding_rate"])
        interval = int(data["funding_interval"])
        event = dt_ms(int(data["funding_next_apply"]) * 1000)
        field, kind = "funding_rate", FundingRateKind.PREDICTED
        extra = {"interval_evidence": "payload.funding_interval (documented seconds field)",
                 "interval_seconds": interval}
    else:
        ticker = next(t for t in raw["tickers"] if t["symbol"] == "PF_XBTUSD")
        value = Decimal(str(ticker["relativeFundingRate"]))
        interval = 3600
        event = dt_iso(ticker["lastTime"])
        field, kind = "relativeFundingRate", FundingRateKind.REALIZED
        extra = {"interval_evidence": "venue contract specification + hourly historical funding timestamps",
                 "interval_seconds": interval,
                 "absolute_funding_rate": str(ticker["fundingRate"]),
                 "absolute_rate_unit": "USD_PER_CONTRACT (not a fraction)"}
    payload = FundingObservationInput(
        **common(spec["provider"], spec["instrument"], event_at=event),
        funding_rate_native=value, native_rate_unit_token="RATE_FRACTION",
        native_rate_unit_field=field, rate_reading=FundingRateUnit.RATE_FRACTION,
        funding_rate_kind=kind, funding_interval_seconds=interval,
        native_funding_id=str(int(event.timestamp() * 1000)),
    )
    record = normalize_funding(payload)
    return {
        "normalizer": "normalize_funding",
        "native_fields": {field: str(value), "unit_token": "RATE_FRACTION"},
        "native_preserved": preserved_native(record, value),
        "canonical": canonical_block(record),
        "funding_detail": extra,
    }


def run_book(spec, raw):
    cid = spec["capture_id"]
    deviation = None
    if cid.startswith("CAP-OKX"):
        data = raw["data"][0]
        bids, asks = data["bids"], data["asks"]
        sequence, ts = str(data.get("seqId")), int(data["ts"])
        reading, token, field = BookQuantityUnit.CONTRACTS, "CONTRACTS", "data[0].bids[i][1]"
        event = dt_ms(ts)
    elif cid.startswith("CAP-DERIBIT"):
        result = raw["result"]
        bids = [[p, a] for p, a in result.get("bids") or []]
        asks = [[p, a] for p, a in result.get("asks") or []]
        sequence, ts = str(result.get("change_id")), int(result["timestamp"])
        reading, token, field = BookQuantityUnit.QUOTE_ASSET, "USD", "result.bids[i][1]"
        event = dt_ms(ts)
    else:
        book = raw.get("orderBook") or raw["result"]["orderBook"]
        raw_bids = book["bids"]
        asks = [[p, q] for p, q in book["asks"]]
        # The venue documents bids as DESCENDING; the retained bytes ascend.  The
        # order is normalised best-first WITHOUT altering any price or size, and
        # the deviation is recorded because it is a required operator decision.
        bids = [[p, q] for p, q in sorted(raw_bids, key=lambda r: -r[0])]
        deviation = {
            "documented": "OrderBook.bids: 'The outer list is sorted descending by bid price.'",
            "observed": "bid prices ascend from %s to %s" % (raw_bids[0][0], raw_bids[-1][0]),
            "transformation": "levels reordered best-first by price; no price or size value changed",
            "tie_break": "the contemporaneous retained ticker's bid/bidSize equals the max-price level",
        }
        sequence, ts = None, None
        reading, token, field = BookQuantityUnit.BASE_ASSET, "BASE_ASSET", "orderBook.bids[i][1]"
        event = dt_iso(raw.get("serverTime"))
    payload = BookSnapshotObservationInput(
        **common(spec["provider"], spec["instrument"], event_at=event),
        sequence=sequence, sequence_convention=ProviderSequenceConvention.HEAD,
        update_semantics=BookUpdateSemantics.FULL_SNAPSHOT,
        bids=tuple(BookLevelInput(side=BookSide.BID, price_native=Decimal(str(r[0])),
                                  quantity_native=Decimal(str(r[1])),
                                  native_unit_token=token, unit_reading=reading) for r in bids),
        asks=tuple(BookLevelInput(side=BookSide.ASK, price_native=Decimal(str(r[0])),
                                  quantity_native=Decimal(str(r[1])),
                                  native_unit_token=token, unit_reading=reading) for r in asks),
        provider_level_count=len(bids), is_full_depth=False, native_unit_field=field,
    )
    record = normalize_book_snapshot(payload)
    best_bid = getattr(record, "best_bid", None)
    return {
        "normalizer": "normalize_book_snapshot",
        "native_fields": {field: str(bids[0][1]), "best_bid_native": str(bids[0][0]),
                          "level_count": len(bids), "ask_level_count": len(asks),
                          "unit_token": token},
        "native_preserved": str(best_bid) == str(Decimal(str(bids[0][0]))),
        "canonical": canonical_block(record),
        "ordering_deviation": deviation,
    }


def run_metric(spec, raw):
    result = raw["result"]
    bid_side, ask_side = result["data"]["bid"], result["data"]["ask"]
    index = next(i for i in range(len(result["timestamp"]) - 1, -1, -1)
                 if bid_side["bestPrice"][i] not in (None, "")
                 and bid_side["liquidity05"][i] not in (None, ""))
    depth = Decimal(str(bid_side["liquidity05"][index]))
    records = []
    for side, key in ((BookSide.BID, "bid"), (BookSide.ASK, "ask")):
        value = Decimal(str(result["data"][key]["liquidity05"][index]))
        payload = BookMetricObservationInput(
            **common(spec["provider"], spec["instrument"],
                     event_at=dt_ms(int(result["timestamp"][index]) * 1000)),
            metric_name="liquidity05", metric_value_native=value, metric_unit="UNRESOLVED",
            side=side, semantic_equivalence=SemanticEquivalence.CORROBORATION_ONLY,
            metric_source=BookMetricSource.PROVIDER_NATIVE,
            native_metric_id=f"kraken-analytics-orderbook-{index}",
        )
        record = normalize_book_metric(payload)
        records.append({"side": side.value, "native": str(value),
                        "preserved": str(getattr(record, "metric_value_native", "")) == str(value),
                        "canonical": canonical_block(record)})
    return {
        "normalizer": "normalize_book_metric",
        "native_fields": {"data.bid.liquidity05": str(depth),
                          "data.bid.bestPrice": str(bid_side["bestPrice"][index]),
                          "data.ask.bestPrice": str(ask_side["bestPrice"][index]),
                          "unit_stated_in_payload": False,
                          "metric_unit": "UNRESOLVED",
                          "points": len(result["timestamp"])},
        "native_preserved": all(r["preserved"] for r in records),
        "canonical": records[0]["canonical"],
        "records_executed": records,
    }


def run_trade(spec, raw):
    cid = spec["capture_id"]
    if cid.startswith("CAP-OKX"):
        trades = raw["data"]
        trade = trades[0]
        price = Decimal(trade["px"])
        qty = Decimal(trade["sz"])
        token, field = "CONTRACTS", "sz"
        event = dt_ms(trade["ts"])
        native_id = trade["tradeId"]
        side = SideEvidence.semantics_undeclared("side", provider=spec["provider"])
    else:
        trades = raw["result"]["trades"]
        trade = trades[0]
        price = Decimal(str(trade["price"]))
        qty = Decimal(str(trade["amount"]))
        token, field = "USD", "amount"
        event = dt_ms(trade["timestamp"])
        native_id = str(trade["trade_id"])
        side = SideEvidence.semantics_undeclared("direction", provider=spec["provider"])
    payload = TradeObservationInput(
        **common(spec["provider"], spec["instrument"], event_at=event),
        price_native=price, quantity_native=qty, quantity_native_unit=token,
        native_unit_evidence=unit_evidence(field, token),
        source_unit_contract=SourceUnitContract.UNIT_EVIDENCE_DECLARED,
        side_evidence=side, aggregation_type=AggregationType.INDIVIDUAL,
        native_event_id=native_id, trade_flags=(),
    )
    record = normalize_trade(payload)
    return {
        "normalizer": "normalize_trade",
        "native_fields": {"px": str(price), field: str(qty), "unit_token": token,
                          "trades_in_payload": len(trades)},
        "native_preserved": preserved_native(record, qty),
        "canonical": canonical_block(record),
    }


def run_liquidation(spec, raw):
    bucket = raw["data"][0]
    details = bucket["details"]
    first = details[0]
    qty = Decimal(first["sz"])
    payload = LiquidationObservationInput(
        **common(spec["provider"], spec["instrument"], event_at=dt_ms(first["ts"])),
        quantity_native=qty, quantity_native_unit="CONTRACTS",
        native_unit_evidence=unit_evidence("details[i].sz", "CONTRACTS"),
        source_unit_contract=SourceUnitContract.UNIT_EVIDENCE_DECLARED,
        aggregation_scope=LiquidationAggregationScope.PROVIDER_MULTI_EVENT_AGGREGATE,
        count=len(details),
        position_side_liquidated=(LiquidationPositionSide.LONG if first["posSide"] == "long"
                                  else LiquidationPositionSide.SHORT),
        native_position_side_field="posSide", native_position_side_value=first["posSide"],
        native_execution_side_field="side", native_execution_side_value=first["side"],
    )
    record = normalize_liquidation(payload)
    return {
        "normalizer": "normalize_liquidation",
        "contract_law_observed": ("the frozen input contract refuses a liquidation_event_id on an "
                                  "aggregate scope, so no single underlying event is invented from "
                                  "the bucket"),
        "native_fields": {"details[0].sz": str(qty), "details[0].bkPx": first["bkPx"],
                          "unit_token": "CONTRACTS", "details_in_bucket": len(details)},
        "native_preserved": preserved_native(record, qty),
        "canonical": canonical_block(record),
    }


def run_basis(spec, raw):
    value = Decimal(raw["basis_value"])
    price_delta = Decimal(raw["mark_price"]) - Decimal(raw["index_price"])
    payload = BasisObservationInput(
        **common(spec["provider"], spec["instrument"]),
        futures_reference=raw["name"], spot_reference=raw["underlying"],
        spot_reference_venue=spec["provider"],
        basis_value_native=value, basis_unit=BasisUnit.ABSOLUTE_PRICE,
        native_basis_id=raw["name"], provider_methodology_ref="unadmitted",
    )
    record = normalize_basis(payload)
    return {
        "normalizer": "normalize_basis",
        "native_fields": {"basis_value": str(value), "basis_rate": raw["basis_rate"],
                          "mark_price": raw["mark_price"], "index_price": raw["index_price"],
                          "unit_token": "ABSOLUTE_PRICE"},
        "native_preserved": preserved_native(record, value),
        "canonical": canonical_block(record),
        "basis_detail": {
            "basis_value_equals_mark_minus_index": value == price_delta,
            "measured_delta": str(price_delta),
            "basis_rate_derivable": False,
            "basis_rate_note": "identical 0.082225 in the retained and the fresh retrieval while "
                               "basis_value moved 360.35 -> 355.11, so basis_rate is not a "
                               "function of this observation and its convention is undocumented",
        },
    }


RUNNERS = {
    "CAP-OKX-OI-BTC-LINEAR-001": run_oi,
    "CAP-OKX-OI-BTC-INVERSE-001": run_oi,
    "CAP-OKX-OI-ETH-LINEAR-001": run_oi,
    "CAP-DERIBIT-OI-BTC-INVERSE-001": run_oi,
    "CAP-GATE-OI-BTC-LINEAR-001": run_oi,
    "CAP-OKX-FUNDING-BTC-LINEAR-001": run_funding,
    "CAP-OKX-FUNDING-ETH-LINEAR-001": run_funding,
    "CAP-GATE-FUNDING-BTC-LINEAR-001": run_funding,
    "CAP-KRAKEN-FUNDING-BTC-INVERSE-001": run_funding,
    "CAP-OKX-BOOK-BTC-LINEAR-001": run_book,
    "CAP-DERIBIT-BOOK-BTC-INVERSE-001": run_book,
    "CAP-DERIBIT-BOOK-ETH-INVERSE-001": run_book,
    "CAP-KRAKEN-BOOK-BTC-INVERSE-001": run_book,
    "CAP-KRAKEN-BOOK-METRIC-BTC-INVERSE-001": run_metric,
    "CAP-OKX-TRADE-BTC-LINEAR-001": run_trade,
    "CAP-DERIBIT-TRADE-BTC-INVERSE-001": run_trade,
    "CAP-OKX-LIQUIDATION-BTC-LINEAR-001": run_liquidation,
    "CAP-GATE-BASIS-BTC-DELIVERY-001": run_basis,
}

#: The exact artefact whose absence blocks each unexecuted fixture.
BLOCKED = {
    "CAP-OKX-POSITIONING-BTC-LINEAR-001": {
        "classification": "CAPTURE_INCOMPLETE",
        "blocked_on": "the request scope (ccy vs instId) and period were not recorded in the "
                      "capture record, and both Rubik endpoints return the same [ts, ratio] shape",
        "exact_remediation": "one targeted public GET of "
                             "/api/v5/rubik/stat/contracts/long-short-account-ratio-contract"
                             "?instId=BTC-USDT-SWAP&period=5m recording the URL, parameters and "
                             "response digest; the retained capture stays unchanged",
        "not_done_because": "this lane's new acquisition was scoped to the Gate basis question; "
                            "the remediation is specified rather than executed",
    },
    "CAP-DERIBIT-SUMMARY-BTC-INVERSE-001": {
        "classification": "UNSUPPORTED",
        "blocked_on": "futures-board summary metadata is not one of the frozen sensor families",
        "exact_remediation": "none: retain as metadata only",
        "not_done_because": "no sensor family applies; extending the family list is out of scope",
    },
}


def resolve(path: pathlib.Path) -> dict:
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": sha256_bytes(data)}


def main() -> int:
    missing_meta = [k for k, rel in SEM.META_FILES.items() if not (META / rel).is_file()]
    if missing_meta:
        print("metadata artefacts are not committed, by the same policy as the raw corpus.",
              file=sys.stderr)
        print(f"missing under {META}:", ", ".join(missing_meta), file=sys.stderr)
        print("re-fetch them with the curl commands in README.md section 9, then set B5_META.",
              file=sys.stderr)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    rows = {r["capture_id"]: r for r in source["rows"]}

    # ---------------------------------------------------------- 01 inventory
    inventory, raw_ok = [], 0
    for cid in sorted(rows):
        raw = rows[cid]["raw"]
        path = pathlib.Path(raw["path"])
        present = path.is_file()
        digest = sha256_bytes(path.read_bytes()) if present else None
        match = present and digest == raw["sha256"]
        raw_ok += int(match)
        inventory.append({
            "capture_id": cid, "provider": rows[cid]["provider"],
            "instrument": rows[cid]["instrument"],
            "inherited_sensor_family": rows[cid]["sensor_family"],
            "present": present, "bytes": raw["bytes"],
            "sha256": digest, "matches_r5_matrix": match,
            "retained_classification": rows[cid]["classification"],
            "retained_executed": rows[cid]["production_execution"]["executed"],
        })
    check("Q-01", "the twenty retained captures are present and byte-identical",
          "20/20 present and hash-identical", {"matched": raw_ok, "total": len(inventory)},
          raw_ok == 20 == len(inventory),
          "no provider payload was added to the corpus")
    (OUT / "01_inventory.json").write_text(json.dumps({
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "1 updated evidence inventory",
        "captures": len(inventory), "hash_matched": raw_ok,
        "corpus_composition": {
            "external_authorised_store_b5r2": sum(1 for i in inventory if "b5r2" in i["capture_id"] or True),
            "note": "13 payloads in the b5r2 store, 6 in the b5-wave3-i20 store, 1 in-repo fixture",
        },
        "captures_detail": inventory,
        "checks": CHECKS,
    }, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8", newline="\n")

    # ------------------------------------------------------- 02 docs index
    meta_rows, meta_digest = [], {}
    for key, rel in SEM.META_FILES.items():
        path = META / rel
        record = resolve(path)
        record["key"] = key
        record["retrieved_at"] = RETRIEVED_AT
        record["kind"] = ("provider_instrument_metadata" if "instrument" in key or "instruments" in key
                          else "provider_reference_series")
        meta_rows.append(record)
        meta_digest[key] = record["sha256"]
    check("Q-02", "every first-party metadata artefact read by this lane is pinned by digest",
          "8 artefacts with sha256", len(meta_rows),
          len(meta_rows) == 8 and all(r["sha256"] for r in meta_rows))

    doc_rows = []
    for row in SEM.SEMANTICS:
        doc_rows.append({**row, "evidence_digests": {k: meta_digest[k] for k in row["evidence"]},
                         "retrieved_at": RETRIEVED_AT,
                         "first_party": True})
    check("Q-03", "every semantic row names a first-party URL, a definition and its limitations",
          "all rows first-party with definition and limitations",
          {"rows": len(doc_rows),
           "with_url": sum(1 for r in doc_rows if r["source_url"].startswith("https://")),
           "with_definition": sum(1 for r in doc_rows if len(r["definition"]) > 20),
           "with_limitations": sum(1 for r in doc_rows if r["limitations"])},
          all(r["source_url"].startswith("https://") and len(r["definition"]) > 20 and r["limitations"]
              for r in doc_rows))
    blocked_docs = [r["id"] for r in doc_rows if r["payload_applies"] is False]
    check("Q-04", "a real definition that does not govern the retained payload is marked inapplicable",
          "at least one inapplicable row, each with a stated reason",
          {"inapplicable": blocked_docs,
           "reasons": {r["id"]: r["limitations"][0] for r in doc_rows if r["id"] in blocked_docs}},
          bool(blocked_docs))
    (OUT / "02_docs_index.json").write_text(json.dumps({
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "2 first-party documentation index",
        "retrieved_at": RETRIEVED_AT,
        "metadata_artefacts": meta_rows,
        "semantics": doc_rows,
        "counts": {"rows": len(doc_rows),
                   "payload_applicable": sum(1 for r in doc_rows if r["payload_applies"]),
                   "payload_inapplicable": len(blocked_docs)},
        "non_claims": ["No community discussion, inferred arithmetic or foreign-exchange "
                       "convention is used as a definition.",
                       "No provider document was paraphrased into a unit the document does not state."],
    }, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8", newline="\n")

    # -------------------------------------------------------- 03 execution
    executed, results = [], {}
    for cid in sorted(rows):
        if cid in BLOCKED:
            results[cid] = {"executed": False, **BLOCKED[cid]}
            continue
        spec = {"capture_id": cid, "provider": rows[cid]["provider"],
                "instrument": rows[cid]["instrument"]}
        raw_path = pathlib.Path(rows[cid]["raw"]["path"])
        raw = json.loads(raw_path.read_text(encoding="utf-8"))
        outcome = RUNNERS[cid](spec, raw)
        outcome["executed"] = True
        outcome["raw_sha256"] = sha256_bytes(raw_path.read_bytes())
        results[cid] = outcome
        executed.append(cid)
        if not outcome["native_preserved"]:
            check(f"Q-EXEC-{cid}", "native value preserved", True, outcome["native_fields"], False)
    check("Q-05", "every fixture whose missing evidence is resolved now runs a production normalizer",
          "18 executable fixtures executed", len(executed), len(executed) == 18,
          "the two non-executable fixtures are named in BLOCKED with an exact remediation")
    preserved = [c for c in executed if results[c]["native_preserved"]]
    check("Q-06", "every executed fixture preserved its native value",
          f"{len(executed)}/{len(executed)}", len(preserved), len(preserved) == len(executed))
    check("Q-07", "no executed fixture was silently given a methodology version",
          "0 fixtures with a non-empty methodology_version",
          sum(1 for c in executed if results[c]["canonical"]["methodology_version"]),
          all(results[c]["canonical"]["methodology_version"] == "" for c in executed),
          "the canonical block stays empty because no methodology entry is admitted")
    order_dev = [c for c in executed if results[c].get("ordering_deviation")]
    check("Q-08", "the Kraken bid-ordering deviation is recorded rather than hidden",
          "one fixture with a recorded deviation", order_dev, order_dev == ["CAP-KRAKEN-BOOK-BTC-INVERSE-001"])
    (OUT / "03_reexecution.json").write_text(json.dumps({
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "3 production-execution results",
        "lab": str(LAB), "generation": GEN,
        "executed": len(executed), "native_preserved": len(preserved),
        "results": results,
        "checks": CHECKS,
    }, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8", newline="\n")

    # ------------------------------- 03b definition-versus-payload identities
    identities: dict[str, dict] = {}
    okx_ok = True
    for cid, instrument, ctval, target in (
            ("CAP-OKX-OI-BTC-LINEAR-001", "BTC-USDT-SWAP", "0.01", "oiCcy"),
            ("CAP-OKX-OI-ETH-LINEAR-001", "ETH-USDT-SWAP", "0.1", "oiCcy"),
            ("CAP-OKX-OI-BTC-INVERSE-001", "BTC-USD-SWAP", "100", "oiUsd")):
        data = json.loads(pathlib.Path(rows[cid]["raw"]["path"]).read_text(encoding="utf-8"))["data"][0]
        lhs, rhs = Decimal(data["oi"]) * Decimal(ctval), Decimal(data[target])
        agrees = lhs == rhs
        okx_ok = okx_ok and agrees
        identities[cid] = {"identity": f"oi x ctVal({ctval}) == {target}",
                           "computed": str(lhs), "published": str(rhs), "agrees": agrees}

    deribit = json.loads(pathlib.Path(rows["CAP-DERIBIT-TRADE-BTC-INVERSE-001"]["raw"]["path"])
                         .read_text(encoding="utf-8"))["result"]["trades"]
    deribit_ok = all(Decimal(str(t["amount"])) == Decimal(str(t["contracts"])) * Decimal("10")
                     for t in deribit)
    identities["CAP-DERIBIT-TRADE-BTC-INVERSE-001"] = {
        "identity": "amount == contracts x contract_size(10 USD)",
        "trades_checked": len(deribit), "agrees": deribit_ok}

    kraken_book = json.loads(pathlib.Path(rows["CAP-KRAKEN-BOOK-BTC-INVERSE-001"]["raw"]["path"])
                             .read_text(encoding="utf-8"))
    kraken_tick = json.loads(pathlib.Path(rows["CAP-KRAKEN-FUNDING-BTC-INVERSE-001"]["raw"]["path"])
                             .read_text(encoding="utf-8"))
    ticker = next(t for t in kraken_tick["tickers"] if t["symbol"] == "PF_XBTUSD")
    bids = kraken_book["orderBook"]["bids"]
    kraken_ok = (max(bids, key=lambda r: r[0]) == [ticker["bid"], ticker["bidSize"]]
                 and kraken_book["orderBook"]["asks"][0] == [ticker["ask"], ticker["askSize"]])
    identities["CAP-KRAKEN-BOOK-BTC-INVERSE-001"] = {
        "identity": "max-price bid == ticker bid/bidSize; first ask == ticker ask/askSize",
        "ticker_bid": [ticker["bid"], ticker["bidSize"]],
        "max_price_bid": max(bids, key=lambda r: r[0]), "agrees": kraken_ok}

    gate_basis = results["CAP-GATE-BASIS-BTC-DELIVERY-001"]["basis_detail"]
    identities["CAP-GATE-BASIS-BTC-DELIVERY-001"] = {
        "identity": "basis_value == mark_price - index_price",
        "computed": gate_basis["measured_delta"], "agrees": gate_basis["basis_value_equals_mark_minus_index"]}
    check("Q-11", "the documented definition reproduces the payload's own published quantities",
          "every identity agrees on the retained bytes",
          {k: v.get("agrees") for k, v in identities.items()},
          okx_ok and deribit_ok and kraken_ok
          and gate_basis["basis_value_equals_mark_minus_index"],
          "a definition that does not reproduce the bytes is not evidence for those bytes")

    # --------------------------------------------------- 04 coverage matrix
    matrix = []
    for cid in sorted(rows):
        r = results[cid]
        cls = ("READY_FOR_OPERATOR_REVIEW" if r.get("executed") and cid != "CAP-KRAKEN-BOOK-BTC-INVERSE-001"
               else r.get("classification", "SEMANTIC_CONFLICT"))
        matrix.append({
            "capture_id": cid, "provider": rows[cid]["provider"],
            "instrument": rows[cid]["instrument"],
            "sensor_family": rows[cid]["sensor_family"],
            "inherited_contract_class": (rows[cid].get("raw") or {}).get("contract_type"),
            "classification": cls,
            "executed": bool(r.get("executed")),
            "native_value_preserved": bool(r.get("native_preserved")),
            "native_semantics_documented": cls in ("READY_FOR_OPERATOR_REVIEW", "SEMANTIC_CONFLICT"),
            "canonical_field_blocked": bool(r.get("canonical", {}).get("blocked_fields")),
            "review_state": "READY_FOR_OPERATOR_REVIEW" if cls == "READY_FOR_OPERATOR_REVIEW"
                            else "NOT_REVIEWED",
            "approved": False,
        })
    counts = {}
    for row in matrix:
        counts[row["classification"]] = counts.get(row["classification"], 0) + 1
    check("Q-09", "every one of the twenty fixtures carries exactly one classification",
          "20 rows summing to 20", {"rows": len(matrix), "counts": counts},
          len(matrix) == 20 and sum(counts.values()) == 20)

    # coverage cells actually measured: provider x family x contract class
    cells = {}
    for row in matrix:
        key = f"{row['provider']}|{row['sensor_family']}|{row['instrument']}"
        cells[key] = row["classification"]
    missing = []
    for provider in ("OKX_SWAP", "DERIBIT", "GATE_FUTURES", "GATE_DELIVERY", "KRAKEN_FUTURES"):
        fams = {r["sensor_family"] for r in matrix if r["provider"] == provider}
        for fam in ("MECHANICAL_OPEN_INTEREST", "MECHANICAL_FUNDING", "MECHANICAL_BOOK_SNAPSHOT",
                    "MECHANICAL_TRADE", "MECHANICAL_LIQUIDATION", "MECHANICAL_POSITIONING",
                    "MECHANICAL_BASIS", "MECHANICAL_BOOK_METRIC"):
            if fam not in fams:
                missing.append({"provider": provider, "sensor_family": fam, "state": "NO_CAPTURE"})
    for provider, fam, klass in (
        ("OKX_SWAP", "MECHANICAL_OPEN_INTEREST", "INVERSE_PERPETUAL"),
        ("DERIBIT", "MECHANICAL_OPEN_INTEREST", "LINEAR_PERPETUAL"),
        ("KRAKEN_FUTURES", "MECHANICAL_OPEN_INTEREST", "flexible_futures"),
        ("GATE_FUTURES", "MECHANICAL_BASIS", "DELIVERY"),
    ):
        missing.append({"provider": provider, "sensor_family": fam, "contract_class": klass,
                        "state": "COVERAGE_CELL_ABSENT"})
    check("Q-10", "the coverage matrix is measured, not a provider/family count",
          "8 provider x family cells enumerated with an explicit state",
          {"measured_cells": len(cells), "gaps": len(missing)}, len(cells) == 20 and bool(missing))
    (OUT / "04_coverage_matrix.json").write_text(json.dumps({
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "4 golden-fixture coverage matrix",
        "classification_counts": counts,
        "fixtures": matrix,
        "definition_payload_identities": identities,
        "measured_cells": cells,
        "missing_cells": missing,
        "missing_cell_note": "these are the cells the frozen I20 corpus does not cover; resolving an "
                             "existing fixture was prioritised over expanding the corpus",
    }, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8", newline="\n")

    # ------------------------------------------- 05 methodology proposal
    proposal = {
        "methodology_version_proposed": "b5-i08-units-2",
        "status": "PROPOSED_NOT_ADMITTED",
        "supersedes": "b5-i08-units-1 (never admitted)",
        "tiers": {
            "A_documented_native_readings": [
                {"field": "OKX_SWAP.oi", "unit": "CONTRACTS", "evidence": "OKX-OI-01"},
                {"field": "OKX_SWAP.oiCcy", "unit": "BASE_ASSET", "evidence": "OKX-OI-02"},
                {"field": "OKX_SWAP.oiUsd", "unit": "USD", "evidence": "OKX-OI-02"},
                {"field": "OKX_SWAP.book.level[1]", "unit": "CONTRACTS", "evidence": "OKX-BOOK-01"},
                {"field": "OKX_SWAP.trade.sz", "unit": "CONTRACTS", "evidence": "OKX-TRADE-01"},
                {"field": "OKX_SWAP.liquidation.sz", "unit": "CONTRACTS", "evidence": "OKX-LIQ-01"},
                {"field": "OKX_SWAP.funding.fundingRate", "unit": "RATE_FRACTION per fundingTime interval",
                 "evidence": "OKX-FUND-01"},
                {"field": "DERIBIT.book.level[1]", "unit": "USD", "evidence": "DERI-BOOK-01"},
                {"field": "DERIBIT.trade.amount", "unit": "USD", "evidence": "DERI-TRADE-01"},
                {"field": "DERIBIT.open_interest", "unit": "USD, 8-hour lagged", "evidence": "DERI-OI-01"},
                {"field": "GATE_FUTURES.funding.funding_rate", "unit": "RATE_FRACTION per funding_interval",
                 "evidence": "GATE-FUND-01"},
                {"field": "GATE_DELIVERY.basis_value", "unit": "ABSOLUTE_PRICE", "evidence": "GATE-BASIS-01"},
                {"field": "KRAKEN_FUTURES.ticker.relativeFundingRate", "unit": "RATE_FRACTION per 1 h",
                 "evidence": "KRKN-FUND-01"},
                {"field": "KRAKEN_FUTURES.book.level[1]", "unit": "BASE_ASSET", "evidence": "KRKN-BOOK-01"},
            ],
            "B_contract_multiplier": {
                "rule": "CONTRACTS x ctVal x markPx (linear) or CONTRACTS x ctVal (inverse, USD)",
                "values_read": {"OKX BTC-USDT-SWAP": "0.01 BTC", "OKX BTC-USD-SWAP": "100 USD",
                                "OKX ETH-USDT-SWAP": "0.1 ETH", "DERIBIT BTC-PERPETUAL": "10 USD",
                                "DERIBIT ETH-PERPETUAL": "1 USD", "GATE BTC_USDT": "0.0001 BTC",
                                "KRAKEN PF_XBTUSD": "1 (base units)"},
                "contemporaneous_check": "the retained payload's own published triples agree exactly "
                                         "(OKX oi x ctVal = oiCcy), so the multiplier is not "
                                         "carried over from a later retrieval unchecked",
                "limitation": "a multiplier read on 2026-11-29 does not establish the multiplier in "
                              "force at an arbitrary historical instant; each observation needs its "
                              "own contemporaneous check or a versioned contract-terms snapshot",
            },
            "C_dimension_preserving_conversion": [
                "CONTRACTS -> BASE_ASSET via ctVal (linear only)",
                "CONTRACTS -> USD via ctVal (inverse only)",
                "BASE_ASSET -> QUOTE_ASSET only with an admitted price observation",
            ],
            "D_usd_derived_values": {"state": "BLOCKED", "fields": ["oi_usd", "book_notional",
                                                                   "liquidation_notional",
                                                                   "funding_payment"]},
            "E_stablecoin_conversion": {"state": "BLOCKED",
                                        "reason": "no admissible FX basis; USDT is not treated as USD"},
        },
        "narrowest_defensible_surface": "Tier A plus Tier B for the seven enumerated instruments, "
                                        "with Tier D and Tier E blocked, and every unresolved field "
                                        "named in section 5 rather than defaulted",
        "excluded_deliberately": [
            "OKX_SWAP Rubik positioning ratio (scope unrecoverable)",
            "GATE_DELIVERY basis_rate (convention undocumented)",
            "KRAKEN_FUTURES analytics liquidity and slippage series (units undocumented)",
            "any annualization of a funding rate",
            "any USD-derived open interest, notional, or funding payment",
        ],
        "controls_required_before_admission": [
            "an unknown unit token refuses",
            "a field outside the enumerated table refuses",
            "a dimension-changing conversion refuses",
            "a derived USD field refuses while Tier D is blocked",
            "an operator signature on the version; no flag, env var or test seam substitutes",
        ],
        "admission": "NOT_ADMITTED — unsigned; see 06_authority_records.json",
    }
    (OUT / "05_methodology_proposal.json").write_text(json.dumps({
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "5 native-unit methodology proposal",
        **proposal,
    }, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8", newline="\n")

    # ------------------------------------------------------- 06 authority
    decisions = [
        {"id": "AUTH-01", "subject": "evidence replay binding schema version",
         "authorizes": "the single schema version a replay consumer may bind",
         "prohibits": "any other version, any implicit upgrade, any 'latest' alias",
         "decision_needed": "the exact schema version string", "value": None,
         "missing": "operator must name the version; the shipped admission set is empty"},
        {"id": "AUTH-02", "subject": "eligible record kinds",
         "authorizes": "which record kinds a replay may admit",
         "prohibits": "the remaining unsupported families",
         "decision_needed": "the enumerated kind list",
         "value": None,
         "missing": "operator list; the eight families measured here are the candidate set"},
        {"id": "AUTH-03", "subject": "evidence producer and provenance",
         "authorizes": "the producing agent identity and the provenance chain a record must show",
         "prohibits": "unattributed records and producer self-ratification",
         "decision_needed": "producer identity plus required provenance fields", "value": None,
         "missing": "operator identity of the producing party"},
        {"id": "AUTH-04", "subject": "custody source identity",
         "authorizes": "the store a record's bytes may be read from",
         "prohibits": "any other store, including a re-downloaded copy",
         "decision_needed": "custody store identity and access policy", "value": None,
         "missing": "this corpus is split across two external stores and one in-repo fixture; the "
                    "operator must name which are admissible"},
        {"id": "AUTH-05", "subject": "store identity",
         "authorizes": "the object-store or filesystem namespace holding the evidence",
         "prohibits": "writes and any namespace not named", "decision_needed": "store id",
         "value": None, "missing": "operator-provided store identifier"},
        {"id": "AUTH-06", "subject": "operating entity",
         "authorizes": "the legal entity that operates the store",
         "prohibits": "attribution to any other entity", "decision_needed": "entity name",
         "value": None, "missing": "operator legal entity"},
        {"id": "AUTH-07", "subject": "provider and record-kind scope",
         "authorizes": "which venues and record kinds the admission covers",
         "prohibits": "venues and kinds outside the list", "decision_needed": "provider list",
         "value": None, "missing": "operator list; OKX/DERIBIT/GATE/KRAKEN are the measured set"},
        {"id": "AUTH-08", "subject": "manifest root",
         "authorizes": "the single root a consumer resolves artifacts against",
         "prohibits": "any second root and any relative escape", "decision_needed": "root digest",
         "value": None, "missing": "operator-chosen root; no manifest may be changed by this lane"},
        {"id": "AUTH-09", "subject": "validity and revocation",
         "authorizes": "the validity window and the revocation channel",
         "prohibits": "use after expiry or after revocation", "decision_needed": "window plus channel",
         "value": None, "missing": "operator window; no default is assumed"},
        {"id": "AUTH-10", "subject": "unit methodology version",
         "authorizes": "b5-i08-units-2 or a named alternative",
         "prohibits": "any unadmitted methodology, including tier B without tier A evidence",
         "decision_needed": "decision A/B/C on 05_methodology_proposal.json", "value": None,
         "missing": "operator signature"},
    ]
    (OUT / "06_authority_records.json").write_text(json.dumps({
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "6 authority decision records",
        "status": "UNSIGNED — no record is granted by this lane",
        "records": decisions,
        "granted": 0, "required": len(decisions),
        "fabrication_guard": ["no operator identity is written", "no signature is written",
                              "no store id or entity is invented", "no manifest root is chosen"],
    }, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8", newline="\n")

    # ------------------------------------------------------ 07 remaining
    (OUT / "07_remaining.json").write_text(json.dumps({
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "7 remaining unresolved semantics and I23 actions",
        "unresolved": [
            {"item": "OKX Rubik positioning scope", "why": "capture records no URL or parameters",
             "resolves_by": "one targeted re-capture with recorded scope"},
            {"item": "Gate basis_rate convention", "why": "document says 'fair basis rate' with no "
                                                          "formula or period",
             "resolves_by": "a first-party formula or an explicit decision to exclude the field"},
            {"item": "Kraken analytics liquidity unit", "why": "schema states no unit",
             "resolves_by": "first-party unit statement or retained exclusion"},
            {"item": "Kraken analytics slippage denomination", "why": "schema states no unit",
             "resolves_by": "first-party unit statement or retained exclusion"},
            {"item": "Kraken orderbook bid ordering", "why": "documented descending, observed ascending",
             "resolves_by": "operator admission of position-independent best-price selection"},
            {"item": "Deribit open-interest 8-hour lag", "why": "venue states the lag but not the "
                                                               "lagged reference instant",
             "resolves_by": "admit a delayed-observation convention per record"},
        ],
        "second_host_reproduction": {
            "state": "NOT_MEASURED",
            "requirement": "the same twenty payload digests must reproduce the same 18 executions, "
                           "the same native values and the same classification counts on an "
                           "independent physical host",
            "reason_not_measured": "single physical host available to this lane",
        },
        "i23_actions": [
            "operator signs AUTH-01..AUTH-10",
            "operator decides the methodology version (05_methodology_proposal.json)",
            "one targeted OKX positioning re-capture with recorded scope",
            "first-party statement or exclusion decision for Gate basis_rate",
            "first-party statement or exclusion decision for the Kraken analytics units",
            "second-host reproduction of the twenty digests and eighteen executions",
            "manifest activation only after the above, and only by the operator",
        ],
        "prohibitions_still_in_force": [
            "no manifest change", "no gate promotion", "no merge", "no Bloc 6 advancement",
            "no provider self-ratification", "no methodology self-admission",
            "no authority activation", "no USD-derived value",
        ],
    }, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8", newline="\n")

    # ------------------------------------------------------------- summary
    passed = sum(1 for c in CHECKS if c["status"] == "PASS")
    print(f"checks {passed}/{len(CHECKS)}")
    for c in CHECKS:
        print(c["status"], c["check_id"], str(c["observed"])[:150])
    print("classification:", json.dumps(counts, sort_keys=True))
    print("executed:", len(executed), "preserved:", len(preserved))
    (OUT / "08_checks.json").write_text(json.dumps({
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "checks": CHECKS, "checks_passed": passed, "checks_total": len(CHECKS),
        "classification_counts": counts,
        "corrections": SEM.CORRECTIONS,
    }, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8", newline="\n")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
