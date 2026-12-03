#!/usr/bin/env python3
"""Build the retained-bundle identity record (results/01_bundle_identity.json).

Recomputes every digest of the retained final5 bundle, compares it with the
bundle's own SHA256SUMS.txt, with the runner's own copy of the same run, and with
the anchor the run recorded.  Nothing is executed here.

  python probes/build_bundle_identity.py --bundle <dir> --mirror <dir> \\
      --anchor <json> --expected-count N --expected-digest HEX --out results
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ARTIFACTS = (
    "collection.json",
    "evidence.json",
    "guard_baseline.json",
    "junit_0.xml",
    "partition_0.json",
    "results_0.jsonl",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_sums(path: Path) -> dict[str, str]:
    entries = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, name = line.split()[0], line.split()[-1].lstrip("*")
        entries[name] = digest
    return entries


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--mirror", required=True)
    parser.add_argument("--anchor", required=True)
    parser.add_argument("--expected-count", type=int, required=True)
    parser.add_argument("--expected-digest", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    bundle = Path(args.bundle)
    mirror = Path(args.mirror)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    checks: list[dict] = []

    def check(name: str, ok: bool, detail) -> None:
        checks.append({"check": name, "status": "PASS" if ok else "FAIL", "detail": detail})

    declared = parse_sums(bundle / "SHA256SUMS.txt")
    recomputed = {name: sha256(bundle / name) for name in ARTIFACTS}
    check(
        "retained_digests_match_bundle_manifest",
        all(declared.get(name) == recomputed[name] for name in ARTIFACTS),
        {
            "declared": {name: declared.get(name) for name in ARTIFACTS},
            "recomputed": recomputed,
        },
    )

    mirrored = {
        name: (sha256(mirror / name) if (mirror / name).is_file() else None)
        for name in ARTIFACTS
    }
    check(
        "runner_copy_is_byte_identical",
        all(mirrored[name] == recomputed[name] for name in ARTIFACTS),
        {"mirror": str(mirror), "digests": mirrored},
    )

    collection = json.loads((bundle / "collection.json").read_text(encoding="utf-8"))
    evidence = json.loads((bundle / "evidence.json").read_text(encoding="utf-8"))
    anchor = json.loads(Path(args.anchor).read_text(encoding="utf-8"))["collection"]
    check(
        "collection_matches_expected_anchor",
        collection["count"] == args.expected_count
        and collection["digest"] == args.expected_digest,
        {
            "expected": {"count": args.expected_count, "digest": args.expected_digest},
            "collection": {"count": collection["count"], "digest": collection["digest"]},
        },
    )
    check(
        "recorded_anchor_matches_expected_anchor",
        anchor["count"] == args.expected_count and anchor["digest"] == args.expected_digest,
        {"anchor": {"count": anchor["count"], "digest": anchor["digest"]}},
    )
    check(
        "run_is_owned_by_the_pinned_candidate",
        evidence["ownership"]["commit"] == args.label,
        evidence["ownership"],
    )

    payload = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "Task 1 - final5 bundle identity",
        "candidate": args.label,
        "bundle": str(bundle),
        "mirror": str(mirror),
        "artifacts": len(ARTIFACTS),
        "checks": checks,
        "passed": sum(1 for entry in checks if entry["status"] == "PASS"),
        "failed": [entry["check"] for entry in checks if entry["status"] == "FAIL"],
        "digests": recomputed,
        "bundle_manifest_sha256": sha256(bundle / "SHA256SUMS.txt"),
    }
    (out / "01_bundle_identity.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps({"passed": payload["passed"], "failed": payload["failed"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
