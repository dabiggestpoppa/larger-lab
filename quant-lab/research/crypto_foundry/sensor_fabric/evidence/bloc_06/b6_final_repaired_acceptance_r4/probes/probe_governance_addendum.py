#!/usr/bin/env python3
"""Task 6 - governance addendum: the final manifest and the publication delta.

The R3 governance acceptance is not reopened.  This probe measures only what the
repair branch and its acceptance publication changed:

* the authorized-path count, MEASURED from the manifest rather than inherited
  from the historical 61 / 62 / 74 discrepancy;
* exact-file-only shape (no globs, no directory prefixes) and authorized roots;
* the manifest against the set of paths Bloc 6 actually added, derived from Git
  independently (same base commit as the in-repo admission control);
* the publication delta: which paths the acceptance publication added or changed,
  whether the manifest change is purely additive, and whether any tested quality
  mechanism changed.

  python probes/probe_governance_addendum.py --candidate <tree> \
      --publication <tree> --label <commit> --publication-label <commit> --out results

Writes ``results/06_governance_addendum.json``.
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
from pathlib import Path

#: the base the in-repo admission control derives its added-path set from
B6_BRANCH_BASE = "15dbd38a00020ccfa0423bfe515650b42d350860"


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
            f"git {' '.join(args)} failed in {tree}: "
            f"{(result.stderr or '').strip()[:400]}"
        )
    return result.stdout


def _literal_set(path: Path, name: str) -> set[str]:
    """Read ``NAME = frozenset({...})`` out of scope.py without importing it."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in node_assign_targets(tree):
        if node.targets and any(
            isinstance(target, ast.Name) and target.id == name
            for target in node.targets
        ):
            call = node.value
            if isinstance(call, ast.Call) and call.args:
                return set(ast.literal_eval(call.args[0]))
            return set(ast.literal_eval(call))
    raise KeyError(f"{name} not found in {path}")


def node_assign_targets(tree: ast.AST):
    return (node for node in ast.walk(tree) if isinstance(node, ast.Assign))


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

    scope_rel = "quant-lab/src/crypto_sensor_fabric/quality/scope.py"
    checks: list[dict] = []

    def check(name: str, ok: bool, detail) -> None:
        checks.append(
            {"check": name, "status": "PASS" if ok else "FAIL", "detail": detail}
        )

    candidate_paths = _literal_set(candidate / scope_rel, "B6_AUTHORIZED_PATHS")
    publication_paths = _literal_set(publication / scope_rel, "B6_AUTHORIZED_PATHS")

    # 1. exact-file-only shape
    globs = sorted(path for path in publication_paths if "*" in path)
    prefixes = sorted(path for path in publication_paths if path.endswith("/"))
    check(
        "manifest_is_exact_file_only",
        not globs and not prefixes and bool(publication_paths),
        {"globs": globs, "directory_prefixes": prefixes, "entries": len(publication_paths)},
    )

    # 2. authorized roots
    roots = _literal_set(candidate / scope_rel, "B6_AUTHORIZED_ROOTS")
    # the manifest's own roots already end with "/", and ``within_authorized_roots``
    # in scope.py tests ``startswith(root)``, so mirror that exactly
    outside = sorted(
        path
        for path in publication_paths
        if not any(path.startswith(root) for root in roots)
    )
    check(
        "manifest_within_authorized_roots",
        not outside,
        {"roots": sorted(roots), "outside": outside},
    )

    # 3. the grant equals what Bloc 6 actually added, derived from Git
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
            line.removeprefix("quant-lab/")
            for line in raw.splitlines()
            if line.strip()
        }

    candidate_added = added(candidate)
    publication_added = added(publication)
    check(
        "candidate_grant_equals_added_paths",
        candidate_paths == candidate_added,
        {
            "granted": len(candidate_paths),
            "added": len(candidate_added),
            "granted_not_added": sorted(candidate_paths - candidate_added),
            "added_not_granted": sorted(candidate_added - candidate_paths),
        },
    )
    check(
        "publication_grant_equals_added_paths",
        publication_paths == publication_added,
        {
            "granted": len(publication_paths),
            "added": len(publication_added),
            "granted_not_added": sorted(publication_paths - publication_added),
            "added_not_granted": sorted(publication_added - publication_paths),
        },
    )

    # 4. the publication delta
    delta = [
        line
        for line in _git(
            publication, "diff", "--name-status", args.label, args.publication_label
        ).splitlines()
        if line.strip()
    ]
    changed_src = [
        line
        for line in _git(
            publication, "diff", "--name-only", args.label, args.publication_label, "--",
            "quant-lab/src",
        ).splitlines()
        if line.strip()
    ]
    check(
        "publication_changes_only_scope_and_evidence",
        changed_src == [scope_rel],
        {"src_changed": changed_src, "delta": delta},
    )

    scope_diff = _git(
        publication, "diff", "-U0", args.label, args.publication_label, "--", scope_rel
    )
    removed = [
        line for line in scope_diff.splitlines() if line.startswith("-") and not line.startswith("---")
    ]
    added_lines = [
        line for line in scope_diff.splitlines() if line.startswith("+") and not line.startswith("+++")
    ]
    check(
        "manifest_change_is_purely_additive",
        not removed and bool(added_lines),
        {"removed_lines": removed, "added_lines": added_lines},
    )

    grant_delta = publication_paths - candidate_paths
    check(
        "grant_delta_is_the_publication_evidence",
        all(
            path.startswith(
                "research/crypto_foundry/sensor_fabric/evidence/bloc_06/"
                "b6_repair_r3_acceptance/"
            )
            for path in grant_delta
        )
        and not (candidate_paths - publication_paths),
        {"added": sorted(grant_delta), "removed": sorted(candidate_paths - publication_paths)},
    )

    # 5. quality mechanism bytes are identical between candidate and publication
    mechanism_diff = _git(
        publication,
        "diff",
        "--stat",
        args.label,
        args.publication_label,
        "--",
        "quant-lab/src/crypto_sensor_fabric/quality",
    )
    check(
        "quality_mechanisms_unchanged_by_publication",
        changed_src == [scope_rel],
        {"stat": mechanism_diff.strip()},
    )

    payload = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "Task 6 - governance addendum (final manifest, publication delta)",
        "candidate": args.label,
        "publication": args.publication_label,
        "authorized_path_count": {
            "candidate": len(candidate_paths),
            "publication": len(publication_paths),
            "historical_discrepancy": {
                "published_report": 61,
                "r2_findings": 74,
                "r3_measured": 62,
                "r4_candidate": len(candidate_paths),
                "r4_publication": len(publication_paths),
            },
        },
        "checks": checks,
        "passed": sum(1 for entry in checks if entry["status"] == "PASS"),
        "failed": [entry["check"] for entry in checks if entry["status"] == "FAIL"],
        "delta": delta,
    }
    (out / "06_governance_addendum.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "counts": payload["authorized_path_count"],
                "passed": payload["passed"],
                "failed": payload["failed"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
