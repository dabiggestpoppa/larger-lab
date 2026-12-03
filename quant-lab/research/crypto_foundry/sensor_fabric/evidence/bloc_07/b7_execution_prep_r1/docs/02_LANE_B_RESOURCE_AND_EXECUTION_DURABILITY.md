# Lane B — Resource and execution durability (I04–I06)

**Status:** PREPARATORY EXECUTION PACKAGE. Nothing here authorizes provider
contact, acquisition, admission or activation.

**Frozen authority:** `4bb677f9e0266f4dc48405181696019f359ae49f`, books
`03_RESOURCE_BUDGETS_STORAGE_FORECAST_AND_RATE_LIMITS.md`,
`01_HISTORICAL_BACKFILL_PROGRAM_ARCHITECTURE.md`,
`06_ACCEPTANCE_TESTS_AND_STAGED_IMPLEMENTATION_COMMITS.md`,
`07_BLOC_07_FREEZE_MANIFEST.md`.

**Inherited implementation this lane reuses rather than reimplements**
| Existing surface | Path | Use in Lane B |
| --- | --- | --- |
| storage quota / pressure states | `src/crypto_sensor_fabric/storage/quota.py` | `NORMAL/WATCH/CONSTRAINED/CRITICAL` from `config/crypto_sensor_fabric/quota.yaml` |
| retention policy | `src/crypto_sensor_fabric/storage/retention.py` | `automatic_t0a_destructive_actions: false`, U2 books off |
| atomic commit | `src/crypto_sensor_fabric/storage/atomic.py` | checkpoint and manifest commits |
| manifest / pointer CAS | `src/crypto_sensor_fabric/storage/manifests.py` | durable T0 manifest and current pointer |
| content-addressed blobs | `src/crypto_sensor_fabric/storage/blob_store.py`, `checksums.py` | at-least-once, idempotent evidence |
| provider rate limiting | `src/crypto_sensor_fabric/providers/base/rate_limit.py` | token bucket, `Retry-After` |

All of the above are read-only for this lane. Budget calibration is the same as
Lane A: measured reference `5,954` nodes / `2,040.0 s`; every node count below is
an ESTIMATE.

---

## I04 — Resource budgets and provider rate scheduler

