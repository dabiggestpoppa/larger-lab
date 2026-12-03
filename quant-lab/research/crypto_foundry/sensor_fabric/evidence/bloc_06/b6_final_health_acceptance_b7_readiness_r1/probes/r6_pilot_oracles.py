#!/usr/bin/env python3
"""R6 bounded pilot acceptance oracles (mission section 5).

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Prepares CONTROLS ONLY.  No backfill system is implemented, no pilot data is
acquired, and no producer file is touched.

Each oracle is written so that it can distinguish a correct implementation from a
plausible-looking wrong one.  The field that does that work is ``discriminator``:
a specific, deliberate defect that MUST make the control fail.  An oracle without a
discriminator is a smoke test, so the audit below refuses one.

  python r6_pilot_oracles.py --out results

Writes ``results/03_pilot_oracles.json``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

LABEL = "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT"

#: the fourteen controls the mission names, in its order
REQUIRED = (
    "deterministic_shard_identities",
    "safe_resume",
    "idempotent_processing",
    "crash_recovery",
    "rate_limit_enforcement",
    "storage_and_disk_limits",
    "pit_instrument_universe",
    "explicit_ragged_coverage",
    "non_destructive_revisions",
    "t0_integrity",
    "incremental_normalization",
    "independence_aware_historical_quality",
    "event_window_coverage",
    "research_readiness",
)

ORACLES = [
    {
        "id": "R6-O01",
        "requirement": "deterministic_shard_identities",
        "claim": "the same plan inputs produce byte-identical shard keys in the same "
        "order, across processes",
        "frozen_reference": "bloc_07/06 B7-T01, Gate A; bloc_07/02 sharding",
        "method": "run the planner twice in separate interpreters over one frozen "
        "plan fixture; serialize shard keys and compare bytes",
        "observable": "ordered list of shard keys, their JSON serialization and a "
        "digest of that serialization",
        "expected": "identical digest; identical order; no key depends on wall clock, "
        "iteration order of a set, locale or random state",
        "discriminator": "inject a set-iteration or dict-order dependency (e.g. build "
        "the key from an unordered set) — the second run must differ and the oracle "
        "must fail",
        "false_pass_guard": "identity must be COMPUTED, not memoized: a planner that "
        "writes shards to disk on the first run and reads them back would pass "
        "naively, so the second run executes in a clean state",
        "authorization_scope": "A_offline_synthetic",
    },
    {
        "id": "R6-O02",
        "requirement": "safe_resume",
        "claim": "a crash after a durable T0 commit resumes without re-fetching "
        "committed work and without skipping uncommitted work",
        "frozen_reference": "bloc_07/06 B7-T04, Gate C; bloc_07/01 §8 invariant 2",
        "method": "kill the shard worker between manifest commit and checkpoint "
        "update; restart from the checkpoint store only",
        "observable": "set of shard states before/after restart, attempted fetches, "
        "and whether the committed T0 blob is reused",
        "expected": "committed shards are not re-acquired; uncommitted shards run; "
        "final state equals the uninterrupted run",
        "discriminator": "advance the checkpoint BEFORE the manifest is durable — the "
        "oracle must then show a committed-but-skipped shard",
        "false_pass_guard": "a resume that simply restarts everything from scratch is "
        "not safe resume; the control counts fetch attempts",
        "authorization_scope": "A_offline_synthetic",
    },
    {
        "id": "R6-O03",
        "requirement": "idempotent_processing",
        "claim": "processing the same shard twice yields one set of canonical rows",
        "frozen_reference": "bloc_07/06 B7-T05 and B7-T17 (hard-ID duplicates are not "
        "doubled in T1)",
        "method": "run the pipeline over the same fixture twice into one generation",
        "observable": "T1 row count, distinct t1_record_id count, and the partition "
        "digest after each run",
        "expected": "identical digest and identical distinct-observation count after "
        "the second run",
        "discriminator": "count rows instead of distinct identities — the second run "
        "must double row_count and the oracle must fail.  This exact defect is "
        "MEASURED on the accepted Bloc 6 pass by R6-C01: one row presented twice gives "
        "row_count 2 with one distinct observation, so the oracle must be stated on "
        "identities and not on the pass's row arithmetic",
        "false_pass_guard": "idempotence of the WRITE is not idempotence of the READ; "
        "both the stored partitions and the consumer-visible counts are checked",
        "authorization_scope": "A_offline_synthetic",
    },
    {
        "id": "R6-O04",
        "requirement": "crash_recovery",
        "claim": "an interrupted archive download never becomes committed evidence, "
        "and a partial file cannot be mistaken for a complete one",
        "frozen_reference": "bloc_07/06 B7-T12, B7-T13; bloc_04 §3 atomicity",
        "method": "truncate a fixture download at N byte offsets and at N-1 bytes",
        "observable": "T0 commit outcome, quarantine record, and the typed state "
        "recorded for the attempt",
        "expected": "no truncated artifact is committed; the attempt is typed "
        "(retryable/quarantined), never silently completed",
        "discriminator": "skip the size/checksum gate for one path — a truncated blob "
        "must then reach T0 and the oracle must fail",
        "false_pass_guard": "a checksum that is computed over the truncated file "
        "always matches; the expected checksum must come from the provider manifest",
        "authorization_scope": "A_offline_synthetic",
    },
    {
        "id": "R6-O05",
        "requirement": "rate_limit_enforcement",
        "claim": "the scheduler cannot exceed the configured provider quota under "
        "concurrency, and a 429 pauses the right scope",
        "frozen_reference": "bloc_07/06 B7-T07, B7-T08; bloc_07/03 rate budgets",
        "method": "drive a fake clock through a concurrency burst against a provider "
        "stub that records request timestamps",
        "observable": "requests per window per provider endpoint, pause duration after "
        "429, and which endpoint resumes first",
        "expected": "never above quota; pause honours Retry-After; other endpoints "
        "keep their own budget",
        "discriminator": "make the limiter per-worker instead of per-provider — the "
        "burst then exceeds the quota and the oracle must fail",
        "false_pass_guard": "serial execution trivially satisfies a rate limit; the "
        "control requires the configured concurrency to be actually exercised",
        "authorization_scope": "A_offline_synthetic",
    },
    {
        "id": "R6-O06",
        "requirement": "storage_and_disk_limits",
        "claim": "CONSTRAINED and CRITICAL disk states pause the correct sensor classes "
        "without deleting T0",
        "frozen_reference": "bloc_07/06 B7-T09, B7-T10, B7-T24; bloc_07/03 storage "
        "forecast",
        "method": "drive the free-space signal across the frozen thresholds during a "
        "book-heavy shard",
        "observable": "shard terminal states, bytes written after the threshold, and "
        "T0 blob digests before/after",
        "expected": "deep-book work pauses or defers first; no committed blob is "
        "removed; the shard is typed DISK_DEFERRED rather than FAILED",
        "discriminator": "apply the pressure rule after writing — the control must "
        "then observe bytes written past the threshold",
        "false_pass_guard": "a forecast that is never compared with pilot actuals is "
        "not a forecast; the control requires the post-pilot error to move the "
        "estimate",
        "authorization_scope": "A_offline_synthetic",
    },
    {
        "id": "R6-O07",
        "requirement": "pit_instrument_universe",
        "claim": "no shard requests an instrument outside its known lifecycle, and a "
        "pre-listing period is NOT_EXPECTED rather than a gap",
        "frozen_reference": "bloc_07/06 B7-T02, B7-T03, Gate B; bloc_07/01 §4/§5",
        "method": "plan a 2020-06..2026 window for an instrument whose verified launch "
        "is later, using the Bloc 5 lifecycle registry",
        "observable": "shard start/end clipped to lifecycle, and the coverage state of "
        "the pre-listing period",
        "expected": "no request before active_from; pre-listing cells are "
        "NOT_EXPECTED; the current symbol universe is never back-projected",
        "discriminator": "clip to the CURRENT universe instead of the PIT universe — "
        "the control must then show a request dated before the instrument existed",
        "false_pass_guard": "a provider that returns empty for a pre-listing window "
        "must not convert that emptiness into a gap; absence of data is not evidence "
        "of a defect",
        "authorization_scope": "A_offline_synthetic",
    },
    {
        "id": "R6-O08",
        "requirement": "explicit_ragged_coverage",
        "claim": "the coverage matrix preserves partial, known-gap, "
        "history-unavailable and not-expected states without coercing a rectangle",
        "frozen_reference": "bloc_07/06 B7-T25, Gate H; bloc_07/01 §11",
        "method": "build a fixture with one complete sensor, one partial, one "
        "known-gap, one unsupported and one pre-listing cell",
        "observable": "the emitted coverage cells and their typed states",
        "expected": "five distinct typed states; no zero-fill; no cell promoted to "
        "AVAILABLE_COMPLETE",
        "discriminator": "coerce unknown to MISSING — the control must then show a "
        "typed state collapsing into a binary",
        "false_pass_guard": "a matrix that is ragged only because it is empty passes "
        "trivially; the fixture requires at least one genuinely complete cell",
        "authorization_scope": "A_offline_synthetic",
    },
    {
        "id": "R6-O09",
        "requirement": "non_destructive_revisions",
        "claim": "a changed source for the same logical boundary creates a revision "
        "ticket and retains the old evidence",
        "frozen_reference": "bloc_07/06 B7-T14, B7-T18; bloc_07/04 revision handling",
        "method": "re-acquire one boundary with different bytes",
        "observable": "revision registry entry, both blob digests, and the T1 "
        "generation lineage",
        "expected": "both digests present; a REVISION_REVIEW_REQUIRED state; the old "
        "blob still readable; no silent overwrite",
        "discriminator": "overwrite in place — the control must then fail to find the "
        "original digest",
        "false_pass_guard": "a system that refuses all revision is also wrong; the "
        "control requires the new bytes to be accepted as a NEW revision",
        "authorization_scope": "A_offline_synthetic",
    },
    {
        "id": "R6-O10",
        "requirement": "t0_integrity",
        "claim": "every committed artifact is hash-verified against a provider-supplied "
        "or independently anchored digest before it can be normalized",
        "frozen_reference": "bloc_07/06 B7-T13, Gate E; bloc_04 §3",
        "method": "commit one good archive, one with a mismatched declared checksum, "
        "and one with no declared checksum at all",
        "observable": "commit outcome and quarantine state for each",
        "expected": "only the verified artifact normalizes; the mismatch is "
        "quarantined; absence of any checksum is typed, not assumed safe",
        "discriminator": "treat 'no checksum declared' as verified — the control must "
        "then show an unverifiable artifact reaching T1",
        "false_pass_guard": "self-hashing the downloaded bytes proves nothing; the "
        "expected digest must originate outside the downloaded file",
        "authorization_scope": "A_offline_synthetic",
    },
    {
        "id": "R6-O11",
        "requirement": "incremental_normalization",
        "claim": "each durable shard is normalized, quality-checked and reflected in "
        "coverage before the next shard completes, with complete lineage",
        "frozen_reference": "bloc_07/05 §1/§2; bloc_07/06 B7-T20, Gate F",
        "method": "run three shards and inspect the state after each one",
        "observable": "per-shard lineage chain T1 -> T0B -> AcquisitionRecord -> T0A, "
        "and the coverage update timing",
        "expected": "no shard reaches COMPLETE before T0/T1/quality; lineage is "
        "complete per row; coverage updates incrementally rather than at the end",
        "discriminator": "defer all quality checking to the end of the program — the "
        "control must then observe a COMPLETE shard with no quality state",
        "false_pass_guard": "a batch-at-the-end design produces the same final matrix; "
        "the control inspects intermediate states, not just the end state",
        "authorization_scope": "A_offline_synthetic",
    },
    {
        "id": "R6-O12",
        "requirement": "independence_aware_historical_quality",
        "claim": "Bloc 6 quality over historical data resolves source dependencies "
        "before counting quorum, so an aggregator never manufactures redundancy",
        "frozen_reference": "bloc_07/06 B7-T19, Gate G; bloc_06/02 independence and "
        "quorum",
        "method": "feed one first-party venue source plus an aggregator that "
        "re-publishes it, and one genuinely independent source",
        "observable": "independent source count, quorum state and quality mode",
        "expected": "aggregator contributes zero independent sources; quorum is "
        "unchanged by it; the genuinely independent source does raise quorum",
        "discriminator": "count distinct provider_id labels — the control must then "
        "report three independent sources where two are one",
        "false_pass_guard": "an implementation that always reports quorum=1 also "
        "never over-counts; the control requires the independent source to raise it",
        "authorization_scope": "A_offline_synthetic",
    },
    {
        "id": "R6-O13",
        "requirement": "event_window_coverage",
        "claim": "research event overlap marks missing pre/post mechanical windows "
        "rather than imputing them",
        "frozen_reference": "bloc_07/05 §7; bloc_07/06 B7-T21",
        "method": "score two events: one fully covered across PRE-SHOCK / ABSORPTION "
        "/ REORGANIZATION / PROPAGATION / CONTAINMENT, one missing the propagation "
        "window",
        "observable": "per-event window states and the resulting readiness flag",
        "expected": "the incomplete event is marked unavailable with the missing "
        "window named; no value is imputed or forward-filled",
        "discriminator": "carry the last observation across a missing window — the "
        "control must then see a filled window that has no source row",
        "false_pass_guard": "a year-level coverage percentage can look excellent "
        "while an event window is empty; the control is per event and per window",
        "authorization_scope": "A_offline_synthetic",
    },
    {
        "id": "R6-O14",
        "requirement": "research_readiness",
        "claim": "readiness is scope-aware and can never be reported as one global "
        "boolean",
        "frozen_reference": "bloc_07/05 §4/§5/§12, Gate I",
        "method": "query readiness for the same sensor at two scopes that differ only "
        "in required independence and PIT mode",
        "observable": "ready flag, readiness_state, coverage, independent source count, "
        "known gaps, allowed operations",
        "expected": "the two scopes return different states; every response names its "
        "scope key; no unscoped data_ready=true exists",
        "discriminator": "return one cached global readiness value — the two scopes "
        "must then disagree with the expected states",
        "false_pass_guard": "a readiness response that always says not-ready is "
        "useless; at least one scope must reach a positive state in the fixture",
        "authorization_scope": "A_offline_synthetic",
    },
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    checks: list[dict] = []

    def add(name: str, ok: bool, detail) -> None:
        checks.append(
            {"check": name, "status": "PASS" if ok else "FAIL", "detail": detail}
        )

    covered = [oracle["requirement"] for oracle in ORACLES]
    add(
        "every_named_requirement_has_an_oracle",
        sorted(covered) == sorted(REQUIRED),
        {
            "required": list(REQUIRED),
            "covered": covered,
            "missing": sorted(set(REQUIRED) - set(covered)),
            "extra": sorted(set(covered) - set(REQUIRED)),
        },
    )

    required_fields = (
        "id", "requirement", "claim", "frozen_reference", "method", "observable",
        "expected", "discriminator", "false_pass_guard", "authorization_scope",
    )
    incomplete = {
        oracle["id"]: [field for field in required_fields if not oracle.get(field)]
        for oracle in ORACLES
        if any(not oracle.get(field) for field in required_fields)
    }
    add("every_oracle_is_complete", not incomplete, {"incomplete": incomplete})

    ids = [oracle["id"] for oracle in ORACLES]
    add(
        "oracle_ids_are_unique",
        len(ids) == len(set(ids)),
        {"ids": ids},
    )

    discriminators = [oracle["discriminator"] for oracle in ORACLES]
    add(
        "every_oracle_has_a_distinct_discriminator",
        len(discriminators) == len(set(discriminators)),
        {
            "count": len(discriminators),
            "distinct": len(set(discriminators)),
            "duplicates": sorted(
                {value for value in discriminators if discriminators.count(value) > 1}
            ),
        },
    )

    cited = [oracle["frozen_reference"] for oracle in ORACLES]
    add(
        "every_oracle_cites_a_frozen_document",
        all("bloc_" in value for value in cited),
        {"citations": cited},
    )

    unguarded = [
        oracle["id"] for oracle in ORACLES
        if "must" not in oracle["discriminator"]
    ]
    add(
        "discriminators_state_what_must_fail",
        not unguarded,
        {"oracles_without_explicit_failure_statement": unguarded},
    )

    scopes = sorted({oracle["authorization_scope"] for oracle in ORACLES})
    add(
        "oracles_are_offline_only",
        scopes == ["A_offline_synthetic"],
        {
            "authorization_scopes": scopes,
            "note": "a pilot oracle that needs provider access belongs in tier B, not "
            "here; this record prepares controls, not acquisition",
        },
    )

    payload = {
        "label": LABEL,
        "task": "Section 5 - bounded pilot acceptance oracles (controls only)",
        "oracles": ORACLES,
        "checks": checks,
        "passed": sum(1 for entry in checks if entry["status"] == "PASS"),
        "failed": [entry["check"] for entry in checks if entry["status"] == "FAIL"],
        "counts": {"oracles": len(ORACLES), "required_requirements": len(REQUIRED)},
        "not_implemented": [
            "no backfill planner, scheduler, adapter or consumer was written",
            "no pilot data was acquired",
            "no provider was contacted",
        ],
    }

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "03_pilot_oracles.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(
        {
            "oracles": len(ORACLES),
            "passed": payload["passed"],
            "failed": payload["failed"],
            "checks": {entry["check"]: entry["status"] for entry in checks},
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
