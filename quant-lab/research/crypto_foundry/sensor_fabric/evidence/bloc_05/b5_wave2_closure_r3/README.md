# B5 Wave 2 targeted closure and Wave 3 verification — R3

**SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT**

Target lane: `B5_WAVE2_TARGETED_ACCEPTANCE_AND_WAVE3_VERIFICATION_PROGRESS`

This package is additive. It overwrites neither README nor any prior evidence
inventory; it links to them by digest and adds one directory:
`evidence/bloc_05/b5_wave2_closure_r3/`.

---

## 0. Hard stops observed

| Stop | Status |
|---|---|
| No production implementation changes | satisfied — no file in any implementation worktree was written; the pending repair was copied read-only into this audit's workspace |
| No P3 reopening | not approached |
| No manifest activation | not approached |
| No provider self-ratification | satisfied — 6 new captures are recorded as payloads, not as ratified meanings |
| No actual custody-source authorization | satisfied — only the refusal path was exercised |
| No methodology approval | satisfied |
| No production merge | satisfied |
| No unsupported gate advancement | satisfied |
| No Bloc 6 advancement | satisfied |
| No competing full regression | satisfied — targeted controls only |

---

## 1. Reference lock and provenance

| Item | Value |
|---|---|
| Audit carrier | `f5828b92df05b607bc31774be6c2ff2e0f234e04` (`agent/crypto-sensor-fabric-b5-wave1-audit-r2`; origin confirmed) |
| Wave 2 candidate audited | `e72895ae8142e7d91242219dcdda563da2bae738` |
| Wave 1 implementation | `bc53ada805b8309e6aaf4d31684afb27a2b0e370` |
| Agent 1 canonical publication | `3cb0c667740b0d4144cb2c2141565bb6704fed02` |
| Current origin tip of the Wave 2 branch | `3cb0c667740b0d4144cb2c2141565bb6704fed02` (confirmed by `git ls-remote`) |
| Product bytes `e72895ae8` → `3cb0c6677` | unchanged (`git diff` empty for `quant-lab/src`, `tests`, `config`, `oce`) |

### How the audited candidate was obtained

From the **shared local ref** `refs/heads/agent/crypto-sensor-fabric-b5-wave2-r1`
in the main repository, at a time when that local ref equalled the
remote-tracking ref. After the audit, Agent 1 added the Wave 1 canonical
publication on top, so the branch head is now `3cb0c6677`.

`e72895ae8` is therefore **reachable from a verified origin ref** (it is the
parent of the confirmed origin tip) but is **not a confirmed remote tip**, and
its historical remote-tip status cannot be proven from local data now. The
supervisory connector's failure to retrieve the branch is recorded as a
retrieval failure, not as evidence of non-publication. Classification:
`LOCALLY_ACCESSIBLE_AND_ORIGIN_REACHABLE_NOT_A_CONFIRMED_REMOTE_TIP`.

### The localized repair is unpublished

Agent 1's W2 repair exists **only as uncommitted working-tree changes** in
`.worktrees/b5-wave2-r1` (`models.py`, `writer.py`, `boundary.py`, plus an
untracked test). There is **no commit and no SHA to pin**. This audit copied the
pending bytes into its own workspace, recorded their sha256, and ran a
**labelled preview** against them. It did not stage, commit, push or modify
that worktree.

Pinned pending bytes:

| File | sha256 |
|---|---|
| `generation/models.py` | `63122d40…` |
| `generation/writer.py` | `34113d32…` |
| `query/boundary.py` | `4bf8b85f…` |
| `tests/…/test_b5_wave3_w2_repairs.py` | `eb61447e…` |

---

## 2. Wave 1 canonical reconciliation

The retained bundle, not the committed summary, was reconciled
(`results/02_wave1_canonical_reconciliation.json`, 25 checks, 22 pass, 3
package limitations):

| Figure | Recomputed |
|---|---|
| Collection | **5,096** nodes, digest `33c37400…9d4c` |
| External anchor | identical count and digest |
| Raw stream | 15,286 reports + one `session_end` sentinel; 5,096 nodes |
| Counts | **5,085 passed / 0 failed / 0 error / 11 skipped** |
| Duplicate executions | **0** |
| Partition membership | one partition, 5,096 unique nodes, exit 0, not timed out |
| Candidate binding | `bc53ada80`, tree clean after |
| Missing / extra | 0 / 0 |

**Verified.** Collection, candidate binding, partition membership, raw executed
node set, JUnit totals *as claimed by the bundle*, exit codes, skip node
identities and the 5,085/0/0/11 accounting.