**Frozen:** book 03 §1–§5, §12–§13, §15, §16; book 07 F15, F16, §7; book 01 §10;
book 06 B7-T07, B7-T08, B7-T09, B7-T23, Gate D, Gate J.
**Obligations covered:** provider rate policies; disk/storage budget enforcement;
resource deferment instead of violation or deletion.

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/budgets.py
src/crypto_sensor_fabric/backfill/scheduler.py
config/crypto_sensor_fabric/backfill_budgets.yaml
config/crypto_sensor_fabric/backfill_rate_policies.yaml
config/crypto_sensor_fabric/schema_snapshots/BackfillBudget.schema.json
tests/crypto_sensor_fabric/backfill/test_b7_i04_budget_object.py
tests/crypto_sensor_fabric/backfill/test_b7_i04_rate_budget.py
tests/crypto_sensor_fabric/backfill/test_b7_i04_retry_after.py
tests/crypto_sensor_fabric/backfill/test_b7_i04_disk_pressure.py
tests/crypto_sensor_fabric/backfill/test_b7_i04_free_only_gate.py
tests/crypto_sensor_fabric/backfill/test_b7_i04_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/rate_budget_two_providers.json
tests/crypto_sensor_fabric/fixtures/backfill/disk_pressure_matrix.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i04_budgets/docs/01_CONTROLS.md
```

**Dependencies**
`I01` (models/enums), `I03` (shard order to pace). Frozen: book 03 §2
`BackfillBudget` fields, §3 `ProviderRateBudget` fields, §4 scheduler classes, §5
soft/hard rate behaviour, §12 disk states, §16 zero-cost gate; book 07 F15/F16.

**Synthetic implementation eligibility**
YES. A scheduler over a synthetic clock and synthetic provider stubs; `Retry-After`
supplied by fixture, never by a socket.

**Real execution requirements**
Real provider rate limits are *provider authorisation* evidence (matrix §2 `I04`
row). Until a provider is authorised and its limits verified, every rate policy is
declared from documentation only and must be labelled `RATE_POLICY_UNVERIFIED`; the
scheduler must still refuse to exceed it.

**Required fixtures**
`rate_budget_two_providers.json` (Kraken 1 rps / Gate 20 rpm, fabricated limits,
explicitly marked `synthetic=true`); `rate_limit_429_retry_after.json`
(`Retry-After: 30`, one endpoint family only); `disk_pressure_matrix.json`
(free-bytes at 69 %, 70 %, 85 %, 95 %, floor breach);
`paid_source_manifest.json` (a source declaring `payment_method_required: true`
that must be refused before any request object is built).

**Acceptance controls**
| Control | Assertion |
| --- | --- |
| `test_b7_i04_budget_object::test_frozen_fields_present` | all eleven `BackfillBudget` fields of book 03 §2 exist and are required; a missing budget cannot be defaulted silently |
| `test_b7_i04_budget_object::test_budget_exhaustion_is_clean_pause` | exhausting wall clock or bytes yields a resumable pause record, not a partial commit (book 03 §2, §15) |
| `test_b7_i04_rate_budget::test_scheduler_never_exceeds_quota` | B7-T07: under 8 concurrent synthetic shards the emitted request timestamps never exceed the configured rps/rpm, including weighted units |
| `test_b7_i04_rate_budget::test_provider_fairness` | with two providers and P1 priority, the lower-priority provider still receives progress (no starvation; book 03 §4) |
| `test_b7_i04_retry_after::test_429_pauses_only_the_endpoint_family` | B7-T08: the affected family yields `RATE_DEFERRED`, the other family keeps acquiring, and resumption happens only after the header interval on the synthetic clock |
| `test_b7_i04_retry_after::test_repeated_429_requires_review` | repeated compliant 429 produces `RATE_POLICY_REVIEW_REQUIRED`, not aggressive retry (book 03 §5) |
| `test_b7_i04_disk_pressure::test_constrained_pauses_deep_books_only` | B7-T09: at 85 % deep-book/high-volume shards defer, P0 acquisition continues while the floor is safe |
| `test_b7_i04_disk_pressure::test_critical_stops_new_acquisition_and_deletes_nothing` | at 95 % no new acquisition starts and the T0A delete call count is zero (book 03 §12, book 07 F16) |
| `test_b7_i04_free_only_gate::test_paid_source_cannot_enter_backfill` | B7-T23: a source with `payment_method_required`, `cost_usd_required > 0`, staking or transaction gate raises before request construction (book 07 F15) |
| `test_b7_i04_scope_audit::test_only_granted_paths_changed` | Git delta equals manifest delta |

**Commit sequence**
1. `SENSOR-B7-I04` — `budgets.py`, `scheduler.py`, the two config files, the budget
   schema snapshot, the five control modules, the two fixtures, the evidence doc,
   the manifest entries.

**Canonical budget**
ESTIMATE 55–70 nodes, < 10 s (synthetic clock).

**Blocking gates**
Before start: `I03` accepted. Before acceptance: B7-T07, B7-T08, B7-T09, B7-T23
green; Gate D and Gate J demonstrated; no rate policy may claim a verified provider
limit.

---

## I05 — Storage forecasting and pilot estimator

**Frozen:** book 03 §6 (forecast fields, `LOW_CONFIDENCE`), §7 (mandatory pilot),
§8 (Bloc 4 priority), §9 (deep-book gate), §10–§11, §13–§15; book 07 F8, F16; book
06 B7-T10, B7-T11, B7-T24, Gate D.
**Obligations covered:** disk and storage estimates; forecast error as a
first-class output; the deep-book pre-condition.

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/storage_forecast.py
config/crypto_sensor_fabric/backfill_storage_targets.yaml
config/crypto_sensor_fabric/schema_snapshots/BackfillStorageForecast.schema.json
tests/crypto_sensor_fabric/backfill/test_b7_i05_storage_forecast.py
tests/crypto_sensor_fabric/backfill/test_b7_i05_pilot_estimator.py
tests/crypto_sensor_fabric/backfill/test_b7_i05_streaming.py
tests/crypto_sensor_fabric/backfill/test_b7_i05_deep_book_gate.py
tests/crypto_sensor_fabric/backfill/test_b7_i05_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/forecast_samples.json
tests/crypto_sensor_fabric/fixtures/backfill/archive_monthly_sample.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i05_forecast/docs/01_CONTROLS.md
```

