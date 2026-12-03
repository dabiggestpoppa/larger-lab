#!/usr/bin/env python3
"""Task 2 (R4) - targeted reattack of the six Bloc 6 material findings.

Runs, against one pinned candidate tree:

1. the R2 controls UNMODIFIED (``r2_counterexamples/probe``), for the record;
2. the R4 adapted controls (``probes/r4_controls.py``), which re-express the
   controls whose legitimate interface the repairs changed, keeping the original
   intended expected behaviour.

A control that cannot execute because the interface moved is reported as
``ERROR`` in the unmodified pass and is NOT counted as closure; closure is
decided only on rows executed against the candidate.

  python probes/probe_repairs_r4.py --candidate <tree> --r2 <r2 dir> \
      --label <commit> --out results

Writes ``results/02_repair_reattack_r4.json`` and
``results/03_targeted_controls_r4.json``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

#: the six material findings of the R3 mission
MATERIAL = ("I16-03", "I16-04", "I11-02", "I09-03", "I04-03", "I13-08")

#: adjacent bounded debt named in the mission
RELATED = ("I07-01", "I07-04", "I19-01", "I16-01", "I16-02", "I11-03", "I09-01")


def _material_rows(rows: list[dict], finding: str) -> list[dict]:
    return [
        row
        for row in rows
        if row["check_id"] == finding or row["check_id"].startswith(f"{finding}-")
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--r2", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    candidate = Path(args.candidate).resolve()
    r2 = Path(args.r2).resolve()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    sys.path.insert(0, str(candidate / "quant-lab/src"))
    sys.path.insert(0, str(r2))
    sys.path.insert(0, str(HERE))

    from probe import controls_a, controls_b  # noqa: PLC0415

    import r4_controls  # noqa: PLC0415

    config = candidate / "quant-lab/config/crypto_sensor_fabric"
    quality = candidate / "quant-lab/src/crypto_sensor_fabric/quality"

    # 1. the R2 controls, byte-identical copies, executed unmodified
    r2_rows = controls_a.run()
    r2_rows += controls_b.run(
        config_dir=config, quality_dir=quality, candidate_root=candidate
    )

    # 2. the adapted controls against the repaired interfaces
    r4_controls.ITEMS.clear()
    r4_rows = r4_controls.run(candidate, quality, r2)

    by_id_r2 = {}
    for row in r2_rows:
        by_id_r2.setdefault(row["check_id"], row)

    material: list[dict] = []
    for finding in MATERIAL:
        adapted = _material_rows(r4_rows, finding)
        unmodified = _material_rows(r2_rows, finding)
        closed = bool(adapted) and all(
            row["verdict"] in ("AGREE", "BOUNDED_DEBT") for row in adapted
        ) and any(row["verdict"] == "AGREE" for row in adapted)
        material.append(
            {
                "finding": finding,
                "disposition": "CLOSED" if closed else "OPEN",
                "adapted_rows": [
                    {
                        "check_id": row["check_id"],
                        "verdict": row["verdict"],
                        "claim": row["claim"],
                        "adapted_from": row.get("adapted_from"),
                        "adaptation": row.get("adaptation"),
                        "oracle_expected": row["oracle_expected"],
                        "production_observed": row["production_observed"],
                        "note": row.get("note", ""),
                        "frozen_reference": row.get("frozen_reference"),
                    }
                    for row in adapted
                ],
                "unmodified_rows": [
                    {
                        "check_id": row["check_id"],
                        "verdict": row["verdict"],
                        "note": row.get("note", ""),
                    }
                    for row in unmodified
                ],
            }
        )

    related = [
        {
            "check_id": row["check_id"],
            "verdict": row["verdict"],
            "claim": row["claim"],
            "oracle_expected": row["oracle_expected"],
            "production_observed": row["production_observed"],
            "note": row.get("note", ""),
        }
        for row in r4_rows
        if row["check_id"] in RELATED
    ]

    payload = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "SENSOR-B6-MATERIAL-FINDINGS-CLOSURE-R4 / targeted reattack",
        "candidate": args.label,
        "candidate_path": str(candidate),
        "counterexample_source": str(r2),
        "unmodified_pass": {
            "executed": len(r2_rows),
            "errored": [row["check_id"] for row in r2_rows if row["verdict"] == "ERROR"],
            "note": "errors here are INTERFACE MOVES, not findings: the repair changed the "
            "call surface the R2 control was written against. They are superseded by the "
            "adapted rows and are never counted as closure.",
        },
        "material": material,
        "material_closed": [entry["finding"] for entry in material if entry["disposition"] == "CLOSED"],
        "material_open": [entry["finding"] for entry in material if entry["disposition"] == "OPEN"],
        "related": related,
        "adapted_rows": len(r4_rows),
    }
    (out / "02_repair_reattack_r4.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    (out / "03_targeted_controls_r4.json").write_text(
        json.dumps(
            {"candidate": args.label, "controls": r4_rows}, indent=2, default=str
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "candidate": args.label,
                "material": {entry["finding"]: entry["disposition"] for entry in material},
                "open": payload["material_open"],
                "adapted": {
                    row["check_id"]: row["verdict"] for row in r4_rows
                },
                "unmodified_errors": payload["unmodified_pass"]["errored"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
