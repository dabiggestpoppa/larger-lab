# Lane F — operational safeguards and the bounded pilot (I22–I25)

Mission `SENSOR-B6-FINAL-HEALTH-CLOSURE-B7-PREPARATION-R1`, directive
`AUTHORIZE_B6_BOUNDED_HEALTH_CORRECTION_AND_B7_EXECUTION_PREPARATION`.
**Preparation only. No disk reservation, no deep-book download, no pilot run, no
provider contact, no implementation and no merge is authorized here.**

## 0. Where the line falls in this lane

| Checkpoint | Synthetic implementation eligible | Real execution authorized |
| --- | --- | --- |
| I22 disk / deep-book controls | yes — state machine and gate tested against fixture disk states | no bytes are moved; no book history exists to gate |
| I23 adversarial / crash suite | yes — fault injection is in-process against fixtures | no live endpoint is faulted |
| I24 bounded pilot packet | **partly** — packet schema, validator and refusal-to-emit can be built and tested offline | **no** — the pilot itself needs provider authorization (`bloc_07/07` §15) plus the six real-data gates in the transition matrix §2 |
| I25 final validation / Bloc 8 handoff | partly — gate evaluator, truth-report generator and handoff checklist | **no** — final validation over real history requires the real chain to have run |

Frozen contract read for this lane: `bloc_07/03` §7–§16; `bloc_07/04` §16;
`bloc_07/05` §11–§13; `bloc_07/06` §2 B7-T09/T10/T24, §3 (15 adversarial
scenarios), §7 (pilot), §8 Gates A–J, §9 (blocking failures), §10 (Bloc 8 handoff),
§11; `bloc_07/07` F8, F9, F10, F16, F20, §7, §15, §16, §17, §18.

Shared rules: no T0A deletion under any pressure state (`bloc_07/03` §12, F16); a
pause is always preferred to a violation; every new path is admitted exact-file,
prospectively, before the commit that adds it.

---

## I22 — disk limits and deep-book restrictions

**Frozen definition.** `bloc_07/03` §9 (the ten preconditions before any full-depth
book program, and `DEEP_BOOK_BACKFILL_DEFERRED` if any fails), §10 (U0 richest,
U1 coarse/selective, U2 no full-depth by default), §12 (the four Bloc 4 disk states
and the per-state policy; "no automatic deletion of T0A"), §13 (streaming and memory
bounds), §14 (partial downloads never promoted); `bloc_07/07` F8 ("rich U0 first;
selective U1; U2 full-depth disabled by default"), F16 (budgets are first-class; may
pause or defer, may not violate limits or delete T0A); `bloc_07/06` §2 B7-T09,
B7-T24; Gate D.

**Authorized paths**

```
quant-lab/src/crypto_sensor_fabric/backfill/budgets.py
quant-lab/config/crypto_sensor_fabric/backfill_disk_policy.yaml
quant-lab/tests/crypto_sensor_fabric/backfill/test_disk_pressure.py
quant-lab/tests/crypto_sensor_fabric/backfill/test_deep_book_gate.py
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/disk_states_matrix.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/deep_book_gate_checklist.json
```

`backfill/budgets.py` is created in I04 (`BackfillBudget`, `ProviderRateBudget`);
I22 extends it with the disk-state policy and the deep-book gate. No new production
module is introduced.

**Dependencies**

I04 (`BackfillBudget`, `min_free_disk_bytes`, `max_disk_utilization_ratio`), I05
(`StorageForecast`, forecast confidence), I06 (deferment must be resumable).
Read-only: the accepted Bloc 4 disk-state vocabulary and T0 store. Frozen: F8, F16;
`bloc_07/03` §9–§14.

**Synthetic implementation eligibility**

Yes. Disk states are fixture inputs, not measurements; the gate is evaluated over a
checklist object.

**Real execution requirements**

To gate a real book program: verified history, understood PIT semantics, understood
reconstruction method, completed pilot storage estimate, passed local free-space
gate, U0/U1 policy permission, documented research value, tested pause/resume,
tested gap handling, and preservable source files (`bloc_07/03` §9 items 1–10) —
each backed by real measurements and a custody authorization for the retained
bytes. None is granted here.

