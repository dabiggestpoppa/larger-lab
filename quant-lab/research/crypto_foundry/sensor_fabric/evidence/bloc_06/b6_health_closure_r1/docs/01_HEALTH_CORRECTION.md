# The descriptive health correction (I16-06b/health)

**Mission:** `SENSOR-B6-FINAL-HEALTH-CLOSURE-B7-PREPARATION-R1`
**Directive:** `AUTHORIZE_B6_BOUNDED_HEALTH_CORRECTION_AND_B7_EXECUTION_PREPARATION`
**Condition:** `I16-06b/health` — independent control `R5B-03`, verdict `DISAGREE`
at `7d75db2560e5b2745cd68e0c0dd9cce94b110472`
**Function:** `quality/observation_health.py::health_of_dimension_states`

## 1. What was wrong, in the independent record's words

The independent R5 acceptance closed every strict-replay eligibility
contradiction at `7d75db25` but withheld unqualified acceptance while this
surface disagreed (`b6_final_independent_closure_r5/docs/06_CARRIED_CONDITIONS.md`
§1 C2, `docs/02_I16_RESIDUALS.md` §6):

* the descriptor did not read the replay, time or identity axes **at all** — 14
  axis/state cells reproduced the unmodified row's baseline health exactly;
* `PARTIAL` semantic quality had no branch, so it rose *above* the baseline to
  `HEALTHY`;
* the effect a consumer sees: a `PARTIAL`, `UNKNOWN`, `BLOCKED` or `QUARANTINED`
  hard gate can leave the batch row reading `DEGRADED` or `HEALTHY` while the
  shared gate classifier says `FAIL` / `NOT_EVALUATED` and the quality status
  says `UNUSABLE`.

Eligibility was repaired. The surface a consumer reads was not. That is a
material propagation gap under `bloc_06/04` F13 (non-compensation) and F22 (a
decision surface that contradicts the gates is not replayable as one decision).

## 2. The change (one function, one call site)

**Structural, not a new check.** `health_of_dimension_states` now takes the whole
declared `T1Quality`:

```
health_of_dimension_states(*, quality: T1Quality, revision, freshness, status,
                           quarantined=False) -> HealthStatus
```

Because the whole object is required, an axis cannot be omitted: there is no
parameter set that expresses "replay, time and identity are not read". The old
five-state signature made the omission expressible, which is why the defect could
survive a repair that every producer test passed.

Classification is **the same exhaustive reading** the gate and the eligibility
boundary use: `strict_replay_gate_outcomes(quality)` → `scoring.hard_gate_outcome`
(`VERIFIED`/`ACCEPTABLE_WITH_FLAGS` = PASS, `PARTIAL`/`UNKNOWN` = NOT_EVALUATED,
`BLOCKED`/`QUARANTINED` and any later state = FAIL). There is no second reading of
a declared state, and no new vocabulary: every value comes from the frozen
fifteen-member `HealthStatus`.

### 2.1 Mapping, per axis and declared state

One axis changed from `VERIFIED` per row; the other four axes are `VERIFIED`, the
row is `NORMALIZED`, the freshness is `FRESH`, and no quarantine is active.

