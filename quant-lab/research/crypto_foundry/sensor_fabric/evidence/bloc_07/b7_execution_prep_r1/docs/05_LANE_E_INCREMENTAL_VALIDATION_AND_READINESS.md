# Lane E — incremental validation and research readiness (I19–I21)

Mission `SENSOR-B6-FINAL-HEALTH-CLOSURE-B7-PREPARATION-R1`, directive
`AUTHORIZE_B6_BOUNDED_HEALTH_CORRECTION_AND_B7_EXECUTION_PREPARATION`.
**Preparation only. No Bloc 7 implementation, no provider contact, no acquisition,
no activation is authorized by this document.**

## 0. What makes this lane different

Lane E is the first lane that consumes the Bloc 6 quality plane's **judgement**
rather than only its mechanisms. The independent transition matrix is explicit:
I19–I21 need *full* Bloc 6 acceptance, while their synthetic implementations need
only the mechanisms. Both statements are kept in every checkpoint below.

### 0.1 The exact Bloc 6 surfaces read

| Surface | Where it lives | Read by | Independent acceptance state |
| --- | --- | --- | --- |
| `replay_eligible` | `quality/observation_health.py` → `BatchRowAssessment.replay_eligible` | I19 (chain gate), I20 (readiness input) | repaired at `7d75db25`, closed by `R5B-02` (30/30 cells agree with the classifier) |
| `data_blocked` | same, derived as "not replay-eligible" | I20 | follows `replay_eligible`; no divergent definition exists |
| `quality_status` (batch health) | `quality/observation_health.py` → `health_of_dimension_states` → `BatchRowAssessment.quality_status` | I20 (readiness input) | **carried condition `I16-06b/health` (C2)**: the batch surface did not read the replay/time/identity axes and had no `PARTIAL` semantic branch. The bounded acceptance explicitly does **not** grant it. The current B6 correction addresses exactly this surface and must be independently accepted before any real readiness claim rests on it |
| `hard_gate_outcome` | `quality/scoring.py` (shared classifier) | I19 | accepted (PARTIAL correction `51cca518e`) |
| missingness taxonomy | `quality/observation_health.py`, `quality/enums.py` | I19 | accepted |
| `synthetic_generation` / `real_observation_authority` | `quality/models.py`, `quality/observation_health.py` | I19, I20 | always `True` / `False` in this build: `ADMITTED_GENERATION_DIGESTS` is empty |
| dependency graph / `source_dependencies.yaml` | `config/crypto_sensor_fabric/source_dependencies.yaml` + quality dependency mechanism | I20 (readiness redundancy) | accepted (bounded) |

Consequence, stated once and applied in every checkpoint: a **synthetic** I19–I21
is implementation-eligible now, because a synthetic pass carries
`real_observation_authority = False` and a readiness answer derived from it cannot
be mistaken for a historical claim. A **real** I19–I21 — a readiness answer over
acquired rows — waits for full Bloc 6 acceptance of the rows above, including the
batch health surface, plus real PIT, replay and custody authority.

### 0.2 Frozen contract read for this lane

`bloc_07/05` §1–§13 (whole book); `bloc_07/06` §2 B7-T20–T22, §3 scenarios 11 and
14, §8 Gates F, G, H, I, §9; `bloc_07/07` F9, F12, F17, F18, F19, F20, §10–§12,
§15, §18; `bloc_07/04` §16; `bloc_06/04` §4–§5 and F13 (quality semantics the
chain must not re-implement).

Shared rules: the chain never re-derives a quality decision (it calls the accepted
classifier and batch pass); every state in `bloc_07/05` §4 and `bloc_07/07` §10 is
enum-total; no readiness answer is a global boolean (F18); every new path is named
exactly in the Bloc 7 scope manifest before its commit.

---

## I19 — incremental T0 → T1 → quality processing

**Frozen definition.** `bloc_07/05` §1 (seven-stage pipeline; "a shard is not
scientifically ready merely because data exists on disk"), §2 (validate after each
durable shard, never after six years), §12 (promotion prerequisites); `bloc_07/06`
§2 B7-T20; `bloc_07/07` F9 ("HTTP success alone cannot produce COMPLETE"), F17;
Gate F, Gate G.

**Authorized paths**

