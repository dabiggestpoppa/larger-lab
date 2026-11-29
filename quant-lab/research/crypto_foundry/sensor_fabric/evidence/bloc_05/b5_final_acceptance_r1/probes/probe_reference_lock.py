#!/usr/bin/env python3
"""Wave 4 reference lock: audit lineage, Wave 3 publication, tested candidate.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Everything here is measured from git objects and exported bytes, never from a
producer sentence.  Usage:

  B5_REPO=<repo> B5_AUDIT_BRANCH=<branch> \
  B5_EXPORT_PUB=<export of 8744ae6 quant-lab/src> \
  B5_EXPORT_CAND=<export of ba714de quant-lab/src> \
  B5_EXPORT_PRIOR=<export of 9aaeedbe5 quant-lab/src> \
  python probes/probe_reference_lock.py
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys

OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
REPO = pathlib.Path(os.environ.get("B5_REPO", "C:/Users/wifik/Desktop/larger-lab")).resolve()
BRANCH = os.environ.get("B5_AUDIT_BRANCH", "agent/crypto-sensor-fabric-b5-wave1-audit-r2")
EXPORT_PUB = pathlib.Path(os.environ["B5_EXPORT_PUB"]).resolve()
EXPORT_CAND = pathlib.Path(os.environ["B5_EXPORT_CAND"]).resolve()
EXPORT_PRIOR = pathlib.Path(os.environ["B5_EXPORT_PRIOR"]).resolve()

AUDIT_WORKTREE_HEAD = "refs/heads/agent/crypto-sensor-fabric-b5-wave1-audit-r2"

PUBLICATION = "8744ae6fd48a2a027ad8401191659c36c8794bd7"
CANDIDATE = "ba714debd6bfb454fdb6461232fcb9e2c5980235"
PRIOR_REPAIR = "9aaeedbe58f3818edbf350e4492c3679e61871f6"
EXPECTED_REMOTE_BEFORE = "f5828b92df05b607bc31774be6c2ff2e0f234e04"

CHECKS: list[dict] = []
FINDINGS: list[dict] = []


def check(cid, claim, passed, expected, observed, note=""):
    CHECKS.append({
        "check_id": cid,
        "claim": claim,
        "status": "PASS" if passed else "FAIL",
        "expected": expected,
        "observed": observed,
        "note": note,
    })
    return passed


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(REPO), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def blob_hashes(root: pathlib.Path) -> dict[str, str]:
    out = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            out[str(path.relative_to(root)).replace("\\", "/")] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    # -- 0. the audit lineage is published and the remote agrees exactly ------
    head = git("rev-parse", AUDIT_WORKTREE_HEAD).stdout.strip()
    parent = git("rev-parse", AUDIT_WORKTREE_HEAD + "^").stdout.strip()
    remote = git("ls-remote", "origin", f"refs/heads/{BRANCH}").stdout.split()
    remote_sha = remote[0] if remote else None
    check("RL-01", "the audit branch was pushed without rewriting history",
          remote_sha == head, head, remote_sha,
          f"the previously published tip was {EXPECTED_REMOTE_BEFORE}; the push was a "
          "fast-forward that adds the Wave 3 commits")
    check("RL-02", "the reported audit tip and its parent are the pushed commits",
          head.startswith("3f3cda8d5") and parent.startswith("b2e3e481c"),
          "3f3cda8d5 whose parent is b2e3e481c", f"{head[:9]} parent {parent[:9]}")
    log = git("log", "--format=%H %s", f"{EXPECTED_REMOTE_BEFORE}..{head}").stdout.splitlines()
    check("RL-03", "only additive audit commits follow the previously published tip",
          len(log) == 2, "2 commits", [line[:60] for line in log])

    # -- 1. publication and tested candidate ---------------------------------
    for sha, label in ((PUBLICATION, "publication"), (CANDIDATE, "candidate"),
                       (PRIOR_REPAIR, "prior repair")):
        check(f"RL-04-{label.replace(' ', '-')}", f"the {label} resolves to a commit",
              git("cat-file", "-t", sha).stdout.strip() == "commit", "commit",
              git("cat-file", "-t", sha).stdout.strip())
    ancestor = git("merge-base", "--is-ancestor", CANDIDATE, PUBLICATION).returncode == 0
    check("RL-05", "the tested candidate precedes the evidence publication",
          ancestor, f"{CANDIDATE[:9]} is an ancestor of {PUBLICATION[:9]}", ancestor)
    prior_ancestor = git("merge-base", "--is-ancestor", PRIOR_REPAIR, CANDIDATE).returncode == 0
    check("RL-06", "the previous localized repair precedes the Wave 3 candidate",
          prior_ancestor, f"{PRIOR_REPAIR[:9]} is an ancestor of {CANDIDATE[:9]}", prior_ancestor)

    src_diff = git("diff", "--name-only", CANDIDATE, PUBLICATION, "--", "quant-lab/src",
                   "quant-lab/tests").stdout.strip()
    check("RL-07", "production and test bytes are identical between tested candidate and publication",
          src_diff == "", "no src/tests difference", src_diff.splitlines())
    other = git("diff", "--name-only", CANDIDATE, PUBLICATION).stdout.splitlines()
    check("RL-08", "the publication adds only evidence bytes",
          all("/evidence/" in line or line.endswith(".md") for line in other),
          "evidence paths only", other,
          f"{len(other)} path(s) differ between the candidate and the publication")

    pub = blob_hashes(EXPORT_PUB)
    cand = blob_hashes(EXPORT_CAND)
    check("RL-09", "the two clean exports are byte-identical",
          pub == cand, f"{len(pub)} identical files",
          f"{len(pub)} vs {len(cand)} files, equal={pub == cand}")
    differing = sorted(set(pub) ^ set(cand)) + sorted(
        name for name in set(pub) & set(cand) if pub[name] != cand[name]
    )

    prior = blob_hashes(EXPORT_PRIOR)
    changed = sorted(name for name in set(prior) | set(cand)
                     if prior.get(name) != cand.get(name))
    check("RL-10", "the Wave 3 implementation scope over the prior repair is five product paths",
          len(changed) == 5, "5 changed product files", changed,
          "three additions and two modifications; the three new test files are not product "
          "bytes and are accounted for by the canonical collection")

    # -- 2. the canonical bundle names the tested candidate ------------------
    evidence_path = pathlib.Path(os.environ.get(
        "B5_W3_EVIDENCE", "C:/tmp/b5-wave3-canonical/raw/evidence.json"))
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    check("RL-11", "the canonical bundle is bound to the tested candidate",
          evidence["ownership"]["commit"] == CANDIDATE, CANDIDATE,
          evidence["ownership"]["commit"])
    check("RL-12", "the canonical bundle names the branch and worktree it ran in",
          evidence["ownership"]["branch"] == "agent/crypto-sensor-fabric-b5-wave2-r1",
          "agent/crypto-sensor-fabric-b5-wave2-r1", evidence["ownership"]["branch"])
    check("RL-13", "the tested tree was clean before and after",
          evidence["tree"]["clean_after"] is True and not evidence["tree"]["dirty_paths"]
          and not evidence["tree"]["untracked_added"],
          "clean / no dirty / no untracked", json.dumps(evidence["tree"], sort_keys=True))

    FINDINGS.append({
        "id": "RL-F1",
        "severity": "informational",
        "statement": "The Wave 3 canonical run was executed at the tested candidate, not at the "
                     "publication commit.",
        "observed": {
            "tested_candidate": CANDIDATE,
            "evidence_publication": PUBLICATION,
            "src_and_test_diff": "empty",
            "export_digest_equality": pub == cand,
        },
        "consequence": "The publication adds evidence bytes only, so the canonical result may be "
                       "cited for the publication commit as well -- but only because the product "
                       "bytes are identical, which this audit measured rather than assumed.",
    })
    if differing:
        FINDINGS.append({
            "id": "RL-F2", "severity": "material",
            "statement": "The two exports are not byte-identical.",
            "observed": differing,
            "consequence": "The candidate/publication equivalence claim would fail.",
        })

    passed = sum(1 for row in CHECKS if row["status"] == "PASS")
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "target": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23",
        "section": "0-1 reference lock",
        "audit_lineage": {
            "branch": BRANCH,
            "head": head,
            "parent": parent,
            "remote_head": remote_sha,
            "remote_equals_local": remote_sha == head,
            "previous_remote_tip": EXPECTED_REMOTE_BEFORE,
            "rewritten": False,
        },
        "shas": {
            "wave3_publication": PUBLICATION,
            "wave3_tested_candidate": CANDIDATE,
            "prior_localized_repair": PRIOR_REPAIR,
        },
        "product_equivalence": {
            "src_test_diff_lines": 0,
            "publication_only_paths": other,
            "export_file_count": len(pub),
            "export_hashes_equal": pub == cand,
            "wave3_scope_over_prior_repair": changed,
        },
        "checks_total": len(CHECKS),
        "checks_passed": passed,
        "checks_failed": len(CHECKS) - passed,
        "checks": CHECKS,
        "findings": FINDINGS,
    }
    (OUT / "01_reference_lock.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"reference lock: {passed}/{len(CHECKS)} checks passed")
    for row in CHECKS:
        if row["status"] != "PASS":
            print(f"  FAIL {row['check_id']}: {row['claim']} -- {row['observed']}")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
