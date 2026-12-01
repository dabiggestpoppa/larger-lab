# B6 R3 — hardened anchored canonical regression

Run id: `b6-repair-r3-final3`
Tree: `.worktrees/b6-repair`, branch `agent/crypto-sensor-fabric-b6-repair-r3`
Candidate: `63c6355c4462813a720221ea1bf0e9fbb3490bf6`
Started `2026-12-01T01:30:22+00:00`, finished `2026-12-01T01:48:44+00:00`.

## Verdict

```
disposition : COMPLETE
assurance   : ANCHORED_COMPLETE
test_outcome: GREEN
```

| Measure | Value |
| --- | --- |
| Collected / executed | 5,800 (anchor `count`) |
| Unique executions | 5,800 |
| Passed | 5,789 |
| Failed | 0 |
| Errored | 0 |
| Skipped | 11 |
| Missing nodes | 0 |
| Extra nodes | 0 |
| Duplicate executions | 0 |
| Guarded paths restored and re-hash verified | 11 |
| Worktree clean after | true (no dirty paths, no untracked additions) |

Universe anchor (recorded into the bundle at run time):

```
count : 5800
digest: 7a19ecb7387aada4786eea802642139b098521060e2955fdaf5f8e923d6d046f
```

The universe was collected, not invented: the node list came from `pytest`
collection of the frozen tree, was partitioned deterministically into whole
files, and the executed set was compared against the collected set exactly.

The 11 skips are the explained skips carried by the frozen suite; they are
unchanged in count from the governance baseline.

## Why this run is the accepted one

Three canonical attempts were made on the frozen candidate. The first two are
retained as infrastructure evidence and are **not** test verdicts:

| Attempt | Outcome | Cause |
| --- | --- | --- |
| `b6-repair-r3-final` | `INCOMPLETE_INFRA` | the operator deleted the run bundle and restored guarded evidence while pytest was executing; pytest exited 3 and the result stream lost its sentinel |
| `b6-repair-r3-final2` | `INCOMPLETE_INFRA` | partition 0 exceeded the 900 s partition budget after 4,886 of 5,800 nodes; no test failed (`errored` 1 is the truncated `call` phase of the test that was executing) |
| `b6-repair-r3-final3` | **`COMPLETE` / `ANCHORED_COMPLETE` / `GREEN`** | serial execution with a 1,800 s partition budget, untouched for the whole run |

The runner distinguishes these conditions deliberately: a timeout or a broken
stream is infrastructure, never a red test. Attempts 1 and 2 are disclosed so
that the accepted run is not mistaken for a first attempt, and so no one reads
their `errored: 1` or `missing_nodes: 5800` as a regression in the candidate.

## Retained artifacts and exact digests

Directory (relative to the worktree):

```
quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_05/canonical_runs/b6-repair-r3-final3/
```

| Artifact | Role | SHA-256 |
| --- | --- | --- |
| `collection.json` | collection anchor (5,800 node ids) | `07f0cd8c8719f0500d145afcc7c18fba3338937e81f35699aecc0ad358e8f052` |
| `partition_0.json` | partition manifest (whole files, disjoint) | `d86cc7dda8e251d31d8c5db28c511c29bdaba953513e50eda510bd90db41e9a7` |
| `results_0.jsonl` | raw execution stream, 17,399 rows | `12aa441f945d65c844ba901fa32f06420752a47d1294e51253dc8493f347c2a5` |
| `guard_baseline.json` | guard baseline snapshot | `6315ace903a8eb164c0ae51c78aac3f415eabc5d1947a69cebe7f495e761c7da` |
| `evidence.json` | evidence receipt and verdict | `8534e13e6a06789b9fd27273df2b1e3589e99cdb46a45c4a0dc7f02fe17e7430` |
| `junit_0.xml` | JUnit XML for partition 0 | `0f332d6c26eda2fe4646d6c10a550ee861e0b474814783c1d957da326f218c5a` |

## JUnit XML disclosure

The governance evidence for the earlier anchored run listed six retained
artifacts without naming the JUnit XML. The runner always retains one JUnit file
per partition, and this run's file **was** retained:

```
location : quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_05/canonical_runs/b6-repair-r3-final3/junit_0.xml
sha256   : 0f332d6c26eda2fe4646d6c10a550ee861e0b474814783c1d957da326f218c5a
```

Serial execution (`--workers 1`) yields exactly one partition and therefore one
JUnit file; multi-worker runs yield `junit_<index>.xml` per partition.

## Reproduction

```
python research/crypto_foundry/sensor_fabric/scripts/canonical_runner.py run \
  --worktree <worktree> \
  --expect-branch agent/crypto-sensor-fabric-b6-repair-r3 \
  --workers 1 --timeout 1800 \
  --run-id b6-repair-r3-final3 \
  --expect-count 5800 \
  --expect-digest 7a19ecb7387aada4786eea802642139b098521060e2955fdaf5f8e923d6d046f
```

A 900 s partition budget is not sufficient for this universe at `--workers 1`
(5,800 nodes take roughly 1,100 s); use at least 1,800 s, or partition across
workers.