**Dependencies**
`I04` (budgets; the forecast is consumed by the disk gate). Read-only:
`storage/retention.py` (deep-book default off), `storage/quota.py`. Frozen: book 03
§6 field list, §7 pilot sample shape, §9 ten-point gate.

**Synthetic implementation eligibility**
YES. Forecasts over synthetic byte samples and a synthetic archive; no download.

**Real execution requirements**
A *real* forecast basis needs either a verified capability probe sample or a real
archive size (matrix §2 `I05` row: custody authorisation required for real bytes).
Absent both, the forecast must be labelled `LOW_CONFIDENCE` with `basis` naming the
synthetic sample (book 03 §6).

**Required fixtures**
`forecast_samples.json` (three sensors × two eras, sample bytes, sample seconds);
`archive_monthly_sample.json` (a 1 MiB synthetic monthly archive descriptor with
checksum); a forecast whose `confidence` is `LOW_CONFIDENCE` and must not be
silently promoted; a deep-book request missing one of the ten §9 pre-conditions.

**Acceptance controls**
| Control | Assertion |
| --- | --- |
| `test_b7_i05_storage_forecast::test_forecast_fields_are_frozen` | all eleven `StorageForecast` fields of book 03 §6 present; `basis` and `confidence` are mandatory |
| `test_b7_i05_storage_forecast::test_unknown_estimate_is_low_confidence` | an estimate with no sample basis reports `LOW_CONFIDENCE`, never a silent number |
| `test_b7_i05_pilot_estimator::test_pilot_actuals_update_forecast_error` | B7-T10: after actuals, `forecast_error` is recorded and the next estimate moves toward the actual, and the error record is retained (book 03 §15) |
| `test_b7_i05_pilot_estimator::test_quiet_day_is_not_extrapolated_to_books` | book 03 §7: a quiet-day book sample alone cannot authorize a full-depth forecast |
| `test_b7_i05_streaming::test_monthly_archive_does_not_load_whole_file` | B7-T11: peak resident rows stay bounded (chunked iteration) for a synthetic archive larger than the chunk size |
| `test_b7_i05_deep_book_gate::test_all_ten_conditions_required` | B7-T24: removing any one of the ten book 03 §9 conditions yields `DEEP_BOOK_BACKFILL_DEFERRED` and no acquisition |
| `test_b7_i05_deep_book_gate::test_u2_full_depth_refused` | U2 full-depth book plan is refused by default (`retention.yaml: u2_full_depth_books_enabled: false`) |
| `test_b7_i05_scope_audit::test_only_granted_paths_changed` | Git delta equals manifest delta |

**Commit sequence**
1. `SENSOR-B7-I05` — `storage_forecast.py`, one config, one schema snapshot, four
   control modules, scope audit, two fixtures, evidence doc, manifest entries.

**Canonical budget**
ESTIMATE 40–55 nodes, < 10 s.

**Blocking gates**
Before start: `I04` accepted. Before acceptance: B7-T10, B7-T11, B7-T24 green; the
deep-book gate refuses by default; no forecast may be promoted to `HIGH` without a
measured sample of at least `high_confidence_sample_seconds` (86400) from
`retention.yaml`.

---

## I06 — Shard state machine, durable checkpoints, idempotence and interruption recovery