```
quant-lab/src/crypto_sensor_fabric/backfill/orchestrator.py
quant-lab/config/crypto_sensor_fabric/backfill_validation_policy.yaml
quant-lab/tests/crypto_sensor_fabric/backfill/test_validation_chain.py
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/chain_t0_manifest.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/chain_quality_refusal.json
```

**Dependencies**

I03 (shard identity), I06 (shard state machine and checkpoints), I15 (a quality
refusal becomes a typed gap or quarantine, never a silent drop), I17 (coverage
update after validation). Read-only: Bloc 4 T0 commit path, Bloc 5 T1 generation
and query boundary, Bloc 6 `run_batch_quality_pass` and `hard_gate_outcome`.
Frozen: F9, F17; Gates F and G.

**Synthetic implementation eligibility**

Yes. The chain is driven by fixture manifests and a synthetic published generation;
no acquisition stage is executed, and the acquisition boundary is stubbed at the
T0-manifest input.

**Real execution requirements**

All of: full Bloc 6 acceptance (including the batch health surface), provider
authorization, real PIT lifecycle evidence, approved unit methodology, replay
admission and custody authorization — the six real-data gates in the transition
matrix §2. For I19 the replay-admission and custody gates are the ones that matter
most, because the stage marks rows fit for later research use.

**Required fixtures**

| Fixture | Shape |
| --- | --- |
| `chain_t0_manifest.json` | one shard's T0 manifest with blob digests, projection metadata and lineage refs |
| `chain_quality_refusal.json` | same shard with a member whose declared hard-gate axis is `BLOCKED`, so the quality stage must refuse `COMPLETE` |

**Acceptance controls**

| Control | Assertion | T-group |
| --- | --- | --- |
| `test_shard_cannot_reach_complete_before_all_stages` | `COMPLETE` requires `T0_COMMITTED` → `T1_NORMALIZED` → `QUALITY_EVALUATED` in order | B7-T20 |
| `test_http_success_alone_never_yields_complete` | acquisition success without T0 commit + T1 + quality stays `ACQUIRING` | F9 |
| `test_quality_refusal_stops_the_chain_and_is_typed` | refused member → `GAP_DETECTED`/`QUARANTINED`, never `COMPLETE`, never dropped | I15 interface |
| `test_chain_calls_the_accepted_classifier_and_does_not_restate_gates` | one hard-gate reading for eligibility and stage outcome; no local PASS/PARTIAL table | `bloc_06/04` F13 |
| `test_stage_transitions_are_monotone_and_total` | every state in `bloc_07/07` §6 reachable; no backwards transition except via an explicit revision ticket | F13 |
| `test_synthetic_chain_never_reports_real_authority` | `synthetic_generation is True`, `real_observation_authority is False` on every produced assessment | `bloc_07/05` §12 + empty admission set |
| `test_resume_reuses_a_quality_evaluated_shard` | resume after `QUALITY_EVALUATED` does not re-acquire or re-normalize | F10 / B7-T04 interface |

**Commit sequence**

One commit: `SENSOR-B7-I19  incremental T0→T1→Bloc6 validation pipeline` —
`backfill/orchestrator.py`, `config/.../backfill_validation_policy.yaml`,
`test_validation_chain.py`, two fixtures.

**Canonical budget**

No frozen number. Labelled **ESTIMATE**: 24–32 nodes (the refusal control is
parametrized over declared axes).

**Blocking gates**

Before start: I03/I06/I15/I17 merged; Bloc 6 eligibility accepted (it is); the
batch health correction independently accepted *before* the real variant is
declared. Before acceptance: F9 and Gate F/G controls green; no provider contact
in tests; §18 human review.

---

## I20 — event-window coverage and scope-specific research readiness

**Frozen definition.** `bloc_07/05` §4 (eleven readiness states, scope-aware), §5
(the readiness contract: nine query fields, eleven response fields, "no global
`data_ready=true` flag"), §6 (per-research-family minimums), §7 (event-overlap
coverage; LF14 windows PRE-SHOCK/ABSORPTION/REORGANIZATION/PROPAGATION/CONTAINMENT;
"marked unavailable rather than imputed"), §8 (static horizons 1D/3D/7D/14D/30D/60D
and rolling 3D/7D/14D/30D), §9 (cross-provider overlap diagnostics), §12–§13
(promotion and demotion); `bloc_07/06` §2 B7-T21; `bloc_07/07` F18, F19; Gate I.

**Authorized paths**

