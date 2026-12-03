#!/usr/bin/env python3
"""R6 historical feasibility inventory (mission section 4).

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Builds the planning inventory for BTC, ETH, SOL and XRP from evidence that already
exists:

* ``evidence/bloc_02/13_FINAL_PROVIDER_ROLE_MATRIX.csv``  -- role / access / hazards
* ``evidence/bloc_02/08_HISTORY_BOUNDARIES.csv``          -- verified windows
* ``evidence/bloc_02/02_PROVIDER_COVERAGE_MATRIX.csv``    -- coverage / semantics
* ``evidence/bloc_03/FINAL_ADAPTER_READINESS_MATRIX.csv`` -- adapter access class

The rule this builder obeys is the mission's own rule: it never upgrades a row.
Every field is copied from a recorded measurement, or the cell is marked

* ``UNMEASURED``     -- the evidence set contains no row for that provider/sensor,
* ``NOT_RECORDED``   -- the row exists but this field was never measured,
* ``NO_EVIDENCE``    -- the asset has no row at all in the Bloc 2 evidence set.

In particular, an adapter that can be called today is NOT evidence of historical
depth, and a 2020-06 program horizon does NOT imply any provider has 2020-06 data.

  python build_feasibility_inventory.py \
      --evidence <quant-lab/research/crypto_foundry/sensor_fabric/evidence> \
      --out results

Writes ``results/02_feasibility_inventory.json`` and ``.csv``.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

LABEL = "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT"

#: proposed research priorities, NOT frozen universe admissions
ASSETS = ("BTC", "ETH", "SOL", "XRP")

#: instrument token -> asset.  Longest tokens first so BTCUSDT_PERP.BINANCE cannot
#: be mistaken for a bare BTC match.
TOKENS = (
    ("PI_ETHUSD", "ETH"),
    ("PI_XBTUSD", "BTC"),
    ("BTCUSDT", "BTC"),
    ("BTC_USDT", "BTC"),
    ("BTC-PERPETUAL", "BTC"),
    ("BTC-USDT-SWAP", "BTC"),
    ("BTC", "BTC"),
    ("ETH", "ETH"),
    ("SOL", "SOL"),
    ("XRP", "XRP"),
)


def asset_of(instrument: str) -> str | None:
    upper = instrument.upper()
    for token, asset in TOKENS:
        if token in upper:
            return asset
    return None


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def blank(value) -> bool:
    return value is None or str(value).strip() == "" or str(value).strip() == "n/a"


def cell(record: dict, key: str, fallback: str = "NOT_RECORDED"):
    value = record.get(key)
    return fallback if blank(value) else str(value).strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    evidence = Path(args.evidence)
    roles = read_csv(evidence / "bloc_02/13_FINAL_PROVIDER_ROLE_MATRIX.csv")
    bounds = read_csv(evidence / "bloc_02/08_HISTORY_BOUNDARIES.csv")
    coverage = read_csv(evidence / "bloc_02/02_PROVIDER_COVERAGE_MATRIX.csv")
    adapters = read_csv(evidence / "bloc_03/FINAL_ADAPTER_READINESS_MATRIX.csv")

    adapter_index = {
        (row["provider_id"], row["sensor_family"]): row for row in adapters
    }
    coverage_index = {
        (row["provider_id"], row["sensor_family"], row.get("instrument_scope", "")): row
        for row in coverage
    }

    entries: list[dict] = []
    for bound in bounds:
        asset = asset_of(bound["instrument"])
        if asset is None:
            continue
        key = (bound["provider_id"], bound["sensor_family"])
        role = next(
            (
                row
                for row in roles
                if row["provider_id"] == bound["provider_id"]
                and row["sensor_family"] == bound["sensor_family"]
            ),
            {},
        )
        adapter = adapter_index.get(key, {})
        cov = next(
            (
                row
                for row in coverage
                if row["provider_id"] == bound["provider_id"]
                and row["sensor_family"] == bound["sensor_family"]
            ),
            {},
        )
        earliest_verified = cell(bound, "earliest_verified", "")
        entries.append(
            {
                "asset": asset,
                "provider_id": bound["provider_id"],
                "sensor_family": bound["sensor_family"],
                "instrument": bound["instrument"],
                "verified_history": (
                    "UNMEASURED"
                    if not earliest_verified
                    else f"{earliest_verified}..{cell(bound, 'latest_verified', '')}"
                ),
                "boundary_confidence": cell(bound, "boundary_confidence"),
                "granularity": cell(bound, "granularity"),
                "documented_claimed_depth": cell(bound, "earliest_claimed", "NOT_CLAIMED"),
                "probe_method": cell(bound, "probe_method"),
                "evidence_level": cell(role, "evidence_level", "NOT_RECORDED"),
                "provider_role": cell(role, "final_provider_role", "NOT_RECORDED"),
                "promotion_eligible": cell(role, "promotion_eligible", "NOT_RECORDED"),
                "access_classification": cell(role, "access_mode", cell(
                    adapter, "access_class", "NOT_RECORDED")),
                "auth_mode": cell(adapter, "auth_mode"),
                "adapter_completion": cell(adapter, "completion_status", "NO_ADAPTER"),
                "adapter_history_scope": cell(adapter, "history_scope", "NOT_RECORDED"),
                "adapter_resume": cell(adapter, "resume_status", "NOT_RECORDED"),
                "pit_readiness": cell(role, "PIT_readiness",
                                      cell(adapter, "pit_readiness", "NOT_RECORDED")),
                "unit_restrictions": cell(cov, "unit_clarity", "NOT_RECORDED"),
                "pagination_quality": cell(cov, "pagination_quality", "NOT_RECORDED"),
                "semantic_restrictions": cell(cov, "semantic_equivalence_class",
                                              "NOT_RECORDED"),
                "remaining_hazards": cell(role, "remaining_hazards", "NONE_RECORDED"),
                "recorded_limitations": cell(role, "limitations", "NONE_RECORDED"),
                "evidence_ids": cell(role, "evidence_ids", "NONE"),
            }
        )

    by_asset: dict[str, list[dict]] = {asset: [] for asset in ASSETS}
    for entry in entries:
        by_asset[entry["asset"]].append(entry)

    summary = {}
    for asset in ASSETS:
        rows = by_asset[asset]
        providers = sorted({row["provider_id"] for row in rows})
        sensors = sorted({row["sensor_family"] for row in rows})
        verified = [
            row for row in rows if row["verified_history"] != "UNMEASURED"
        ]
        summary[asset] = {
            "status": (
                "EVIDENCE_PRESENT" if rows else "NO_EVIDENCE"
            ),
            "rows": len(rows),
            "providers": providers,
            "sensor_families": sensors,
            "rows_with_verified_window": len(verified),
            "rows_unmeasured": len(rows) - len(verified),
            "earliest_verified_any": min(
                (row["verified_history"].split("..")[0] for row in verified),
                default=None,
            ),
            "granularities": sorted({row["granularity"] for row in rows}),
            "access_classes": sorted({row["access_classification"] for row in rows}),
            "roles": sorted({row["provider_role"] for row in rows}),
            "note": None,
        }

    by_asset["SOL"] = by_asset.get("SOL", [])
    summary["SOL"]["note"] = (
        "SOL appears in NO Bloc 2 capability row. The nine qualified providers were "
        "probed on BTC (and one ETH instrument) only. SOL is a proposed research "
        "priority with an entirely UNMEASURED history; nothing here asserts that ANY "
        "provider has SOL history, and no SOL depth may be inferred from a BTC "
        "instrument on the same venue."
    )
    summary["XRP"]["note"] = (
        "XRP appears in NO Bloc 2 capability row. Same status as SOL: a proposed "
        "research priority whose historical availability is UNMEASURED on every "
        "provider and sensor."
    )
    summary["ETH"]["note"] = (
        "ETH evidence exists for exactly one instrument (Kraken PI_ETHUSD, open "
        "interest, 2024-06-15..2026-08-23). A single ETH OI window is not ETH "
        "liquidation, funding, trade or book coverage."
    )
    summary["BTC"]["note"] = (
        "BTC is the only asset with multi-provider, multi-sensor verified windows, "
        "and even there most windows start in 2021-06 or 2024-06: the 2020-06 "
        "program horizon is NOT covered by any verified row."
    )

    payload = {
        "label": LABEL,
        "task": "Section 4 - historical coverage feasibility inventory",
        "sources": {
            "role_matrix": "evidence/bloc_02/13_FINAL_PROVIDER_ROLE_MATRIX.csv",
            "history_boundaries": "evidence/bloc_02/08_HISTORY_BOUNDARIES.csv",
            "coverage_matrix": "evidence/bloc_02/02_PROVIDER_COVERAGE_MATRIX.csv",
            "adapter_readiness": "evidence/bloc_03/FINAL_ADAPTER_READINESS_MATRIX.csv",
            "qualification_authority": "c9a91470232f3a44c9497da06bd982a1225bce15",
            "rows_read": {
                "role_matrix": len(roles),
                "history_boundaries": len(bounds),
                "coverage_matrix": len(coverage),
                "adapter_readiness": len(adapters),
            },
            "no_new_collection": True,
        },
        "assets": {asset: by_asset.get(asset, []) for asset in ASSETS},
        "summary": summary,
        "classification_vocabulary": {
            "UNMEASURED": "the evidence set records no verified window for this "
            "provider/sensor",
            "NOT_RECORDED": "the row exists; this field was never measured",
            "NO_EVIDENCE": "the asset has no row at all in the evidence set",
        },
        "warnings": [
            "A June 2020 program horizon does not imply any provider has June 2020 "
            "data; every verified window here starts later.",
            "Current endpoint access is not historical depth: an adapter marked "
            "CURRENT_ONLY has no verified history at all.",
            "GEO-blocked REST from the operator region does not imply its PUBLIC "
            "archive is blocked, and vice versa; the two are recorded separately.",
            "A corroborator (aggregator or community archive) never counts as an "
            "independent first-party source for quorum.",
        ],
        "scope": {
            "provider_collection": "none",
            "new_measurements": "none",
            "universe_admission": "none - SOL and XRP are proposed priorities only",
        },
    }

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "02_feasibility_inventory.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    columns = [
        "asset", "provider_id", "sensor_family", "instrument", "verified_history",
        "boundary_confidence", "granularity", "documented_claimed_depth",
        "evidence_level", "provider_role", "access_classification", "pit_readiness",
        "unit_restrictions", "pagination_quality", "semantic_restrictions",
        "remaining_hazards", "adapter_completion", "adapter_history_scope",
    ]
    with (out / "02_feasibility_inventory.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for asset in ASSETS:
            for row in sorted(by_asset.get(asset, []), key=lambda r: (
                r["provider_id"], r["sensor_family"])):
                writer.writerow(row)

    print(json.dumps(
        {
            asset: {
                "rows": summary[asset]["rows"],
                "verified": summary[asset]["rows_with_verified_window"],
                "status": summary[asset]["status"],
                "earliest": summary[asset]["earliest_verified_any"],
            }
            for asset in ASSETS
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
