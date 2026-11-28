# BLOC 5 — WAVE 1 CANONICAL VERIFICATION R1

**Mission:** `SENSOR-B5-WAVE2-LINEAGE-GENERATION-QUERY-R1`
**Directive:** `AUTHORIZE_B5_WAVE2_BOUNDED_IMPLEMENTATION`, §2 "Wave 1 verification"
**Tested tree:** `bc53ada805b8309e6aaf4d31684afb27a2b0e370` (`agent/crypto-sensor-fabric-b5-wave1-r1`)

This package records the Wave 1 canonical verification the Wave 1 delivery declared
outstanding. It is a **regression result on a frozen tree**, not an acceptance and not
an independent verification.

---

## 1. Result

| Field | Value |
|---|---|
| Disposition | `COMPLETE` |
| Assurance | `ANCHORED_COMPLETE` |
| Test outcome | **GREEN** |
| Collection | **5,096 nodes**, digest `33c374005beb663bd8ff43479bea157251ae961423f74c09b3f6c60fcb699d4c` |
| Executed | 5,096 unique nodes, 0 duplicate executions |
| Counts | **5,085 passed, 0 failed, 0 errored, 11 skipped** |
| Missing / extra | 0 / 0 |
| Partition | 1 of 1, status `ok`, exit 0, no timeout (1,259.5 s of a 5,400 s budget) |
| Wall clock | 2026-11-28T23:32:30Z → 2026-11-28T23:53:33Z (21 m 03 s) |
| Guarded-evidence restoration | attempted, **verified**, 11 paths restored, 0 failures |
| Tree after the run | clean, no untracked additions |

The universe is the whole repository suite as collected at the tested commit: 13 groups
across `contracts` (68), `normalization` (1,663), the nested replay-safety suite (24),
`probes` (159), `providers` (308 + 170 + 178 + 109 + 137 + 142), `registry` (61),
`schemas` (48) and `storage` (2,029).

## 2. Configuration actually used

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
NUMEXPR_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 PYTHONPATH=src \
python research/crypto_foundry/sensor_fabric/scripts/canonical_runner.py run \
  --worktree "C:/Users/wifik/Desktop/larger-lab/.worktrees/b5-wave1-r1" \
  --expect-branch agent/crypto-sensor-fabric-b5-wave1-r1 \
  --workers 1 --timeout 5400 --run-id b5-wave1-r1 \
  --expect-count 5096 \
  --expect-digest 33c374005beb663bd8ff43479bea157251ae961423f74c09b3f6c60fcb699d4c
```

One worker, one partition, numerical-library thread caps of one, a 5,400 s partition
timeout, the default guarded prefix (`…/sensor_fabric/evidence`), and an external
artifact directory (`C:/tmp/b5-wave1-canonical-r1`) holding the run log and the JUnit
bundle. Python 3.11.9, pytest 9.0.3, Windows-10-10.0.26200-SP0, 8 cores.

**No other canonical run was in flight.** The Wave 2 source ladder had already been
committed in its own worktree; no Wave 2 authoring, producer run or suite execution
overlapped this run.

## 3. External collection anchor

The count and digest were established *before* execution by a separate collection on
the same commit, written outside the tested tree, and handed to the run as
`--expect-count` / `--expect-digest`. The run therefore could not certify a universe it
invented. `B5_WAVE1_CANONICAL_R1_COLLECTION_ANCHOR.json` is that anchor. It previews a
four-way partition because collection reports a partition preview; the anchor itself is
a count and a node-ID digest, both partition-independent, and the execution used one
partition.

## 4. Independent re-check

The retained bundle was re-verified from a **different worktree** with that tree's own
source on the path:

```bash
python research/crypto_foundry/sensor_fabric/scripts/canonical_runner.py verify \
  "evidence/bloc_05/b5_wave1_canonical_r1/B5_WAVE1_CANONICAL_R1_EVIDENCE.json" \
  --expect-count 5096 --expect-digest 33c37400… --require-anchor