**Frozen:** book 01 §7 (state machine), §8 invariants 1, 2, 4, 10; book 03 §14
(partial download), §12 (no automatic deletion); book 07 F9, F10, §6; book 06
B7-T04, B7-T05, B7-T12, B7-T13, Gate C, Gate E.
**Obligations covered:** resumable shard state; durable checkpoints; idempotence;
interruption recovery.

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/checkpoints.py
src/crypto_sensor_fabric/backfill/orchestrator.py
src/crypto_sensor_fabric/backfill/shard_state.py
tests/crypto_sensor_fabric/backfill/test_b7_i06_state_machine.py
tests/crypto_sensor_fabric/backfill/test_b7_i06_resume_after_crash.py
tests/crypto_sensor_fabric/backfill/test_b7_i06_idempotence.py
tests/crypto_sensor_fabric/backfill/test_b7_i06_partial_download.py
tests/crypto_sensor_fabric/backfill/test_b7_i06_checksum.py
tests/crypto_sensor_fabric/backfill/test_b7_i06_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/shard_lifecycle_trace.json
tests/crypto_sensor_fabric/fixtures/backfill/archive_partial_then_complete.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i06_durability/docs/01_CONTROLS.md
```

**Dependencies**
`I01` (states), `I03` (shard ids), `I05` (size gate). Read-only:
`storage/atomic.py`, `storage/manifests.py`, `storage/blob_store.py`,
`storage/checksums.py`, `storage/recovery.py`. Frozen: book 01 §7 progression and
terminal lists; book 07 §6.

**Synthetic implementation eligibility**
YES. A synthetic acquisition port plus a crash hook that raises between manifest
commit and checkpoint update; the repository already provides this pattern in
`storage/manifests.py` (`PointerFaultHook`, `PointerFaultPoint`).

**Real execution requirements**
none to implement or test. A *real* resume needs real T0 bytes and custody
authorisation (matrix §2 `I06` row); not available here.

**Required fixtures**
`shard_lifecycle_trace.json` (the twelve terminal + eight progression transitions
in order, with the expected refusal for each illegal jump);
`archive_partial_then_complete.json` (a `.partial` file at 60 %, then the complete
bytes with a matching checksum); a corrupted archive whose checksum mismatch must
quarantine (B7-T13).

**Acceptance controls**
| Control | Assertion |
| --- | --- |
| `test_b7_i06_state_machine::test_no_skipped_progression` | a shard cannot reach `COMPLETE` without `T0_COMMITTED → T1_NORMALIZED → QUALITY_EVALUATED` (book 07 F9) |
| `test_b7_i06_state_machine::test_http_success_alone_is_not_complete` | `ACQUIRING` plus a synthetic 200 response leaves the shard at `ACQUIRING`/`T0_COMMITTED` |
| `test_b7_i06_state_machine::test_terminal_states_are_terminal` | each of the twelve terminal states cannot transition to `COMPLETE` |
| `test_b7_i06_resume_after_crash::test_crash_after_t0_commit_resumes_without_skipping` | B7-T04: injected fault after manifest commit and before checkpoint update; on restart the shard continues from `T0_COMMITTED` with the same evidence id, and no evidence is skipped or re-fetched into a second blob |
| `test_b7_i06_resume_after_crash::test_checkpoint_write_is_atomic` | a checkpoint write interleaved with a second writer never yields a torn checkpoint (reuses `atomic.py` CAS semantics) |
| `test_b7_i06_idempotence::test_repeated_acquisition_is_one_blob` | B7-T05: two identical synthetic acquisitions produce one content-addressed blob and no duplicate T0 manifest |
| `test_b7_i06_partial_download::test_partial_never_promoted` | B7-T12: interrupted download leaves `.partial`, never a committed evidence record |
| `test_b7_i06_checksum::test_mismatch_quarantines` | B7-T13: checksum mismatch yields `QUARANTINED` and preserves both the file and the expected checksum |
| `test_b7_i06_scope_audit::test_only_granted_paths_changed` | Git delta equals manifest delta |

**Commit sequence**
1. `SENSOR-B7-I06` — `shard_state.py`, `checkpoints.py`, `orchestrator.py` (state
   transitions only; provider dispatch arrives in Lane C), four control modules,
   scope audit, two fixtures, evidence doc, manifest entries.

**Canonical budget**
ESTIMATE 60–80 nodes, < 15 s (fault injection is in-process).

**Blocking gates**
Before start: `I05` accepted. Before acceptance: B7-T04, B7-T05, B7-T12, B7-T13
green; Gate C ("crash injection cannot skip committed work") and Gate E ("archives
and responses are T0-committed with checksum/revision rules") demonstrated. No
`COMPLETE` state may be reachable from a successful HTTP status alone.

---

## Lane B exit conditions

1. A budget object exists before any acquisition, and its absence is an error.
2. Rate, disk, memory and wall-clock budgets can pause work and always resume.
3. Every shard has a durable, atomic checkpoint and a content-addressed evidence
   blob; repeated acquisition is idempotent.
4. No paid or requester-pays path can be constructed at all (Gate J is structural,
   not a runtime check that can be skipped).
5. `provider_registry.yaml`, `quota.yaml`, `retention.yaml` and every `storage/` and
   `providers/base/` file are byte-unchanged by this lane.
