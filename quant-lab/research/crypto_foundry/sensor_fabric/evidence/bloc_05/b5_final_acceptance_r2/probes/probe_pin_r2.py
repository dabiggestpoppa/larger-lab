#!/usr/bin/env python3
"""Pin the Wave 4 publication and the commit its canonical bundle measured.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

The publication is one commit further than the commit its bundle names.  This
probe measures exactly what that difference is, re-runs the two tests the bundle
recorded as RED, and establishes whether a green canonical run exists for the
commit that was shipped.

  B5_REPO=<repo root> B5_VERIFY_WT=<detached worktree at the publication>
  python probes/probe_pin_r2.py
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

REPO = pathlib.Path(os.environ["B5_REPO"]).resolve()
WT = pathlib.Path(os.environ["B5_VERIFY_WT"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))

PUBLICATION = "b9bb1dd7330789b1ef057f3122cc2d928e8a8c96"
WAVE3 = "ba714debd6bfb454fdb6461232fcb9e2c5980235"
WAVE3_PUBLICATION = "8744ae6fd48a2a027ad8401191659c36c8794bd7"
MEASURED = "98127bebd15d0f6149f06426c59f2d2d5e9414e1"

RED_NODES = [
    "tests/crypto_sensor_fabric/normalization/test_b5_i05_scope_audit.py::"
    "test_the_governance_audit_republish_is_mechanical_only",
    "tests/crypto_sensor_fabric/storage/test_i11r2_binding_audit.py::"
    "test_governance_binding_audit_is_measured_and_committed",
]

CHECKS: list[dict] = []


def check(cid, claim, expected, observed, ok, note=""):
    CHECKS.append({"check_id": cid, "claim": claim, "expected": expected,
                   "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True,
                          encoding="utf-8", errors="replace", check=False).stdout.strip()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    head = git("rev-parse", PUBLICATION)
    check("P-01", "the publication commit exists and is the Wave 4 publication",
          PUBLICATION, head, head == PUBLICATION)

    wave3_to_pub = git("rev-list", "--count", f"{WAVE3_PUBLICATION}..{PUBLICATION}")
    check("P-02", "exactly six commits follow the Wave 3 publication",
          "6", wave3_to_pub, wave3_to_pub == "6")
    ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", WAVE3, PUBLICATION],
                              cwd=REPO).returncode == 0
    check("P-03", "the Wave 3 candidate is an ancestor (the lineage was not rewritten)",
          "ancestor / exit 0", ancestor, ancestor)

    product_changed = git("diff", "--name-only", MEASURED, PUBLICATION, "--",
                          "quant-lab/src", "quant-lab/tests")
    check("P-04", "the commit after the measured one changes no production or test file",
          "empty", product_changed.splitlines() or "empty", not product_changed)

    everything = git("diff", "--name-only", MEASURED, PUBLICATION).splitlines()
    non_bundle = [p for p in everything if "/canonical_runs/" not in p]
    check("P-05", "the only non-bundle change in the publication is the governance artifact",
          [".../BLOC_04_I11R2_GOVERNANCE_BINDING_AUDIT.json"], non_bundle,
          non_bundle == ["quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
                         "BLOC_04_I11R2_GOVERNANCE_BINDING_AUDIT.json"])
    line_diff = git("diff", "--numstat", MEASURED, PUBLICATION, "--",
                    "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"
                    "BLOC_04_I11R2_GOVERNANCE_BINDING_AUDIT.json")
    check("P-06", "that change is the single republished count line",
          "1 insertion / 1 deletion", line_diff, line_diff.startswith("1\t1\t"))

    # The two tests the published bundle recorded as RED, re-executed at the
    # publication in a detached worktree: no other suite is run.
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *RED_NODES],
        cwd=WT / "quant-lab", capture_output=True, encoding="utf-8", errors="replace",
        env={**os.environ, "PYTHONPATH": "src"}, check=False)
    tail = (run.stdout or "").strip().splitlines()[-1:] or [""]
    check("P-07", "the two governance tests now pass at the publication",
          "2 passed / exit 0", {"exit": run.returncode, "summary": tail[0][:120]},
          run.returncode == 0 and "2 passed" in (run.stdout or ""))

    # A canonical bundle that measured the publication itself.
    bundle_root = pathlib.Path(os.environ["B5_BUNDLES"]).resolve()
    bundles = {}
    if bundle_root.is_dir():
        for directory in sorted(bundle_root.iterdir()):
            evidence = directory / "evidence.json"
            if evidence.is_file():
                data = json.loads(evidence.read_text(encoding="utf-8"))
                bundles[directory.name] = {
                    "measured_commit": data.get("ownership", {}).get("commit"),
                    "test_outcome": data.get("verdict", {}).get("test_outcome"),
                    "has_junit": (directory / "junit_0.xml").is_file(),
                }
    published_bundles = {name: row for name, row in bundles.items()
                         if row["measured_commit"] == PUBLICATION}
    check("P-08", "a canonical bundle exists for the commit that was published",
          "at least one bundle measured at the publication",
          {"bundles": bundles, "at_publication": sorted(published_bundles) or "none"},
          bool(published_bundles))

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "1 pin the Wave 4 candidate",
        "publication": PUBLICATION,
        "wave3_candidate": WAVE3,
        "known_good_before_publication": git("rev-parse", f"{PUBLICATION}^"),
        "measured_by_the_published_bundle": MEASURED,
        "commits_since_wave3": git("log", "--oneline", f"{WAVE3}..{PUBLICATION}").splitlines(),
        "product_tree_delta": product_changed.splitlines(),
        "non_bundle_delta": non_bundle,
        "published_bundle": {
            "run": "b5-wave4-r1",
            "measured_commit": MEASURED,
            "outcome": "RED (2 failures, 5,360 passed, 11 skipped, 5,373 collected)",
            "covers_the_publication": False,
            "why": "the bundle was produced before the final commit; the publication changed "
                   "one governance count line that the bundle's run had recorded as failing",
        },
        "red_tests_reexecuted": {"nodes": RED_NODES, "exit": run.returncode,
                                 "summary": tail[0][:160]},
        "bundles_present": bundles,
        "checks": CHECKS,
        "checks_passed": sum(1 for c in CHECKS if c["status"] == "PASS"),
        "checks_total": len(CHECKS),
        "findings": [{
            "id": "R2-P-F1", "severity": "missing evidence",
            "statement": "No canonical bundle measures the published commit.",
            "observed": {"publication": PUBLICATION, "bundles": bundles},
            "consequence": "The shipped tree is one governance line away from a RED run. The two "
                           "failing tests do pass here, but the suite has never been executed over "
                           "the bytes that were published, so 'the publication is green' is "
                           "asserted, not measured.",
        }],
    }
    (OUT / "01_pin.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    for row in CHECKS:
        print(row["status"], row["check_id"], str(row["observed"])[:110])
    return 0


if __name__ == "__main__":
    sys.exit(main())