| declared state | source integrity | semantic | time | identity | replay |
| --- | --- | --- | --- | --- | --- |
| `VERIFIED` | `HEALTHY` | `HEALTHY` | `HEALTHY` | `HEALTHY` | `HEALTHY` |
| `ACCEPTABLE_WITH_FLAGS` | `DEGRADED` | `DEGRADED` | `DEGRADED` | `DEGRADED` | `DEGRADED` |
| `PARTIAL` | `PARTIAL` | `PARTIAL` | `PARTIAL` | `PARTIAL` | `PARTIAL` |
| `UNKNOWN` | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` |
| `BLOCKED` | `INTEGRITY_FAILURE` | `SEMANTIC_REVIEW_REQUIRED` | `DATA_BLOCKED` | `DATA_BLOCKED` | `DATA_BLOCKED` |
| `QUARANTINED` | `INTEGRITY_FAILURE` | `SEMANTIC_REVIEW_REQUIRED` | `DATA_BLOCKED` | `DATA_BLOCKED` | `DATA_BLOCKED` |

`DATA_BLOCKED` for a failed placement axis is the frozen meaning of the status
("evidence insufficient or invalid for the requested use", `bloc_06/01` §6 and
§13, `bloc_06/04` §6), not an eligibility boolean under another name: eligibility
stays a separate field, and the descriptive status still answers `STALE`,
`REVISION_CONFLICT`, `PARTIAL` and `UNVERIFIED` for rows that are equally
ineligible.

### 2.2 Precedence

Order is severity, and each step cites the clause that fixes it:

| # | Condition | Status | Frozen basis |
| --- | --- | --- | --- |
| 1 | explicit quarantine | `INTEGRITY_FAILURE` | `bloc_06/04` §4 origin-integrity block |
| 2 | integrity gate FAIL | `INTEGRITY_FAILURE` | F13 — a hard failure cannot be averaged away |
| 3 | source mutation | `REVISION_CONFLICT` | `bloc_06/04` §6 provenance |
| 4 | semantic gate FAIL | `SEMANTIC_REVIEW_REQUIRED` | `bloc_06/04` §4 semantic-incompatibility block |
| 5 | replay / time / identity gate FAIL | `DATA_BLOCKED` | `bloc_06/04` §5 `UNUSABLE`, §6 PIT/lineage validity |
| 6 | any axis `UNKNOWN` | `UNVERIFIED` | F13 — an unevaluated gate is never a pass |
| 7 | freshness `STALE` | `STALE` | `bloc_06/03` |
| 8 | freshness `NOT_EXPECTED` | `PARTIAL` | `bloc_06/03` |
| 9 | freshness `UNKNOWN_CADENCE` | `UNVERIFIED` | `bloc_06/03` |
| 10 | normalization `NATIVE_ONLY` | `DEGRADED` | `bloc_06/04` unit methodology |
| 11 | normalization `PARTIALLY_NORMALIZED` | `PARTIAL` | `bloc_06/04` |
| 12 | any axis `PARTIAL` | `PARTIAL` | F22 — partially measured is not verified |
| 13 | any axis `ACCEPTABLE_WITH_FLAGS` | `DEGRADED` | the one permitted non-`VERIFIED` pass |
| 14 | otherwise | `HEALTHY` | — |

Three properties are deliberate and are controlled:

* `PARTIAL` and `UNVERIFIED` are different answers (partially measured vs never
  evaluated) and neither is `HEALTHY`;
* the three failure diagnoses stay distinct — a consumer learns *which* failure,
  not merely that something failed (the mission forbids collapsing the vocabulary
  into one generic blocked status);
* a normalization degradation is more specific than a partial dimension and keeps
  its pinned `DEGRADED` label; a *failed* or *unevaluated* axis still outranks it
  (control `test_a_blocked_axis_is_not_masked_by_a_normalization_degradation`).

### 2.3 What did not change

| Surface | State |
| --- | --- |
| strict replay eligibility (`replay_eligible`, `data_blocked`) | untouched — still derived from `strict_replay_gate_outcomes` |
| generation verification, content-bound membership, no caller proof | untouched |
| `_missingness`, blocking-status mapping, measured-zero law | untouched |
| descriptive fields (`t1_quality`, identity, window, missingness, reasons, flags) | untouched — an ineligible row is still fully described |
| provider availability | never an input; the descriptor has no provider parameter |

No new module, no new enum, no generalized authority framework, no configuration
change.

## 3. Controls

`tests/crypto_sensor_fabric/quality/test_observation_health.py` (new, appended):

| Control | Asserts |
| --- | --- |
| `test_every_hard_axis_state_reaches_the_descriptive_health` ×30 | the table in §2.1, cell by cell |
| `test_healthy_flagged_partial_and_unknown_remain_distinguishable` | four positive/descriptive answers are four distinct statuses |
| `test_the_three_failure_diagnoses_stay_distinct` | integrity, semantic and placement failures are three distinct statuses |
| `test_integrity_precedence_survives_a_semantic_and_a_placement_failure` | F13 precedence holds with four axes failing at once |
| `test_semantic_precedence_survives_a_placement_failure` | semantic outranks placement |
| `test_an_explicit_quarantine_outranks_every_declared_axis` | explicit quarantine is never masked |
| `test_a_blocked_axis_is_not_masked_by_a_normalization_degradation` | a native-only row with a failed gate is `DATA_BLOCKED`, not `DEGRADED` |
| `test_a_non_passing_row_keeps_every_descriptive_detail` | `DATA_BLOCKED` still carries record id, declared quality, missingness and reasons |
| `test_health_reads_no_provider_or_availability_state` | the signature has no provider/availability input (structural) |

`tests/crypto_sensor_fabric/quality/test_end_to_end_quality.py` (new, appended):

| Control | Asserts |
| --- | --- |
| `test_the_batch_health_surface_carries_every_hard_axis` ×30 | one **published, verified generation member** per axis and state: the batch row's `quality_status` is the §2.1 value, and a non-passing state is never `HEALTHY`, never `replay_eligible` and always `data_blocked` |

Controls that pin what must not regress keep their existing positives: a clean row
is `HEALTHY`, `ACCEPTABLE_WITH_FLAGS` is `DEGRADED`, `STALE` stays `STALE`,
`REVISION_CONFLICT` stays `REVISION_CONFLICT`, and the repaired I16 mechanisms keep
their controls unchanged.

## 4. Measurements (this candidate)

| Check | Result |
| --- | --- |
| `tests/crypto_sensor_fabric/quality/` | **465 passed, 0 failed** (392 at the accepted candidate; +68 health nodes and +5 scope-admission cases for the five new documents) |
| the eight governance surfaces | **399 passed, 0 failed**, exit 0 (389 before the five documents landed; +10 parametrized admission cases) |
| independent R5B probe, run unchanged against this tree | `R5B-01`…`R5B-07` all **AGREE**; `R5B-03` flips `DISAGREE` → **AGREE** |
| `R5B-03` observed after the fix | `cells_identical_to_baseline: []`, `cells_reported_HEALTHY_above_baseline: []` |
| production delta | one function and one call site in `quality/observation_health.py`; tests appended |

The independent probe is the second agent's own instrument, executed here only as
a producer-side sanity check. It is **not** this package's independent closure;
that is `docs/02` and the second agent's decision.
