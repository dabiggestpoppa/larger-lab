# B5 Wave 4 - implementation closure package

**Mission:** `SENSOR-B5-WAVE4-FINAL-RESIDUAL-CLOSURE-R2`
**Accepted candidate:** `35985fe43ecb60e2870c910df3a1ce492a43c1fb`
**Target:** `B5_IMPLEMENTATION_CLOSURE_READY_FOR_I23_REVIEW`

| File | Role |
|---|---|
| `B5_I23_OPERATOR_DECISION_PACKAGE.md` | the three separated decisions, findings, accounting, gate status |
| `B5_WAVE4_R2_RESIDUAL_CLOSURE.md` | the two closed counterexamples, controls, retained surfaces |
| `B5_WAVE4_CANONICAL_PROVENANCE.md` | every Wave 4 run, its candidate and its hashes |
| `B5_I08_UNITS_V1_PROVIDER_EVIDENCE_TABLE.md` | what a later units admission needs; admits nothing |
| `B5_WAVE4_R2_CANONICAL.json` | compact record of the accepted run |
| `B5_WAVE4_R2_EVIDENCE.json` | the runner's complete bundle |
| `B5_WAVE4_R2_RECORDS.jsonl` | raw pytest record stream |
| `B5_WAVE4_R2_COLLECTION_ANCHOR.json` | independent collection anchor |
| `B5_WAVE4_R2_PARTITION_MANIFEST.json` | executed partition manifest |
| `B5_WAVE4_R2_JUNIT.xml` | per-case JUnit |
| `B5_WAVE4_R2_GUARD_BASELINE.json` | pre-run guarded-evidence hashes |
| `PACKAGE.sha256` | hashes of the retained canonical files |
| `B5_WAVE4_CANONICAL_R1*` (superseded) | the `b9bb1dd73` bundle, kept for history |

The raw six-artifact handoff for Wave 1 and Wave 3, including what was never
retained, is in `../b5_wave3_r1/B5_RAW_EVIDENCE_HANDOFF.md`.

## Verify

```
canonical_runner.py verify B5_WAVE4_R2_EVIDENCE.json \
  --expect-count 5390 \
  --expect-digest c86ad84925b6da97fd1f94a0237a91f6a44b353d761bf27967e572eecbfbfed2 \
  --require-anchor
```

Expected: `ANCHORED_COMPLETE`, `GREEN`, exit 0. Raw copies are in
`C:/tmp/b5-wave4-canonical/`.

## Result

5,390 collected / 5,390 executed / 5,379 passed / 0 failed / 0 errored / 11
explained skips / 0 missing / 0 extra / 0 duplicates, 1,016 s, restoration
verified over 11 guarded paths, tree clean after.

Two earlier Wave 4 runs were RED and are retained: one caught a governance count
drift, the other caught both committed evidence dirt and four P3-era tests that
still treated the replay boolean as an authorization.
