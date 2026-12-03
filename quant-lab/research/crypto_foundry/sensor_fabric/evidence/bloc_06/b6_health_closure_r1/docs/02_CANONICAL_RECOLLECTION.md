# Canonical recollection for the health candidate

Status: **candidate published, targeted closure obtained, recollection recorded
below.** This document is created with the candidate commit (so the exact-file
grant covers it) and carries the measured results from the publication commit
onward.

## 1. Why a new anchor is required

The health correction changes production source and the test universe
(`+68` test nodes), so the previous anchor — 5,876 nodes, digest
`ee51ef5c6206dbf0f41c1979a5c4d7f62aa9b2fb75ef3457d0868068f2fc8dc8` — cannot be
reused and was not. The universe is measured independently **before** execution and
carried as the run's external anchor.

## 2. Execution parameters

| Field | Value |
| --- | --- |
| Runner | `research/crypto_foundry/sensor_fabric/scripts/canonical_runner.py` (the established serial runner) |
| Workers | 1 |
| Thread caps | `OMP_NUM_THREADS` = `MKL_NUM_THREADS` = `OPENBLAS_NUM_THREADS` = `NUMEXPR_NUM_THREADS` = `VECLIB_MAXIMUM_THREADS` = 1 |
| Partition timeout | 3,600 s |
| Execution process | persistent process, not an interactive shell |
| Worktree | clean immutable candidate worktree, no untracked drafts |
| Evidence location | outside the governed worktree |
| Previous run's 900 s default | not reused |

## 3. Independently measured universe

`canonical_runner.py collect --worktree C:/tmp/b7-health-candidate --workers 1
--out C:/tmp/b7-health-collection.json`, measured **before** execution:

| Field | Value |
| --- | --- |
| Count | **5,954** |
| Digest | `570a2bd3c592081d966f2730d3e036db75a5f5e145fdd00b5a703937cfc0bc89` |
| Duplicates / malformed / errors | 0 / 0 / none |
| `quality` group | 465 nodes (392 at the accepted candidate, +68 health nodes, +5 scope-admission cases for the five new docs) |
| Previous anchor | 5,876 / `ee51ef5c…` — **not reused**; source and tests changed |

The anchor was carried into the run as `--expect-count 5954 --expect-digest
570a2bd3…` and re-checked against the retained bytes afterwards.

## 4. Run

| Field | Value |
| --- | --- |
| Run id | `b7-health-closure-r1` |
| Verdict | `COMPLETE` / `ANCHORED_COMPLETE` / `GREEN` |
| Collected / executed | 5,954 / 5,954 |
| Passed / failed / errored / skipped | 5,943 / 0 / 0 / 11 |
| Missing / extra / duplicates | 0 / 0 / 0 |
| Anchored | `external_anchor_checked=true`, `anchored=true`; explicit `verify --require-anchor` exit 0 |
| Restoration | `restoration.attempted=true`, `restoration.verified=true` (11 guarded paths) |
| Tree after the run | `tree.clean_after=true`, no dirty paths, no untracked additions |
| Run window | 2026-12-03T23:20:03Z → 23:54:26Z (34m23s; JUnit time 2,040.0 s) |
| Environment | Python 3.11.9, pytest 9.0.3, Windows 10.0.26200, 8 CPUs |
| Ownership | worktree `C:\tmp\b7-health-candidate`, commit `abddc5692…`, detached (`HEAD`), no untracked drafts |
| Interrupted | false |

## 5. Results and retained inventory

`C:\tmp\b7-health-closure-retained\b7-health-closure-r1\` — every hash below was
measured from the retained bytes and re-verified with `sha256sum -c SHA256SUMS.txt`
(all six OK):

| Artifact | SHA-256 |
| --- | --- |
| `collection.json` (external anchor + inventory) | `0780e33a462e5448ea90f1eff6c8b7a152e001687ecec062075dde12837a0dc6` |
| `evidence.json` (receipt) | `dcc60faee1e9a062f7a35a3fa1ebae40588e042089501bb51ccf7d65762a30f4` |
| `guard_baseline.json` | `6aad6473a9a4067e646cc93143684b5e045f011e74b4c8d54b756049cabc7f1b` |
| `junit_0.xml` (original JUnit, 5,954 cases) | `fb2294ad1799b7b8d3209679231b29cfe973d04ca5f398537444671da6937339` |
| `partition_0.json` (partition manifest) | `7875a19b0e3dbb806808ecace430052efa555a156cb2d33e2c7767fc324b2795` |
| `results_0.jsonl` (raw stream, 17,861 lines) | `c033e77054aca3ba3fe491155059ff7ea078bb8519a310f2ebc8153a3b80bf0c` |

No attempt was discarded: this is the first and only attempt of this run, and its
artifacts are complete. The runner's own copy inside the candidate worktree is
byte-identical for all six artifacts (the copy step and `sha256sum -c` were run
against both).

## 6. Execution survived a runner restart

The agent runner restarted while the run was in flight (about 25 minutes in). The
persistent process was checked rather than assumed: the canonical runner
(`python …/canonical_runner.py`) and its pytest child were both alive, the stream
kept growing, and the run completed normally with `interrupted=false`. No step was
re-run and no artifact was regenerated, which is why the receipts and this document
agree down to the second.
