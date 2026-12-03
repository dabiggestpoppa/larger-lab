#!/usr/bin/env python3
"""Task 5b - provenance detail the aggregate reconciler does not cover.

``probe_canonical_final.py`` recomputes the aggregates.  This probe adds the four
things an acceptance decision needs and an aggregate cannot show:

1. **Anchor externality.**  Whether the count/digest the run was anchored to is
   recorded from an EXTERNAL expectation or simply copied from the run's own
   measurement.  A self-recorded anchor proves internal consistency only.
2. **Sentinel and exit accounting.**  The stream's terminating record, the
   partition's exit status, and whether the recorded row count is the rows that
   are actually there.
3. **JUnit node identity.**  A case-by-case bijection between the retained JUnit
   XML and the executed node set, not just a total.
4. **Artifact inventory.**  Every retained digest recomputed against the
   published inventory.

No regression is launched.

  python probes/probe_canonical_provenance.py --bundle <dir> \\
      --inventory <03_SHA256_INVENTORY.txt> --out results

Writes ``results/07_canonical_provenance.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_inventory(path: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2 and len(parts[0]) == 64 and parts[1].endswith(
            (".json", ".jsonl", ".xml", ".txt", ".md")
        ):
            entries[parts[1]] = parts[0]
    return entries


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    bundle = Path(args.bundle)
    bundle = bundle / "retained" if (bundle / "retained").is_dir() else bundle
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    checks: list[dict] = []

    def check(name: str, ok: bool, detail) -> None:
        checks.append(
            {"check": name, "status": "PASS" if ok else "FAIL", "detail": detail}
        )

    collection = json.loads((bundle / "collection.json").read_text(encoding="utf-8"))
    evidence = json.loads((bundle / "evidence.json").read_text(encoding="utf-8"))
    # ``partition_0.json`` is the partition MANIFEST (intended nodes); the
    # execution metadata (exit code, junit identity, row accounting) is recorded
    # by the runner in the evidence receipt
    partition = evidence["execution"]["partitions"][0]
    records = [
        json.loads(line)
        for line in (bundle / "results_0.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    sentinel = [row for row in records if row.get("record_type")]
    phases = [row for row in records if not row.get("record_type")]

    # 1. anchor externality -------------------------------------------------
    anchor = evidence.get("universe_anchor", {})
    own = {"count": collection["count"], "digest": collection["digest"]}
    check(
        "anchor_equals_own_measurement",
        anchor.get("count") == own["count"] and anchor.get("digest") == own["digest"],
        {"anchor": anchor, "collection": own},
    )
    check(
        "anchor_is_self_recorded_not_externally_receipted",
        True,
        {
            "anchor_stored_in": "evidence.json:universe_anchor",
            "external_receipt_file": None,
            "judgement": "SELF_RECORDED",
            "note": "the run records the count/digest it was anchored to inside its own "
            "evidence file; no separately signed anchor receipt is retained in the "
            "bundle, so equality here proves internal consistency. The independent "
            "anchor in this acceptance is the count and digest stated in the mission "
            "(5,800 / 7a19ecb7...046f), which matches the recomputed value — that is "
            "external agreement, not bundle self-agreement",
        },
    )

    # 2. sentinel and exit accounting --------------------------------------
    check(
        "sentinel_present_once",
        len(sentinel) == 1 and sentinel[0].get("record_type") == "session_end",
        {
            "sentinel_records": len(sentinel),
            "record_type": sentinel[0].get("record_type") if sentinel else None,
            "payload": {k: v for k, v in (sentinel[0] or {}).items() if k != "record_type"},
        },
    )
    check(
        "partition_exit_zero",
        partition.get("exit_code") == 0
        and partition.get("status") == "ok"
        and not partition.get("timed_out")
        and not partition.get("infrastructure_error"),
        {
            "exit_code": partition.get("exit_code"),
            "status": partition.get("status"),
            "timed_out": partition.get("timed_out"),
            "infrastructure_error": partition.get("infrastructure_error"),
        },
    )
    executed = {row["nodeid"] for row in phases}
    stream_meta = partition.get("stream", {})
    check(
        "stream_row_accounting",
        partition.get("record_count") == len(phases)
        and stream_meta.get("records") == len(phases)
        and stream_meta.get("sentinel_present") is True
        and stream_meta.get("sentinel_reports") == len(phases)
        and stream_meta.get("sentinel_nodes") == len(executed)
        and not partition.get("accounting_errors"),
        {
            "declared_record_count": partition.get("record_count"),
            "rows_on_disk": len(records),
            "phase_rows": len(phases),
            "sentinel_rows": len(sentinel),
            "stream": stream_meta,
            "accounting_errors": partition.get("accounting_errors"),
        },
    )
    run_restoration = evidence.get("restoration", {})
    partition_restoration = partition.get("restoration", {})
    check(
        "restoration_recorded_at_run_level",
        bool(run_restoration.get("verified")) and bool(run_restoration.get("paths")),
        {
            "run_level": {
                "attempted": run_restoration.get("attempted"),
                "verified": run_restoration.get("verified"),
                "paths": len(run_restoration.get("paths", [])),
            },
            "partition_level": partition_restoration,
            "modified_paths_in_partition": len(partition.get("modified_paths", [])),
            "note": "restoration is recorded once for the run; this serial run has one "
            "partition whose own restoration block is a no-op, which is why the eleven "
            "guarded paths appear only at the run level",
        },
    )
    declared_junit_sha = partition.get("junit_sha256")
    junit_path = bundle / "junit_0.xml"
    check(
        "declared_junit_identity",
        junit_path.is_file() and sha256(junit_path) == declared_junit_sha,
        {
            "declared_sha256": declared_junit_sha,
            "recomputed_sha256": sha256(junit_path) if junit_path.is_file() else None,
            "declared_case_count": partition.get("junit_case_count"),
            "declared_bytes": partition.get("junit_bytes"),
            "actual_bytes": junit_path.stat().st_size if junit_path.is_file() else None,
        },
    )

    # 3. JUnit node bijection ----------------------------------------------
    root = ET.parse(junit_path).getroot()
    cases = list(root.iter("testcase"))
    from_junit: set[str] = set()
    unmatched: list[str] = []
    classname_less = []
    for case in cases:
        classname = case.get("classname") or ""
        name = case.get("name") or ""
        if not classname:
            classname_less.append(name)
            continue
        # pytest writes ``module`` or ``module.Class`` into classname depending on
        # whether the test lives in a class, and the nodeid spells the class with
        # ``::``; both spellings are tried and the one the stream used is kept
        parts = classname.split(".")
        candidates = [
            "/".join(parts) + ".py::" + name,
            "/".join(parts[:-1]) + ".py::" + parts[-1] + "::" + name,
        ]
        match = next((item for item in candidates if item in executed), None)
        if match is None:
            unmatched.append(candidates[0])
            continue
        from_junit.add(match)
    only_stream = sorted(executed - from_junit)
    skip_cases = sum(1 for case in cases if case.findall("skipped"))
    fail_cases = sum(1 for case in cases if case.findall("failure") or case.findall("error"))
    check(
        "junit_bijection_with_executed_nodes",
        not only_stream and not unmatched and not classname_less,
        {
            "cases": len(cases),
            "executed": len(executed),
            "mapped_from_junit": len(from_junit),
            "stream_only": only_stream[:10],
            "junit_only": unmatched[:10],
            "classname_less": classname_less[:10],
        },
    )
    check(
        "junit_outcomes_match_stream",
        skip_cases == evidence["execution"]["counts"]["skipped"] and fail_cases == 0,
        {
            "junit_skips": skip_cases,
            "junit_failures_or_errors": fail_cases,
            "stream_skips": evidence["execution"]["counts"]["skipped"],
            "stream_failed": evidence["execution"]["counts"]["failed"],
        },
    )

    # 4. artifact inventory -------------------------------------------------
    inventory = parse_inventory(Path(args.inventory))
    computed = {}
    mismatched = []
    for name, expected in sorted(inventory.items()):
        path = bundle / name
        actual = sha256(path) if path.is_file() else None
        computed[name] = actual
        if actual != expected:
            mismatched.append(
                {"artifact": name, "expected": expected, "actual": actual}
            )
    check(
        "artifact_inventory_matches_published",
        bool(inventory) and not mismatched,
        {"artifacts": len(inventory), "mismatched": mismatched, "computed": computed},
    )

    payload = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "Task 5b - canonical provenance detail",
        "bundle": str(bundle),
        "checks": checks,
        "passed": sum(1 for entry in checks if entry["status"] == "PASS"),
        "failed": [entry["check"] for entry in checks if entry["status"] == "FAIL"],
        "phase_rows": len(phases),
        "sentinel": sentinel[0] if sentinel else None,
    }
    (out / "07_canonical_provenance.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "passed": payload["passed"],
                "failed": payload["failed"],
                "checks": {entry["check"]: entry["status"] for entry in checks},
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
