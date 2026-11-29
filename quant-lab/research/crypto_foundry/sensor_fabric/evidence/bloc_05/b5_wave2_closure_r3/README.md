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
| Agent 1 Wave 1 canonical publication | `3cb0c667740b0d4144cb2c2141565bb6704fed02` |
| **Published localized Wave 2 repair** | **`9aaeedbe58f3818edbf350e4492c3679e61871f6`** (origin confirmed) |
| Current origin tip of the Wave 2 branch | `9aaeedbe58f3818edbf350e4492c3679e61871f6` (confirmed by `git ls-remote`) |
| Product bytes `e72895ae8` → `3cb0c6677` | unchanged (`git diff` empty for `quant-lab/src`, `tests`, `config`, `oce`) |
| Product bytes `3cb0c6677` → `9aaeedbe5` | the W2 repair: 3 product modules, 3 tests, 1 script, 3 evidence JSONs |

### How the audited candidate was obtained

From the **shared local ref** `refs/heads/agent/crypto-sensor-fabric-b5-wave2-r1`
in the main repository, at a time when that local ref equalled the
remote-tracking ref. The branch then advanced twice: `3cb0c6677` (Wave 1
canonical publication) and `9aaeedbe5` (the localized repair). The origin head
is confirmed as `9aaeedbe5` by `git ls-remote`.

`e72895ae8` is therefore **reachable from a verified origin ref** (it is an
ancestor two commits behind the confirmed origin tip) but is **not a confirmed
remote tip**, and
its historical remote-tip status cannot be proven from local data now. The
supervisory connector's failure to retrieve the branch is recorded as a
retrieval failure, not as evidence of non-publication. Classification:
`LOCALLY_ACCESSIBLE_AND_ORIGIN_REACHABLE_NOT_A_CONFIRMED_REMOTE_TIP`.

### The localized repair was published mid-session

At the start of this round the W2 repair existed **only as uncommitted
working-tree changes**. While the audit was running, Agent 1 committed and
pushed it as **`9aaeedbe5`** (`B5-W3-REPAIR: close W2-F1..F4 at the row and
partition boundaries`), and `git ls-remote` confirms that SHA is the origin
head. This audit then pinned the published SHA, exported a clean tree of it,
and re-ran the official controls against that export. The three product files
are **byte-identical** to the snapshot this audit had already pinned, so the
earlier preview and the official run agree.

`9aaeedbe5` changes 11 files: `models.py`, `writer.py`, `boundary.py`, a new
484-line repair test, two scope-audit tests, `b5_i06_replay_safety.py` and its
test, and three evidence JSONs. No path outside `src`, `tests` and `research`
changed. Repair bytes:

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

Against the pre-repair candidate `e72895ae8` these controls **could not certify
closure**: 29 controls, 21 pass, 8 fail, every failure one of the four known
defects (`results/04_w2_reattack.json`). The same controls were then re-run
against a clean export of the published repair `9aaeedbe5`
(`results/repair_9aaeedbe5/04_w2_reattack.json`, 28 controls, 27 pass, 1 fail).

| Defect | At `e72895ae8` | At published `9aaeedbe5` |
|---|---|---|
| W2-F1 duplicate providers | OPEN — `source_provider_set=('OKX','OKX')` constructs; `set(x) != set(x)` is dead code | **CLOSED** — duplicate refused, distinct accepted, deterministic manifest |
| W2-F2 overlapping classification | OPEN — a row in both groups verifies; a persisted 3/2 split also verifies | **CLOSED** — the writer and verifier re-derive membership from rows and reject the overlap and the tamper |
| W2-F3 typed withholding | OPEN — withheld revision only in `deferred_record_ids`, no typed exclusion | **OPEN (residual)** — typed `REVISION_NOT_YET_KNOWN` is delivered, but as a scope absence for a scope that produced rows |
| W2-F4 fabricated absences | OPEN — `(BINANCE,OKX)` and `(OKX,BINANCE)` reported absent | **CLOSED** — exact scope tuples only; denominator equals observed partitions |

The corrected F2 attack matters: the prior "2 + 2 > 5" formulation was weak.
This round uses actual per-row membership (one row is both replay-eligible and
retrospective-only) **and** a post-publication tamper of the persisted counts.
At `e72895ae8` the verifier catches a mutated partition payload and a broken
record digest but never re-derives the replay/retrospective split. At
`9aaeedbe5` it re-derives the split from rows and refuses both the overlapping
row and the rewritten counts, which is why F2 closes.

### At the published repair `9aaeedbe5` (official)

**27 of 28 controls pass.** F1, F2 and F4 are closed by measurement. One
residual remains:

* **W2-F3-04** — with a mixed eligible+withheld scope, the query returns its
  rows **and** one scope absence. The reason is now typed
  (`REVISION_NOT_YET_KNOWN`, with the withheld record id), which satisfies the
  typed-exclusion requirement in `W2-F3-03`; but the carrier is
  `QueryAbsence`, whose contract is "a scope that produced no row". The mission
  requires that an observed scope not become a scope-level absence merely
  because one later revision was withheld. F3 is therefore **not closed**: the
  semantics must move out of the scope-absence list while keeping the record
  named and typed.

---

## 4. Mutation controls (§7)

`results/repair_9aaeedbe5/05_w2_mutation_controls.json`: baseline is a clean
export of the **published repair `9aaeedbe5`**, mutated four times in private
copies. The identical run against the earlier snapshot is retained as
`results/05_w2_mutation_controls.json`.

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
| Wave 2 targeted reattack (pre-repair) | 29 controls: 21 pass / 8 fail (the four defects) |
| Wave 2 targeted reattack (published repair) | 28 controls: 27 pass / 1 fail (W2-F3 residual) |
| Mutation controls | 4/4 detected |
| Wave 3 controls (both SHAs) | 24: 20 pass / 4 fail (I14 range, replay binding ×2, I22 absent) |
| I20 | prior 13 preserved; 6 new validated |

---

## 7. Wave 3 independent verification

`results/06_wave3_controls.json` and, at the published repair,
`results/repair_9aaeedbe5/06_wave3_controls.json` — **24 controls, 20 pass at
both SHAs**. The repair did not change any Wave 3 verdict.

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

Wave 1 reconciles on its retained copies and the published repair closes three
of the four Wave 2 defects. But W2-F3 still turns an observed scope into a
scope-level absence, Wave 3 still has an open range-classification gap and an
open replay-binding gap, I22 does not exist, and no Wave 2 or Wave 3 canonical
bundle has been published. No gate is earned by this package.

---

## 10. Reproduction

```bash
# Wave 1 reconciliation
B5_CANON=<wave2 worktree>/…/b5_wave1_canonical_r1 \
B5_EXTERNAL=C:/tmp/b5-wave1-canonical-r1 \
B5_P3_ANCHOR=<repo>/.p3-r6-evidence/final-canonical-r3/bundle/p3-r6-final-r3/collection.json \
B5_W1_COLLECTION=<wave1 worktree>/…/canonical_runs/b5-wave1-r1/collection.json \
B5_REPO=<repo> python probes/probe_w1_canonical.py

# W2 reattack against a CLEAN export of a pinned SHA (target or repair)
B5_WAVE2_LAB=<export>/ B5_PRIOR=<prior probe.py.txt> B5_OUT=<dir> \
B5_REPAIR_SHA=<sha> B5_TARGET_CANDIDATE=<sha> B5_BRANCH_HEAD=<sha> \
python probes/probe_w2_reattack.py

# Wave 3 at the same export
B5_WAVE2_LAB=<export>/ B5_MANIFEST=<approval_manifest.json> \
B5_PRIOR=<prior probe.py.txt> B5_OUT=<dir> B5_CANDIDATE=<sha> \
python probes/probe_w3.py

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
| `results/04_w2_reattack.json` | 29 controls against pre-repair `e72895ae8` |
| `results/repair_9aaeedbe5/04_w2_reattack.json` | 28 controls against published repair `9aaeedbe5` |
| `results/repair_9aaeedbe5/06_wave3_controls.json` | 24 Wave 3 controls at `9aaeedbe5` |
| `results/05_w2_mutation_controls.json` | 4 mutations, 4 detections (snapshot baseline) |
| `results/repair_9aaeedbe5/05_w2_mutation_controls.json` | 4 mutations, 4 detections (published-repair baseline) |
| `results/06_wave3_controls.json` | 24 Wave 3 controls |
| `results/07_i20_capture_r3.json` | 6 new captures, prior 13 preserved |
| `results/08_golden_fixture_matrix.json` | review matrix |
| `results/09_dependencies_and_i23.json` | dependencies and NOT_READY recommendation |
| `results/pending_repair_uncommitted.diff` / `.sha256` | the repair bytes as first captured (later published as `9aaeedbe5`) |
| `results/pending_repair_preview/04_w2_reattack.json` | preview against those bytes; superseded by the official run for content, retained for provenance |
| `EVIDENCE_DIR.sha256` | digest manifest over this package |

---

## 12. Disposition

**Wave 1's canonical accounting is verified from its retained copies, and its
one-node difference is explained exactly — but its restoration and JUnit
artifacts are not retained where the record says they are.**

**Wave 2 is closed except F3.** At the published `9aaeedbe5`, F1, F2 and F4
pass every targeted control; F3 delivers a typed reason but still does so
through a scope-level absence for a scope that produced a row.

**Wave 3 narrows the readiness picture.** Custody refusal and I08 methodology
behave correctly and fail closed. I14 range classification, record-specific
replay binding and I22 remain the substantive gaps.

Nothing here authorises ratification, a production merge, a gate, or Bloc 6.