**Not verifiable from retained bytes.** The named external directory
`C:/tmp/b5-wave1-canonical-r1` contains only `collection_workers4.json`,
`run.log`, `diff_nodes.py` and `reconcile.py`. The JUnit XML
(`e7a7d516…`), partition manifest (`76210407…`) and guard baseline
(`e2cb40b5…`) that the record hashes and the README says "remain in the
external artifact directory" are **absent**. JUnit case identities and
guarded-evidence restoration therefore rest on the producer's claim; the 11
restoration paths are named but not re-hashable. `PACKAGE.sha256` also omits
the main record and README.

### The exact one-node difference (4,968 → 4,967)

| Quantity | Value |
|---|---|
| Frozen P3 anchor | 4,968 / `45c206d6…` |
| Wave 1 base universe | **4,967** |
| Anchor − base | **1** |
| Base − anchor | **0** |
| Differing node | `quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_i05_scope_audit.py::test_no_unauthorized_normalization_subpackage_exists[lineage]` |

**Condition: a test-definition change, not a collection-environment
difference.** `git diff 66200f3cb bc53ada80` removes `"lineage"` from the
forbidden-subpackage `parametrize` list because `lineage/` became an
operator-authorized Wave 1 subpackage. No pytest, plugin, platform, marker or
ignore rule suppressed the id. The Wave 1 README's sentence calling this a
host collection difference is not supported by the bytes; its arithmetic
(4,967 + 129 = 5,096) is correct.

---

## 3. W2-F1–F4 targeted reattack

No repair is published, so these controls **cannot certify closure**. They
re-measure the published candidate with corrected attack formulations
(`results/04_w2_reattack.json`, 29 controls, 21 pass, 8 fail — every failure is
one of the four known defects).

| Defect | Status | Measured |
|---|---|---|
| W2-F1 duplicate providers | **OPEN** | `source_provider_set=('OKX','OKX')` constructs; `set(x) != set(x)` is dead code |
| W2-F2 overlapping classification | **OPEN** | four real rows with replay=2, retro=2, row_count=4 (sum is valid) still count one row in both; tampering the persisted split to 3/2 verifies **VERIFIED** |
| W2-F3 typed withholding | **OPEN** | withheld revision is in `deferred_record_ids`; no typed row-level exclusion carries it; an entirely withheld scope does type `REVISION_NOT_YET_KNOWN`, and an observed scope is not turned into a scope absence |
| W2-F4 fabricated absences | **OPEN** | a two-partition `(OKX,OKX)/(BINANCE,BINANCE)` record reports `(BINANCE,OKX)` and `(OKX,BINANCE)` absent; the published denominator is 2, the reported absences are 2 |

The corrected F2 attack matters: the prior "2 + 2 > 5" formulation was weak.
This round uses actual per-row membership (one row is both replay-eligible and
retrospective-only) **and** a post-publication tamper of the persisted counts.
Positive controls show the verifier does catch a mutated partition payload and
a broken record digest; it simply never re-derives the replay/retrospective
split.

### Preview of the uncommitted repair (not a ratification)

Against the pinned pending bytes (`results/pending_repair_preview/`): **27 of 28
controls pass**. F1, F2 and F4 behave as repaired. One residual appears:

* **W3-R3-R1** — with a mixed eligible+withheld scope, the repair reports a
  scope-level absence for a scope that **did** produce a row (reason
  `REVISION_NOT_YET_KNOWN`, with record ids). The mission requires that an
  observed scope not become a scope-level absence merely because one later
  revision was withheld. The typed reason is now present; its carrier
  contradicts `QueryAbsence`'s own contract ("a scope that produced no row").

This is a pre-publication observation about uncommitted bytes, not a finding
against a published SHA.

---

## 4. Mutation controls (§7)

`results/05_w2_mutation_controls.json`: baseline is the pending repair snapshot,
mutated four times in private copies.

| Mutation | Detector | Result |
|---|---|---|
| MUT-A restore the duplicate-provider tautology | W2-F1-01 | **detected** (detector FAIL) |
| MUT-B remove row-derived accounting verification | W2-F2-04 | **detected** |
| MUT-C suppress typed withholding | W2-F3-03 | **detected** |
| MUT-D restore Cartesian-product scope construction | W2-F4-01 | **detected** |

Each run confirms the mutated module is the imported one (`module_provenance_ok`)
and applies its anchor exactly once. A green detector under a mutation would
have indicted the detector; none did.

---

## 5. Provider evidence (I20)

