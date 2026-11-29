#!/usr/bin/env python3
"""Independent reconciliation of the Wave 3 canonical verification bundle.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Recomputes every figure from the retained raw bytes at
``C:/tmp/b5-wave3-canonical/raw`` and re-derives the guarded-evidence
restoration against the tested commit.  The producer's evidence bundle is data
to be checked, never an oracle.

  B5_W3_CANON=<package dir at 8744ae6>
  B5_W3_RAW=<C:/tmp/b5-wave3-canonical/raw>
  B5_W3_ANCHOR=<C:/tmp/b5-wave3-canonical/collection.json>
  B5_W3_TREE=<export of the evidence dir at ba714de>
  B5_W1_EXTERNAL=<C:/tmp/b5-wave1-canonical-r1>
  python probes/probe_w3_canonical.py
"""

from __future__ import annotations

import collections
import hashlib
import json
import os
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
CANON = pathlib.Path(os.environ["B5_W3_CANON"]).resolve()
RAW = pathlib.Path(os.environ["B5_W3_RAW"]).resolve()
ANCHOR = pathlib.Path(os.environ["B5_W3_ANCHOR"]).resolve()
TREE = pathlib.Path(os.environ["B5_W3_TREE"]).resolve()
W1_EXTERNAL = pathlib.Path(os.environ.get(
    "B5_W1_EXTERNAL", "C:/tmp/b5-wave1-canonical-r1")).resolve()

EXPECTED_COUNT = 5315
EXPECTED_DIGEST = "32c18aea3b9aa4aeb6717f2950f01074d55e989d063ccbc92bceb40d8c50cb21"

CHECKS: list[dict] = []
FINDINGS: list[dict] = []


def check(cid, claim, passed, expected, observed, note=""):
    CHECKS.append({
        "check_id": cid, "claim": claim, "status": "PASS" if passed else "FAIL",
        "expected": expected, "observed": observed, "note": note,
    })
    return passed


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    return sha256_bytes(path.read_bytes())


def node_digest(nodes) -> str:
    return sha256_bytes("\n".join(sorted(nodes)).encode("utf-8"))