**Required fixtures**

| Fixture | Shape |
| --- | --- |
| `disk_states_matrix.json` | four states `NORMAL`/`WATCH`/`CONSTRAINED`/`CRITICAL` with free bytes, utilisation, and the sensor classes that must pause in each |
| `deep_book_gate_checklist.json` | ten preconditions, one deliberately failing per parametrized case, plus an all-pass case |

**Acceptance controls**

| Control | Assertion | T-group |
| --- | --- | --- |
| `test_disk_pressure_pauses_without_deleting_t0` | `CONSTRAINED` pauses deep-book/high-volume U1/U2 and keeps T0A; `CRITICAL` stops new acquisition | B7-T09 |
| `test_critical_commits_atomic_work_and_emits_pressure_evidence` | in-flight atomic unit completes; pressure evidence written; operator action required | `bloc_07/03` §12 |
| `test_watch_defers_speculative_p2_only` | no new P2 expansion; P0/P1 continue | `bloc_07/03` §12 |
| `test_deep_book_gate_refuses_on_any_single_missing_precondition` | each of the ten conditions independently yields `DEEP_BOOK_BACKFILL_DEFERRED` | B7-T24 |
| `test_u2_full_depth_is_disabled_by_default` | a U2 full-depth request is refused unless policy explicitly enables it | F8 |
| `test_large_archive_processing_is_streamed` | monthly archive is processed in bounded chunks, not loaded whole | B7-T11 interface |
| `test_partial_download_is_never_committed` | `.partial` state never becomes T0A evidence | B7-T12 interface |

**Commit sequence**

One commit: `SENSOR-B7-I22  disk-pressure / deep-book controls` —
`backfill/budgets.py` (extension), `config/.../backfill_disk_policy.yaml`,
`test_disk_pressure.py`, `test_deep_book_gate.py`, two fixtures.

**Canonical budget**

No frozen number. Labelled **ESTIMATE**: 18–24 nodes (ten gate preconditions are
parametrized).

**Blocking gates**

Before start: I04/I05/I06 merged. Before acceptance: F8/F16 and Gate D green, no
deletion path exists, §18 human review.

---

## I23 — crash and adversarial verification

**Frozen definition.** `bloc_07/06` §3 (fifteen adversarial scenarios, each with a
deterministic expected state), §2 B7-T04/T05/T11/T12/T13, §8 Gates C, D, E;
`bloc_07/07` F10 (at-least-once acquisition + idempotent evidence storage), F16;
`bloc_07/03` §14 (network interruption and partial files).

**Authorized paths**

```
quant-lab/tests/crypto_sensor_fabric/backfill/faults.py
quant-lab/tests/crypto_sensor_fabric/backfill/test_crash_restart.py
quant-lab/tests/crypto_sensor_fabric/backfill/test_adversarial_suite.py
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/adversarial_provider_history.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/adversarial_archives.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/adversarial_rate_limits.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/adversarial_books.json
```

`faults.py` is a **test-only** helper (fault injection, crash-at-point, deterministic
clock); it must not be importable from production code. No production module is
created by I23.

**Dependencies**

I06 (checkpoint persistence), I07–I14 (provider policy interfaces the scenarios
drive), I15–I17 (typed gap/coverage outcomes), I19 (chain stages injected against),
I22 (disk pressure during a book shard). Frozen: F10; `bloc_07/06` §3, §8 C/D/E.

**Synthetic implementation eligibility**

Yes, entirely: scenarios 1–15 are driven by fixture responses and an injected
clock, with no network (`bloc_07/06` §4).

**Real execution requirements**

None for the suite. Live smoke tests are separately opt-in (`bloc_07/06` §5) and
are **not** authorized by this mission.

**Required fixtures**

One file per scenario family, covering the fifteen scenarios:

| Fixture | Scenarios it drives |
| --- | --- |
| `adversarial_provider_history.json` | 1 (claims 2021, returns empty), 2 (symbol launched 2023, plan targets 2020), 5 (units change mid-history), 6 (same interval twice, revised value), 13 (free endpoint becomes premium), 15 (community archive disagrees with first-party) |
| `adversarial_archives.json` | 3 (monthly archive missing one day), 11 (checksum passes, T1 normalization fails), 12 (killed between manifest commit and checkpoint), 14 (current partial month mistaken for closed history) |
| `adversarial_rate_limits.json` | 4 (REST repeats final page forever), 8 (429 on one endpoint only), 9 (Coinalyze overlaps Binance/Bybit and would fake R3) |
| `adversarial_books.json` | 7 (disk hits 86% during book backfill), 10 (book delta sequence has one missing update) |

**Acceptance controls**

| Control | Assertion | T-group |
| --- | --- | --- |
| `test_crash_after_t0_commit_before_checkpoint_resumes_without_skipping` | resume replays the uncheckpointed work; no committed evidence skipped | B7-T04 |
| `test_repeated_fetch_is_idempotent` | at-least-once acquisition produces no duplicate T1 rows and no corrupted T0 | B7-T05 |
| `test_each_adversarial_scenario_has_its_expected_state` | all fifteen assertions, one per scenario, deterministic | `bloc_07/06` §3 |
| `test_retry_after_is_honoured_and_scoped` | 429 pauses only the affected provider/endpoint family and resumes later | B7-T08 |
| `test_partial_archive_is_never_committed_exact_evidence` | interrupted download stays `.partial` and is retried | B7-T12 |
| `test_checksum_mismatch_quarantines_the_file` | quarantine state, no T1 row | B7-T13 |
| `test_streaming_archive_does_not_load_whole_file` | bounded peak memory assertion over a synthetic large archive | B7-T11 |
| `test_no_scenario_reaches_the_network` | socket use is refused by the harness for the whole module | `bloc_07/06` §4 |

**Commit sequence**

One commit: `SENSOR-B7-I23  adversarial + crash/restart suite` —
`faults.py`, both test modules, four fixtures. No production change.

**Canonical budget**

No frozen number. Labelled **ESTIMATE**: 30–40 nodes (fifteen scenarios plus the
crash points are parametrized).

**Blocking gates**

Before start: I06, I07–I14, I15–I17, I19, I22 merged. Before acceptance: Gates C,
D and E green; zero network; every scenario deterministic across two runs; §18
human review.

---

## I24 — bounded pilot packet

**Frozen definition.** `bloc_07/06` §7 (pilot minimum: BTC + ETH + one alt, three
providers where available, liquidation + OI + funding, one trade/archive path, one
book path if authorized; 2022 stress, 2024 ordinary, 2026 recent windows; the pilot
proves storage estimates, resume, lineage, normalization, coverage states, provider
disagreement, quality/readiness; "the pilot is evidence, not a research
conclusion"), §8 Gates A–J; `bloc_07/07` §15 ("No full historical sweep before pilot
acceptance"); `bloc_07/03` §7 (one-day samples per asset, quiet/high-volatility/recent
days, no book footprint extrapolated from one quiet day), §15 (budget evidence,
forecast error retained); B7-T10 (forecast actuals update the estimate).

**Authorized paths**

```
quant-lab/src/crypto_sensor_fabric/backfill/orchestrator.py        (pilot mode; extends I19)
quant-lab/src/crypto_sensor_fabric/backfill/storage_forecast.py    (actuals → error; extends I05)
quant-lab/config/crypto_sensor_fabric/backfill_pilot_policy.yaml
quant-lab/tests/crypto_sensor_fabric/backfill/test_pilot_packet.py
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/pilot_requirement_matrix.json
```

Generated pilot evidence is written under
`quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_07/<pilot_run_id>/`
and admitted exact-file, prospectively, before the run. No market data is committed
(`bloc_07/05` §11).

**Dependencies**

I01–I23. In particular I06 (resume), I19 (chain), I20 (readiness), I21 (checkpoint
report), I22 (disk gate), I23 (crash suite must already be green: a pilot is not a
place to discover a restart bug). Frozen: `bloc_07/06` §7–§8; `bloc_07/07` §15.

