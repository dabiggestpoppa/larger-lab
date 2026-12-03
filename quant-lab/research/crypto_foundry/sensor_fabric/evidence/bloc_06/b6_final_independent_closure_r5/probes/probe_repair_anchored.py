#!/usr/bin/env python3
"""Task 5 (late) - reconcile the repaired candidate's anchored execution.

The mission says to reconcile the exact candidate against its retained bundle
"when the exact candidate and retained bundle are available".  The repaired
candidate published its canonical run while this record was being assembled, so
this probe reuses the R5 reconciler, provenance probe and governance probe
UNCHANGED against that bundle instead of describing it in prose.

It also checks the two things a single retained copy cannot show on its own:

* the runner's mirror inside the candidate worktree is byte-identical to the copy
  retained outside it, so "retained" is not a re-typed summary;
* the run's owned commit is the candidate, and the publications that contain the
  reconcile are the ones this record names.

  python probes/probe_repair_anchored.py \
      --bundle C:/tmp/b6-i16-closure-r5-retained/b6-i16-closure-r5-final \
      --mirror C:/tmp/b6-i16-candidate/quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_05/canonical_runs/b6-i16-closure-r5-final \
      --tree C:/tmp/b6-i16-candidate \
      --candidate-label 7d75db2560e5b2745cd68e0c0dd9cce94b110472 \
      --anchored-publication 83bf4e0f656e8371e57967dd55eeb297a94896a9 \
      --current-tip 00ab61b77b2b9d8c0e0149c7d537838218c5747d \
      --out results

Writes ``results/10_repaired_anchored_run.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(script: str, *args: str) -> None:
    result = subprocess.run(
        [sys.executable, str(HERE / script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"{script} failed ({result.returncode}): "
            f"{(result.stderr or result.stdout).strip()[:800]}"
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--mirror", required=True)
    parser.add_argument("--tree", required=True)
    parser.add_argument("--candidate-label", required=True)
    parser.add_argument("--anchored-publication", required=True)
    parser.add_argument("--current-tip", required=True)
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    bundle = Path(args.bundle)
    mirror = Path(args.mirror)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    checks: list[dict] = []

    def check(name: str, ok: bool, detail) -> None:
        checks.append(
            {"check": name, "status": "PASS" if ok else "FAIL", "detail": detail}
        )

    # 1. retained copy against the runner's own mirror -----------------------
    retained_hashes = {p.name: sha256(p) for p in sorted(bundle.glob("*")) if p.is_file()}
    mirror_hashes = {p.name: sha256(p) for p in sorted(mirror.glob("*")) if p.is_file()}
    inventory_only = {"SHA256SUMS.txt"}
    differing = sorted(
        name
        for name in set(retained_hashes) | set(mirror_hashes)
        if name not in inventory_only
        and retained_hashes.get(name) != mirror_hashes.get(name)
    )
    check(
        "retained_bundle_equals_runner_mirror",
        not differing and bool(mirror_hashes),
        {
            "retained_files": sorted(retained_hashes),
            "mirror_files": sorted(mirror_hashes),
            "inventory_only_in_retained": sorted(
                set(retained_hashes) - set(mirror_hashes)
            ),
            "differing": differing,
        },
    )

    # 2. the owned commit is the candidate ----------------------------------
    evidence = json.loads((bundle / "evidence.json").read_text(encoding="utf-8"))
    owned = evidence.get("ownership", {}).get("commit")
    check(
        "anchored_run_owns_the_candidate",
        owned == args.candidate_label,
        {
            "run_id": evidence.get("run_id"),
            "ownership_commit": owned,
            "candidate": args.candidate_label,
            "ownership_worktree": evidence.get("ownership", {}).get("worktree"),
            "ownership_branch": evidence.get("ownership", {}).get("branch"),
        },
    )

    # 3. reuse the R5 reconciler / provenance / governance probes unchanged -
    scratch = Path(tempfile.mkdtemp(prefix="repair-anchored-"))
    # the retained inventory is written in ``sha256sum`` binary-mode form
    # (``<digest> *./name``); the provenance probe reads the plain two-column form
    inventory = scratch / "inventory.txt"
    normalized = []
    for line in (bundle / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        parts = line.replace("*./", "  ").replace("*", "  ").split()
        if len(parts) == 2:
            normalized.append(f"{parts[0]}  {parts[1]}")
    inventory.write_text("\n".join(normalized) + "\n", encoding="utf-8")
    run(
        "probe_canonical_final.py",
        "--bundle",
        str(bundle),
        "--tree",
        args.tree,
        "--label",
        args.candidate_label,
        "--out",
        str(scratch),
    )
    run(
        "probe_canonical_provenance.py",
        "--bundle",
        str(bundle),
        "--inventory",
        str(inventory),
        "--out",
        str(scratch),
    )
    run(
        "probe_governance_r5.py",
        "--candidate",
        args.tree,
        "--publication",
        args.tree,
        "--label",
        args.candidate_label,
        "--publication-label",
        args.anchored_publication,
        "--out",
        str(scratch),
    )

    canonical = json.loads((scratch / "04_canonical_final.json").read_text(encoding="utf-8"))
    provenance = json.loads(
        (scratch / "07_canonical_provenance.json").read_text(encoding="utf-8")
    )
    governance = json.loads((scratch / "07_governance.json").read_text(encoding="utf-8"))

    check(
        "reconciler_clean",
        canonical["passed"] > 0 and not canonical["failed"],
        {
            "passed": canonical["passed"],
            "failed": canonical["failed"],
            "limitations": canonical["limitations"],
            "recomputed": canonical["recomputed"],
        },
    )
    check(
        "provenance_clean",
        provenance["passed"] > 0 and not provenance["failed"],
        {"passed": provenance["passed"], "failed": provenance["failed"]},
    )
    check(
        "governance_clean",
        governance["passed"] > 0 and not governance["failed"],
        {
            "passed": governance["passed"],
            "failed": governance["failed"],
            "counts": governance["authorized_path_count"],
            "delta": governance["delta"],
        },
    )

    payload = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "Task 5 (late) - repaired candidate anchored execution",
        "candidate": args.candidate_label,
        "anchored_publication": args.anchored_publication,
        "branch_tip_at_measurement": args.current_tip,
        "bundle": str(bundle),
        "mirror": str(mirror),
        "reconciler": {
            "passed": canonical["passed"],
            "failed": canonical["failed"],
            "limitations": canonical["limitations"],
            "recomputed": canonical["recomputed"],
        },
        "provenance": {
            "passed": provenance["passed"],
            "failed": provenance["failed"],
            "checks": {
                entry["check"]: entry["status"] for entry in provenance["checks"]
            },
        },
        "governance": {
            "passed": governance["passed"],
            "failed": governance["failed"],
            "counts": governance["authorized_path_count"],
            "publication_delta": governance["delta"],
        },
        "checks": checks,
        "passed": sum(1 for entry in checks if entry["status"] == "PASS"),
        "failed": [entry["check"] for entry in checks if entry["status"] == "FAIL"],
        "verdict": "ANCHORED_RECONCILED"
        if not any(entry["status"] == "FAIL" for entry in checks)
        else "NOT_RECONCILED",
        "note": "the three R5 probes are reused unaltered, so the repaired candidate "
        "is measured by the same instruments as the pinned one; the producer's own "
        "tests and its own 57-control report are not counted as this record's evidence",
        "scope": {
            "production_modifications": "none",
            "provider_collection": "none",
            "admission_or_activation": "none",
        },
    }
    (out / "10_repaired_anchored_run.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "verdict": payload["verdict"],
                "passed": payload["passed"],
                "failed": payload["failed"],
                "recomputed": payload["reconciler"]["recomputed"],
                "admitted_paths": payload["governance"]["counts"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
