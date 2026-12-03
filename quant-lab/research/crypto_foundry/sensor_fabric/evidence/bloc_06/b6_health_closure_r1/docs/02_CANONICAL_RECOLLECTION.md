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

Filled from `collect`, measured before the run:

| Field | Value |
| --- | --- |
| Count | see §5 |
| Digest | see §5 |
| Duplicates / malformed | 0 / 0 |

## 4. Run

| Field | Value |
| --- | --- |
| Run id | see §5 |
| Verdict | see §5 |
| Collected / executed | see §5 |
| Passed / failed / errored / skipped | see §5 |
| Missing / extra / duplicates | see §5 |
| Restoration / tree after | see §5 |

## 5. Results and retained inventory

Recorded in the publication commit. The retained bundle lives outside the
governed worktree, with a SHA-256 inventory verified against the retained bytes.
No failed or incomplete attempt is discarded: if an attempt fails, its artifacts
are retained and this section says so.
