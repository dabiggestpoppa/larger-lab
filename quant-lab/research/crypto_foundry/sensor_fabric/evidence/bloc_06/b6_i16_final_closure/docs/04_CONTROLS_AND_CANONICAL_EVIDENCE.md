# Controls and canonical evidence

All controls are OFFLINE: no provider, no capture, no credential, no network, no
wall clock. Fixtures are synthetic and identified as synthetic.

## 1. Focused I16 controls

Command (from `quant-lab`, with the candidate worktree on
`agent/crypto-sensor-fabric-b6-repair-r3`):

```
cd .worktrees/b6-repair/quant-lab
PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric/quality/ -q --tb=line -p no:cacheprovider
```

Result: **387 passed, 0 failed** (the quality subtree, including the twelve control
modules, the evidence determinism control and the Bloc 6 admission controls).

## 2. I16-06b — strict-replay eligibility matrix

`tests/crypto_sensor_fabric/quality/test_end_to_end_quality.py`

| Control | Declared state | Expected | Observed |
| --- | --- | --- | --- |
| `test_a_hard_gate_axis_decides_strict_replay_eligibility` × 5 axes | `VERIFIED` | eligible, not blocked, no `REPLAY_NOT_ELIGIBLE` | as expected |
| same | `ACCEPTABLE_WITH_FLAGS` | eligible — the one permitted non-`VERIFIED` state | as expected |
| same | `QUARANTINED` | not eligible, `DATA_BLOCKED`, axis reason, `REPLAY_NOT_ELIGIBLE` | as expected |
| same | `BLOCKED` | not eligible, `DATA_BLOCKED`, axis reason, `REPLAY_NOT_ELIGIBLE` | as expected |
| same | `PARTIAL` | not eligible, `HARD_GATE_NOT_EVALUATED`, never a pass | as expected |
| same | `UNKNOWN` | not eligible, `HARD_GATE_NOT_EVALUATED`, never a pass | as expected |

Five applicable axes: `source_integrity_quality`, `time_quality`,
`identity_quality`, `semantic_quality`, `replay_quality`. The matrix is 30 executed
rows; each row is a published generation member, not a caller-built row.

Additional I16-06b controls:

| Control | Expectation | Observed |
| --- | --- | --- |
| `test_eligibility_agrees_with_the_shared_hard_gate_classifier` | every non-pass state blocks; the classifier's `PASS` set is exactly what the pass admits | as expected |
| `test_a_replay_ineligible_row_keeps_its_descriptive_health` | `DATA_BLOCKED` with `t1_record_id`, `missingness` and a descriptive `quality_status` retained | as expected (`INTEGRITY_FAILURE`, row present) |
| `test_an_explicit_observation_quarantine_blocks_strict_replay` | `QUARANTINED` reason, not eligible, `INTEGRITY_FAILURE` | as expected |
| `test_stale_evidence_blocks_strict_replay` | `FRESHNESS_LATE`, not eligible, blocked | as expected |
| `test_a_source_mutation_blocks_strict_replay` | `REVISION_CONFLICT`, not eligible, blocked | as expected |

## 3. I16-03e / I16-03f / I16-04b controls

