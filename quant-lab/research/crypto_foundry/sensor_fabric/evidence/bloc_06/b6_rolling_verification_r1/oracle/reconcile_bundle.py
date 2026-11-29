#!/usr/bin/env python3
"""Read-only reconciliation of the published Bloc 5 canonical bundle (section 8).

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Agent 1 owns canonical execution; this lane does NOT re-run it.  The bundle is
reconciled from its own committed bytes: artifact hashes, collection anchor,
JUnit node identity, partition membership, exits, restoration and admission
state.  Nothing is executed, so nothing here can turn a red bundle green or a
green bundle red.

  python oracle/reconcile_bundle.py --bundle <...>/evidence/bloc_05/b5_final_canonical_r1
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
import xml.etree.ElementTree as ElementTree

EXPECTED_CANDIDATE = "12298a610d8490f1f5272c8806015faec37c3af2"
EXPECTED_COLLECTION_DIGEST = "e35d08c6b5d1209d43a3f2cccb39eb5bd6464dcd75aa07b411f095c1aef54b3a"
EXPECTED_COUNT = 5395
EXPECTED_SKIPPED = 11


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def node_key(node: str) -> tuple[str, str, str]:
    """One key for one test, whichever way the two artefacts spell it.

    The collection anchor writes ``pkg/mod.py::TestClass::test``; JUnit writes
    ``pkg.mod.TestClass`` as the classname and ``test`` as the name.  The same
    test therefore has two spellings, and comparing the sets without folding
    the class segment would report 5,395 differences that do not exist.
    """
    path, _, test = node.rpartition("::")
    if "::" in path:
        module, _, klass = path.rpartition("::")
    else:
        head, _, tail = path.rpartition(".")
        if tail[:1].isupper():
            module, klass = head, tail
        else:
            module, klass = path, ""
    module = module.replace("/", ".")
    if module.endswith(".py"):
        module = module[: -len(".py")]
    return (module, klass, test)


def normalize_anchor_node(node: str) -> str:
    """'a/b/test_x.py::t' and 'a.b.test_x::t' name the same test.

    Only the node-id part is normalised: parameterised ids can contain file paths
    (a test that reads an approval manifest is parametrised BY that path), and
    rewriting those slashes would rename the test instead of the module.
    """
    node_part, separator, rest = node.partition("::")
    module = node_part.replace("/", ".")
    if module.endswith(".py"):
        module = module[: -len(".py")]
    return f"{module}{separator}{rest}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    bundle = pathlib.Path(args.bundle).resolve()
    checks: list[dict] = []

    def check(check_id: str, claim: str, expected, observed, ok: bool, note: str = "") -> None:
        checks.append(
            {
                "check_id": check_id,
                "claim": claim,
                "expected": expected,
                "observed": observed,
                "status": "PASS" if ok else "FAIL",
                "note": note,
            }
        )

    canonical = json.loads((bundle / "B5_FINAL_CANONICAL.json").read_text(encoding="utf-8"))
    anchor = json.loads((bundle / "B5_FINAL_CANONICAL_COLLECTION_ANCHOR.json").read_text(encoding="utf-8"))
    partition = json.loads((bundle / "B5_FINAL_CANONICAL_PARTITION_MANIFEST.json").read_text(encoding="utf-8"))
    evidence = json.loads((bundle / "B5_FINAL_CANONICAL_EVIDENCE.json").read_text(encoding="utf-8"))

    # 1. package hashes
    listed = {}
    for line in (bundle / "PACKAGE.sha256").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, _, name = line.partition(" *")
        listed[name.strip()] = digest.strip()
    mismatched = {
        name: {"expected": digest, "actual": sha256(bundle / name)}
        for name, digest in listed.items()
        if not (bundle / name).exists() or sha256(bundle / name) != digest
    }
    check(
        "B6-CAN-01",
        "every artifact in PACKAGE.sha256 hashes to its listed digest",
        f"{len(listed)} files match",
        {"files": len(listed), "mismatched": sorted(mismatched)},
        bool(listed) and not mismatched,
    )

    # 2. canonical artifact hash table
    table = canonical.get("artifact_hashes", {})
    bad_table = {
        name: {"table": digest, "actual": sha256(bundle / name)}
        for name, digest in table.items()
        if not (bundle / name).exists() or sha256(bundle / name) != digest
    }
    check(
        "B6-CAN-02",
        "the canonical record's own artifact_hashes table agrees with the bytes",
        f"{len(table)} artifacts agree",
        {"artifacts": len(table), "mismatched": sorted(bad_table)},
        bool(table) and not bad_table,
    )

    # 3. tested tree
    tree = canonical.get("tested_tree", {})
    check(
        "B6-CAN-03",
        "the measured tree is the accepted candidate and was clean before and after",
        {
            "commit": EXPECTED_CANDIDATE,
            "clean_before": True,
            "clean_after": True,
            "untracked_added": [],
        },
        {
            "commit": tree.get("commit"),
            "clean_before": tree.get("clean_before"),
            "clean_after": tree.get("clean_after"),
            "untracked_added": tree.get("untracked_added"),
            "branch": tree.get("branch"),
        },
        tree.get("commit") == EXPECTED_CANDIDATE
        and tree.get("clean_before") is True
        and tree.get("clean_after") is True
        and not tree.get("untracked_added"),
    )

    # 4. execution counts and exits
    execution = canonical.get("execution", {})
    counts = execution.get("counts", {})
    check(
        "B6-CAN-04",
        "the recorded exit accounting is 5,384 passed / 0 failed / 0 errored / 11 skipped with no missing or extra node",
        {"passed": 5384, "failed": 0, "errored": 0, "skipped": EXPECTED_SKIPPED, "missing": 0, "extra": 0},
        {
            "passed": counts.get("passed"),
            "failed": counts.get("failed"),
            "errored": counts.get("errored"),
            "skipped": counts.get("skipped"),
            "missing_count": execution.get("missing_count"),
            "extra_count": execution.get("extra_count"),
            "wall_clock_seconds": execution.get("wall_clock_seconds"),
        },
        counts.get("passed") == 5384
        and counts.get("failed") == 0
        and counts.get("errored") == 0
        and counts.get("skipped") == EXPECTED_SKIPPED
        and execution.get("missing_count") == 0
        and execution.get("extra_count") == 0,
    )

    # 5. collection anchor
    collection = canonical.get("collection", {})
    check(
        "B6-CAN-05",
        "the collection universe is 5,395 nodes with the published digest",
        {"count": EXPECTED_COUNT, "digest": EXPECTED_COLLECTION_DIGEST, "malformed": 0, "errors": []},
        {
            "count": collection.get("count"),
            "digest": collection.get("digest"),
            "malformed_count": collection.get("malformed_count"),
            "collection_errors": collection.get("collection_errors"),
            "anchor_count": anchor.get("count"),
            "anchor_digest": anchor.get("digest"),
            "anchor_exit_code": anchor.get("exit_code"),
            "anchor_duplicates": anchor.get("duplicates"),
        },
        collection.get("count") == EXPECTED_COUNT
        and collection.get("digest") == EXPECTED_COLLECTION_DIGEST
        and collection.get("malformed_count") == 0
        and not collection.get("collection_errors")
        and anchor.get("count") == EXPECTED_COUNT
        and anchor.get("digest") == EXPECTED_COLLECTION_DIGEST
        and anchor.get("exit_code") == 0
        and not anchor.get("duplicates"),
    )

    # 6. JUnit totals and node identity
    junit_path = bundle / "B5_FINAL_CANONICAL_JUNIT.xml"
    suite = ElementTree.parse(junit_path).getroot().find("testsuite")
    attributes = suite.attrib if suite is not None else {}
    cases = suite.findall("testcase") if suite is not None else []
    junit_ids = [f"{case.get('classname')}::{case.get('name')}" for case in cases]
    check(
        "B6-CAN-06",
        "the JUnit report states 5,395 tests with 11 skips and no failure or error",
        {"tests": "5395", "skipped": "11", "failures": "0", "errors": "0", "cases": EXPECTED_COUNT},
        {
            "tests": attributes.get("tests"),
            "skipped": attributes.get("skipped"),
            "failures": attributes.get("failures"),
            "errors": attributes.get("errors"),
            "cases": len(cases),
        },
        attributes.get("tests") == str(EXPECTED_COUNT)
        and attributes.get("skipped") == str(EXPECTED_SKIPPED)
        and attributes.get("failures") == "0"
        and attributes.get("errors") == "0"
        and len(cases) == EXPECTED_COUNT,
        "the JUnit file is parsed, not re-executed",
    )

    anchor_nodes = {normalize_anchor_node(node) for node in anchor.get("nodes", [])}
    anchor_keys = {node_key(node) for node in anchor.get("nodes", [])}
    junit_keys = {node_key(node) for node in junit_ids}
    junit_set = set(junit_ids)
    only_anchor = sorted(anchor_keys - junit_keys)[:5]
    only_junit = sorted(junit_keys - anchor_keys)[:5]
    check(
        "B6-CAN-07",
        "the JUnit node identities are a bijection onto the collected universe",
        {"anchor": EXPECTED_COUNT, "junit": EXPECTED_COUNT, "only_in_anchor": [], "only_in_junit": []},
        {
            "anchor": len(anchor_keys),
            "junit": len(junit_keys),
            "anchor_spellings": len(anchor_nodes),
            "junit_spellings": len(junit_set),
            "duplicate_junit_ids": len(junit_ids) - len(junit_set),
            "only_in_anchor": only_anchor,
            "only_in_junit": only_junit,
        },
        anchor_keys == junit_keys and len(junit_ids) == len(junit_set),
        "a node set that matches only in size is not a bijection",
    )

    # 7. partition membership
    intended = partition.get("intended_nodes", [])
    intended_normalized = {normalize_anchor_node(node) for node in intended}
    check(
        "B6-CAN-08",
        "the partition manifest covers exactly the collected universe",
        {"intended_count": EXPECTED_COUNT, "covered": EXPECTED_COUNT, "files": len(partition.get('files', {}))},
        {
            "intended_count": partition.get("intended_count"),
            "intended_nodes": len(intended_normalized),
            "coverage_equals_anchor": intended_normalized == anchor_nodes,
            "partition_files": len(partition.get("files", {})),
        },
        partition.get("intended_count") == EXPECTED_COUNT
        and intended_normalized == anchor_nodes,
    )

    # 8. restoration
    restoration = canonical.get("restoration", {})
    check(
        "B6-CAN-09",
        "every restoration path was verified after the run",
        {"verified": True, "paths": 11},
        {"verified": restoration.get("verified"), "paths": restoration.get("paths")},
        restoration.get("verified") is True and restoration.get("paths") == 11,
    )

    # 9. admission state stays closed
    admission = canonical.get("admission_state", {})
    gates = canonical.get("gates", {})
    verdict = canonical.get("verdict", {})
    check(
        "B6-CAN-10",
        "the bundle admits nothing and its gates stay as the audit left them",
        {
            "OPERATOR_ADMITTED_BINDING_VERSIONS": [],
            "ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS": [],
            "REPLAY_RECORD_BINDING_ESTABLISHED": False,
            "UNIT_GATE": "OPEN",
        },
        {
            "OPERATOR_ADMITTED_BINDING_VERSIONS": admission.get("OPERATOR_ADMITTED_BINDING_VERSIONS"),
            "ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS": admission.get("ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS"),
            "REPLAY_RECORD_BINDING_ESTABLISHED": admission.get("REPLAY_RECORD_BINDING_ESTABLISHED"),
            "UNIT_GATE": gates.get("UNIT_GATE"),
            "assurance": verdict.get("assurance"),
            "test_outcome": verdict.get("test_outcome"),
        },
        admission.get("OPERATOR_ADMITTED_BINDING_VERSIONS") == []
        and admission.get("ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS") == []
        and admission.get("REPLAY_RECORD_BINDING_ESTABLISHED") is False
        and gates.get("UNIT_GATE") == "OPEN"
        and verdict.get("assurance") == "ANCHORED_COMPLETE"
        and verdict.get("test_outcome") == "GREEN",
    )

    # 10. the I22 order law recorded in the bundle
    order_law = canonical.get("i22_order_law", {})
    canonicalised = order_law.get("canonicalised", [])
    check(
        "B6-CAN-11",
        "the bundle records the I22 canonicalisation law that makes the replay digest permutation-invariant",
        {
            "version": "b5-i22-golden-replay-3",
            "canonicalised_contains": ["assembled_record_ids", "native_projection_digest"],
            "projection_association_names_no_independent_sort": True,
        },
        order_law,
        order_law.get("version") == "b5-i22-golden-replay-3"
        and {"assembled_record_ids", "native_projection_digest"} <= set(canonicalised)
        and "never sorted" in str(order_law.get("projection_association", "")),
        "the two measured digests themselves live in the acceptance record (04_i22.json: ordered == permuted == 0bf26d34...), which the second-host handoff pins",
    )

    failed = [item for item in checks if item["status"] != "PASS"]
    payload = {
        "section": "8 canonical reconciliation (read only, no duplicate run)",
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "bundle": str(bundle).replace(str(bundle.parents[6]), "<repo>") if len(bundle.parents) > 6 else str(bundle),
        "candidate": tree.get("commit"),
        "canonical_run_repeated": False,
        "pytest_executed": False,
        "checks": checks,
        "checks_total": len(checks),
        "checks_passed": sum(1 for item in checks if item["status"] == "PASS"),
        "checks_failed": len(failed),
        "exit_code": 0 if not failed else 1,
    }
    out = pathlib.Path(args.out) if args.out else pathlib.Path(__file__).resolve().parents[1] / "results" / "canonical_reconciliation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "checks": payload["checks_total"],
                "passed": payload["checks_passed"],
                "failed": payload["checks_failed"],
                "failures": [item["check_id"] for item in failed],
                "out": str(out),
            },
            indent=2,
        )
    )
    return payload["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
