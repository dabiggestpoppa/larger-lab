# B5 Wave 4 R1 - final implementation closure package

**Mission:** `SENSOR-B5-WAVE4-FINAL-IMPLEMENTATION-CLOSURE-R1`
**Directive:** `AUTHORIZE_B5_BOUNDED_FINAL_IMPLEMENTATION_CLOSURE`
**Candidate:** `b9bb1dd7330789b1ef057f3122cc2d928e8a8c96`
**Target:** `B5_IMPLEMENTATION_CLOSURE_READY_FOR_I23_REVIEW`

| File | Role |
|---|---|
| `B5_I23_OPERATOR_DECISION_PACKAGE.md` | the three separated decisions, findings, accounting, gate status |
| `B5_I08_UNITS_V1_PROVIDER_EVIDENCE_TABLE.md` | what a later units admission would need; admits nothing |
| `B5_WAVE4_CANONICAL_R1.json` | compact canonical record, including the superseded RED run |
| `B5_WAVE4_CANONICAL_R1_EVIDENCE.json` | the runner's complete bundle |
| `B5_WAVE4_CANONICAL_R1_RECORDS.jsonl` | raw pytest record stream |
| `B5_WAVE4_CANONICAL_R1_COLLECTION_ANCHOR.json` | independent collection anchor |
| `B5_WAVE4_CANONICAL_R1_PARTITION_MANIFEST.json` | executed partition manifest |
| `B5_WAVE4_CANONICAL_R1_JUNIT.xml` | per-case JUnit |
| `B5_WAVE4_CANONICAL_R1_GUARD_BASELINE.json` | pre-run guarded-evidence hashes |
| `PACKAGE.sha256` | hashes of the retained files |

The raw six-artifact handoff for Wave 1 and Wave 3, including what was never
retained, is in `../b5_wave3_r1/B5_RAW_EVIDENCE_HANDOFF.md`.

## Verify

```
canonical_runner.py verify B5_WAVE4_CANONICAL_R1_EVIDENCE.json \
  --expect-count 5373 \
  --expect-digest d287fe28c4b262499ec61d28615ade32e4f8a61c806d0c15c8e4fc1f2dfc97fd \
  --require-anchor
```

Expected: `ANCHORED_COMPLETE`, `GREEN`, exit 0. Raw copies also live in
`C:/tmp/b5-wave4-canonical/`.

## Result

5,373 collected / 5,373 executed / 5,362 passed / 0 failed / 0 errored / 11
explained skips / 0 missing / 0 extra / 0 duplicates, 1,613 s, restoration
verified over 11 guarded paths, tree clean after.

A previous run of the same universe was RED on two governance rows and is
retained in the record as evidence of the detection, not as the accepted result.