| Control | Counterexample | Observed |
| --- | --- | --- |
| `test_the_original_verified_member_still_passes` | POSITIVE: an unmodified member | eligible, not blocked |
| `test_a_member_with_altered_content_cannot_inherit_verification[altered_quantity]` | same ID, changed native quantity | `ValueError` (content is not the member's verified content) |
| `…[altered_economic_value]` | same ID, same number naming a different economic field | `ValueError` |
| `…[altered_quality]` | same ID, changed quality dimension | `ValueError` |
| `…[altered_revision]` | same ID, changed source revision | `ValueError` |
| `…[altered_lineage]` | same ID, changed lineage references | `ValueError` |
| `test_a_row_outside_the_published_generation_is_refused` | foreign member | `ValueError` |
| `test_a_mixed_generation_batch_is_refused` | mixed generation members | `ValueError` |
| `test_a_decision_context_naming_another_generation_is_refused` | decision context names another generation | `ValueError` |
| `test_an_unpublished_generation_blocks_every_row` | no measured generation | every row `DATA_BLOCKED`, `T1_GENERATION_UNVERIFIED` |
| `test_the_pass_accepts_no_caller_supplied_verification_state` | a forged binding | no `binding`/`verified*`/`admitted` parameter exists; the binding type does not exist |
| `test_a_bare_verification_string_is_not_a_verified_generation[UNVERIFIED]` | `"UNVERIFIED"` contains `"VERIFIED"` | not verified; every row blocked |
| `…[NOT_VERIFIED]` | same | not verified; every row blocked |
| `…[verified]` | a lowercase string is not the enum | not verified; every row blocked |
| `test_a_generation_whose_record_no_longer_rederives_is_not_verified` | stored record bytes tampered | not verified; every row blocked |
| `test_a_synthetic_generation_cannot_authorize_real_observations` | synthetic generation presented as real | `real_observation_authority=False`; `OPERATOR_ADMITTED` raises; the admission set is empty |

The pass is never made green by refusing every observation: the positive controls
above (clean batch, original member, matrix `PASS` states) all return
`replay_eligible=True` and `data_blocked=False`.

## 4. Existing repaired finding positives

The six R3 material findings keep their positives in the same subtree:
`I16-03` foreign generation, `I16-04` no caller admission, `I11-02` exhaustive
quarantined gates, `I09-03` incompatible observation eligibility, `I04-03` feed vs
provider health, `I13-08` redundancy as degradation. All are executed by the
`tests/crypto_sensor_fabric/quality/` run in §1 and all pass.

## 5. Affected governance controls

```
PYTHONPATH=src python -m pytest \
  tests/crypto_sensor_fabric/quality/test_b6_scope_admission_controls.py \
  tests/crypto_sensor_fabric/normalization/test_b5_i05_scope_audit.py \
  tests/crypto_sensor_fabric/normalization/test_b5_i06_replay_safety/test_b5_i06_replay_safety.py \
  tests/crypto_sensor_fabric/normalization/test_b5_i09_scope_audit.py \
  tests/crypto_sensor_fabric/normalization/test_b5_i09_semantics.py \
  tests/crypto_sensor_fabric/normalization/test_b5_i10_scope_audit.py \
  tests/crypto_sensor_fabric/normalization/test_b5_i11_scope_audit.py \
  tests/crypto_sensor_fabric/storage/test_i11r2_binding_audit.py \
  -q --tb=line -p no:cacheprovider
```

Result: **389 passed, 0 failed** (`pytest` exit status 0).

## 6. Local pre-publication results

| Check | Result |
| --- | --- |
| `tests/crypto_sensor_fabric/quality/` (incl. the closure matrix) | 392 passed, 0 failed |
| the eight governance surfaces above | 389 passed, 0 failed |
| production + test diff | 7 files, 764 insertions, 271 deletions |

Changed files (candidate):

| File | Δ |
| --- | --- |
| `quality/observation_health.py` | 332 |
| `quality/scoring.py` | 17 |
| `quality/models.py` | 11 |
| `quality/scope.py` | 5 |
| `tests/.../quality/conftest.py` | 50 |
| `tests/.../quality/test_end_to_end_quality.py` | 584 |
| `tests/.../quality/generate_evidence.py` | 36 |

Five additive evidence documents are added under this directory (`01`–`05`) and
named one by one in `quality/scope.py`; no directory prefix, glob or suffix
variant is admitted. The committed evidence CSVs are unchanged: the generator
still reproduces them byte for byte (`test_committed_evidence_matches_a_fresh_
deterministic_run`).

## 7. Canonical anchored run and publication

### 7.1 The tested candidate

| Field | Value |
| --- | --- |
| Candidate commit tested | `7d75db2560e5b2745cd68e0c0dd9cce94b110472` |
| Branch | `agent/crypto-sensor-fabric-b6-repair-r3` |
| Remote reference (`git ls-remote`) at publication time | `7d75db2560e5b2745cd68e0c0dd9cce94b110472\trefs/heads/agent/crypto-sensor-fabric-b6-repair-r3` |
| Execution worktree | clean registered worktree `C:\tmp\b6-i16-candidate`, branch `b6-i16-candidate`, no untracked evidence drafts |
| Run id | `b6-i16-closure-r5-final` |
| Verdict | `COMPLETE` / `ANCHORED_COMPLETE` / `GREEN` |
| Collected / executed | 5,876 / 5,876 |
| Passed / failed / errored / skipped | 5,865 / 0 / 0 / 11 |
| Missing / extra / duplicates | 0 / 0 / 0 |
| Collection digest | `ee51ef5c6206dbf0f41c1979a5c4d7f62aa9b2fb75ef3457d0868068f2fc8dc8` |
| JUnit SHA-256 | `48065e755a5f5a1f9bdf71f275b6cb16b75cf1c5e111707c7b7aa7495b517749` |
| Run window | 2026-12-03T16:30:23Z → 2026-12-03T16:48:01Z (17m38s) |
| Limits | `workers=1`, partition timeout 3,600 s, thread caps of one (`OMP_NUM_THREADS`, `MKL_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `NUMEXPR_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`) |
| Guarded paths restored | `restoration.attempted=true`, `restoration.verified=true` |
| Candidate worktree after the run | `tree.clean_after=true`, no dirty paths, no untracked additions |

The universe was measured independently BEFORE execution with
`canonical_runner.py collect` into `C:\tmp\b6-i16-collection.json` (count 5,876,
digest `ee51ef5c…`, 0 duplicates, 0 malformed). The run carried that count and
digest as its external anchor (`--expect-count 5876 --expect-digest ee51ef5c…`), and
`verify --require-anchor` re-checked both against the retained bytes:
`external_anchor_checked=true`, `anchored=true`. The previous 5,819-node anchor was
**not** reused: the source and the tests changed.

### 7.2 Retained artifact inventory (outside the worktree)

`C:\tmp\b6-i16-closure-r5-retained\b6-i16-closure-r5-final\`

| Artifact | SHA-256 |
| --- | --- |
| `collection.json` (external collection anchor + collection inventory) | `a1effd9ef4d44a5ba81c46761bc0af554efb86e53cb6e438fdd37f9ec0115f03` |
| `evidence.json` (evidence receipt) | `ae13c09896e8eaf38e374a5668fa5500e19c3440a4f8acb0e70706c6856562c3` |
| `guard_baseline.json` (guard baseline) | `e4aa041d3d64fe7c5490855cd63baae2edb569d9b769b0b7ca928e7b342b8046` |
| `junit_0.xml` (original JUnit XML) | `48065e755a5f5a1f9bdf71f275b6cb16b75cf1c5e111707c7b7aa7495b517749` |
| `partition_0.json` (partition manifest) | `74775e87a5823327ddf0ff777105eff8a50cc7df5a7e63452047ae82cc4f618f` |
| `results_0.jsonl` (raw execution stream, 17,627 lines) | `fe5ff2074ee028864f97e9fc089834ddbf0b401866a54960fe338acfc63a8405` |
| `SHA256SUMS.txt` | `sha256sum -c SHA256SUMS.txt` → all six OK |

Every hash above was measured from the retained bytes, not copied from an
expectation. No attempt was discarded: this is the first and only attempt of this
run, and its artifacts are complete.

### 7.3 Independent targeted closure before the regression

Agent 2 executed 57 independent controls against this candidate from a separate
temporary directory (`C:\tmp\b6_i16_verify\`), writing nothing into the candidate:
**0 DISAGREE, 0 ERROR**. Six positive paths returned `replay_eligible=True`
(including a generation staged from the production `T1LiquidationRecord` class) and
20/20 non-passing states were refused, so the repair is not green by refusing
everything. Its two observations — exact-byte membership refuses a legitimate
member re-serialized through a DIFFERENT record class (fail-closed), and duplicate
input rows are counted twice — are recorded and do not reopen any finding.

### 7.4 The addendum and the publication commit

This section is the additive addendum commit on
`agent/crypto-sensor-fabric-b6-repair-r3`. It changes one document: it adds no test
node, no source line and no manifest entry, so the universe anchor in §7.1 and
every mechanism it measured are unchanged. The tested candidate `7d75db2` and the
publication commit that contains this section are therefore identical for every
governed surface. The publication SHA is the branch tip reported to Agent 2 in the
handoff and resolvable with `git ls-remote` / `git rev-parse`.