**Synthetic implementation eligibility**

**Partly, and the split matters.** The packet *schema*, its *validator*, the
forecast-actuals→error path and the refusal to emit a pilot packet from synthetic
authority are all implementable and testable offline. The pilot *run* is not
synthetic-eligible in any useful sense: a packet built from fixtures proves the
schema, not the program, and must be labelled `SYNTHETIC_PILOT_DRY_RUN`.

**Real execution requirements**

Provider authorization for every endpoint in the pilot (F15 free-only still
applies), real PIT lifecycle evidence, approved unit methodology, replay admission,
custody authorization for retained bytes, and the disk/storage gate of I22. Scope:
three assets, three providers, three sensors, one trade/archive path, one book path
only if separately authorized; three windows (2022 stress, 2024 ordinary, 2026
recent). No full sweep before the pilot is accepted.

**Required fixtures**

| Fixture | Shape |
| --- | --- |
| `pilot_requirement_matrix.json` | the assets × providers × sensors × windows matrix, each cell marked `REQUIRED` / `IF_AVAILABLE` / `IF_AUTHORIZED`, with the expected state when unavailable |

**Acceptance controls**

| Control | Assertion | T-group |
| --- | --- | --- |
| `test_pilot_packet_declares_every_required_cell` | every `REQUIRED` cell present or explicitly typed unavailable; no silent omission | `bloc_07/07` §15 |
| `test_pilot_packet_carries_all_eight_proofs` | deterministic shards, resume, T0 integrity, T1 normalization, independence, ragged coverage, quality/readiness, forecast accuracy | `bloc_07/06` §7 |
| `test_forecast_actuals_update_the_estimate` | `storage_actuals` vs forecast yields a recorded error that changes the next estimate | B7-T10 |
| `test_quiet_and_volatile_days_are_both_sampled` | book footprint is not extrapolated from one quiet day | `bloc_07/03` §7 |
| `test_pilot_run_requires_explicit_provider_authorization` | absent authorization → refused before any request, typed reason | F15 + §15 |
| `test_synthetic_pilot_is_labelled_and_cannot_be_acceptance_evidence` | dry-run packet carries `SYNTHETIC_PILOT_DRY_RUN` and is refused as pilot acceptance | empty admission set |
| `test_pilot_is_evidence_not_a_conclusion` | packet contains no research verdict, no signal, no economic composite | `bloc_07/06` §7 |

**Commit sequence**

One commit for the implementable half:
`SENSOR-B7-I24  pilot backfill evidence packet` — orchestrator pilot mode,
storage-forecast actuals, policy yaml, test module, fixture. The pilot run itself is
a **separate, later, operator-authorized execution** producing evidence outside the
candidate worktree, with its own receipt; it is not part of the commit.

**Canonical budget**

No frozen number for the packet: labelled **ESTIMATE** 20–28 nodes. The pilot run
budget is not estimable from the books and must be set by the operator from the
I05 forecast and `bloc_07/03` §7 samples; no number is asserted here.

**Blocking gates**

Before start: I01–I23 merged and green. Before the *real* pilot: `bloc_07/07` §15
scope met, all ten Gates A–J demonstrated or explicitly deferred with reasons, F15
free-only verified per endpoint, §18 human review. Before any full sweep: pilot
accepted by an independent verifier **and** the operator.

---

## I25 — final validation and Bloc 8 handoff

**Frozen definition.** `bloc_07/06` §8 (Gates A–J), §9 (blocking failures that
forbid the Bloc 8 handoff), §10 (what Bloc 8 inherits), §11
(`PASS_BLOC_07F_ACCEPTANCE_AND_COMMITS`); `bloc_07/04` §16 (historical truth
report); `bloc_07/05` §11–§13; `bloc_07/07` §16 (completion checklist), §17 (the
fifteen Bloc 8 handoff items), §18 (`human_review_required = TRUE`,
`next_bloc_planning_authorized = FALSE until operator asks for Bloc 8`).

