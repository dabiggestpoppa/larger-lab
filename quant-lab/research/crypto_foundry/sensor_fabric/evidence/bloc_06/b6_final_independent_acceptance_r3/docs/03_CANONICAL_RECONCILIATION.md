# 03 — Final canonical reconciliation: status

SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT

## 1. No final bundle exists

Task 3 reconciles the exact repaired candidate's retained canonical evidence.
There is no repaired candidate and therefore no final bundle:

| Expected input | State |
| --- | --- |
| Repaired candidate commit | not published |
| Final full-regression bundle (collection, stream, partitions, guards, restoration) | not produced |
| Final JUnit and run log | not produced |

The only anchored canonical run in existence is `gov-r1`, executed at
`1324c8514` — the governance-tested candidate, **before** any repair. It is
reconciled in `01_GOVERNANCE_CLOSURE.md` and is green, but it cannot be
transferred to a repaired tree: a repair changes source and test bytes, so both
the universe and the outcome set must be recollected and re-executed.

## 2. What the governance run does and does not establish for Task 3

Establishes:

- the hardened runner works end to end at this base: 5,787 collected = 5,787
  executed, 5,776 passed, 0 failed, 0 errored, 11 skipped, no duplicates, no
  missing or extra nodes, verified restoration over 11 guarded paths;
- the accounting machinery (collection digest, partition intent, per-node
  outcomes, guard baseline) recomputes exactly from retained bytes.

Does not establish:

- that the six repairs are correct (not attempted at that commit);
- any post-repair node count, outcome count or digest;
- JUnit-level agreement: the JUnit artifact was not retained.

## 3. Method the final reconciliation will use

`probes/probe_canonical_final.py` is committed ready to run:

```bash
python probes/probe_canonical_final.py \
  --bundle  <repaired-candidate-canonical>/retained \
  --tree    <clean checkout of the repaired candidate> \
  --label   <repaired candidate commit> \
  --out     results
```

It recomputes, from the retained bytes only:

1. collection count, digest and duplicate/malformed/collection-error state;
2. per-node outcomes by grouping the phase stream, and the resulting counts;
3. executed-set bijection with the collection and with the declared stream;
4. partition intent versus executed set;
5. JUnit case count and failure/skip counts, when the artifact is retained — and
   records a limitation when it is not;
6. the guard baseline against the audited tree, with the mismatching paths named;
7. the restoration list, its guard coverage and the run's own verdict.

No regression is launched by this lane under any circumstances.

## 4. Acceptance condition for Task 3

The final reconciliation passes only if, at the repaired commit:

- collected = executed, zero missing/extra/duplicates, zero collection errors;
- zero failed and zero errored outcomes, with every skip explained;
- the recorded counts equal the recomputed counts and the digest recomputes;
- the guard baseline matches the audited tree (or every mismatch is named and
  explained), and the restoration list is verified and guarded;
- the JUnit artifact is retained and agrees with the stream, or its absence is
  carried as an explicit limitation rather than silently accepted.

Until then the state is `NOT_MEASURED`, not `PASS`.
