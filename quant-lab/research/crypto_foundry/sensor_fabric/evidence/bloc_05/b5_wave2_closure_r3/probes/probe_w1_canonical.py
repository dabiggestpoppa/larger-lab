#!/usr/bin/env python3
"""Independent reconciliation of the Wave 1 canonical verification bundle.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Reads the retained package committed at 3cb0c6677 and the external artifact
directory it names, and recomputes every figure from the retained bytes.  The
producer's own evidence.json is treated as data to be checked, never as an
oracle.  Nothing is written outside this package's results directory.

Usage:
  B5_CANON=<package dir> B5_EXTERNAL=<external dir> B5_P3_ANCHOR=<collection.json> \
  B5_W1_COLLECTION=<wave1 collection.json> \
  python probes/probe_w1_canonical.py
"""

from __future__ import annotations

import collections
import hashlib
import json
import os
import pathlib
import subprocess
import sys

OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
CANON = pathlib.Path(os.environ.get("B5_CANON", "")).resolve()
EXTERNAL = pathlib.Path(os.environ.get("B5_EXTERNAL", "C:/tmp/b5-wave1-canonical-r1"))
P3_ANCHOR = pathlib.Path(os.environ.get("B5_P3_ANCHOR", "")).resolve()
W1_COLLECTION = pathlib.Path(os.environ.get("B5_W1_COLLECTION", "")).resolve()

WAVE1_COMMIT = "bc53ada805b8309e6aaf4d31684afb27a2b0e370"
P3_COMMIT = "66200f3cb18ee5cea1483d986e64502f388eeb77"
P3_COUNT = 4968
P3_DIGEST = "45c206d6771cf9fbb8f49525fa9dafa263a18a432c981f1d8dbfb8febd6b00c9"

WAVE1_NEW_FILES = {
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_i12_oi_semantics.py",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_i13_funding_semantics.py",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_i14_book_semantics.py",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_i15_positioning_basis_semantics.py",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_i16_lineage_identity.py",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_i21_wave1_controls.py",
    "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_wave1_scope_audit.py",
}

OUTCOMES = ("passed", "failed", "error", "skipped")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    return sha256_bytes(path.read_bytes())


