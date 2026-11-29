#!/usr/bin/env python3
"""Pin the corrective commit and the final Wave 4 candidate.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

The R3 audit pinned ``14eaa8f5b`` and found eight regressions plus eleven
rewritten Bloc 4 evidence files.  Agent 1 then published ``35985fe`` (restore
the eleven files, align four P3 test modules) and ``12298a610`` (a real binding
surface, a positive acceptance control, and the I22-06 canonicalisation).

This probe measures what each commit touches, proves the eleven protected files
are byte-identical to the authorized baseline again, and records which canonical
bundle belongs to which commit.  It does not re-run the suite.

  B5_REPO=<repo> B5_BUNDLES=<canonical_runs> B5_FINAL_WT=<pin at FINAL> \
    python probes/probe_pin_r5.py
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys

REPO = pathlib.Path(os.environ["B5_REPO"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
RAW_ROOT = pathlib.Path(os.environ["B5_BUNDLES"]).resolve()
FINAL_WT = pathlib.Path(os.environ["B5_FINAL_WT"]).resolve()

PREVIOUS_AUDIT = "17f1ebaab74e5c6e856d4090362435b2212774ef"
PUBLICATION = "b9bb1dd7330789b1ef057f3122cc2d928e8a8c96"
PACKAGE = "231dc0909e1a593c9c756b0c0eb615a637265235"
REPAIR = "14eaa8f5b4a7b46b1ceb0188cada5d1cec408ea9"
CORRECTIVE = "35985fe43ecb60e2870c910df3a1ce492a43c1fb"
FINAL = "12298a610d8490f1f5272c8806015faec37c3af2"
FINAL_PUBLICATION = "15dbd38a00020ccfa0423bfe515650b42d350860"
PROTECTED_PREFIX = "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_04/"

CHECKS: list[dict] = []


def check(cid, claim, expected, observed, ok, note=""):
    CHECKS.append({"check_id": cid, "claim": claim, "expected": expected,
                   "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True,
                          encoding="utf-8", errors="replace", check=False).stdout.strip()


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bundle(name: str) -> dict:
    raw = RAW_ROOT / name
    evidence_path = raw / "evidence.json"
    if not evidence_path.is_file():
        return {"present": False, "raw_dir": str(raw)}
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    collection = json.loads((raw / "collection.json").read_text(encoding="utf-8"))
    return {
        "present": True,
        "raw_dir": str(raw),
        "measured_commit": evidence.get("ownership", {}).get("commit"),
        "branch": evidence.get("ownership", {}).get("branch"),
        "test_outcome": evidence.get("verdict", {}).get("test_outcome"),
        "counts": evidence.get("verdict", {}).get("counts"),
        "assurance": evidence.get("verdict", {}).get("assurance"),
        "collected": collection.get("count"),
        "collection_digest": collection.get("digest"),
        "exit": collection.get("exit_code"),
        "restored_paths": len(evidence.get("restoration", {}).get("paths") or []),
        "tree_clean_after": evidence.get("tree", {}).get("clean_after"),
        "interrupted": evidence.get("interrupted"),
        "has_junit": (raw / "junit_0.xml").is_file(),
        "evidence_sha256": sha256(evidence_path),
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    check("P5-00", "the previous audit commit is what this cycle succeeds",
          PREVIOUS_AUDIT, git("rev-parse", PREVIOUS_AUDIT), git("rev-parse", PREVIOUS_AUDIT) == PREVIOUS_AUDIT)
    check("P5-01", "the final candidate exists", FINAL, git("rev-parse", FINAL),
          git("rev-parse", FINAL) == FINAL)
    check("P5-02", "the final candidate descends from the corrective commit",
          f"{CORRECTIVE} -> 1ca346813 -> {FINAL}",
          git("log", "--format=%h %p %s", "-3", FINAL).splitlines(),
          git("rev-parse", f"{FINAL}^") == "1ca3468135b1d63e2133913d0769f04fc581289b"
          and git("rev-parse", f"{FINAL}^^") == CORRECTIVE,
          "the evidence-only publication sits between the corrective commit and the final code")
    check("P5-03", "the corrective commit descends from the residual repair",
          f"{REPAIR} -> {CORRECTIVE}",
          git("rev-parse", f"{CORRECTIVE}^") == REPAIR,
          git("rev-parse", f"{CORRECTIVE}^") == REPAIR)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=FINAL_WT, capture_output=True,
                          encoding="utf-8", check=False).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=FINAL_WT, capture_output=True,
                           encoding="utf-8", check=False).stdout.strip()
    check("P5-04", "the audit pin is the final candidate and is clean",
          {"head": FINAL, "dirty": "empty"}, {"head": head, "dirty": dirty.splitlines()[:5]},
          head == FINAL and not dirty)
    published = git("rev-parse", "origin/agent/crypto-sensor-fabric-b5-wave2-r1")
    publication_delta = git("diff", "--name-only", FINAL, FINAL_PUBLICATION).splitlines()
    check("P5-05", "the final code candidate is published with an evidence-only head",
          {"head": FINAL_PUBLICATION, "parent": FINAL, "evidence_only": True},
          {"head": published, "parent": git("rev-parse", f"{FINAL_PUBLICATION}^"),
           "non_evidence": [path for path in publication_delta
                            if "/src/" in path or "/tests/" in path]},
          published == FINAL_PUBLICATION
          and git("rev-parse", f"{FINAL_PUBLICATION}^") == FINAL
          and not [path for path in publication_delta
                   if "/src/" in path or "/tests/" in path],
          "the branch is the producer's; this audit does not merge or promote it")

    # -- the eleven protected files --------------------------------------------
    protected = sorted(git("diff", "--name-only", REPAIR, CORRECTIVE, "--",
                           PROTECTED_PREFIX).splitlines())
    check("P5-06", "the corrective commit names exactly the eleven protected files",
          "11 Bloc 4 evidence JSON files",
          {"count": len(protected), "files": protected},
          len(protected) == 11 and all(path.startswith(PROTECTED_PREFIX) for path in protected))
    rows = []
    for path in protected:
        baseline_pkg = git("rev-parse", f"{PACKAGE}:{path}")
        baseline_pub = git("rev-parse", f"{PUBLICATION}:{path}")
        corrected = git("rev-parse", f"{CORRECTIVE}:{path}")
        final = git("rev-parse", f"{FINAL}:{path}")
        tree_hash = sha256(FINAL_WT / path) if (FINAL_WT / path).is_file() else None
        blob_bytes = subprocess.run(["git", "cat-file", "blob", final], cwd=REPO,
                                    capture_output=True, check=False).stdout
        rows.append({"path": path, "package_blob": baseline_pkg, "publication_blob": baseline_pub,
                     "corrective_blob": corrected, "final_blob": final,
                     "tree_sha256": tree_hash,
                     "sha256": hashlib.sha256(blob_bytes).hexdigest(),
                     "matches_package": baseline_pkg == corrected == final,
                     "matches_publication": baseline_pub == corrected == final,
                     "tree_matches_blob": tree_hash == hashlib.sha256(blob_bytes).hexdigest()})
    check("P5-07", "every protected file is byte-identical to the authorized baseline",
          "11/11 blobs equal at package, publication, corrective and final",
          {"matched": sum(1 for row in rows if row["matches_package"]
                          and row["matches_publication"] and row["tree_matches_blob"]),
           "total": len(rows),
           "failures": [row["path"] for row in rows
                        if not (row["matches_package"] and row["matches_publication"]
                                and row["tree_matches_blob"])]},
          len(rows) == 11 and all(row["matches_package"] and row["matches_publication"]
                                  and row["tree_matches_blob"] for row in rows))
    check("P5-08", "the repair's rewrite is undone, not merely overwritten by another dump",
          "the final bytes equal the accepted baseline bytes",
          {row["path"].split("/")[-1]: row["sha256"][:16] for row in rows},
          all(row["matches_package"] and row["matches_publication"] for row in rows),
          "each blob was compared at 231dc0909 and b9bb1dd7, not only to the repair's parent")

    # -- what each commit touches ---------------------------------------------
    corrective_delta = sorted(git("diff", "--name-only", REPAIR, CORRECTIVE).splitlines())
    corrective_tests = [path for path in corrective_delta if "/tests/" in path]
    corrective_evidence = [path for path in corrective_delta if PROTECTED_PREFIX in path]
    corrective_bundles = [path for path in corrective_delta if "/canonical_runs/" in path]
    corrective_other = [path for path in corrective_delta
                        if path not in corrective_tests + corrective_evidence + corrective_bundles]
    check("P5-09", "the corrective commit restores the evidence and amends four test modules",
          "11 evidence + 4 tests + the superseded r3 bundle, no production source",
          {"tests": corrective_tests, "evidence": len(corrective_evidence),
           "superseded_bundle_files": len(corrective_bundles), "other": corrective_other},
          len(corrective_tests) == 4 and len(corrective_evidence) == 11
          and not corrective_other)

    final_delta = sorted(git("diff", "--name-only", "1ca346813", FINAL).splitlines())
    final_sources = [path for path in final_delta if "/src/" in path]
    final_tests = [path for path in final_delta if "/tests/" in path]
    final_evidence = [path for path in final_delta
                      if "/evidence/" in path and "/tests/" not in path]
    check("P5-10", "the final candidate changes implementation and its controls only",
          "3 source files + 4 test modules, no evidence rewrite",
          {"sources": final_sources, "tests": final_tests, "evidence": final_evidence},
          len(final_sources) == 3 and len(final_tests) == 4 and not final_evidence)
    check("P5-11", "the final candidate does not rewrite the protected baseline",
          "zero protected paths in the final delta",
          [path for path in protected if path in final_delta],
          not any(path in final_delta for path in protected))
    between = git("log", "--format=%H", f"{CORRECTIVE}..{FINAL}").splitlines()
    evidence_only = git("diff", "--name-only", CORRECTIVE, "1ca346813").splitlines()
    check("P5-12", "the evidence publication between them is evidence-only and superseded",
          "2 commits: one evidence publication, one code/control delta",
          {"between": between,
           "evidence_only_non_evidence": [path for path in evidence_only
                                          if "/src/" in path or "/tests/" in path]},
          len(between) == 2 and not [path for path in evidence_only
                                     if "/src/" in path or "/tests/" in path],
          "1ca346813 published the r4 bundle at 35985fe; 12298a610 supersedes it with the "
          "I22-06 and positive-path work")

    # -- canonical bundles -----------------------------------------------------
    r2 = bundle("b5-wave4-r2")
    r3 = bundle("b5-wave4-r3")
    r4 = bundle("b5-wave4-r4")
    r5 = bundle("b5-wave4-r5")
    check("P5-13", "the accepted publication bundle remains the GREEN r2 run",
          "GREEN at b9bb1dd7",
          {key: r2.get(key) for key in ("measured_commit", "test_outcome", "counts",
                                        "collected", "collection_digest")},
          r2.get("measured_commit") == PUBLICATION and r2.get("test_outcome") == "GREEN")
    check("P5-14", "the superseded repair bundle remains RED and is not inherited",
          "RED at 14eaa8f5b, 8 failed",
          {key: r3.get(key) for key in ("measured_commit", "test_outcome", "counts")},
          r3.get("measured_commit") == REPAIR and r3.get("test_outcome") == "RED"
          and (r3.get("counts") or {}).get("failed") == 8)
    check("P5-15", "the corrective commit has its own completed GREEN run",
          "GREEN at 35985fe, 0 failed",
          {key: r4.get(key) for key in ("measured_commit", "test_outcome", "counts")},
          r4.get("measured_commit") == CORRECTIVE and r4.get("test_outcome") == "GREEN"
          and (r4.get("counts") or {}).get("failed") == 0)
    check("P5-16", "the final candidate has its own canonical bundle, measured at it",
          f"GREEN at {FINAL}",
          {key: r5.get(key) for key in ("measured_commit", "test_outcome", "counts",
                                        "collected", "collection_digest", "assurance",
                                        "restored_paths", "tree_clean_after")},
          r5.get("measured_commit") == FINAL and r5.get("test_outcome") == "GREEN"
          and (r5.get("counts") or {}).get("failed") == 0
          and (r5.get("counts") or {}).get("errored") == 0)
    check("P5-17", "the final universe is the corrected universe, not the historical one",
          "more nodes than r4; a different collection digest",
          {"r4": [r4.get("collected"), r4.get("collection_digest")],
           "r5": [r5.get("collected"), r5.get("collection_digest")]},
          (r5.get("collected") or 0) > (r4.get("collected") or 0)
          and r5.get("collection_digest") != r4.get("collection_digest"),
          "the four amended modules add controls; the RED r3 result is not reused")
    check("P5-18", "the final bundle is complete, restored and uninterrupted",
          "ANCHORED_COMPLETE / 11 restored paths / clean tree",
          {key: r5.get(key) for key in ("assurance", "restored_paths", "tree_clean_after",
                                        "interrupted", "has_junit")},
          r5.get("assurance") == "ANCHORED_COMPLETE" and r5.get("restored_paths") == 11
          and r5.get("tree_clean_after") is True and r5.get("interrupted") is False
          and r5.get("has_junit") is True)
    committed_evidence = subprocess.run(
        ["git", "show", f"{FINAL_PUBLICATION}:quant-lab/research/crypto_foundry/"
                        "sensor_fabric/evidence/bloc_05/canonical_runs/b5-wave4-r5/evidence.json"],
        cwd=REPO, capture_output=True, check=False).stdout
    check("P5-22", "the published head contains the exact r5 bytes this audit reconciles",
          r5.get("evidence_sha256"),
          hashlib.sha256(committed_evidence).hexdigest(),
          bool(committed_evidence)
          and hashlib.sha256(committed_evidence).hexdigest() == r5.get("evidence_sha256"),
          "the run was measured from the producer worktree and is now committed unchanged")
    committed_mismatch = {}
    for name in ("collection.json", "partition_0.json", "guard_baseline.json",
                 "junit_0.xml", "results_0.jsonl", "evidence.json"):
        blob = subprocess.run(
            ["git", "show", f"{FINAL_PUBLICATION}:quant-lab/research/crypto_foundry/"
                             f"sensor_fabric/evidence/bloc_05/canonical_runs/b5-wave4-r5/{name}"],
            cwd=REPO, capture_output=True, check=False).stdout
        if hashlib.sha256(blob).hexdigest() != sha256(RAW_ROOT / "b5-wave4-r5" / name):
            committed_mismatch[name] = hashlib.sha256(blob).hexdigest()
    check("P5-23", "all six committed r5 artifacts equal the retained bundle bytes",
          "0 mismatched", committed_mismatch or "0 mismatched", not committed_mismatch,
          "the inventory in this record describes the published bundle, not a working copy")

    # -- the positive path and the shipped off state --------------------------
    policy_text = (FINAL_WT / "quant-lab/src/crypto_sensor_fabric/normalization/consumer/policy.py").read_text(
        encoding="utf-8", errors="replace")
    binding_text = (FINAL_WT / "quant-lab/src/crypto_sensor_fabric/normalization/consumer/replay_binding.py").read_text(
        encoding="utf-8", errors="replace")
    golden_text = (FINAL_WT / "quant-lab/src/crypto_sensor_fabric/normalization/query/golden_replay.py").read_text(
        encoding="utf-8", errors="replace")
    check("P5-19", "the shipped replay capability remains off",
          "REPLAY_RECORD_BINDING_ESTABLISHED: bool = False",
          "REPLAY_RECORD_BINDING_ESTABLISHED: bool = False" in policy_text,
          "REPLAY_RECORD_BINDING_ESTABLISHED: bool = False" in policy_text)
    check("P5-20", "the shipped binding admission set remains empty",
          "OPERATOR_ADMITTED_BINDING_VERSIONS: frozenset[str] = frozenset()",
          "OPERATOR_ADMITTED_BINDING_VERSIONS: frozenset[str] = frozenset()" in binding_text,
          "OPERATOR_ADMITTED_BINDING_VERSIONS: frozenset[str] = frozenset()" in binding_text)
    check("P5-21", "the replay surface is a new version, not a silent reinterpretation",
          "b5-i22-golden-replay-3",
          "GOLDEN_REPLAY_VERSION = \"b5-i22-golden-replay-3\"" in golden_text,
          "GOLDEN_REPLAY_VERSION = \"b5-i22-golden-replay-3\"" in golden_text)

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "1 pin the corrective commit and the final candidate",
        "previous_audit": PREVIOUS_AUDIT,
        "publication": PUBLICATION,
        "canonical_package": PACKAGE,
        "residual_repair": REPAIR,
        "corrective_commit": CORRECTIVE,
        "final_candidate": FINAL,
        "final_publication": FINAL_PUBLICATION,
        "commits": {
            "corrective_delta": {"tests": corrective_tests, "protected": corrective_evidence,
                                 "superseded_bundle": corrective_bundles,
                                 "other": corrective_other},
            "final_delta": {"sources": final_sources, "tests": final_tests,
                            "evidence": final_evidence},
        },
        "protected_files": rows,
        "protected_files_restored": sum(1 for row in rows if row["matches_package"]
                                        and row["matches_publication"]),
        "bundles": {"r2_accepted": r2, "r3_red": r3, "r4_corrective": r4, "r5_final": r5},
        "checks": CHECKS,
        "checks_passed": sum(1 for row in CHECKS if row["status"] == "PASS"),
        "checks_total": len(CHECKS),
        "findings": [],
        "limitations": [
            "The final run was produced in the producer's worktree; this audit pin is detached.",
            "Host independence is not established; only one host is available.",
        ],
    }
    (OUT / "01_pin.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    for row in CHECKS:
        print(row["status"], row["check_id"], str(row["observed"])[:140])
    print(f"pin: {payload['checks_passed']}/{payload['checks_total']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
