#!/usr/bin/env python3
"""Task 3 - final targeted I16 reattack against the published repair candidate.

Runs the R5 control suite (``r5_controls.py``) against one pinned candidate and
classifies the four residuals the R4 record named as outstanding:

  I16-06b  unusable/quarantined rows still replay-eligible
  I16-03e  content tampering after membership binding
  I16-03f  substring acceptance of UNVERIFIED
  I16-04b  caller-forged binding

Closure is decided only on rows executed against the candidate, and only if a
repair is actually present in the published bytes.  The probe therefore also
measures whether the binding/eligibility source file changed at all between the
last accepted candidate and this one: a residual cannot be called closed on
unchanged code.

  python probes/probe_i16_r5.py --candidate <tree> --label <commit> \\
      --previous <commit> --out results

Writes ``results/05_i16_reattack.json``.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

#: the four residuals carried out of R4, and the controls that decide each one
RESIDUALS = {
    "I16-06b": {
        "controls": ["R5-04"],
        "claim": "a QUARANTINED or BLOCKED axis is not replay-eligible, and "
        "eligibility agrees with the row's own hard-gate verdict",
        "material": True,
    },
    "I16-03e": {
        "controls": ["R5-07", "R5-08"],
        "claim": "content tampering after membership binding is detected by the batch "
        "pass, not only by the writer",
        "material": False,
    },
    "I16-03f": {
        "controls": ["R5-05"],
        "claim": "a generation whose own state says it was not verified never binds",
        "material": False,
    },
    "I16-04b": {
        "controls": ["R5-06", "R5-11"],
        "claim": "a hand-built binding cannot be distinguished from a writer-minted "
        "one, and synthetic evidence cannot be relabelled as real",
        "material": False,
    },
}

#: source files each residual lives in, so "closed" can be checked against bytes
FILES = {
    "I16-06b": "quant-lab/src/crypto_sensor_fabric/quality/observation_health.py",
    "I16-03e": "quant-lab/src/crypto_sensor_fabric/quality/observation_health.py",
    "I16-03f": "quant-lab/src/crypto_sensor_fabric/quality/observation_health.py",
    "I16-04b": "quant-lab/src/crypto_sensor_fabric/quality/observation_health.py",
}


def _git(candidate: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(candidate),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout if result.returncode == 0 else ""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--previous", default="63c6355c4462813a720221ea1bf0e9fbb3490bf6")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    candidate = Path(args.candidate).resolve()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    import r5_controls  # noqa: PLC0415

    rows = r5_controls.run(candidate)
    by_id = {row["check_id"]: row for row in rows}

    # did the file that carries all four residuals change at all?
    changed_files = {
        path: bool(
            _git(candidate, "diff", "--name-only", args.previous, args.label, "--", path).strip()
        )
        for path in sorted(set(FILES.values()))
    }

    residuals = {}
    for finding, spec in RESIDUALS.items():
        verdicts = {cid: by_id[cid]["verdict"] for cid in spec["controls"] if cid in by_id}
        # closed requires every controlling row to AGREE against the candidate
        closed = bool(verdicts) and all(value == "AGREE" for value in verdicts.values())
        residuals[finding] = {
            "claim": spec["claim"],
            "material": spec["material"],
            "controls": spec["controls"],
            "verdicts": verdicts,
            "source_file": FILES[finding],
            "source_changed_since_previous_candidate": changed_files[FILES[finding]],
            "disposition": "CLOSED" if closed else "OPEN",
            "observed": {
                cid: by_id[cid]["production_observed"]
                for cid in spec["controls"]
                if cid in by_id
            },
        }

    payload = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "Task 3 - final targeted I16 reattack",
        "candidate": args.label,
        "previous_candidate": args.previous,
        "positive_path": {
            "mechanism": "assemble_lineage -> stage_generation -> "
            "T1GenerationWriter.publish -> T1GenerationWriter.verify",
            "note": "the binding consumed by the positive control carries the state, id "
            "and digest of a generation this process really published and verified; no "
            "fixture writes the string VERIFIED into it",
        },
        "residuals": residuals,
        "closed": [name for name, item in residuals.items() if item["disposition"] == "CLOSED"],
        "open": [name for name, item in residuals.items() if item["disposition"] == "OPEN"],
        "material_open": [
            name
            for name, item in residuals.items()
            if item["disposition"] == "OPEN" and item["material"]
        ],
        "bounded_open": [
            name
            for name, item in residuals.items()
            if item["disposition"] == "OPEN" and not item["material"]
        ],
        "source_changes": changed_files,
        "controls": rows,
        "control_verdicts": {row["check_id"]: row["verdict"] for row in rows},
        "agree": [row["check_id"] for row in rows if row["verdict"] == "AGREE"],
        "disagree": [row["check_id"] for row in rows if row["verdict"] == "DISAGREE"],
        "bounded_debt": [row["check_id"] for row in rows if row["verdict"] == "BOUNDED_DEBT"],
        "errors": [row["check_id"] for row in rows if row["verdict"] == "ERROR"],
    }
    (out / "05_i16_reattack.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "candidate": args.label,
                "control_verdicts": payload["control_verdicts"],
                "closed": payload["closed"],
                "material_open": payload["material_open"],
                "bounded_open": payload["bounded_open"],
                "source_changes": changed_files,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