Previous 13 captures are preserved and re-hashed against their manifest
(`all_preserved: true`). Six new public captures were taken, all HTTP 200 and
all validated at payload level (`results/07_i20_capture_r3.json`; raw bytes in
`C:/tmp/b5-wave3-i20/raw`, outside Git):

| Capture | Provider / instrument | Family | Key payload fact |
|---|---|---|---|
| `CAP-OKX-TRADE-BTC-LINEAR-001` | OKX `BTC-USDT-SWAP` | trade | 5 fills with tradeId/px/sz/side/ts |
| `CAP-OKX-LIQUIDATION-BTC-LINEAR-001` | OKX `BTC-USDT` family | liquidation | 5 realized events with posSide/side/sz/bkPx/ts; grouped buckets |
| `CAP-OKX-POSITIONING-BTC-LINEAR-001` | OKX Rubik | positioning | 576 native `[ts, long/short ratio]` points at 5m |
| `CAP-GATE-BASIS-BTC-DELIVERY-001` | Gate `BTC_USDT_20261225` | native basis | `basis_value=360.35` equals mark−index; `basis_rate` is not explained by the payload |
| `CAP-DERIBIT-TRADE-BTC-INVERSE-001` | Deribit `BTC-PERPETUAL` | trade | 5 fills with price/amount/contracts/direction/trade_seq |
| `CAP-DERIBIT-SUMMARY-BTC-INVERSE-001` | Deribit BTC futures board | summary metadata | OI/volume/mark per instrument — **not** a depth-derived book metric |

**Family outcome:** trade, liquidation, positioning and native basis are now
captured. `MECHANICAL_BOOK_METRIC` remains **not captured**: no documented free
endpoint publishes a native depth-derived metric, and the Deribit summary is
not one. No field meaning is ratified; Tier A remains unratified and no fixture
was promoted.

---

## 6. Golden fixture review matrix

`results/08_golden_fixture_matrix.json`.

| Layer | Measure |
|---|---|
| Wave 1 corpus | 58 fixtures: 24 executed-passed, 0 failed, 23 adaptation-required, 11 unsupported; 114/114 assertions |
| Wave 2 rolling audit | 86 controls: 82 pass / 4 fail (W2-F1–F4) |
| Wave 2 targeted reattack | 29 controls: 21 pass / 8 fail (the same four defects) |
| Mutation controls | 4/4 detected |
| Wave 3 controls | 24: 20 pass / 4 fail (I14 range, replay binding ×2, I22 absent) |
| I20 | prior 13 preserved; 6 new validated |

---

## 7. Wave 3 independent verification

`results/06_wave3_controls.json` (24 controls, 20 pass).

### I14 — range classification (open gap)

Pairwise classification is correct (`1000→1001` is `CONTIGUOUS`), but one real
range update has **two verdicts depending on which token is passed**: the head
`1001` certifies, the tail `1005` reports `GAP_DETECTED`. `BookSequenceStatus`
has no range member. This is the same capability gap the Wave 1 round reported
as SEQ-9; it is unchanged.

### Replay binding — a global Boolean substitutes for record evidence (open gap)

`REPLAY_RECORD_BINDING_ESTABLISHED` is `False`; a query requiring replay
eligibility correctly ends in `INTEGRATION_REQUIRED` with 0 rows. But the T1
query boundary never reads the consumer policy's four claims or its
`RECORD_PROVIDER_ARTIFACT_BINDING`: flipping the one module Boolean returns the
row with no per-record binding evidence. The individual-binding machinery
exists on the consumer side and is bypassed at the canonical query boundary.

### Custody-source authority — correctly unresolved

The shipped root hashes to the trusted pin and approves zero artifacts. Every
identity tested yields `INTEGRATION_REQUIRED` and names
`OPERATOR_CUSTODY_SOURCE_AUTHORITY_RECORD_V1`; a foreign root yields
`UNAUTHORIZED`; a synthetic root that approves an artifact still never yields
`AUTHORIZED`. No real authority was demanded or activated.

### I08 — unit methodology

The methodology registry is versioned and fail-closed: registered pairs
resolve; unknown versions and ambiguous unversioned lookups raise
`UnknownNormalizationMethodology`; duplicate `(id, version)` rows are refused;
`METHODOLOGY_VERSION` is `B5_I08_UNITS_V1`. No methodology is approved.

### I22 — not implemented

No I22 module, class or test exists. The mission's I22 reproduction cannot be
run. Partial determinism evidence (I18/I19 properties) is recorded, explicitly
labelled as not I22.

---

## 8. Remaining authority and evidence dependencies

