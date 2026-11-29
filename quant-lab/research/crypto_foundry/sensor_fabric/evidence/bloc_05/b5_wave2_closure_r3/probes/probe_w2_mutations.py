#!/usr/bin/env python3
"""Mutation controls for the W2-F1..F4 detectors (E-1 style, targeted).

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Baseline: the uncommitted localized repair snapshot (candidate + Agent 1's
pending working-tree changes), because the published candidate already contains
the four defects and a mutation test needs a repaired baseline to mutate away
from.  The baseline is explicitly NOT a published SHA.

For each mutation the script:
  1. copies the baseline source tree to a private temporary directory;
  2. applies exactly one textual weakening, asserting the anchor occurs once;
  3. confirms the mutated module is the one imported (module __file__ and the
     mutated file's sha256);
  4. re-runs the targeted reattack probe in that tree;
  5. requires the named detector control to FAIL.

A mutation that leaves its detector green is a broken detector, not a pass.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

BASE = pathlib.Path(os.environ["B5_BASE_LAB"]).resolve()
PROBE = pathlib.Path(__file__).with_name("probe_w2_reattack.py").resolve()
PRIOR = pathlib.Path(os.environ["B5_PRIOR"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))

NORMALIZATION = "src/crypto_sensor_fabric/normalization"

MUTATIONS = [
    {
        "id": "MUT-A",
        "title": "restore the duplicate-provider tautology",
        "file": f"{NORMALIZATION}/generation/models.py",
        "old": "if len(set(self.source_provider_set)) != len(self.source_provider_set):",
        "new": "if set(self.source_provider_set) != set(self.source_provider_set):",
        "detector": "W2-F1-01",
        "expected_detector": "FAIL (duplicate tuple accepted)",
    },
    {
        "id": "MUT-B",
        "title": "remove row-derived accounting verification",
        "file": f"{NORMALIZATION}/generation/writer.py",
        "replacements": [
            ("            if overlapped:", "            if False:"),
            (
                "                replayed != partition.replay_eligible_count",
                "                False and replayed != partition.replay_eligible_count",
            ),
        ],
        "detector": "W2-F2-04",
        "expected_detector": "FAIL (tampered counts verify clean)",
    },
    {
        "id": "MUT-C",
        "title": "suppress typed withholding",
        "file": f"{NORMALIZATION}/query/boundary.py",
        "old": (
            "            typed = {\n"
            "                reason: ids\n"
            "                for reason, ids in reasons.items()\n"
            "                if reason != \"SCOPE_NOT_OBSERVED\"\n"
            "            }"
        ),
        "new": "            typed = {}",
        "detector": "W2-F3-03",
        "expected_detector": "FAIL (no typed row-level exclusion)",
    },
    {
        "id": "MUT-D",
        "title": "restore Cartesian-product scope construction",
        "file": f"{NORMALIZATION}/query/boundary.py",
        "replacements": [
            (
                "        pairs = sorted(published)",
                "        pairs = [\n"
                "            (provider, venue)\n"
                "            for provider in sorted({p for p, _ in published})\n"
                "            for venue in sorted({v for _, v in published})\n"
                "        ]",
            ),
            (
                "            if pair not in published and not explicitly_requested:\n"
                "                continue\n",
                "            if False:\n"
                "                continue\n",
            ),
        ],
        "detector": "W2-F4-01",
        "expected_detector": "FAIL (fabricated cross-term absences)",
    },
]


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    for mutation in MUTATIONS:
        with tempfile.TemporaryDirectory(prefix=f"b5audit-{mutation['id'].lower()}-") as tmp:
            root = pathlib.Path(tmp)
            shutil.copytree(BASE / "src", root / "src")
            target = root / mutation["file"]
            text = target.read_text(encoding="utf-8")
            edits = mutation.get("replacements") or [(mutation["old"], mutation["new"])]
            for old, new in edits:
                count = text.count(old)
                if count != 1:
                    raise SystemExit(f"{mutation['id']}: anchor occurs {count} times")
                text = text.replace(old, new, 1)
            target.write_text(text, encoding="utf-8", newline="\n")

            provenance = subprocess.run(
                [sys.executable, "-c",
                 "import crypto_sensor_fabric.normalization.generation as g;"
                 "import crypto_sensor_fabric.normalization.query.boundary as b;"
                 "print(g.__file__); print(b.__file__)"],
                cwd=str(root), capture_output=True, text=True,
                env={**os.environ, "PYTHONPATH": str(root / "src")},
            )
            prov_ok = str(root) in provenance.stdout
            out_dir = root / "out"
            run = subprocess.run(
                [sys.executable, str(PROBE)],
                cwd=str(root), capture_output=True, text=True,
                env={**os.environ, "B5_WAVE2_LAB": str(root), "B5_OUT": str(out_dir),
                     "B5_PRIOR": str(PRIOR)},
            )
            payload = json.loads((out_dir / "04_w2_reattack.json").read_text(encoding="utf-8"))
            by_id = {row["check_id"]: row for row in payload["controls"]}
            detector = by_id.get(mutation["detector"], {})
            detected = detector.get("status") == "FAIL"
            results.append({
                "id": mutation["id"],
                "title": mutation["title"],
                "file": mutation["file"],
                "mutated_file_sha256": sha256(target),
                "module_provenance_ok": prov_ok,
                "module_provenance": provenance.stdout.strip().splitlines(),
                "probe_exit": run.returncode,
                "detector": mutation["detector"],
                "expected_detector": mutation["expected_detector"],
                "detector_status": detector.get("status"),
                "detector_observed": detector.get("observed"),
                "detected": detected and prov_ok,
            })

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "baseline": {
            "kind": ("PUBLISHED_REPAIR_CLEAN_EXPORT" if os.environ.get("B5_BASELINE_SHA")
                     else "UNCOMMITTED_WORKING_TREE_SNAPSHOT"),
            "published_sha": os.environ.get("B5_BASELINE_SHA") or None,
            "note": ("clean git-archive export of the published repair commit; the four product "
                     "modules are byte-identical to the earlier pinned snapshot"
                     if os.environ.get("B5_BASELINE_SHA") else
                     "candidate e72895ae8 + Agent 1's pending localized repair, copied read-only "
                     "into this audit's workspace; not a published commit"),
            "base_lab": str(BASE),
        },
        "law": "each weakening must make its named detector FAIL; a green detector under a "
               "mutation indicts the detector",
        "mutations": results,
        "all_detected": all(r["detected"] for r in results),
    }
    (OUT / "05_w2_mutation_controls.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    for row in results:
        print(f"{row['id']}: detected={row['detected']} provenance={row['module_provenance_ok']} "
              f"{row['detector']}={row['detector_status']}")
    return 0 if payload["all_detected"] else 1


if __name__ == "__main__":
    sys.exit(main())