**Authorized paths**

```
quant-lab/src/crypto_sensor_fabric/backfill/checkpoints.py          (truth report; extends I21)
quant-lab/tests/crypto_sensor_fabric/backfill/test_final_validation.py
quant-lab/tests/crypto_sensor_fabric/backfill/test_bloc8_handoff.py
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/final_gate_matrix.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/bloc8_handoff_checklist.json
```

No new production module and no new policy file: final validation reads the
policies the earlier checkpoints created.

**Dependencies**

I01–I24. Frozen: `bloc_07/06` §8–§10; `bloc_07/07` §16–§18.

**Synthetic implementation eligibility**

Yes for the gate evaluator and the handoff checklist, driven by fixture evidence
references. A `PASS` produced over fixtures validates the evaluator, not Bloc 7.

**Real execution requirements**

The real chain (I19–I21) and the accepted pilot (I24) must have produced real
evidence; then every gate is evaluated against retained artifacts, with real
methodology, replay and custody authority. `PASS_BLOC_07_PLAN_FROZEN` is planning;
the implementation verdict requires this checkpoint's real run.

**Required fixtures**

| Fixture | Shape |
| --- | --- |
| `final_gate_matrix.json` | the ten gates A–J, each with its evidence reference type and the blocking failure that trips it |
| `bloc8_handoff_checklist.json` | the nine inherited mechanisms and the fifteen handoff items, each with an acceptance predicate |

**Acceptance controls**

| Control | Assertion | T-group |
| --- | --- | --- |
| `test_all_ten_gates_are_evaluated_with_evidence_refs` | A–J each has a verdict and a reference; no gate silently skipped | `bloc_07/06` §8 |
| `test_each_blocking_failure_blocks_the_handoff` | the nine §9 failures each independently refuse handoff | `bloc_07/06` §9 |
| `test_handoff_inherits_all_nine_mechanisms` | provider adapters, T0 path, T1 path, Bloc 6 quality, storage pressure, universe tiers, typed gaps, lineage, free-only gate | `bloc_07/06` §10 |
| `test_handoff_declares_all_fifteen_items` | §17 items 1–15 present with predicates | `bloc_07/07` §17 |
| `test_truth_report_answers_all_nine_questions` | the `bloc_07/04` §16 questions are answered, including permanent unavailability and revisions | F20 |
| `test_no_zero_fill_no_pit_back_projection_no_fake_independence` | the three scientific assertions are proven, not restated | `bloc_07/06` §9 |
| `test_human_review_remains_required` | output carries `human_review_required = TRUE`; no Bloc 8 planning is opened | `bloc_07/07` §18 |

**Commit sequence**

One commit: `SENSOR-B7-I25  final Bloc 7 validation / Bloc 8 handoff` —
`backfill/checkpoints.py` (truth report), both test modules, two fixtures. The real
validation run's evidence is a separate execution, retained outside the worktree.

**Canonical budget**

No frozen number. Labelled **ESTIMATE**: 20–26 nodes.

**Blocking gates**

Before start: I01–I24 merged, I23 green, I24 pilot accepted. Before acceptance:
Gates A–J all decided, §9 failures enumerated (none open), §18 human review, no
production merge, no Bloc 8 implementation or planning opened.

---

## Lane F exit conditions

1. Four commits, in order I22 → I23 → I24 → I25, unsquashed.
2. No deletion path for T0A exists anywhere in the lane; every pressure state
   pauses and reports instead.
3. The fifteen adversarial scenarios and the crash points are deterministic across
   two consecutive runs with no network.
4. A pilot packet is emitted only from real, authorized evidence; a dry run is
   labelled and refused as acceptance evidence.
5. Final validation is evidence-referenced, not asserted; `human_review_required`
   stays `TRUE` and Bloc 8 remains unopened.

**Actual next authorization.** An operator directive naming Bloc 7 implementation
scope (I01 first), and later a separate pilot authorization. This document
authorizes nothing: no disk reservation, no deep-book program, no pilot, no
provider contact, no production merge, and no Bloc 8 work.