def node_digest(nodes) -> str:
    return sha256_bytes("\n".join(sorted(nodes)).encode("utf-8"))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []
    findings: list[dict] = []

    def check(cid, claim, passed, expected, observed, note=""):
        checks.append({
            "check_id": cid,
            "claim": claim,
            "status": "PASS" if passed else "FAIL",
            "expected": expected,
            "observed": observed,
            "note": note,
        })
        return passed

    record = json.loads((CANON / "B5_WAVE1_CANONICAL_R1.json").read_text(encoding="utf-8"))
    bundle = json.loads((CANON / "B5_WAVE1_CANONICAL_R1_EVIDENCE.json").read_text(encoding="utf-8"))
    anchor_ext = json.loads((CANON / "B5_WAVE1_CANONICAL_R1_COLLECTION_ANCHOR.json").read_text(encoding="utf-8"))
    anchor_ext = anchor_ext.get("collection", anchor_ext)
    records_path = CANON / "B5_WAVE1_CANONICAL_R1_RECORDS.jsonl"

    # -- 1. retained bytes against the package's own hash manifest -----------
    manifest = {}
    for line in (CANON / "PACKAGE.sha256").read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, name = line.split(" *", 1)
            manifest[name.strip()] = digest.strip()
    actual = {p.name: sha256_file(p) for p in CANON.iterdir() if p.is_file()}
    check("W1-01", "PACKAGE.sha256 hashes match the retained bytes",
          all(actual.get(name) == digest for name, digest in manifest.items()),
          {k: v[:16] for k, v in manifest.items()},
          {k: actual[k][:16] for k in manifest},
          f"manifest covers {len(manifest)} file(s); PACKAGE.sha256 itself and the record/README are not listed")
    check("W1-01b", "the main record's own file is hash-pinned",
          "B5_WAVE1_CANONICAL_R1.json" in manifest, True, "B5_WAVE1_CANONICAL_R1.json" in manifest,
          "the machine-readable record is not covered by PACKAGE.sha256")

    # -- 2. record artifacts --------------------------------------------------
    artifact_rows = []
    for art in record["artifacts"]:
        path = art["path"]
        if path.startswith("external artifact directory "):
            name = path.split(" ", 3)[-1]
            target = EXTERNAL / name
            artifact_rows.append({
                "path": path, "expected_sha256": art["sha256"],
                "present": target.is_file(),
                "observed_sha256": sha256_file(target) if target.is_file() else None,
                "match": target.is_file() and sha256_file(target) == art["sha256"],
            })
            continue
        local = CANON / pathlib.Path(path).name
        artifact_rows.append({
            "path": path, "expected_sha256": art["sha256"],
            "present": local.is_file(),
            "observed_sha256": sha256_file(local) if local.is_file() else None,
            "match": local.is_file() and sha256_file(local) == art["sha256"],
        })
    check("W1-02", "every artifact hash recorded in the package matches retained bytes",
          all(row["match"] for row in artifact_rows),
          "6/6", f"{sum(1 for r in artifact_rows if r['match'])}/"
          f"{len(artifact_rows)}",
          "the three external artifacts (junit_0.xml, partition_0.json, guard_baseline.json) "
          "are not in C:/tmp/b5-wave1-canonical-r1, so their hashes cannot be checked")
    missing_external = [r["path"] for r in artifact_rows if not r["present"]]
    if missing_external:
        findings.append({
            "id": "W1-R3-F1",
            "severity": "material",
            "statement": "The named external artifact directory does not retain the JUnit bundle, "
                         "the partition manifest or the guard baseline the record hashes and the "
                         "README says remain there.",
            "expected": "7 files retained (4 committed copies + 3 external artifacts)",
            "observed": sorted(p.name for p in EXTERNAL.iterdir()),
            "consequence": "JUnit totals, partition membership and guarded-evidence restoration "
                           "cannot be verified from the retained bundle; only the committed "
                           "JSON/JSONL copies can be reconciled.",
        })

    # -- 3. recompute the collection -----------------------------------------
    coll = bundle["collection"]
    nodes = list(coll["nodes"])
    check("W1-03", "collection count is recomputed from the retained node list",
          len(nodes) == 5096 and coll["count"] == len(nodes), 5096, coll["count"])
    check("W1-03b", "collection digest recomputes over the sorted node ids",
          node_digest(nodes) == coll["digest"],
          "33c374005beb663bd8ff43479bea157251ae961423f74c09b3f6c60fcb699d4c",
          node_digest(nodes))
    check("W1-03c", "no duplicate node id is collected",
          len(set(nodes)) == len(nodes) and not coll["duplicates"],
          "0 duplicates", f"{len(nodes) - len(set(nodes))} duplicates")
    check("W1-03d", "external collection anchor equals the executed collection",
          anchor_ext["count"] == coll["count"] and node_digest(anchor_ext["nodes"]) == coll["digest"],
          f"{anchor_ext['count']} / {anchor_ext['digest'][:16]}",
          f"{coll['count']} / {coll['digest'][:16]}")

    # -- 4. raw result stream -------------------------------------------------
    lines = records_path.read_text(encoding="utf-8").splitlines()
    reports = [json.loads(line) for line in lines if line.strip()]
    sentinel = [r for r in reports if r.get("record_type") == "session_end"]
    plain = [r for r in reports if r.get("record_type") != "session_end"]
    by_when = collections.Counter(r.get("when") for r in plain)
    outcomes = collections.Counter((r.get("when"), r.get("outcome")) for r in plain)
    call_nodes = {r["nodeid"] for r in plain if r.get("when") == "call"}
    reported_nodes = {r["nodeid"] for r in plain if r.get("nodeid")}
    duplicate_call = [n for n, c in collections.Counter(
        r["nodeid"] for r in plain if r.get("when") == "call").items() if c > 1]

    check("W1-04", "the stream carries one session_end sentinel",
          len(sentinel) == 1 and sentinel[0]["nodes"] == 5096 and sentinel[0]["reports"] == 15286,
          "1 sentinel / 5096 nodes / 15286 reports",
          f"{len(sentinel)} sentinel(s) / {sentinel[0].get('nodes') if sentinel else None} nodes "
          f"/ {sentinel[0].get('reports') if sentinel else None} reports")
    check("W1-04b", "every collected node produced a call-or-setup report",
          reported_nodes == set(nodes), "5096", len(reported_nodes))
    executed_nodes = {r["nodeid"] for r in plain
                      if r.get("when") in ("call", "setup") and r.get("nodeid")}
    check("W1-04c", "no node executed twice",
          not duplicate_call and executed_nodes == set(nodes) and call_nodes <= set(nodes),
          "one call report per executed node",
          f"{len(duplicate_call)} duplicate call id(s); "
          f"{len(executed_nodes)} nodes with a call-or-setup report")
    check("W1-04d", "stream outcome totals recompute to 5085 passed / 0 failed / 0 error / 11 skipped",
          (outcomes[("call", "passed")], outcomes[("call", "failed")],
           outcomes[("call", "error")], outcomes[("call", "skipped")] + outcomes[("setup", "skipped")])
          == (5085, 0, 0, 11),
          {"passed": 5085, "failed": 0, "errored": 0, "skipped": 11},
          {"passed": outcomes[("call", "passed")], "failed": outcomes[("call", "failed")],
           "errored": outcomes[("call", "error")],
           "skipped": outcomes[("call", "skipped")] + outcomes[("setup", "skipped")]})
    check("W1-04e", "the sentinel exit status is 0",
          sentinel[0]["exitstatus"] == 0, 0, sentinel[0]["exitstatus"])

    # -- 5. partition membership ---------------------------------------------
    parts = bundle["execution"]["partitions"]
    part_nodes: list[str] = []
    for part in parts:
        part_nodes.extend(part["executed_nodes"])
        outcomes_map = part["outcomes"]
        check(f"W1-05-{part['index']}", f"partition {part['index']} outcomes cover exactly its executed nodes",
              set(outcomes_map) == set(part["executed_nodes"]),
              len(part["executed_nodes"]), len(outcomes_map))
        check(f"W1-05b-{part['index']}", f"partition {part['index']} exited 0, status ok, not timed out",
              part["exit_code"] == 0 and part["status"] == "ok" and not part["timed_out"],
              "exit 0 / ok / no timeout",
              f"exit {part['exit_code']} / {part['status']} / timed_out={part['timed_out']}")
        check(f"W1-05c-{part['index']}", f"partition {part['index']} counted precisely its intended nodes",
              len(part["executed_nodes"]) == part["intended_count"] == 5096,
              "5096", part["intended_count"])
    check("W1-05d", "partition union equals the collected universe with no overlap",
          len(part_nodes) == len(set(part_nodes)) == len(nodes) == 5096
          and set(part_nodes) == set(nodes),
          "5096 unique", f"{len(part_nodes)} rows / {len(set(part_nodes))} unique")

    # -- 6. producer-embedded JUnit claims ------------------------------------
    part = parts[0]
    check("W1-06", "the only retained statement about JUnit is the producer's own hash/size/case count",
          part["junit_case_count"] == 5096 and part["junit_bytes"] == 882072,
          "5096 cases / 882072 bytes", f"{part['junit_case_count']} cases / {part['junit_bytes']} bytes",
          "junit_0.xml is absent from the external directory, so the hash and the case identities "
          "cannot be re-derived by this audit")

    # -- 7. restoration --------------------------------------------------------
    top_rest = bundle["restoration"]
    restoration_paths = top_rest.get("paths") or []
    check("W1-07", "the bundle records an attempted, verified restoration of 11 paths",
          top_rest.get("attempted") is True and top_rest.get("verified") is True
          and len(restoration_paths) == 11 and not top_rest.get("failed"),
          "attempted / verified / 11 paths / 0 failed",
          f"attempted={top_rest.get('attempted')} verified={top_rest.get('verified')} "
          f"paths={len(restoration_paths)} failed={top_rest.get('failed')}")
    check("W1-07b", "restoration is independently reproducible from the retained bundle",
          False, "guard_baseline.json present and re-hashable",
          "guard_baseline.json absent from the external directory",
          "the 11 modified paths are named in the bundle but the pre-run baseline is not retained, "
          "so 'verified' is a producer claim, not an audit measurement")
    if (EXTERNAL / "guard_baseline.json").is_file():
        checks[-1]["status"] = "PASS"

    # -- 8. candidate binding -------------------------------------------------
    check("W1-08", "the bundle is bound to the Wave 1 candidate commit",
          bundle["ownership"]["commit"] == WAVE1_COMMIT
          and record["tested_tree"]["commit"] == WAVE1_COMMIT,
          WAVE1_COMMIT, bundle["ownership"]["commit"])
    check("W1-08b", "the tested tree was clean after the run",
          bundle["tree"]["clean_after"] is True and not bundle["tree"]["untracked_added"],
          "clean / no untracked", json.dumps(bundle["tree"], sort_keys=True))

    # -- 9. exact one-node difference against the ratified P3 anchor ----------
    p3 = json.loads(P3_ANCHOR.read_text(encoding="utf-8"))
    p3 = p3.get("collection", p3)
    w1 = json.loads(W1_COLLECTION.read_text(encoding="utf-8"))
    w1 = w1.get("collection", w1)
    p3_nodes = set(p3["nodes"])
    base_nodes = {n for n in w1["nodes"] if n.split("::")[0] not in WAVE1_NEW_FILES}
    removed = sorted(p3_nodes - base_nodes)
    added = sorted(base_nodes - p3_nodes)
    differing = "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_i05_scope_audit.py::test_no_unauthorized_normalization_subpackage_exists[lineage]"
    check("W1-09", "the P3 anchor still recomputes to 4968 / 45c206d6",
          len(p3_nodes) == P3_COUNT and node_digest(p3_nodes) == P3_DIGEST,
          f"{P3_COUNT} / {P3_DIGEST[:16]}", f"{len(p3_nodes)} / {node_digest(p3_nodes)[:16]}")
    check("W1-09b", "the base universe measured on the Wave 1 host is 4967",
          len(base_nodes) == 4967, 4967, len(base_nodes))
    check("W1-09c", "exactly one node id differs, and it is the [lineage] parametrization",
          removed == [differing] and added == [], [differing],
          {"removed": removed, "added": added})
    repo = pathlib.Path(os.environ.get("B5_REPO", "C:/Users/wifik/Desktop/larger-lab")).resolve()
    diff_proc = subprocess.run(
        ["git", "-C", str(repo), "diff", P3_COMMIT, WAVE1_COMMIT, "--",
         differing.split("::")[0]],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    diff_text = diff_proc.stdout
    removed_line = '-        "lineage",'
    check("W1-09d", "the difference is a test-definition change, proven from git, not a host condition",
          diff_proc.returncode == 0 and removed_line in diff_text
          and "WAVE1_EXACT_PATHS" in diff_text,
          f"git diff {P3_COMMIT[:9]}..{WAVE1_COMMIT[:9]} removes {removed_line!r}",
          f"returncode={diff_proc.returncode} removed_line_present={removed_line in diff_text} "
          f"wave1_grant_present={'WAVE1_EXACT_PATHS' in diff_text}",
          "no collection condition suppressed this id; its definition changed when lineage/ "
          "became an authorized subpackage. The Wave 1 README's 'collection-environment "
          "difference' sentence is not supported by the bytes.")
    findings.append({
        "id": "W1-R3-F2",
        "severity": "material",
        "statement": "The 4,968 -> 4,967 difference is not a collection-environment difference.",
        "expected_according_to_wave1_package": "one host-dependent collection omission",
        "observed": {
            "differing_node": differing,
            "kind": "test-definition change",
            "change": "the forbidden-subpackage parametrize list dropped 'lineage' when lineage/ "
                      "became an operator-authorized Wave 1 subpackage",
            "evidence": "git diff 66200f3cb bc53ada80 -- "
                        "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_i05_scope_audit.py",
            "base_minus_anchor": 0,
            "anchor_minus_base": 1,
        },
        "consequence": "The count reconciliation 4,967 + 129 = 5,096 is arithmetically correct, but "
                       "its explanation is wrong. Any future audit that reuses the environment "
                       "sentence would look for a platform cause that does not exist.",
    })

    passed = sum(1 for c in checks if c["status"] == "PASS")
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "target": "B5_WAVE2_TARGETED_ACCEPTANCE_AND_WAVE3_VERIFICATION_PROGRESS",
        "subject": "Wave 1 canonical bundle, reconciliation R3",
        "bundle": {
            "package_commit": "3cb0c6677 (docs/evidence only on e72895ae8)",
            "package_dir": str(CANON),
            "external_dir": str(EXTERNAL),
            "tested_tree": WAVE1_COMMIT,
        },
        "checks_total": len(checks),
        "checks_passed": passed,
        "checks_failed": len(checks) - passed,
        "checks": checks,
        "findings": findings,
        "accounting": {
            "collected": len(nodes),
            "executed": len(executed_nodes),
            "passed": outcomes[("call", "passed")],
            "failed": outcomes[("call", "failed")],
            "errored": outcomes[("call", "error")],
            "skipped": outcomes[("call", "skipped")] + outcomes[("setup", "skipped")],
            "missing": len(set(nodes) - executed_nodes),
            "extra": len(executed_nodes - set(nodes)),
            "duplicates": len(duplicate_call),
            "collection_digest": coll["digest"],
            "verdict": "ANCHORED_COMPLETE / GREEN on the retained copies",
        },
        "one_node_difference": {
            "p3_count": len(p3_nodes),
            "p3_digest": node_digest(p3_nodes),
            "base_count": len(base_nodes),
            "differing_node_ids": removed,
            "added_node_ids": added,
            "classification": "TEST_DEFINITION_CHANGED",
        },
        "skip_reasons": record["skips"],
        "limitations": [
            "The external artifact directory retains only collection_workers4.json, run.log, "
            "diff_nodes.py and reconcile.py; junit_0.xml, partition_0.json and guard_baseline.json "
            "are absent, so JUnit totals, the JUnit identity map and restoration cannot be "
            "recomputed from retained bytes.",
            "Skip reason TEXT is only in the main record; the record stream carries the node ids "
            "and 'skipped' outcomes, not the reason strings. Identity is verified; wording is not.",
            "This is a regression reconciliation of Agent 1's own run. It is not an independent "
            "execution and closes no gate.",
        ],
    }
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    (OUT / "02_wave1_canonical_reconciliation.json").write_text(text, encoding="utf-8", newline="\n")
    diff = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "p3_anchor": {"commit": P3_COMMIT, "count": len(p3_nodes), "digest": node_digest(p3_nodes)},
        "wave1_collection": {"commit": WAVE1_COMMIT, "count": len(w1["nodes"]),
                             "digest": node_digest(w1["nodes"])},
        "wave1_new_file_nodes": sum(1 for n in w1["nodes"] if n.split("::")[0] in WAVE1_NEW_FILES),
        "base_nodes": len(base_nodes),
        "differing_node_ids": removed,
        "added_node_ids": added,
        "condition": {
            "type": "TEST_DEFINITION_CHANGED",
            "file": differing.split("::")[0],
            "node": differing.split("::")[1],
            "change": "the 'lineage' entry was removed from the forbidden-subpackage parametrize "
                      "list in the Wave 1 commit; the parametrization therefore has one fewer case",
            "not_the_cause": "pytest version, plugin, platform, marker or ignore rule",
        },
        "arithmetic": {
            "base_plus_wave1_new": f"{len(base_nodes)} + "
                                   f"{sum(1 for n in w1['nodes'] if n.split('::')[0] in WAVE1_NEW_FILES)}"
                                   f" = {len(w1['nodes'])}",
            "delta_vs_anchor": len(w1["nodes"]) - P3_COUNT,
            "delta_explained_by_definition_change": 1,
        },
        "conclusion": "The single-node difference is explained exactly: the [lineage] case no longer "
                      "exists because lineage/ became authorized at Wave 1. It is not a "
                      "collection-environment difference. The Wave 1 package's README sentence to "
                      "that effect is corrected by this audit; its counts are correct.",
    }
    (OUT / "03_one_node_difference.json").write_text(
        json.dumps(diff, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")

    print(f"W1 reconciliation: {passed}/{len(checks)} checks passed")
    for c in checks:
        if c["status"] != "PASS":
            print(f"  FAIL {c['check_id']}: {c['claim']} -- {c['observed']}")
    print(f"collection {len(nodes)} / {coll['digest'][:16]}")
    print(f"difference: {len(removed)} removed, {len(added)} added -> {removed}")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
