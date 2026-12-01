#!/usr/bin/env python3
"""Task 2 - targeted Bloc 6 reattack against a pinned repair candidate.

The counterexamples and their expected outputs are the R2 lane's, imported
read-only (``b6_r2_independent_acceptance/probe``); this probe never rewrites an
expectation.  It re-executes the same controls against the candidate under test
and reports, per control, the production observation and the verdict the R2
control itself computes.

A reference-oracle pass is NOT production agreement: only rows executed against
the candidate count, and the oracle is not re-run here at all.

  python probes/probe_repairs.py --candidate <tree> --r2 <r2 package> \
      --out results --label <commit>

Writes ``results/02_repair_reattack.json``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

MATERIAL = ("I16-03", "I16-04", "I11-02", "I09-03", "I04-03", "I13-08")
RELATED = (
    # the positive controls adjacent to each repair
    "I16-01", "I16-02", "I16-05",
    "I09-01", "I09-02", "I09-04",
    "I11-01", "I11-03", "I11-04", "I11-05",
    "I04-01", "I04-02", "I04-04",
    "I13-01", "I13-02", "I13-03", "I13-04", "I13-05", "I13-06", "I13-07",
    # adjacent bounded debt named in the mission
    "I07-01", "I07-04", "I19-01",
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True, help="candidate tree root")
    parser.add_argument("--r2", required=True, help="R2 package root (probe/)")
    parser.add_argument("--out", default="results")
    parser.add_argument("--label", required=True)
    parser.add_argument("--controls", default="results/03_targeted_controls.json",
                        help="optional file to write the full control list")
    args = parser.parse_args()

    candidate = Path(args.candidate).resolve()
    r2 = Path(args.r2).resolve()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    sys.path.insert(0, str(candidate / "quant-lab/src"))
    sys.path.insert(0, str(r2))

    from probe import controls_a, controls_b  # noqa: PLC0415

    config = candidate / "quant-lab/config/crypto_sensor_fabric"
    quality = candidate / "quant-lab/src/crypto_sensor_fabric/quality"

    rows = controls_a.run()
    rows += controls_b.run(config_dir=config, quality_dir=quality, candidate_root=candidate)

    by_id = {}
    for row in rows:
        by_id.setdefault(row["check_id"], row)

    def summarise(ids):
        result = []
        for check_id in ids:
            row = by_id.get(check_id)
            if row is None:
                result.append({"check_id": check_id, "verdict": "NOT_EXECUTED"})
                continue
            result.append(
                {
                    "check_id": check_id,
                    "verdict": row["verdict"],
                    "oracle_expected": row["oracle_expected"],
                    "production_observed": row["production_observed"],
                    "note": row.get("note", ""),
                }
            )
        return result

    material = summarise(MATERIAL)
    related = summarise(RELATED)
    errored = [row["check_id"] for row in rows if row["verdict"] == "ERROR"]

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "Task 2 - targeted Bloc 6 reattack",
        "candidate": args.label,
        "candidate_path": str(candidate),
        "counterexample_source": str(r2),
        "expected_outputs_source": "b6_r2_independent_acceptance/probe (imported, unmodified)",
        "material": material,
        "related": related,
        "material_repaired": [
            row["check_id"] for row in material
            if row["verdict"] in ("AGREE", "AGREE_DIFFERENT_ERROR_TYPE")
        ],
        "material_open": [
            row["check_id"] for row in material
            if row["verdict"] not in ("AGREE", "AGREE_DIFFERENT_ERROR_TYPE")
        ],
        "executed_controls": len(rows),
        "errored_groups": errored,
        "rows": rows,
    }
    (out / "02_repair_reattack.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    if args.controls:
        (out / "03_targeted_controls.json").write_text(
            json.dumps({"candidate": args.label, "controls": rows}, indent=2, default=str) + "\n",
            encoding="utf-8",
        )
    print(json.dumps(
        {
            "candidate": args.label,
            "material": {row["check_id"]: row["verdict"] for row in material},
            "open": payload["material_open"],
            "errored_groups": errored,
            "executed": len(rows),
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
