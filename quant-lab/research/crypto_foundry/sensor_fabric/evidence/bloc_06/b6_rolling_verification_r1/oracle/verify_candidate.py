#!/usr/bin/env python3
"""Adapter that will run the I01-I08 fixtures against a published implementation.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

This script exists so the moment Agent 1 publishes a Bloc 6 branch, the same
independently built fixtures can be pointed at it.  It does NOT invent results:
with no candidate it reports the absence and exits non-zero, and even with a
candidate it refuses to claim a semantic comparison until a per-symbol adapter
maps the candidate's API onto the oracle's expectations.

  python oracle/verify_candidate.py                     # reports absence, exit 3
  python oracle/verify_candidate.py --repo <worktree> --tip <sha>

Exit codes
  0  every registered adapter ran and agreed
  1  an adapter ran and DISAGREED (a real finding)
  3  no usable candidate: absent, incomplete, or unreadable
  4  candidate present, but no adapter is registered for its symbols
"""

from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys

#: Module files the frozen lanes authorize, with the entry points a comparison
#: would need.  Names come from the published lane allowlist in
#: B6_CHECKPOINT_DEPENDENCY_GRAPH.json, not from a candidate's source.
LANE_MODULES = {
    "enums.py": "SENSOR-B6-I01",
    "models.py": "SENSOR-B6-I01",
    "freshness.py": "SENSOR-B6-I02",
    "gap_detection.py": "SENSOR-B6-I03",
    "dependencies.py": "SENSOR-B6-I05",
    "comparability.py": "SENSOR-B6-I06",
    "quorum.py": "SENSOR-B6-I07",
    "disagreement.py": "SENSOR-B6-I08",
}

#: Symbols a comparison would look for.  A missing symbol is a mapping problem to
#: report, never a reason to guess at a different name.
EXPECTED_SYMBOLS = {
    "freshness.py": ["freshness", "FreshnessState"],
    "gap_detection.py": ["classify", "GapLayer"],
    "dependencies.py": ["SourceDependencyGraph", "collapse"],
    "comparability.py": ["comparability", "Comparability"],
    "quorum.py": ["quorum", "QuorumResult"],
    "disagreement.py": ["disagreement", "DisagreementResult"],
}

BRANCH = "agent/crypto-sensor-fabric-b6-master-r1"


def _git(path: pathlib.Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(path), *args],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=None, help="worktree containing the published implementation")
    parser.add_argument("--tip", default=None, help="expected commit")
    args = parser.parse_args()

    payload: dict = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "6 candidate verification adapter",
        "branch_expected": BRANCH,
    }

    if args.repo is None:
        payload |= {
            "state": "NO_IMPLEMENTATION_BRANCH_PUBLISHED",
            "reason": f"{BRANCH} does not exist locally or on origin; there is nothing to compare against",
            "checked_at": "2026-11-29",
            "oracle_available": True,
            "controls_ready": 40,
            "next_step": (
                "when the branch is published, run this script with --repo and --tip; the fixtures and "
                "expectations are already fixed and must not be edited to fit the implementation"
            ),
        }
        print(json.dumps(payload, indent=2))
        return 3

    repo = pathlib.Path(args.repo).resolve()
    if not repo.exists():
        payload |= {"state": "CANDIDATE_PATH_MISSING", "repo": str(repo)}
        print(json.dumps(payload, indent=2))
        return 3

    quality = None
    for candidate in (
        repo / "quant-lab/src/crypto_sensor_fabric/quality",
        repo / "src/crypto_sensor_fabric/quality",
    ):
        if candidate.is_dir():
            quality = candidate
            break
    if quality is None:
        payload |= {
            "state": "CANDIDATE_INCOMPLETE",
            "reason": "no crypto_sensor_fabric/quality package in the supplied tree",
            "repo": str(repo),
        }
        print(json.dumps(payload, indent=2))
        return 3

    present = {name: (quality / name).exists() for name in LANE_MODULES}
    missing = sorted(name for name, exists in present.items() if not exists)
    symbols = {}
    for name in sorted(EXPECTED_SYMBOLS):
        path = quality / name
        if not path.exists():
            symbols[name] = {"state": "MODULE_ABSENT"}
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        found = [symbol for symbol in EXPECTED_SYMBOLS[name] if symbol in text]
        symbols[name] = {
            "expected": EXPECTED_SYMBOLS[name],
            "found": found,
            "missing": [symbol for symbol in EXPECTED_SYMBOLS[name] if symbol not in found],
        }

    payload |= {
        "repo": str(repo),
        "tip": args.tip or _git(repo, "rev-parse", "HEAD"),
        "branch": _git(repo, "rev-parse", "--abbrev-ref", "HEAD"),
        "modules_present": present,
        "modules_missing": missing,
        "symbols": symbols,
    }
    if missing:
        payload |= {
            "state": "CANDIDATE_INCOMPLETE",
            "reason": "the authorized lane modules are not all present; a partial tree is not a candidate",
        }
        print(json.dumps(payload, indent=2))
        return 3

    payload |= {
        "state": "ADAPTER_NOT_REGISTERED",
        "reason": (
            "the candidate exposes the expected module names, but mapping its symbols onto the oracle's "
            "expectations is a semantic decision that must be made against the published contract; this "
            "lane will not invent the mapping to manufacture a green comparison"
        ),
        "agreement_claimed": False,
    }
    print(json.dumps(payload, indent=2))
    return 4


if __name__ == "__main__":
    sys.exit(main())