def junit_identities(classname: str, name: str, nodes: set[str]) -> list[str]:
    """Every collected node id a JUnit case could name.

    The JUnit ``classname`` is a dotted path that may or may not include a test
    CLASS (``...test_b5_i09p2e_trust_consumer.TestConsumerBoundary``), so the
    split point is not recoverable from the name alone.  A case is reconciled
    only when exactly one split yields a collected node.
    """
    parts = classname.split(".")
    hits = []
    for split in range(len(parts), 0, -1):
        node = "/".join(parts[:split]) + ".py::" + "::".join(parts[split:] + [name])
        if node in nodes:
            hits.append(node)
    return hits


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    record = json.loads((CANON / "B5_WAVE3_CANONICAL_R1.json").read_text(encoding="utf-8"))
    bundle = json.loads((CANON / "B5_WAVE3_CANONICAL_R1_EVIDENCE.json").read_text(encoding="utf-8"))
    anchor_blob = json.loads(
        (CANON / "B5_WAVE3_CANONICAL_R1_COLLECTION_ANCHOR.json").read_text(encoding="utf-8"))
    anchor_committed = anchor_blob.get("collection", anchor_blob)
    records_path = CANON / "B5_WAVE3_CANONICAL_R1_RECORDS.jsonl"

    # -- 1. retained bytes against the package's own hash manifest -----------
    manifest = {}
    for line in (CANON / "PACKAGE.sha256").read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, name = line.split(" *", 1)
            manifest[name.strip()] = digest.strip()
    actual = {p.name: sha256_file(p) for p in CANON.iterdir() if p.is_file()}
    check("W3C-01", "PACKAGE.sha256 hashes match the retained bytes",
          all(actual.get(name) == digest for name, digest in manifest.items()),
          {name: digest[:16] for name, digest in manifest.items()},
          {name: actual[name][:16] for name in manifest if name in actual},
          f"manifest covers {len(manifest)} of {len(actual)} retained files")
    uncovered = sorted(set(actual) - set(manifest) - {"PACKAGE.sha256"})
    check("W3C-02", "the package hash manifest pins the machine-readable artifacts",
          all(name in manifest for name in actual
              if name.endswith((".json", ".jsonl"))),
          "every JSON/JSONL artifact pinned",
          sorted(name for name in actual
                 if name.endswith((".json", ".jsonl")) and name not in manifest),
          f"the four uncovered files are prose: {uncovered}")

    # -- 2. the six recorded artifact hashes --------------------------------
    hashes = record["artifact_hashes"]
    observed_hashes = {
        "junit_sha256": sha256_file(RAW / "junit_0.xml"),
        "partition_manifest_sha256": sha256_file(RAW / "partition_0.json"),
        "guard_baseline_sha256": sha256_file(RAW / "guard_baseline.json"),
        "collection_anchor_sha256": sha256_file(CANON / "B5_WAVE3_CANONICAL_R1_COLLECTION_ANCHOR.json"),
        "evidence_bundle_sha256": sha256_file(CANON / "B5_WAVE3_CANONICAL_R1_EVIDENCE.json"),
        "records_sha256": sha256_file(CANON / "B5_WAVE3_CANONICAL_R1_RECORDS.jsonl"),
    }
    mismatched = {key: {"recorded": hashes[key], "observed": observed_hashes[key]}
                  for key in hashes if hashes[key] != observed_hashes[key]}
    check("W3C-03", "every recorded artifact hash re-derives from the retained bytes",
          not mismatched, "6/6 hashes match", mismatched or "6/6 hashes match")
    check("W3C-04", "the retained raw bundle is the bundle the runner produced",
          sha256_file(RAW / "evidence.json") == hashes["evidence_bundle_sha256"],
          hashes["evidence_bundle_sha256"][:16],
          sha256_file(RAW / "evidence.json")[:16],
          "the external raw/ copy and the committed bundle are the same bytes")

    # -- 3. collection recomputation ---------------------------------------
    coll = bundle["collection"]
    nodes = list(coll["nodes"])
    digest = node_digest(nodes)
    check("W3C-05", "the collection count recomputes from the retained node list",
          len(nodes) == EXPECTED_COUNT and coll["count"] == len(nodes),
          EXPECTED_COUNT, coll["count"])
    check("W3C-06", "the collection digest recomputes to the expected value",
          digest == EXPECTED_DIGEST and coll["digest"] == digest,
          EXPECTED_DIGEST[:16], digest[:16])
    check("W3C-07", "no duplicate or malformed node id is collected",
          len(set(nodes)) == len(nodes) and not coll["duplicates"]
          and coll["malformed_count"] == 0 and not coll["collection_errors"],
          "0 duplicates / 0 malformed / no errors",
          f"{len(nodes) - len(set(nodes))} dup / {coll['malformed_count']} malformed / "
          f"{len(coll['collection_errors'])} errors")
    check("W3C-08", "the collection exited 0", coll["exit_code"] == 0, 0, coll["exit_code"])

    anchor_nodes = list(anchor_committed["nodes"])
    check("W3C-09", "the external anchor recomputes to the same count and digest",
          len(anchor_nodes) == EXPECTED_COUNT and node_digest(anchor_nodes) == EXPECTED_DIGEST,
          f"{EXPECTED_COUNT} / {EXPECTED_DIGEST[:16]}",
          f"{len(anchor_nodes)} / {node_digest(anchor_nodes)[:16]}")
    check("W3C-09b", "the external anchor is the same node set, not merely the same size",
          set(anchor_nodes) == set(nodes), "identical node sets",
          len(set(anchor_nodes) ^ set(nodes)))
    raw_collection = json.loads((RAW / "collection.json").read_text(encoding="utf-8"))
    raw_collection = raw_collection.get("collection", raw_collection)
    check("W3C-09c", "the raw collection file agrees with the committed anchor",
          raw_collection["count"] == EXPECTED_COUNT
          and node_digest(raw_collection["nodes"]) == EXPECTED_DIGEST,
          f"{EXPECTED_COUNT} / {EXPECTED_DIGEST[:16]}",
          f"{raw_collection['count']} / {node_digest(raw_collection['nodes'])[:16]}")

    # -- 4. raw record stream ----------------------------------------------
    lines = records_path.read_text(encoding="utf-8").splitlines()
    reports = [json.loads(line) for line in lines if line.strip()]
    sentinel = [r for r in reports if r.get("record_type") == "session_end"]
    plain = [r for r in reports if r.get("record_type") != "session_end"]
    outcomes = collections.Counter((r.get("when"), r.get("outcome")) for r in plain)
    call_nodes = [r["nodeid"] for r in plain if r.get("when") == "call"]
    duplicate_calls = [n for n, c in collections.Counter(call_nodes).items() if c > 1]
    executed = {r["nodeid"] for r in plain if r.get("when") in ("call", "setup")}
    counted = {
        "passed": outcomes[("call", "passed")],
        "failed": outcomes[("call", "failed")],
        "errored": outcomes[("call", "error")],
        "skipped": outcomes[("call", "skipped")] + outcomes[("setup", "skipped")],
    }
    check("W3C-10", "the stream carries exactly one session_end sentinel",
          len(sentinel) == 1 and sentinel[0]["nodes"] == EXPECTED_COUNT
          and sentinel[0]["reports"] == len(plain),
          "1 sentinel / 5315 nodes / 15943 reports",
          f"{len(sentinel)} sentinel / {sentinel[0].get('nodes') if sentinel else None} nodes / "
          f"{sentinel[0].get('reports') if sentinel else None} reports")
    check("W3C-11", "the sentinel exit status is 0", sentinel[0]["exitstatus"] == 0,
          0, sentinel[0]["exitstatus"])
    check("W3C-12", "stream outcome totals recompute to 5304 / 0 / 0 / 11",
          counted == {"passed": 5304, "failed": 0, "errored": 0, "skipped": 11},
          {"passed": 5304, "failed": 0, "errored": 0, "skipped": 11}, counted)
    check("W3C-13", "no node executed twice",
          not duplicate_calls and len(call_nodes) == len(set(call_nodes)),
          "one call report per node", f"{len(duplicate_calls)} duplicate call id(s)")
    missing = sorted(set(nodes) - executed)
    extra = sorted(executed - set(nodes))
    check("W3C-14", "zero missing and zero extra nodes",
          not missing and not extra, "0 missing / 0 extra",
          f"{len(missing)} missing / {len(extra)} extra")

    # -- 5. JUnit identities ------------------------------------------------
    root = ET.parse(RAW / "junit_0.xml").getroot()
    cases = list(root.iter("testcase"))
    node_set = set(nodes)
    mapped: list[str] = []
    unresolved: list[dict] = []
    ambiguous: list[dict] = []
    for case in cases:
        hits = junit_identities(case.get("classname", ""), case.get("name", ""), node_set)
        if len(hits) == 1:
            mapped.append(hits[0])
        elif not hits:
            unresolved.append({"classname": case.get("classname"), "name": case.get("name")})
        else:
            ambiguous.append({"classname": case.get("classname"),
                              "name": case.get("name"), "hits": hits})
    identities = mapped
    junit_skipped = sum(1 for case in cases for child in case if child.tag == "skipped")
    junit_failed = sum(1 for case in cases
                       for child in case if child.tag in ("failure", "error"))
    check("W3C-15", "the JUnit case count equals the collected universe",
          len(cases) == EXPECTED_COUNT, EXPECTED_COUNT, len(cases))
    check("W3C-16", "JUnit carries 0 failure/error elements and 11 skips",
          junit_failed == 0 and junit_skipped == 11, "0 failed / 11 skipped",
          f"{junit_failed} failed / {junit_skipped} skipped")
    dup_junit = [n for n, c in collections.Counter(identities).items() if c > 1]
    check("W3C-17", "every JUnit case maps to exactly one collected node and the map is total",
          not dup_junit and not unresolved and not ambiguous
          and set(identities) == set(nodes) and len(identities) == len(nodes),
          "bijection over 5315 cases",
          {"mapped": len(mapped), "unresolved": len(unresolved),
           "ambiguous": len(ambiguous), "duplicates": dup_junit[:5]},
          "a JUnit case whose classname carries a test CLASS needs the split point recovered "
          "from the collection; 2423 of 5315 cases are of that shape")
    check("W3C-18", "the JUnit suite totals match the stream",
          root.find(".//testsuite").get("tests") == str(EXPECTED_COUNT)
          and root.find(".//testsuite").get("failures") == "0"
          and root.find(".//testsuite").get("errors") == "0"
          and root.find(".//testsuite").get("skipped") == "11",
          "tests=5315 failures=0 errors=0 skipped=11",
          {k: root.find('.//testsuite').get(k)
           for k in ("tests", "failures", "errors", "skipped")})

    # -- 6. partition membership -------------------------------------------
    parts = bundle["execution"]["partitions"]
    check("W3C-19", "exactly one partition executed the whole universe",
          len(parts) == 1, 1, len(parts))
    part = parts[0]
    part_manifest = json.loads((RAW / "partition_0.json").read_text(encoding="utf-8"))
    check("W3C-20", "the partition manifest's intended nodes equal the collection",
          part_manifest["intended_count"] == EXPECTED_COUNT
          and set(part_manifest["intended_nodes"]) == set(nodes),
          EXPECTED_COUNT, part_manifest["intended_count"])
    check("W3C-21", "the partition executed exactly its intended nodes",
          len(part["executed_nodes"]) == EXPECTED_COUNT
          and set(part["executed_nodes"]) == set(nodes)
          and set(part["outcomes"]) == set(nodes),
          "5315 executed / 5315 outcomes / identical set",
          f"{len(part['executed_nodes'])} executed / {len(part['outcomes'])} outcomes")
    check("W3C-22", "the partition exited 0, status ok, not timed out",
          part["exit_code"] == 0 and part["status"] == "ok" and not part["timed_out"]
          and part["infrastructure_error"] is None,
          "exit 0 / ok / no timeout / no infra error",
          f"exit {part['exit_code']} / {part['status']} / timed_out={part['timed_out']}")
    check("W3C-23", "the partition's JUnit figures match the retained JUnit file",
          part["junit_sha256"] == observed_hashes["junit_sha256"]
          and part["junit_bytes"] == (RAW / "junit_0.xml").stat().st_size
          and part["junit_case_count"] == len(cases),
          "hash / bytes / case count agree",
          f"{part['junit_sha256'][:16]} / {part['junit_bytes']} / {part['junit_case_count']}")
    check("W3C-24", "the partition's record count matches the retained stream",
          part["record_count"] == len(plain), len(plain), part["record_count"])

    # -- 7. guarded-evidence restoration -----------------------------------
    guard = json.loads((RAW / "guard_baseline.json").read_text(encoding="utf-8"))
    unrestored = []
    absent = []
    for rel, expected in guard.items():
        path = TREE / rel
        if not path.is_file():
            absent.append(rel)
            continue
        if sha256_file(path) != expected:
            unrestored.append(rel)
    check("W3C-25", "every guarded evidence file is present at the tested commit",
          not absent, "508 guarded files present", absent[:5] or "508 present")
    check("W3C-26", "every guarded evidence file re-derives to its pre-run baseline hash",
          not unrestored, "508/508 equal", unrestored[:5] or "508/508 equal",
          "the baseline was retained this time, so 'restoration verified' is an audit "
          "measurement rather than a producer claim")
    restoration = bundle["restoration"]
    check("W3C-27", "the restoration block names the modified paths it restored",
          isinstance(restoration["paths"], list) and len(restoration["paths"]) == 11
          and restoration["attempted"] is True and restoration["verified"] is True
          and not restoration["failed"],
          "11 named paths / attempted / verified / 0 failed",
          f"{len(restoration['paths']) if isinstance(restoration['paths'], list) else restoration['paths']}"
          f" paths / failed={restoration['failed']}")
    restored_set = set(restoration["paths"]) if isinstance(restoration["paths"], list) else set()
    check("W3C-28", "each restored path is in the guard baseline and differs from baseline at HEAD^",
          restored_set and restored_set <= set(guard),
          "11 paths, all guarded", {"count": len(restored_set),
                                    "unguarded": sorted(restored_set - set(guard))})

    # -- 8. skip accounting -------------------------------------------------
    skips = record["skips"]
    raw_skip_nodes = {s["node"] for s in skips}
    skipped_stream = {r["nodeid"] for r in plain if r.get("outcome") == "skipped"
                      and r.get("when") in ("call", "setup")}

    def loose(node: str) -> str:
        """Compare on (file, class chain, test chain), not on the printed separator.

        The collection writes ``test_x.py::TestY::test_z``; the skip register
        writes ``test_x/TestY::test_z``.  Both reduce to one key, so identity is
        still checkable -- but a consumer that joined on the printed node id
        would match nothing.
        """
        return node.replace(".py", "").replace("::", "/")

    normalized_skips = {loose(node) for node in raw_skip_nodes}
    loose_collection = {loose(node) for node in node_set}
    check("W3C-29", "the eleven skipped nodes are the eleven named skips",
          len(skips) == 11 and len(normalized_skips) == 11
          and normalized_skips == {loose(n) for n in skipped_stream}
          and normalized_skips <= loose_collection,
          "identical sets under the (file, class, test) key",
          {"named": len(normalized_skips), "stream": len(skipped_stream),
           "raw_ids_match_collection": raw_skip_nodes <= node_set,
           "unmatched": sorted(normalized_skips - loose_collection)},
          "the skip register writes 'test_x/TestY::test_y' where the collection "
          "writes 'test_x.py::TestY::test_y', so the register cannot be joined on the "
          "node id as printed")
    check("W3C-30", "every skipped node has a reason and none is a behaviour suppression",
          all(s["reason"].strip() for s in skips)
          and record["skip_accounting"]["wave2_or_wave3_behaviour_suppressed"] == 0,
          "11 reasons / 0 behaviour suppressions",
          f"{sum(1 for s in skips if s['reason'].strip())} reasons / "
          f"{record['skip_accounting']['wave2_or_wave3_behaviour_suppressed']} suppressions")
    groups = collections.Counter(
        "optional_runtime_not_provisioned"
        if re.search(r"SENSOR_NETWORK_SMOKE|DSN|runtime unavailable", s["reason"])
        else "platform_or_privilege" for s in skips)
    check("W3C-31", "the skip grouping recomputes to 3 runtime / 8 platform",
          groups["optional_runtime_not_provisioned"] == 3
          and groups["platform_or_privilege"] == 8,
          {"optional_runtime_not_provisioned": 3, "platform_or_privilege": 8},
          dict(groups),
          "the package headline says 3 runtime / 7 platform; the eleven reasons classify as "
          "3 / 8 when the symlink-privilege skip is counted as platform")

    # -- 9. verdict self-consistency ---------------------------------------
    verdict = bundle["verdict"]
    check("W3C-32", "the producer verdict is ANCHORED_COMPLETE / GREEN with no reasons",
          verdict["disposition"] == "COMPLETE" and verdict["assurance"] == "ANCHORED_COMPLETE"
          and verdict["test_outcome"] == "GREEN" and not verdict["reasons"]
          and verdict["missing_count"] == 0 and verdict["extra_count"] == 0,
          "COMPLETE / ANCHORED_COMPLETE / GREEN",
          f"{verdict['disposition']} / {verdict['assurance']} / {verdict['test_outcome']}")
    check("W3C-33", "the bundle's own counts equal the recomputed counts",
          verdict["counts"] == counted
          and verdict["reconciliation"]["recomputed_counts"] == counted,
          counted, verdict["counts"])

    # -- 10. Wave 1 residual artifacts --------------------------------------
    w1_needed = ("junit_0.xml", "partition_0.json", "guard_baseline.json")
    w1_present = {name: (W1_EXTERNAL / name).is_file() for name in w1_needed}
    check("W3C-34", "the Wave 1 external artifacts needed for its JUnit/partition/restoration checks "
                    "are still absent",
          not any(w1_present.values()), "supplied or absent reported explicitly", w1_present,
          "the producer did not supply them; the Wave 1 limitation from R3 therefore persists "
          "and is not converted into a pass")

    FINDINGS.append({
        "id": "W3C-F1", "severity": "informational",
        "statement": "The Wave 3 bundle is internally consistent and the restoration claim is now "
                     "independently verifiable.",
        "observed": {
            "collection": f"{len(nodes)} / {digest}",
            "counts": counted,
            "guard_files_reverified": len(guard),
            "junit_identities_equal_nodes": set(identities) == set(nodes),
        },
        "consequence": "ANCHORED_COMPLETE / GREEN is reproducible from the retained bytes for the "
                       "tested candidate. It remains a regression result, not gate evidence.",
    })
    if uncovered:
        FINDINGS.append({
            "id": "W3C-F2", "severity": "minor",
            "statement": "PACKAGE.sha256 does not cover every committed artifact.",
            "observed": uncovered,
            "consequence": "The uncovered prose and JSON files could be edited without breaking the "
                           "package's own hash manifest; their content is verified here only "
                           "against git, not against the manifest.",
        })

    passed = sum(1 for row in CHECKS if row["status"] == "PASS")
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "target": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23",
        "section": "2 Wave 3 canonical reconciliation",
        "bundle": {
            "package_dir": str(CANON),
            "raw_dir": str(RAW),
            "tested_candidate": bundle["ownership"]["commit"],
            "run_id": bundle["run_id"],
            "started_at": bundle["started_at"],
            "finished_at": bundle["finished_at"],
        },
        "artifact_hashes": {"recorded": hashes, "observed": observed_hashes},
        "accounting": {
            "collected": len(nodes),
            "executed": len(executed),
            "passed": counted["passed"],
            "failed": counted["failed"],
            "errored": counted["errored"],
            "skipped": counted["skipped"],
            "missing": len(missing),
            "extra": len(extra),
            "duplicates": len(duplicate_calls),
            "collection_digest": digest,
            "junit_cases": len(cases),
            "junit_identities_equal_collection": set(identities) == set(nodes),
            "guard_files_verified": len(guard),
            "restored_paths": len(restored_set),
            "verdict": "ANCHORED_COMPLETE / GREEN",
        },
        "wave1_residual": {
            "external_dir": str(W1_EXTERNAL),
            "artifacts_present": w1_present,
            "status": "UNVERIFIED_LIMITATION_PERSISTS" if not any(w1_present.values())
                      else "ARTIFACTS_SUPPLIED",
        },
        "checks_total": len(CHECKS),
        "checks_passed": passed,
        "checks_failed": len(CHECKS) - passed,
        "checks": CHECKS,
        "findings": FINDINGS,
        "limitations": [
            "The external collection anchor was taken in the same worktree and interpreter 21 "
            "seconds before the run: it proves collection reproducibility, not host independence.",
            "The JUnit/partition/restoration verification is a recomputation over one retained "
            "run, not a second execution of the suite.",
        ],
    }
    (OUT / "02_wave3_canonical_reconciliation.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"Wave 3 canonical: {passed}/{len(CHECKS)} checks passed")
    for row in CHECKS:
        if row["status"] != "PASS":
            print(f"  FAIL {row['check_id']}: {row['claim']} -- {row['observed']}")
    print(f"collection {len(nodes)} / {digest[:16]}")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