```

Exit 0, `COMPLETE` / `ANCHORED_COMPLETE` / `GREEN`, `external_anchor_count: 5096`,
`external_anchor_digest_checked: true`, `anchored: true`. A bundle that carried no
external anchor would have been refused by `--require-anchor`.

## 5. The eleven skips, explained

| # | Node | Reason |
|---|---|---|
| 1 | `providers/test_network_smoke_live.py::test_live_production_network_smoke` | `SENSOR_NETWORK_SMOKE` not set |
| 2 | `storage/test_blob_store.py::TestPermissions::test_final_not_world_writable` | POSIX mode bits do not apply on Windows |
| 3 | `storage/test_blob_store_namespace.py::TestNameMaxProbe::test_posix_probe_failure_fails_closed` | no `os.pathconf` |
| 4–5 | `storage/test_i11_postgres_metadata.py` (2 nodes) | no PostgreSQL runtime; `SENSOR_POSTGRES_TEST_DSN` unset |
| 6–7 | `storage/test_i13_export_restore.py::TestSecurityAndResources` (2 nodes) | symlink privilege unavailable |
| 8 | `storage/test_i15r2_concurrent_publication.py::TestDirectoryCreateRace::test_race_onto_a_symlink_fails_closed` | Windows symlink privilege (1314) |
| 9 | `storage/test_i15r2_path_canonicalization.py::TestCaseLaw::test_distinct_posix_directories_are_not_merged` | case-insensitive filesystem |
| 10 | `storage/test_json_catalog.py::TestCorruptionFailClosed::test_unreadable_fragment_fails_closed` | POSIX permission semantics |
| 11 | `storage/test_recovery.py::test_symlink_escape_rejected` | POSIX symlink semantics |

Nine are platform/privilege skips, two are opt-in external-runtime skips. **No skip
suppresses a Wave 1 sensor, lineage, identity or revision assertion**, and none is a
Wave 1 test.

## 6. Universe reconciliation — measured, not inherited

The directive forbids inheriting 4,968. The measured universe at the tested commit is
5,096, and the difference is accounted for node by node:

| Quantity | Value |
|---|---|
| Frozen ratified P3 anchor (at `66200f3cb`) | 4,968 / `45c206d6…` |
| Wave 1 new-file nodes measured here | **129** — exactly the Wave 1 package's count (25 + 12 + 20 + 20 + 19 + 17 + 16) |
| Base universe re-measured here | **4,967** |
| Measured universe | **5,096** = 4,967 + 129 |
| Delta vs frozen anchor | **+128** |

No test definition was removed between the ratified anchor commit and the Wave 1 branch
point, or between that point and the tested commit, so the single-node difference between
4,968 and 4,967 is a **collection-environment** difference on this host, disclosed here
rather than absorbed into the numbers. This is precisely why the count was re-measured
instead of inherited.

## 7. Checkpoint coverage

A consolidated run serves these checkpoint records because the exact tested tree is
named above and none of them requires a distinct tree:

- I12 open interest, I13 funding, I14 book, I15a positioning, I15b basis — the Wave 1
  family suites and their shared admission surface;
- I16 preliminary lineage laws **on the Wave 1 tree** — not the Wave 2 verified-evidence
  resolution, which is a later checkpoint with its own ladder;
- I21 Wave 1 end-to-end controls.

Not covered: I16 Wave 2 completion, I17, I18, I19 (Wave 2 ladder, bounded focused runs),
I20 (Agent 2), I22 and I23 (not authorized).

## 8. What this does not prove

- **No gate closes.** A green run over synthetic and provider-fixture evidence is a
  regression result. `LINEAGE_GATE` stays `NOT_CLOSED`, `LINEAGE_GATE_CLOSED` stays
  `False`, `REPLAY_RECORD_BINDING_ESTABLISHED` stays `False`, and no other gate is
  earned.
- **Not independent verification.** Wave 1 independent verification and the I20 corpus
  remain Agent 2's; its fixture package `02d172223` was not touched.
- **Not Wave 2 canonical.** The Wave 2 ladder's evidence is the focused accounting in
  `evidence/bloc_05/b5_wave2_r1/`, not an anchored canonical run.
- **Not a platform verdict.** The nine POSIX/privilege controls did not execute here.

## 9. Contents

| File | What it is |
|---|---|
| `B5_WAVE1_CANONICAL_R1.json` | The machine-readable record: configuration, universe, counts, skips, artifacts, reconciliation, re-verification |
| `B5_WAVE1_CANONICAL_R1_EVIDENCE.json` | The runner's full bundle — collection, partition, per-node outcomes, hashes, verdict; re-verifiable with `--require-anchor` |
| `B5_WAVE1_CANONICAL_R1_RECORDS.jsonl` | The raw pytest record stream the accounting was computed from, including the `session_end` sentinel (15,286 reports / 5,096 nodes) |
| `B5_WAVE1_CANONICAL_R1_COLLECTION_ANCHOR.json` | The pre-run collection anchor taken outside the tested tree |
| `PACKAGE.sha256` | Hashes of the four files above |

The JUnit XML (`e7a7d516…`), the partition manifest (`76210407…`) and the guard baseline
(`e2cb40b5…`) restate content already carried here; they remain in the external artifact
directory and are hashed in the record.
