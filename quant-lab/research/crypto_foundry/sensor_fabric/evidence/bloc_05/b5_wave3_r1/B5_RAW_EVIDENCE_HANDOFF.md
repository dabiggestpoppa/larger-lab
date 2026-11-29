# Raw evidence handoff - six-artifact bundles for Wave 1 and Wave 3

**Mission:** `SENSOR-B5-WAVE4-FINAL-IMPLEMENTATION-CLOSURE-R1`
**Purpose:** give Agent 2 in-repository paths, not historical references, for
every retained canonical artefact, and state plainly what was never retained.

Every hash below was recomputed from the file in this checkout on 2026-11-29 and
compared with the hash recorded when the artefact was produced.

---

## Wave 3 - all six artefacts retained

Package: `evidence/bloc_05/b5_wave3_r1/`
Universe 5,315 / `32c18aea3b9aa4aeb6717f2950f01074d55e989d063ccbc92bceb40d8c50cb21`.
Run `b5-wave3-r1`, tested commit `ba714debd6bfb454fdb6461232fcb9e2c5980235`.

| # | Artefact | Path in the repository | SHA-256 | Matches record |
|---|---|---|---|---|
| 1 | Collection anchor | `B5_WAVE3_CANONICAL_R1_COLLECTION_ANCHOR.json` | `353f1547edfc18c50dd19a1ae272f33cffae7e893420934a2908dcf79576d429` | yes |
| 2 | Partition manifest | `B5_WAVE3_CANONICAL_R1_PARTITION_MANIFEST.json` | `bd6742514b939793e788bafe667f5b8acaeb418f63eea0c49a3c3b5c2a9973fe` | yes |
| 3 | Raw execution stream | `B5_WAVE3_CANONICAL_R1_RECORDS.jsonl` | `6c2e02d339c8813a44b0f0f04b5f25b0f3376d7fdae536110830b6c8926cc2a3` | yes |
| 4 | JUnit XML | `B5_WAVE3_CANONICAL_R1_JUNIT.xml` | `c91119014cc7155428573b24a6cbe4f1172d1f13ddb825494b5d00d95046b3bf` | yes |
| 5 | Guard baseline | `B5_WAVE3_CANONICAL_R1_GUARD_BASELINE.json` | `159f1fd6c03b7534d39ea833051f53db8e9b850f778271f34120d3ebd1bf820f` | yes |
| 6 | Evidence receipt | `B5_WAVE3_CANONICAL_R1_EVIDENCE.json` | `b28da2c90da941c2e8fef4af1d0fd2b34b71dd7e385331d15b86cc1f1e6e17c1` | yes |

The runner wrote these to `evidence/bloc_05/canonical_runs/b5-wave3-r1/` and to
`C:/tmp/b5-wave3-canonical/raw/`. The copies in this package are byte-identical
to both. Verify the receipt with:

```
canonical_runner.py verify B5_WAVE3_CANONICAL_R1_EVIDENCE.json \
  --expect-count 5315 \
  --expect-digest 32c18aea3b9aa4aeb6717f2950f01074d55e989d063ccbc92bceb40d8c50cb21 \
  --require-anchor
```

## Wave 1 - three retained, three not

Package: `evidence/bloc_05/b5_wave1_canonical_r1/`
Universe 5,096 / `33c374005beb663bd8ff43479bea157251ae961423f74c09b3f6c60fcb699d4c`.

| # | Artefact | Path in the repository | Status | SHA-256 |
|---|---|---|---|---|
| 1 | Collection anchor | `B5_WAVE1_CANONICAL_R1_COLLECTION_ANCHOR.json` | **retained, original** | `c1bc26f2a962c8077a7e881f13aa6210a8ba22ae90d26349a196f3639c09c5af` |
| 2 | Partition manifest | `B5_WAVE1_CANONICAL_R1_PARTITION_MANIFEST_DERIVED.json` | **original NOT retained; derived** | `d603e54cedcd0b9e27fcb00378c779c9a3f350f910ebff9c85b4803740e1c1d` |
| 3 | Raw execution stream | `B5_WAVE1_CANONICAL_R1_RECORDS.jsonl` | **retained, original** | `fd6e9ad59a50b3c8260d8e24f02236e25458c8af855f3207a451fd69a4ff1cfb` |
| 4 | JUnit XML | `B5_WAVE1_CANONICAL_R1_JUNIT_DERIVED.xml` | **original NOT retained; derived** | `b2cf1f2821c1e1a75cadf1cc1a6064a02d082a740984e3fe1e81d7bc7d3a332c` |
| 5 | Guard baseline | `B5_WAVE1_CANONICAL_R1_GUARD_BASELINE_STATUS.json` | **original NOT retained, NOT derivable** | `cfe6d57d2445ad38e7cb034b6ea2304ba99b5018665a6c4f000b18129017a495` |
| 6 | Evidence receipt | `B5_WAVE1_CANONICAL_R1_EVIDENCE.json` | **retained, original** | `3947a28e7b49c5a38d359b835143abd9628bb41fb9954b443539023717dc7ba4` |

### What "not retained" means, precisely

The JUnit, partition manifest and guard baseline were written to
`C:/tmp/b5-wave1-canonical-r1/` and that directory now holds only the collection
anchor, a run log and two reconciliation scripts. **The three files are gone.**
No canonical execution was repeated to recreate documentation.

- **JUnit (derived).** The retained receipt embeds the outcome of all 5,096 nodes
  (`execution.partitions[0].outcomes`) together with the original file's
  identity: 882,072 bytes, 5,096 cases, SHA-256
  `e7a7d51668c8ae35019768eabb2d39315cbe5247a5e162bcefaf2e2891abb99a`. The
  derived XML restates exactly those outcomes; it is **not** byte-identical to
  the original (1,254,240 bytes, different serialization, different hash). Use
  the original hash to check the original file if it is ever recovered; use the
  derived file to check the recorded outcomes.
- **Partition manifest (derived).** The receipt embeds the single partition's
  full record (files, intended count, status, counts, JUnit hash and size, record
  count, restoration). The derived file restates it. The original's own hash was
  never recorded, so it cannot be checked even if recovered.
- **Guard baseline (status file).** The receipt records that restoration was
  verified over eleven paths, but not the baseline digests. Nothing can be
  reconstructed, so the package carries a status file rather than an artefact.
  The eleven guarded paths are listed there.

### Consequence for acceptance

Wave 1 is verifiable from the retained receipt, anchor and record stream: the
universe, digest, counts, outcomes, skip list and restoration claim are all
inside them. It is **not** fully reconstructible from the original per-case JUnit
or guard baseline, because those files no longer exist. Any review that requires
those exact bytes must treat them as unavailable rather than assume them.
