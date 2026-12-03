#!/usr/bin/env python3
"""Task 3 (post-pin) - independent reattack of the repaired candidate.

The mission directed waiting for an immutable published repair SHA before
claiming closure of the four I16 residuals.  One appeared while this record was
being assembled:

    7d75db2560e5b2745cd68e0c0dd9cce94b110472
    "quality: strict replay eligibility reuses the hard-gate classifier and the
     batch pass measures its generation (B6 I16 closure)"

It removes the caller-built binding entirely and re-derives eligibility from the
shared hard-gate classifier.  This probe reattacks it with the R5b controls, which
are re-expressed against the repaired interface while keeping the original
intended expectations.

Closure is claimed only for the counterexamples the controls decide.  It is NOT a
claim that the candidate is the accepted final candidate: that needs its own
anchored canonical run, and this probe records whether one exists.

  python probes/probe_repaired_candidate.py --candidate <tree> --label <commit> \\
      --out results

Writes ``results/09_repaired_candidate.json``.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

#: residual -> the R5b controls that decide it against the repaired interface
RESIDUALS = {
    "I16-06b": {
        "controls": ["R5B-02"],
        "material": True,
    },
    "I16-03e": {
        "controls": ["R5B-04"],
        "material": False,
    },
    "I16-03f": {
        "controls": ["R5B-06"],
        "material": False,
    },
    "I16-04b": {
        "controls": ["R5B-06"],
        "material": False,
    },
}

#: the health-surface condition this record raised, decided by R5B-03
HEALTH_CONDITION = "R5B-03"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--previous", default="f96cf63709ee2735c77d849dc524971b84fdf183")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    candidate = Path(args.candidate).resolve()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    import r5b_controls  # noqa: PLC0415

    rows = r5b_controls.run(candidate)
    by_id = {row["check_id"]: row for row in rows}

    def git(*git_args):
        result = subprocess.run(
            ["git", *git_args],
            cwd=str(candidate),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return result.stdout if result.returncode == 0 else ""

    residuals = {}
    for finding, spec in RESIDUALS.items():
        verdicts = {cid: by_id[cid]["verdict"] for cid in spec["controls"]}
        closed = all(value == "AGREE" for value in verdicts.values())
        residuals[finding] = {
            "controls": spec["controls"],
            "verdicts": verdicts,
            "material": spec["material"],
            "disposition": "CLOSED" if closed else "OPEN",
        }

    # A canonical run is a BUNDLE THAT OWNS THIS COMMIT, not a document title and
    # not any bundle that happens to be in the tree.  A bundle counts only when its
    # evidence receipt records this exact candidate as its owner.
    runs_root = candidate / (
        "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_05/canonical_runs"
    )
    owning = []
    if runs_root.is_dir():
        for receipt in sorted(runs_root.glob("*/evidence.json")):
            try:
                body = json.loads(receipt.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if body.get("ownership", {}).get("commit") == args.label:
                owning.append(str(receipt.relative_to(candidate)))
    docs_dir = candidate / (
        "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_06/"
        "b6_i16_final_closure/docs"
    )
    claims = []
    if docs_dir.is_dir():
        for doc in sorted(docs_dir.glob("*.md")):
            lowered = doc.read_text(encoding="utf-8", errors="replace").lower()
            if "anchored" in lowered:
                claims.append(doc.name)
    payload = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "Task 3 (post-pin) - reattack of the repaired candidate",
        "candidate": args.label,
        "interface_moved_from": args.previous,
        "interface_change": "the caller-built BatchGenerationBinding and "
        "bind_verified_generation are removed; the pass takes the Bloc 5 writer plus a "
        "generation id and measures the generation itself; membership is content-bound",
        "residuals": residuals,
        "closed": [k for k, v in residuals.items() if v["disposition"] == "CLOSED"],
        "open": [k for k, v in residuals.items() if v["disposition"] == "OPEN"],
        "health_condition": {
            "control": HEALTH_CONDITION,
            "verdict": by_id[HEALTH_CONDITION]["verdict"],
            "observed": by_id[HEALTH_CONDITION]["production_observed"],
        },
        "control_verdicts": {row["check_id"]: row["verdict"] for row in rows},
        "controls": rows,
        "element": "second-agent technical verification, not organisational independence",
        "canonical_bundle_owning_this_commit": owning,
        "anchored_run_present": bool(owning),
        "docs_mentioning_anchored_evidence": claims,
        "scope": {
            "production_modifications": "none",
            "provider_collection": "none",
            "admission_or_activation": "none",
        },
    }
    (out / "09_repaired_candidate.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "candidate": args.label,
                "control_verdicts": payload["control_verdicts"],
                "closed": payload["closed"],
                "open": payload["open"],
                "health_condition": by_id[HEALTH_CONDITION]["verdict"],
                "anchored_run_present": payload["anchored_run_present"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