```
quant-lab/src/crypto_sensor_fabric/backfill/readiness.py
quant-lab/config/crypto_sensor_fabric/backfill_readiness_policy.yaml
quant-lab/tests/crypto_sensor_fabric/backfill/test_readiness.py
quant-lab/tests/crypto_sensor_fabric/backfill/test_event_windows.py
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/event_windows_lf14.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/readiness_scope_queries.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/readiness_horizons.json
```

**Dependencies**

I17 (coverage cells), I18 (independent source counts), I19 (a shard's validated
state; readiness may not read a shard the chain has not evaluated). Read-only:
Bloc 6 batch assessment and dependency graph. Frozen: F18, F19; `bloc_07/05`
§4–§9, §12–§13.

**Synthetic implementation eligibility**

Yes for the state machine, contract and event-window accounting over fixtures.
The readiness **answer** produced in this mode must be labelled synthetic and may
not be published as a research-readiness claim.

**Real execution requirements**

Full Bloc 6 acceptance of the batch surfaces in §0.1 — in particular
`quality_status`, whose carrier condition is still open — plus real coverage, real
independence evidence, approved methodology, replay admission and custody
authorization. A real `RESEARCH_*` state may not be emitted from synthetic rows.

**Required fixtures**

| Fixture | Shape |
| --- | --- |
| `event_windows_lf14.json` | three events: one with all five mechanical windows covered, one missing PRE-SHOCK, one missing CONTAINMENT+PROPAGATION |
| `readiness_scope_queries.json` | four queries: BTC U0 2022 (redundant), rank-1000 alt U2 2022 (local only), unsupported sensor, and a synthetic-only query |
| `readiness_horizons.json` | fixed windows 1D/3D/7D/14D/30D/60D and rolling 3D/7D/14D/30D with coverage answers |

**Acceptance controls**

| Control | Assertion | T-group |
| --- | --- | --- |
| `test_event_missing_a_critical_window_is_unavailable_not_imputed` | missing PRE-SHOCK → `coverage_state` unavailable for that event; zero imputed rows | B7-T21 |
| `test_readiness_is_scope_aware` | the same sensor answers `RESEARCH_REDUNDANT` for BTC and `RESEARCH_LOCAL_ONLY` for the alt | `bloc_07/05` §4 |
| `test_no_global_data_ready_flag_exists` | the response has no `data_ready`; `ready` is per-scope and carries state + gaps | F18 |
| `test_readiness_query_and_response_field_sets_are_complete` | nine query fields and eleven response fields present | `bloc_07/05` §5 |
| `test_readiness_states_are_enum_total` | all eleven states reachable and distinct | `bloc_07/07` §10 |
| `test_static_and_rolling_horizons_are_queryable` | the ten horizons answer without changing the underlying typed coverage | `bloc_07/05` §8 |
| `test_demotion_is_generation_specific_and_leaves_prior_evidence` | demotion writes a new state; prior generation untouched | `bloc_07/05` §13 |
| `test_synthetic_readiness_cannot_claim_research_use` | synthetic input → readiness labelled synthetic, never `RESEARCH_*` | `bloc_07/05` §12 + empty admission set |
| `test_cross_provider_overlap_is_diagnostic_not_failure` | disagreement lowers confidence, never silently drops a provider | `bloc_07/05` §9 |

**Commit sequence**

One commit: `SENSOR-B7-I20  event-window coverage / research readiness` —
`backfill/readiness.py`, policy yaml, both test modules, three fixtures.

**Canonical budget**

No frozen number. Labelled **ESTIMATE**: 26–34 nodes (horizons and queries are
parametrized).

**Blocking gates**

Before start: I17/I18/I19 merged; batch health closure independently accepted
before the real variant. Before acceptance: F18/F19 and Gate I green, no imputation,
no global boolean, §18 human review.

---

## I21 — sensor-phase checkpoints

**Frozen definition.** `bloc_07/05` §3 (checkpoints L / O / F / T / B and the
minimum content of each), §10 (sentinel periods: 2021 high activity, 2022 stress,
2024 regime, 2026 recent, plus one quiet period), §11 (the nine-file
research-coverage evidence package), §12–§13 (promotion/demotion); `bloc_07/04`
§16 (historical truth report: nine questions); `bloc_07/06` §2 B7-T22; F20; Gates G
and H.

**Authorized paths**

