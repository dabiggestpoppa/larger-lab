# B6 R4 — canonical reconciliation and the final manifest

SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT

## The run

| Field | Value |
| --- | --- |
| run id | `b6-repair-r3-final3` |
| candidate | `63c6355c4462813a720221ea1bf0e9fbb3490bf6` |
| branch | `agent/crypto-sensor-fabric-b6-repair-r3` |
| started / finished | `2026-12-01T01:30:22+00:00` / `2026-12-01T01:48:44+00:00` |
| verdict | `COMPLETE` / `ANCHORED_COMPLETE` / `GREEN` |
| collection | 5,800 nodes, digest `7a19ecb7387aada4786eea802642139b098521060e2955fdaf5f8e923d6d046f` |
| outcomes | 5,789 passed · 0 failed · 0 errored · 11 skipped |
| bundle | `quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_05/canonical_runs/b6-repair-r3-final3/` |

No regression was launched. Everything below is recomputed from the retained
bytes.

## Aggregate reconciliation — 17/17

`probes/probe_canonical_final.py` recomputes the collection count and digest, the
node set, duplicate executions, missing and extra nodes, the recorded versus
recomputed outcome counts, the partition intent, the guard baseline against the
audited tree, the restoration list, the production verdict and the run ownership.
All 17 pass, with **no limitation**: unlike the R3 governance bundle, this run's
JUnit XML was retained.

## Provenance — 10/10

`probes/probe_canonical_provenance.py` adds what an aggregate cannot show.

**Artifact inventory.** All six retained artifacts re-hash to the published
inventory:

```
07f0cd8c…f052  collection.json
d86cc7dd…e9a7  partition_0.json
12aa441f…c2a5  results_0.jsonl
6315ace9…c7da  guard_baseline.json
8534e13e…e7430  evidence.json
0f332d6c…8c5a  junit_0.xml
```

**Sentinel and exit accounting.** Exactly one terminating `session_end` record;
it reports 17,398 phase rows and 5,800 nodes; the partition exited `0` with status
`ok`, no timeout, no infrastructure error and no accounting error; the declared
record count equals the phase rows on disk (17,398, plus the sentinel).

**JUnit identity.** The JUnit file is not merely present: its 5,800 test cases map
**one-to-one** onto the 5,800 executed node ids (module-level and class-based
spellings both resolved), with 11 skips and no failure or error element. This is
the bijection the R3 governance bundle could not be checked for.

**Restoration.** Eleven guarded paths were restored and re-hash verified. The
restoration record sits at the run level; the single partition's own block is a
no-op, which is why the eleven paths appear only once.

**Anchor externality — the distinction that matters.** The bundle's
`universe_anchor` (`count 5800`, `digest 7a19ecb7…`) is **self-recorded**: the run
writes the expectation it was anchored to inside its own evidence file, and no
separately signed anchor receipt is retained. Comparing it with the collection
proves internal consistency, nothing more. The independent anchor used here is the
count and digest stated in the mission, which matches the recomputed value; that
is external agreement, and it is the reason "the anchor was checked" is a claim
about the mission's expectation rather than about the bundle's self-report.

## The final manifest

The R3 governance acceptance is not reopened. Only the additions and the final
manifest were measured (`results/06_governance_addendum.json`, 8/8).

| Measure | Candidate `63c6355c4` | Publication `56ebee773` |
| --- | --- | --- |
| authorized paths | **62** | **66** |
| equals paths Bloc 6 actually added (from Git) | yes | yes |
| exact files only (no glob / directory prefix) | yes | yes |
| inside the four authorized roots | yes | yes |

The historical discrepancy is settled by measurement rather than inheritance: the
published report said 61, the R2 lane found 74, R3 measured 62, and the publication
adds exactly the four evidence documents the repair acceptance published
(66 = 62 + 4).

**Publication delta.** Between the candidate and the publication, the only `src`
change is `quality/scope.py`, and it is purely additive — four granted evidence
paths, nothing removed. No tested quality mechanism changed. The in-repo admission
control was executed in a clean checkout of the publication:
`test_b6_scope_admission_controls.py` → **91 passed**, including
`test_manifest_equals_the_paths_bloc_6_actually_added`, which derives the added
path set from Git independently of the manifest.

## Candidate identity

The tested tree is byte-identical to the commit: `git archive 63c6355c4
quant-lab/src` and the tested checkout diff clean apart from `__pycache__`. The
mutation probe additionally restores every file it touches byte-identically and
leaves the checkout clean.