See `results/09_dependencies_and_i23.json`. In short: the custody-source
contract is unresolved, the provider approval root is empty, no methodology is
approved, I22 is unauthorized, provider evidence is unratified, and no Wave 2 or
Wave 3 canonical bundle exists.

---

## 9. I23 readiness recommendation

**NOT READY.**

Wave 1 reconciles on its retained copies, but Wave 2 has no published repair,
the four defects reproduce, Wave 3 has an open range-classification gap and an
open replay-binding gap, I22 does not exist, and no canonical Wave 2/3 bundle
has been published. No gate is earned by this package.

---

## 10. Reproduction

```bash
# Wave 1 reconciliation
B5_CANON=<wave2 worktree>/…/b5_wave1_canonical_r1 \
B5_EXTERNAL=C:/tmp/b5-wave1-canonical-r1 \
B5_P3_ANCHOR=<repo>/.p3-r6-evidence/final-canonical-r3/bundle/p3-r6-final-r3/collection.json \
B5_W1_COLLECTION=<wave1 worktree>/…/canonical_runs/b5-wave1-r1/collection.json \
B5_REPO=<repo> python probes/probe_w1_canonical.py

# W2 reattack against a CLEAN export of the candidate (e72895ae8)
B5_WAVE2_LAB=<export>/ B5_PRIOR=<prior probe.py.txt> \
python probes/probe_w2_reattack.py

# mutation controls against the pinned pending-repair snapshot
B5_BASE_LAB=<repair snapshot root> B5_PRIOR=<prior probe.py.txt> \
python probes/probe_w2_mutations.py

# Wave 3
B5_WAVE2_LAB=<export>/ B5_MANIFEST=<approval_manifest.json> \
B5_PRIOR=<prior probe.py.txt> python probes/probe_w3.py

# I20 validation
B5_I20_RAW=C:/tmp/b5-wave3-i20/raw B5_I20_PRIOR_RAW=C:/tmp/b5r2/raw \
B5_I20_PRIOR_MANIFEST=C:/tmp/b5r2/captured_manifest.json \
python probes/capture_i20_r3.py
```

Exit code 1 is expected where a control legitimately fails: the failing control
is the measurement, not a harness error. Requirements: Python 3.11, pydantic
2.x, no network for the reconciliation/mutation/Wave 3 probes; network only for
the capture script.

---

## 11. Contents

| File | What it is |
|---|---|
| `README.md` | this report |
| `probes/probe_w1_canonical.py` | independent Wave 1 reconciler |
| `probes/probe_w2_reattack.py` | corrected W2-F1–F4 reattack |
| `probes/probe_w2_mutations.py` | four targeted mutation controls |
| `probes/probe_w3.py` | I14, replay binding, custody, I08, I22 controls |
| `probes/capture_i20_r3.py` | public capture validation and prior-preservation check |
| `probes/make_matrices.py` | golden matrix assembly |
| `results/01_reference_lock.json` | SHAs, refs, candidate provenance, pending-repair pins |
| `results/02_wave1_canonical_reconciliation.json` | 25 reconciliation checks |
| `results/03_one_node_difference.json` | the exact differing node and condition |
| `results/04_w2_reattack.json` | 29 controls against the published candidate |
| `results/05_w2_mutation_controls.json` | 4 mutations, 4 detections |
| `results/06_wave3_controls.json` | 24 Wave 3 controls |
| `results/07_i20_capture_r3.json` | 6 new captures, prior 13 preserved |
| `results/08_golden_fixture_matrix.json` | review matrix |
| `results/09_dependencies_and_i23.json` | dependencies and NOT_READY recommendation |
| `results/pending_repair_uncommitted.diff` / `.sha256` | the unpublished repair as captured |
| `results/pending_repair_preview/04_w2_reattack.json` | preview against uncommitted bytes (not ratified) |
| `EVIDENCE_DIR.sha256` | digest manifest over this package |

---

## 12. Disposition

**Wave 1's canonical accounting is verified from its retained copies, and its
one-node difference is explained exactly — but its restoration and JUnit
artifacts are not retained where the record says they are.**

**Wave 2 is not closed.** The four defects reproduce under corrected attacks;
the localized repair is still uncommitted, and its current form would create a
scope-level absence for a scope that produced a row.

**Wave 3 narrows the readiness picture.** Custody refusal and I08 methodology
behave correctly and fail closed. I14 range classification, record-specific
replay binding and I22 remain the substantive gaps.

Nothing here authorises ratification, a production merge, a gate, or Bloc 6.
