# Governance integrity and final anchored execution

Probes: `probes/build_bundle_identity.py` (→ `results/01_bundle_identity.json`),
`probes/probe_canonical_final.py` (→ `results/02_canonical_final.json`),
`probes/probe_canonical_provenance.py` (→ `results/03_canonical_provenance.json`),
`probes/probe_governance_r5.py` (→ `results/07_governance.json`)

No regression was launched. Every figure below is recomputed from retained bytes
or measured from the tree.

## 1. The bundle is the run the mission names (5/5 checks)

Retained bundle: `C:/tmp/b6-repair-r3-final5-retained/`, six artifacts.

| Artifact | SHA-256 |
| --- | --- |
| `collection.json` | `1688f57a96345bec1ffb131de75ebb1517b8291757cd64b9ac60ac47f0193388` |
| `evidence.json` | `7b63157aaf933bb42e5f1661fa9d7c9909961f9995046c180dd72acbbadb7fc1` |
| `guard_baseline.json` | `f63728f1c1d20d8bc312897d9f13092f5c1120d166f3d988cba25722a0827756` |
| `junit_0.xml` | `5b166c0af928fb0b843125affc023917e4bc1d9bc7d89da8de13b123ec27cdde` |
| `partition_0.json` | `08714acf31b7ad35e5d05ca361b7fe1dcd440f7f5b07ccffe92dd37e453179db` |
| `results_0.jsonl` | `0a43cd499926b49681b4eba43419db662cbc01e24601795465eac61128b9b7e2` |

All six match the bundle's own `SHA256SUMS.txt`, and all six are byte-identical
to the runner's own copy of the same run
(`.worktrees/b6-repair/…/canonical_runs/b6-repair-r3-final5`). The collection
count and digest equal the mission's expected anchor, and `evidence.json`
`ownership.commit` is the pinned candidate.

The bundle's `universe_anchor` is **self-recorded** inside `evidence.json`; there
is no separately signed anchor receipt in the bundle. The independent anchor is
the count and digest the mission states, which the recomputed value matches. That
is external agreement, and the record does not present it as anything more.

## 2. Canonical reconciliation (17/17 PASS, 0 limitations)

Reused unaltered from R4. Recomputed from the retained bytes:

| Quantity | Value |
| --- | --- |
| Collected | **5,819** |
| Collection digest | `7f2916ee3f32a0d348aa91edeaf89e309468225504eb58fa335961e9324e9e11` |
| Executed | 5,819 |
| Passed | **5,808** |
| Failed | **0** |
| Errored | **0** |
| Skipped | **11** |
| Missing / extra | 0 / 0 |
| Duplicate executions | 0 |
| Restoration paths | **11** |

Every expected outcome in the mission is met exactly. Recorded counts equal
recomputed counts; the declared executed set equals the stream; partition intent
equals execution; the guard baseline matches the clean candidate tree at
`f96cf6370`; the restoration list is verified and every path is guarded.

## 3. Provenance detail (10/10 PASS)

- **Sentinel.** Exactly one `session_end` record; `sentinel_reports` 17,455,
  `sentinel_nodes` 5,819, `record_count` 17,455, no accounting errors.
- **Exit.** Partition `exit_code 0`, `status ok`, not timed out, no
  infrastructure error.
- **JUnit.** The original `junit_0.xml` exists and its SHA-256 equals the digest
  the evidence declares (`5b166c0a…7cdde`), with 5,819 declared cases and
  `junit_case_count` equal to the case count. The bijection is case-by-case, not
  a total: every executed node is matched from a JUnit case and no case is
  unmatched. Skips match the stream (11) and there are no failures or errors.
- **Inventory.** All six retained digests recomputed against the published
  inventory.
- **Restoration.** Recorded at run level (attempted, verified, 11 guarded paths),
  which is where a serial run records it.

## 4. Governance — measured, not inherited (8/8 PASS)

`B6_AUTHORIZED_PATHS`, counted from the module's own literals at each revision:

| Point | Entries | Change |
| --- | --- | --- |
| Published report | 61 | historical |
| R2 findings | 74 | historical |
| R3 measured | 62 | historical |
| R4 candidate / publication | 62 / 66 | +4 acceptance docs |
| **R5 candidate `f96cf6370`** | **71** | +5 handoff docs |
| **R5 publication `bf81a1ab7`** | **71** | 0 (evidence-only) |

The grant equals the set of paths Bloc 6 actually added, derived from Git
independently of the manifest, at **both** the candidate and the publication — 71
granted, 71 added, no difference in either direction. The manifest is exact-file
only (no globs, no directory prefixes) and every entry is within an authorized
root. The change is purely additive; nothing was removed.

The in-repo admission control agrees at this head:
`tests/crypto_sensor_fabric/quality/test_b6_scope_admission_controls.py` →
**96 passed**.

## 5. Candidate ↔ publication equivalence

`git diff --name-status f96cf6370 bf81a1ab7` returns exactly one entry:

```
M  …/b6_repair_r3_final_handoff/docs/05_EVIDENCE_HANDOFF_AND_FREEZE.md
```

No file under `quant-lab/src`, `quant-lab/tests` or `quant-lab/config` changed
between the tested candidate and its publication, so the publication cannot alter
behaviour and the anchored run at the candidate describes the published tree. The
scope manifest is unchanged across the two, so there is no prospective addition
to disclose.

This reconciliation describes `f96cf6370` → `bf81a1ab7`. The I16 repair published
later at `7d75db2560e5b2745cd68e0c0dd9cce94b110472` is a different candidate with
its own source delta, so nothing here carries over to it. It was reconciled
separately and by the same instruments — 76 admitted paths at both the candidate
and its publication `83bf4e0f6`, grant == Git-added 76/76, publication delta one
evidence `.md`, source/test/config identical — recorded in
`results/10_repaired_anchored_run.json`; see `docs/00_ACCEPTANCE_RECORD.md` §2 and
`docs/02_I16_RESIDUALS.md` §6.

## 6. What is deliberately absent

The audit package is **not** merged into the governed candidate. The paths this
package adds are not in `B6_AUTHORIZED_PATHS` at either revision, and adding them
would change the collection anchor (each authorized path adds a parametrized case
on two admission surfaces). That is a separate, deliberate amendment — not a
side-effect of this record.
