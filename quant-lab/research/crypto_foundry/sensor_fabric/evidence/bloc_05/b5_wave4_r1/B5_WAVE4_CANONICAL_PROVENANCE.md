# B5 Wave 4 - canonical provenance and candidate binding

**Accepted candidate:** `35985fe43ecb60e2870c910df3a1ce492a43c1fb`
**Universe:** 5,390 collected / digest `c86ad84925b6da97fd1f94a0237a91f6a44b353d761bf27967e572eecbfbfed2`
**Outcome:** GREEN - 5,379 passed, 0 failed, 0 errored, 11 explained skips, 1,016 s,
restoration verified over 11 guarded paths, tree clean after, anchor checked.

## Correction to the closure brief

The brief places the six raw artifacts under
`evidence/bloc_05/canonical_runs/b5-wave4-r1/`. That directory holds the **first**
Wave 4 run, which is **RED** (2 governance failures). It is preserved, not
accepted. The accepted artifacts are `canonical_runs/b5-wave4-r4/`, copied to
`b5_wave4_r1/B5_WAVE4_R2_*.json`.

## Every Wave 4 run, with the candidate it tested

| Run | Commit | Universe | Result | evidence.json sha256 |
|---|---|---|---|---|
| `b5-wave4-r1` | `98127bebd` | 5,373 / `d287fe28…` | **RED** 5,360 / 2 / 11 | `8b38a55ef089dccc3ba27347914518e663ceb31369aea161ad3ef28805c7093a` |
| `b5-wave4-r2` | `b9bb1dd73` | 5,373 / `d287fe28…` | GREEN 5,362 / 0 / 11 | `6b585edc6fb2a884d5acc3ec2b7e56e8b61ffdd845bc5e94654e6b5f248925b1` |
| `b5-wave4-r3` | `14eaa8f5b` | 5,390 / `c86ad849…` | **RED** 5,371 / 8 / 11 | `3abb91bebfd79e6b23e0639f1f3e0665b42d461018b408af0cd551d477bbc5cc` |
| **`b5-wave4-r4`** | **`35985fe43`** | 5,390 / `c86ad849…` | **GREEN** 5,379 / 0 / 11 | `97de042db723fffdc0ecd5d513ca13c47a6d42013c9823f1415dcad1c4c9d248` |

r1 failed on two governance rows because four new test files were untracked when
the I11R2 audit was published (tracked Python 1,148 -> 1,152).
r3 failed for two independent reasons: the commit swept eleven regenerable Bloc 4
artifacts into the tree (the I05/I10 scope audits caught it), and four P3-era
tests still reached an acceptance by flipping the global boolean - the very
bypass this closure removes.

## Accepted bundle (`b5_wave4_r1/`)

| File | sha256 |
|---|---|
| `B5_WAVE4_R2_EVIDENCE.json` | `97de042db723fffdc0ecd5d513ca13c47a6d42013c9823f1415dcad1c4c9d248` |
| `B5_WAVE4_R2_RECORDS.jsonl` | `ea12b0e6c796094d43a76aa951427c2cca6d4d4af58e41d9ee67b70d30e44f96` |
| `B5_WAVE4_R2_COLLECTION_ANCHOR.json` | `4229112d224eca5544146748f6d0db6e9e7c2ac7c6ace185e211d4ed08b18585` |
| `B5_WAVE4_R2_PARTITION_MANIFEST.json` | `3ad6b273e4249cbaecad8f6f99dbed2f2f54d12e87e049559f11f002482838d1` |
| `B5_WAVE4_R2_JUNIT.xml` | `6ecc298c069bf9f513baf91db1557fcc412814cc502e354eaeb6713c650751a2` |
| `B5_WAVE4_R2_GUARD_BASELINE.json` | `72c2aa3dd1d12dcc0372f04c28a6ac58565e29482a6fae7790e4ec00108f48c2` |

Raw copies also live in `C:/tmp/b5-wave4-canonical/`; the run directory keeps its
own `collection.json`, `partition_0.json`, `results_0.jsonl`, `junit_0.xml`,
`guard_baseline.json` and `evidence.json`.

## Verify

```
canonical_runner.py verify b5_wave4_r1/B5_WAVE4_R2_EVIDENCE.json \
  --expect-count 5390 \
  --expect-digest c86ad84925b6da97fd1f94a0237a91f6a44b353d761bf27967e572eecbfbfed2 \
  --require-anchor
```

Expected: `ANCHORED_COMPLETE`, `GREEN`, exit 0.