```
quant-lab/src/crypto_sensor_fabric/backfill/checkpoints.py
quant-lab/config/crypto_sensor_fabric/backfill_checkpoint_policy.yaml
quant-lab/tests/crypto_sensor_fabric/backfill/test_sensor_phase_checkpoints.py
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/checkpoint_required_fields.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/sentinel_periods.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/schema_drift_pair.json   (shared with I16)
```

Generated evidence (not committed as market data, `bloc_07/05` §11): written under
`quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_07/<phase_run_id>/`.
Every such path is admitted exact-file, prospectively, before the run that writes
it; no directory prefix or glob is admissible.

**Dependencies**

I15 (gaps), I16 (revisions, schema drift), I17 (coverage), I18 (redundancy), I19
(validated shards), I20 (readiness). Frozen: `bloc_07/05` §3, §10–§13; F20; Gates G
and H.

**Synthetic implementation eligibility**

Yes for the report generator and its required-field enforcement, driven by fixture
coverage/redundancy/readiness answers. The report may not be published as a
sensor-phase checkpoint for real history until a real chain produced its inputs.

**Real execution requirements**

Real acquired, normalized and quality-evaluated rows for each provider/sensor/era
named; real redundancy evidence; approved methodology; replay and custody
authorization. This is the mechanism that asserts "this sensor family's history is
what we say it is", so it carries every real-data gate in matrix §2.

**Required fixtures**

| Fixture | Shape |
| --- | --- |
| `checkpoint_required_fields.json` | the per-family required field sets for L/O/F/T/B from `bloc_07/05` §3 |
| `sentinel_periods.json` | 2021 high-activity, 2022 stress, 2024 regime, 2026 recent, one quiet period, each with era bounds |
| `schema_drift_pair.json` | historical fixture with a changed schema, to prove versioned parsing or fail-closed | 

**Acceptance controls**

| Control | Assertion | T-group |
| --- | --- | --- |
| `test_sentinel_era_schema_drift_is_versioned_or_fails_closed` | changed schema either parses under its version or refuses the row; never silently coerces | B7-T22 |
| `test_each_sensor_family_checkpoint_carries_its_required_fields` | L/O/F/T/B field sets enforced exactly | `bloc_07/05` §3 |
| `test_sentinel_periods_are_all_present_and_distinct` | five periods present; no recent-only validation | `bloc_07/05` §10, F12 |
| `test_promotion_requires_all_nine_prerequisites` | each of §12's conditions individually blocks promotion | `bloc_07/05` §12 |
| `test_demotion_reasons_are_total_and_generation_specific` | each of §13's six reasons demotes only its generation | `bloc_07/05` §13 |
| `test_evidence_package_names_all_nine_outputs` | §11's nine files declared, with checksums, not raw market data | `bloc_07/05` §11 |
| `test_truth_report_answers_all_nine_questions` | requested / existed / acquired / normalized / redundancy / single-source / permanently unavailable / repairable / revisions | `bloc_07/04` §16, F20 |
| `test_checkpoint_refuses_synthetic_inputs_for_real_history` | synthetic inputs → checkpoint labelled synthetic and refused as sensor-phase evidence | empty admission set |

**Commit sequence**

One commit: `SENSOR-B7-I21  sensor-phase checkpoint reports` —
`backfill/checkpoints.py`, policy yaml, test module, two new fixtures.

**Canonical budget**

No frozen number. Labelled **ESTIMATE**: 20–26 nodes (five families × required
field sets are parametrized).

**Blocking gates**

Before start: I15–I20 merged. Before acceptance: F20 and Gates G/H green, sentinel
coverage proven, no synthetic checkpoint presented as real, §18 human review.

---

## Lane E exit conditions

1. Three commits, in order I19 → I20 → I21, unsquashed.
2. One quality reading: the chain calls the accepted classifier; no lane-local
   PASS/PARTIAL table.
3. Every readiness answer is scope-aware, enum-typed and carries its gaps and
   independence; no global `data_ready`.
4. Synthetic outputs are labelled synthetic end to end; `real_observation_authority`
   stays `False` and operator admission stays empty.
5. Real variants of I19–I21 remain blocked until the batch health surface is
   independently accepted and the six real-data gates in matrix §2 are satisfied.

**Actual next authorization.** An operator directive naming Bloc 7 implementation
scope. Nothing here authorizes provider contact, acquisition, admission, activation
or a readiness claim over real rows; `bloc_07/07` §18 `human_review_required = TRUE`
applies to all three checkpoints.
