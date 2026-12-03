#!/usr/bin/env python3
"""Task 5 - final repaired candidate reconciliation and manifest measurement.

The R3/R4 governance acceptance is not reopened.  This probe measures only the
final candidate and its evidence publication:

* the authorized-path count, MEASURED from each tree's manifest rather than
  inherited from the historical 61 / 62 / 74 discrepancy;
* exact-file-only shape and authorized roots;
* the grant against the set of paths Bloc 6 actually added, derived from Git
  independently;
* source / test / config equivalence between the tested candidate and the
  publication, with any prospective scope-manifest addition named explicitly;
* the publication delta itself.

  python probes/probe_governance_r5.py --candidate <tree> --publication <tree> \\
      --label <commit> --publication-label <commit> --out results

Writes ``results/07_governance.json``.
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
from pathlib import Path

#: the base the in-repo admission control derives its added-path set from
B6_BRANCH_BASE = "15dbd38a00020ccfa0423bfe515650b42d350860"

SCOPE_REL = "quant-lab/src/crypto_sensor_fabric/quality/scope.py"
EQUIVALENCE_ROOTS = (
    "quant-lab/src",
    "quant-lab/tests",
    "quant-lab/config",
)


def _git(tree: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(tree),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} failed in {tree}: {(result.stderr or '').strip()[:400]}"
        )
    return result.stdout


def _literal_set(path: Path, name: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name
            for target in node.targets
        ):
            call = node.value
            if isinstance(call, ast.Call) and call.args:
                return set(ast.literal_eval(call.args[0]))
            return set(ast.literal_eval(call))
    raise KeyError(f"{name} not found in {path}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--publication", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--publication-label", required=True)
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    candidate = Path(args.candidate).resolve()
    publication = Path(args.publication).resolve()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    checks: list[dict] = []

    def check(name: str, ok: bool, detail) -> None:
        checks.append(
            {"check": name, "status": "PASS" if ok else "FAIL", "detail": detail}
        )

    candidate_paths = _literal_set(candidate / SCOPE_REL, "B6_AUTHORIZED_PATHS")
    publication_paths = _literal_set(publication / SCOPE_REL, "B6_AUTHORIZED_PATHS")
    roots = _literal_set(candidate / SCOPE_REL, "B6_AUTHORIZED_ROOTS")

    check(
        "manifest_is_exact_file_only",
        bool(publication_paths)
        and not [path for path in publication_paths if "*" in path]
        and not [path for path in publication_paths if path.endswith("/")],
        {
            "entries": len(publication_paths),
            "globs": sorted(path for path in publication_paths if "*" in path),
            "directory_prefixes": sorted(
                path for path in publication_paths if path.endswith("/")
            ),
        },
    )
    outside = sorted(
        path for path in publication_paths if not any(path.startswith(root) for root in roots)
    )
    check(
        "manifest_within_authorized_roots",
        not outside,
        {"roots": sorted(roots), "outside": outside},
    )

    roots_repo = [f"quant-lab/{root}" for root in sorted(roots)]

    def added(tree: Path) -> set[str]:
        raw = _git(
            tree,
            "diff",
            "--name-only",
            "--diff-filter=A",
            B6_BRANCH_BASE,
            "--",
            *roots_repo,
        )
        return {
            line.removeprefix("quant-lab/") for line in raw.splitlines() if line.strip()
        }

    candidate_added = added(candidate)
    publication_added = added(publication)
    check(
        "candidate_grant_equals_git_added_paths",
        candidate_paths == candidate_added,
        {
            "granted": len(candidate_paths),
            "added": len(candidate_added),
            "granted_not_added": sorted(candidate_paths - candidate_added),
            "added_not_granted": sorted(candidate_added - candidate_paths),
        },
    )
    check(
        "publication_grant_equals_git_added_paths",
        publication_paths == publication_added,
        {
            "granted": len(publication_paths),
            "added": len(publication_added),
            "granted_not_added": sorted(publication_paths - publication_added),
            "added_not_granted": sorted(publication_added - publication_paths),
        },
    )

    # source / test / config equivalence between candidate and publication
    deltas = {}
    for root in EQUIVALENCE_ROOTS:
        deltas[root] = [
            line
            for line in _git(
                publication, "diff", "--name-status", args.label, args.publication_label, "--", root
            ).splitlines()
            if line.strip()
        ]
    non_evidence_changes = {
        root: entries for root, entries in deltas.items() if entries
    }
    check(
        "candidate_and_publication_are_source_equivalent",
        not non_evidence_changes,
        {"deltas": deltas, "changed_roots": sorted(non_evidence_changes)},
    )

    full_delta = [
        line
        for line in _git(
            publication, "diff", "--name-status", args.label, args.publication_label
        ).splitlines()
        if line.strip()
    ]
    check(
        "publication_delta_is_evidence_only",
        all(line.split("\t")[-1].endswith(".md") for line in full_delta if line.strip()),
        {"delta": full_delta},
    )

    grant_delta = publication_paths - candidate_paths
    removed = candidate_paths - publication_paths
    check(
        "manifest_change_is_purely_additive",
        not removed,
        {"added": sorted(grant_delta), "removed": sorted(removed)},
    )

    scope_diff = _git(
        publication, "diff", "-U0", args.label, args.publication_label, "--", SCOPE_REL
    )
    check(
        "scope_changed_only_by_manifest_literals",
        not scope_diff.strip() or all(
            line.startswith("+") or line.startswith("-") or line.startswith("@@")
            for line in scope_diff.splitlines()
            if line.strip()
        ),
        {"diff_present": bool(scope_diff.strip())},
    )

    payload = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "Task 5 - final candidate reconciliation",
        "candidate": args.label,
        "publication": args.publication_label,
        "authorized_path_count": {
            "candidate": len(candidate_paths),
            "publication": len(publication_paths),
            "git_added_at_candidate": len(candidate_added),
            "git_added_at_publication": len(publication_added),
            "history": {
                "published_report": 61,
                "r2_findings": 74,
                "r3_measured": 62,
                "r4_candidate": 62,
                "r4_publication": 66,
                "r5_candidate": len(candidate_paths),
                "r5_publication": len(publication_paths),
            },
        },
        "scope_delta": {
            "added": sorted(grant_delta),
            "removed": sorted(removed),
        },
        "checks": checks,
        "passed": sum(1 for entry in checks if entry["status"] == "PASS"),
        "failed": [entry["check"] for entry in checks if entry["status"] == "FAIL"],
        "delta": full_delta,
    }
    (out / "07_governance.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "counts": payload["authorized_path_count"],
                "passed": payload["passed"],
                "failed": payload["failed"],
                "delta": full_delta,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
