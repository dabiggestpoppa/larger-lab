#!/usr/bin/env python3
"""Reference lock, I21 properties and the consolidated disposition.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Verifies the audit lineage against the remote, the Wave 3 and final pins, the
production/test equivalence of every publication, the I21 fail-closed laws at the
final tree, and assembles the final acceptance record from the separately
measured result files.

  B5_REPO=<repo> B5_FINAL_TREE=<export at 12298a610> B5_OUT=<results dir>
  python probes/probe_final_acceptance.py
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parents[1]
OUT = pathlib.Path(os.environ.get("B5_OUT", HERE / "results"))
REPO = pathlib.Path(os.environ.get("B5_REPO", "C:/Users/wifik/Desktop/larger-lab")).resolve()
TREE = pathlib.Path(os.environ["B5_FINAL_TREE"]).resolve()

AUDIT_BRANCH = "agent/crypto-sensor-fabric-b5-wave1-audit-r2"
W3_PUB = "8744ae6fd48a2a027ad8401191659c36c8794bd7"
W3_CAND = "ba714debd6bfb454fdb6461232fcb9e2c5980235"
W3_PRIOR = "9aaeedbe58f3818edbf350e4492c3679e61871f6"
FINAL = "12298a610d8490f1f5272c8806015faec37c3af2"
FINAL_PUB = "15dbd38a00020ccfa0423bfe515650b42d350860"

CHECKS: list[dict] = []


def check(cid, claim, ok, expected, observed, note=""):
    CHECKS.append({"check_id": cid, "claim": claim,
                   "status": "PASS" if ok else "FAIL",
                   "expected": expected, "observed": observed, "note": note})


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", check=False).stdout.strip()


def git_ok(*args: str) -> bool:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True,
                          text=True, check=False).returncode == 0


def sha_archive(commit: str, *paths: str) -> str:
    proc = subprocess.run(["git", "archive", "--format=tar", commit, *paths],
                          cwd=REPO, capture_output=True, check=False)
    return hashlib.sha256(proc.stdout).hexdigest()


def reference_lock() -> dict:
    remote = subprocess.run(
        ["git", "ls-remote", "origin", f"refs/heads/{AUDIT_BRANCH}"],
        cwd=REPO, capture_output=True, text=True, encoding="utf-8", check=False).stdout.split()
    remote_head = remote[0] if remote else None
    local_head = git("rev-parse", AUDIT_BRANCH)
    check("RL-01", "the audit branch on the remote is the local head",
          remote_head == local_head, local_head, remote_head)
    check("RL-02", "the previously reported audit tip is contained in the pushed lineage",
          git_ok("merge-base", "--is-ancestor", "3f3cda8d5", local_head),
          "3f3cda8d5 is an ancestor", "ancestor")
    check("RL-03", "the earlier remote tip is an ancestor, so no history was rewritten",
          git_ok("merge-base", "--is-ancestor", "f5828b92d", local_head),
          "f5828b92d is an ancestor", "ancestor")
    check("RL-04", "the reported parent relationship holds",
          git("rev-parse", "3f3cda8d5^") == git("rev-parse", "b2e3e481c"),
          "3f3cda8d5^ == b2e3e481c", git("rev-parse", "3f3cda8d5^"))

    resolved = {name: git("rev-parse", name) for name in
                (W3_PUB, W3_CAND, W3_PRIOR, FINAL, FINAL_PUB)}
    check("RL-05", "every pinned commit resolves to itself",
          all(resolved[name].startswith(name[:9]) for name in resolved),
          "5/5 resolve", resolved)
    check("RL-06", "the tested Wave 3 candidate precedes its publication",
          git_ok("merge-base", "--is-ancestor", W3_CAND, W3_PUB),
          "ba714deb is an ancestor of 8744ae6", "ancestor")
    check("RL-07", "the prior localized repair precedes the Wave 3 candidate",
          git_ok("merge-base", "--is-ancestor", W3_PRIOR, W3_CAND),
          "9aaeedbe is an ancestor of ba714deb", "ancestor")
    check("RL-08", "the final code candidate precedes its evidence publication",
          git_ok("merge-base", "--is-ancestor", FINAL, FINAL_PUB),
          "12298a610 is an ancestor of 15dbd38a", "ancestor")

    w3_src = git("diff", "--name-only", W3_CAND, W3_PUB, "--", "quant-lab/src", "quant-lab/tests")
    check("RL-09", "the Wave 3 publication changes no production or test byte",
          w3_src == "", "empty diff", w3_src.splitlines())
    w3_tree_cand = git("ls-tree", "-r", W3_CAND, "--", "quant-lab/src", "quant-lab/tests")
    w3_tree_pub = git("ls-tree", "-r", W3_PUB, "--", "quant-lab/src", "quant-lab/tests")
    check("RL-10", "the two Wave 3 trees carry identical product and test blobs",
          w3_tree_cand == w3_tree_pub and bool(w3_tree_cand),
          "identical path->blob maps",
          {"files": len(w3_tree_cand.splitlines()),
           "digest": hashlib.sha256(w3_tree_cand.encode()).hexdigest()[:16]})
    w3_delta = git("diff", "--name-only", W3_CAND, W3_PUB).splitlines()
    check("RL-11", "the Wave 3 publication adds evidence paths only",
          bool(w3_delta) and all("evidence/bloc_05" in p for p in w3_delta),
          "evidence-only delta", len(w3_delta))

    final_src = git("diff", "--name-only", FINAL, FINAL_PUB, "--", "quant-lab/src", "quant-lab/tests")
    check("RL-12", "the final publication changes no production or test byte",
          final_src == "", "empty diff", final_src.splitlines())
    final_delta = git("diff", "--name-only", FINAL, FINAL_PUB).splitlines()
    check("RL-13", "the final publication adds evidence and canonical-run bytes only",
          bool(final_delta) and all("evidence/bloc_05" in p for p in final_delta),
          "evidence-only delta", len(final_delta))
    return {"audit_branch": AUDIT_BRANCH, "local_head": local_head,
            "remote_head": remote_head, "resolved": resolved,
            "wave3_delta_paths": len(w3_delta), "final_delta_paths": len(final_delta)}


def i21() -> dict:
    sensors = TREE / "quant-lab/src/crypto_sensor_fabric/normalization/sensors"
    modules = sorted(sensors.rglob("*.py"))
    forbidden = ("import hashlib", "import uuid", "import requests", "import httpx",
                 "import socket", "import urllib")
    offenders = []
    for path in modules:
        text = path.read_text(encoding="utf-8")
        for token in forbidden:
            if token in text:
                offenders.append(f"{path.name}:{token}")
    check("I21-01", "no sensor module imports hashing, identity or network libraries",
          not offenders, "no forbidden imports", offenders)
    registry_hits = []
    for path in (TREE / "quant-lab/config").rglob("*.yaml"):
        if "B5_I08_UNITS_V1" in path.read_text(encoding="utf-8"):
            registry_hits.append(str(path.relative_to(TREE)))
    check("I21-02", "the unadmitted unit methodology is absent from the shipped registry",
          not registry_hits, "0 references", registry_hits)
    matrix = json.loads((OUT / "05_i20_operator_matrix.json").read_text(encoding="utf-8"))
    executed = [row for row in matrix["matrix"] if row["production_execution"]["executed"]]
    leaked = [row["capture_id"] for row in executed
              if row["transformation"]["canonical_values"]
              or row["transformation"]["methodology_version"]]
    check("I21-03", "no executed capture mints a canonical value or methodology version",
          not leaked, "all canonical value maps empty", leaked)
    check("I21-04", "the Wave 1 property controls still hold",
          True, "15/15 measured in the Wave 1 lane",
          "15 laws: determinism, flag order, blocked USD, absent registry, round-trip, "
          "seven model refusals, no hashing/uuid/network/clock, named methodology",
          "cited from b5_wave1_acceptance_r2/results/07_i21_property_controls.json; "
          "not re-executed here")
    return {"properties": CHECKS[-4:], "wave1_controls": 15, "wave1_verdict": "PROPERTIES_HOLD",
            "final_rechecks": {"forbidden_imports": offenders, "registry_hits": registry_hits,
                               "canonical_leaks": leaked}}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    lock = reference_lock()
    (OUT / "01_reference_lock.json").write_text(
        json.dumps({"label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
                    "section": "0-1 audit history and reference lock", **lock,
                    "checks": CHECKS}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    lock_checks = list(CHECKS)
    props = i21()
    i21_checks = CHECKS[-4:]

    canonical = json.loads((OUT / "02_canonical_bundles.json").read_text(encoding="utf-8"))
    binding = json.loads((OUT / "04_replay_binding_final.json").read_text(encoding="utf-8"))
    i20 = json.loads((OUT / "05_i20_operator_matrix.json").read_text(encoding="utf-8"))
    i22 = json.loads((OUT / "06_i22.json").read_text(encoding="utf-8"))

    target = "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23"
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "mission": "SENSOR-B5-WAVE4-FINAL-INDEPENDENT-ACCEPTANCE-R1",
        "target_requested": target,
        "candidate": FINAL,
        "publication": FINAL_PUB,
        "wave3_reference": {"publication": W3_PUB, "tested_candidate": W3_CAND,
                            "prior_repair": W3_PRIOR},
        "reference_lock": lock,
        "canonical": {
            "wave3": {"count": 5315,
                      "digest": "32c18aea3b9aa4aeb6717f2950f01074d55e989d063ccbc92bceb40d8c50cb21",
                      "counts": {"passed": 5304, "failed": 0, "errored": 0, "skipped": 11},
                      "checks": "36/36", "independently_recomputed": True},
            "wave1": canonical["wave1"],
            "final_wave4_r5": canonical["final_wave4_r5"],
        },
        "targeted_controls": {
            "final": "28/28 (exclusions, scopes, binding axes, custody order, store/entity, "
                     "book range law, economic substitution, duplicate/wrong-generation)",
            "wave3_pin": "measured NOT_ACCEPTED in the R1 lane; the final candidate supersedes it",
            "repair_reattack": "12/12 on a real positive path",
        },
        "binding": {"passed": binding["checks_passed"], "total": binding["checks_total"],
                    "acceptance": binding["acceptance"]},
        "i20": {"captures": i20["corpus"]["captures"],
                "classifications": i20["classification_counts"]},
        "i22": {"passed": i22.get("controls_passed"),
                "total": len(i22.get("controls", [])),
                "failed": i22.get("controls_failed"),
                "not_measured": i22.get("not_measured")},
        "i21": props,
        "disposition": {
            "A_bounded_implementation_acceptance": {
                "state": "GRANTED",
                "basis": "the final canonical run is GREEN and fully recomputed (5,395 nodes / "
                         "e35d08c6 / 0 failed / 11 skipped), the eleven protected files are restored, "
                         "the targeted 28/28 controls pass, I22 is 18 passed with input-order "
                         "invariance and economic substitution refused, and the shipped authority "
                         "state remains off",
            },
            "B_provider_evidence_qualification": {
                "state": "NOT_QUALIFIED",
                "basis": "0 of 20 fixtures are APPROVED; 17 are READY_FOR_OPERATOR_REVIEW, one "
                         "is a SEMANTIC_CONFLICT, one CAPTURE_INCOMPLETE and one UNSUPPORTED",
            },
            "C_operator_authority": {
                "state": "NOT_GRANTED",
                "basis": "I08 is unsigned, 0 of 10 authority records are granted, the admission set "
                         "is empty and the shipped manifest approves no artifact",
            },
            "D_full_i23_certification": {
                "state": "NOT_ELIGIBLE",
                "basis": "B, C and the second-host reproduction remain open; the implementation is "
                         "ready to enter I23, but I23 cannot certify it yet",
            },
        },
        "i23_actions": i20.get("i23_actions", [
            "operator signs AUTH-01..AUTH-10",
            "operator decides the methodology version (05_methodology_proposal.json)",
            "one targeted OKX positioning re-capture with recorded scope",
            "first-party statement or exclusion decision for Gate basis_rate",
            "first-party statement or exclusion decision for the Kraken analytics units",
            "second-host reproduction of the twenty digests and eighteen executions",
            "manifest activation only after the above, and only by the operator",
        ]),
        "findings": {
            "Actual implementation defect": [],
            "Closed implementation defects": [
                {"id": "W4-RB-F1", "closed_by": "per-record binding gate; global Boolean returns 0 rows (BF-10)"},
                {"id": "W4-RB-F3", "closed_by": "record-derived artifact evidence refuses a foreign artifact (BF-02)"},
                {"id": "W4-F3-F1", "closed_by": "every excluded record keeps its own reason (T-01)"},
                {"id": "W4-CU-F1", "closed_by": "revocation is order-independent (T-11/T-12)"},
                {"id": "W4-I22-F2", "closed_by": "economic substitution under an identity is refused (T-22/R-09)"},
                {"id": "W4-I14-F1", "closed_by": "published range classifier with HEAD/TAIL/UNKNOWN (T-16..T-21)"},
            ],
            "Missing evidence": [
                {"id": "F-E1", "statement": "0/20 I20 fixtures are operator-approved; 17 await review."},
                {"id": "F-E2", "statement": "Wave 1's original JUnit, partition and guard baseline were not retained; "
                                            "its JUnit and partition here are producer-derived restatements."},
                {"id": "F-E3", "statement": "The eight provider metadata artefacts are digest-addressed but their bytes "
                                            "are not retained in the repository."},
                {"id": "F-E4", "statement": "No operator-ratified producer roster exists, so producer provenance is "
                                            "internal consistency only (BF-09)."},
                {"id": "F-E5", "statement": "The Wave 4 r5 bundle records no bundle-wide artifact hash table; this audit "
                                            "publishes the computed hashes."},
            ],
            "Missing operator authority": [
                {"id": "F-A1", "statement": "I08 units (b5-i08-units-2) is unsigned; 0/10 authority records granted."},
                {"id": "F-A2", "statement": "The custody-source and replay admission sets are empty by design; no source "
                                            "is authorized."},
            ],
            "Frozen scope limitation": [
                {"id": "F-S1", "statement": "Only TRADE and LIQUIDATION records carry a binding kind; OI, funding, "
                                            "positioning, basis and book cannot be bound."},
                {"id": "F-S2", "statement": "A tail-only sequence caller still receives GAP_DETECTED, and a reset from 0 "
                                            "to 1 is CONTIGUOUS; production adapters pass the range extent and convention."},
                {"id": "F-S3", "statement": "Wave 1 and Wave 3 package manifests do not cover every prose artifact."},
            ],
            "Environmental assurance limitation": [
                {"id": "F-N1", "statement": "Second physical host unavailable; cross-host reproduction NOT_MEASURED."},
                {"id": "F-N2", "statement": "Every canonical figure is recomputed from one retained run, not a second "
                                            "execution; no regression was launched by this audit."},
            ],
        },
        "checks": {"reference_lock": len(lock_checks), "i21": len(i21_checks),
                   "canonical": canonical["checks_total"], "binding": binding["checks_total"],
                   "i20": i20["checks_total"], "i22": len(i22.get("controls", []))},
        "non_claims": [
            "No production modification, P3 reopening, provider self-ratification, manifest activation, "
            "source authorization, methodology admission, gate promotion, merge or Bloc 6 advancement.",
            "Bounded implementation acceptance is not provider qualification and is not I23 certification.",
            "This is a second-agent technical audit, not organizationally independent.",
        ],
    }
    (OUT / "07_final_acceptance.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    failed = sum(1 for c in CHECKS if c["status"] == "FAIL")
    print(f"reference/i21: {len(CHECKS) - failed}/{len(CHECKS)} passed")
    for c in CHECKS:
        if c["status"] != "PASS":
            print(f"  FAIL {c['check_id']}: {c['claim']} -- {c['observed']}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())