# B5 final canonical bundle (R3 regression recovery)

**State:** `B5_FINAL_CANONICAL_GREEN_AWAITING_INDEPENDENT_ACCEPTANCE`
**Candidate:** `12298a610d8490f1f5272c8806015faec37c3af2`
**Run:** `b5-wave4-r5` - 5,395 collected / `e35d08c6b5d1209d43a3f2cccb39eb5bd6464dcd75aa07b411f095c1aef54b3a`

| File | Role |
|---|---|
| `B5_I23_FINAL_DECISION_PACKAGE.md` | A/B/C/D decisions, gate status, operator actions |
| `B5_REGRESSION_RECOVERY_R3.md` | the eight nodes, the reconstituted controls, the I22 order law |
| `B5_FINAL_CANONICAL.json` | compact record of the accepted run |
| `B5_FINAL_CANONICAL_EVIDENCE.json` | the runner's complete bundle |
| `B5_FINAL_CANONICAL_RECORDS.jsonl` | raw pytest record stream |
| `B5_FINAL_CANONICAL_COLLECTION_ANCHOR.json` | independent collection anchor |
| `B5_FINAL_CANONICAL_PARTITION_MANIFEST.json` | executed partition manifest |
| `B5_FINAL_CANONICAL_JUNIT.xml` | per-case JUnit |
| `B5_FINAL_CANONICAL_GUARD_BASELINE.json` | pre-run guarded-evidence hashes |
| `PACKAGE.sha256` | hashes of the retained files |

Earlier bundles are preserved unchanged: `../b5_wave4_r1/` (R2, candidate
`35985fe43`) and `canonical_runs/b5-wave4-r3/` (RED, candidate `14eaa8f5b`).

## Verify

```
canonical_runner.py verify B5_FINAL_CANONICAL_EVIDENCE.json \
  --expect-count 5395 \
  --expect-digest e35d08c6b5d1209d43a3f2cccb39eb5bd6464dcd75aa07b411f095c1aef54b3a \
  --require-anchor
```

Expected: `ANCHORED_COMPLETE`, `GREEN`, exit 0. Raw copies are in
`C:/tmp/b5-wave4-canonical/`.

## Result

5,395 collected / 5,395 executed / 5,384 passed / 0 failed / 0 errored / 11
explained skips / 0 missing / 0 extra / 0 duplicates, 1,101 s, restoration
verified over 11 guarded paths, tree clean after, anchor recomputed and matched.
