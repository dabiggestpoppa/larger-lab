# Lane A — Planning and point-in-time universe (I01–I03)

**Status:** PREPARATORY EXECUTION PACKAGE. Nothing in this document authorizes
implementation, provider contact, acquisition, admission or activation.

**Frozen authority:** `4bb677f9e0266f4dc48405181696019f359ae49f`, seven books under
`quant-lab/research/crypto_foundry/sensor_fabric/bloc_07/`. Checkpoint ids, commit
subjects, states, eras, tiers and gates below are quoted from
`06_ACCEPTANCE_TESTS_AND_STAGED_IMPLEMENTATION_COMMITS.md` and
`07_BLOC_07_FREEZE_MANIFEST.md`.

**Tree state this lane writes into:** the accepted Bloc 6 candidate `7d75db25` has
**no** `src/crypto_sensor_fabric/backfill/` package and **no**
`tests/crypto_sensor_fabric/backfill/` directory. Every source and test path below
is new; nothing in `quality/`, `normalization/` (Bloc 5), `storage/`, `providers/`
or `config/` is modified by this lane.

**Budget calibration used in every `Canonical budget` field.** The books fix no
node counts. The measured reference in this repository is the accepted candidate's
canonical run `b7-health-closure-r1`: **5,954 collected nodes, 2,040.0 s** wall
clock, `workers=1`; the Bloc 6 quality subtree alone is **465 nodes**. Every number
below is an ESTIMATE derived from those measurements and the checkpoint's control
count, and is labelled as such.

**Two axes, never conflated** (independent R5 matrix §1):

| Axis | What it needs | Lane A status under this mission |
| --- | --- | --- |
| Synthetic implementation eligibility | Bloc 6 bounded acceptance (mechanisms exist) | I01–I03 are eligible |
| Real-data execution / acceptance | operator admission, real PIT evidence, provider authorisation, replay admission, custody | **not available**: `ADMITTED_GENERATION_DIGESTS` is empty and no provider is verified |

A commit that implements I01–I03 is *implementation-eligible*. A shard built from
it over real history is *not authorized*: every provider entry in
`config/crypto_sensor_fabric/provider_registry.yaml` is `status: CANDIDATE`,
`access_class: UNVERIFIED`, `historical_access_verified: false`.

**Prospective scope admission (mission §6).** I01 delivers
`src/crypto_sensor_fabric/backfill/scope.py` and
`tests/crypto_sensor_fabric/backfill/test_b7_scope_admission_controls.py` before
any other backfill file exists. Each later checkpoint adds its own exact paths to
that manifest in the same commit that adds the files, so Bloc 7 never discovers an
inherited scope conflict at the end. The manifest is exact-file equality (the
pattern proven by `quality/scope.py`), never a prefix or glob.

---

## I01 — Backfill models, enums and immutable plan versions

**Frozen:** book 06 §1 tree, §6 commit `SENSOR-B7-I01`; book 01 §4, §6, §7, §11,
§12; book 02 §2, §3, §13; book 07 F5, F6, F9, F18, §5, §6, §14.
**Obligations covered:** immutable plan versions; the frozen object set (sixteen
objects, book 01 §6); the frozen shard state machine and coverage/readiness
vocabularies as *types only*.

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/__init__.py
src/crypto_sensor_fabric/backfill/enums.py
src/crypto_sensor_fabric/backfill/models.py
src/crypto_sensor_fabric/backfill/plan_versions.py
src/crypto_sensor_fabric/backfill/scope.py
config/crypto_sensor_fabric/backfill_policy.yaml
config/crypto_sensor_fabric/schema_snapshots/BackfillPlan.schema.json
config/crypto_sensor_fabric/schema_snapshots/BackfillShard.schema.json
tests/crypto_sensor_fabric/backfill/__init__.py
tests/crypto_sensor_fabric/backfill/conftest.py
tests/crypto_sensor_fabric/backfill/test_b7_i01_enums.py
tests/crypto_sensor_fabric/backfill/test_b7_i01_models.py
tests/crypto_sensor_fabric/backfill/test_b7_i01_plan_versions.py
tests/crypto_sensor_fabric/backfill/test_b7_i01_scope_audit.py
tests/crypto_sensor_fabric/backfill/test_b7_scope_admission_controls.py
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i01_plan_models/docs/01_CONTROLS.md
```

**Dependencies**
nothing (root checkpoint). Frozen clauses: book 01 §6 object list; book 01
§7 shard states; book 01 §11 coverage states; book 01 §12 readiness tiers; book 02
§2 acquisition modes; book 02 §3 shard key; book 07 §2 eras, §5 modes, §6 states,
§10 readiness states. Reads (does not modify) `probes/enums.py::Granularity` and
`contracts/enums.py::SensorFamily`.

**Synthetic implementation eligibility**
YES. Models, enums and version semantics are pure data and pure functions: no
network, no provider, no clock, no filesystem beyond pytest `tmp_path`.

**Real execution requirements**
none. A plan version is not an acquisition.

**Required fixtures**
`tests/crypto_sensor_fabric/fixtures/backfill/plan_minimal.json` (one U0 BTC
liquidation shard key); `plan_two_eras.json` (E2 + E6 partitions);
`plan_released_v1.json` plus `plan_mutated_v1.json` (identical `plan_version`,
changed `end_at`, must be refused); `states_inventory.json` (every frozen state
name, to prove enum totality). All synthetic, fixed dates, fictional instruments.

**Acceptance controls**
| Control | Assertion |
| --- | --- |
| `test_b7_i01_enums::test_state_vocabulary_equals_freeze_manifest` | the eight progression states, twelve terminal states, thirteen coverage states and eleven readiness states are exactly book 07 §6/§3/§10 — no extra member, none missing |
| `test_b7_i01_enums::test_unknown_state_is_refused` | an undeclared state string raises rather than defaulting |
| `test_b7_i01_models::test_plan_object_set_is_complete` | each of the sixteen objects named in book 01 §6 exists with the frozen field names |
| `test_b7_i01_plan_versions::test_released_plan_version_is_immutable` | re-registering a released version with changed bytes raises `PlanVersionConflict`; the released bytes stay retrievable |
| `test_b7_i01_plan_versions::test_new_boundary_requires_new_plan_version` | changing any shard-key field under an existing version is refused (book 02 §3) |
| `test_b7_i01_models::test_plan_digest_covers_semantic_fields` | the plan digest changes for each semantic field and does **not** change for formatting-only re-serialization |
| `test_b7_i01_models::test_no_provider_import` | `backfill` does not import `crypto_sensor_fabric.providers` |
| `test_b7_scope_admission_controls::test_grant_equals_git_added` | the manifest's admitted set equals the Git-added set for this commit, exactly |
| `test_b7_scope_admission_controls::test_new_file_outside_grant_is_refused` | a module dropped into `backfill/` after the commit is refused |

**Commit sequence** (one commit, must not be squashed — book 06 §6, book 07 §14)
1. `SENSOR-B7-I01` — `enums.py`, `models.py`, `plan_versions.py`, `scope.py`,
   `config/…/backfill_policy.yaml`, the two schema snapshots, the four `I01` test
   modules, the admission controls, `docs/01_CONTROLS.md`.
   File set = the `Authorized paths` list exactly.

**Canonical budget**
ESTIMATE 45–60 nodes, < 5 s (calibration above). I01 adds no end-to-end test; it
must leave the full suite green, which costs the full suite (5,954 nodes,
~34 min) only when the operator asks for a canonical run.

**Blocking gates**
Before start: Bloc 6 carried condition `I16-06b/health` closed (book 06 §12 item 9
consumes quality judgement; a type-only lane does not, but the package must not
start while a material Bloc 6 contradiction is open). Before acceptance: the
admission controls green; no modification outside the grant; no provider import in
`backfill/`.

---

## I02 — PIT universe snapshot and lifecycle clipping

**Frozen:** book 01 §3, §4, §5, §8 (invariants 3, 4); book 02 §13 launch/delist
clipping, §14 split, `OPEN_PERIOD`; book 07 F3, F4, §3 tiers.
**Obligations covered:** PIT instrument lifecycle; historical eligibility
intervals; ragged coverage at the universe boundary.

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/universe.py
config/crypto_sensor_fabric/backfill_universe_policy.yaml
tests/crypto_sensor_fabric/backfill/test_b7_i02_pit_universe.py
tests/crypto_sensor_fabric/backfill/test_b7_i02_lifecycle_clipping.py
tests/crypto_sensor_fabric/backfill/test_b7_i02_not_expected.py
tests/crypto_sensor_fabric/backfill/test_b7_i02_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/lifecycle_sol_2023.json
tests/crypto_sensor_fabric/fixtures/backfill/lifecycle_btc_2019.json
tests/crypto_sensor_fabric/fixtures/backfill/universe_snapshot_pit.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i02_pit_universe/docs/01_CONTROLS.md
```
Both control files, both fixtures and the evidence doc are added to
`src/crypto_sensor_fabric/backfill/scope.py` in this commit.

**Dependencies**
`I01` (models, enums, plan versions). Read-only consumption of
`src/crypto_sensor_fabric/normalization/identity/` (Bloc 5 contract identity) and
`src/crypto_sensor_fabric/registry/provider_registry.py`. Frozen: book 01 §4
"never back-project the current symbol universe into prior years"; book 07 F4.

**Synthetic implementation eligibility**
YES. Universe snapshots are synthetic: a SOL-like perpetual launching 2023-01-01,
a BTC-like perpetual active from 2019, a delisted instrument, and a
`MID_TAIL_CONTROL`.

**Real execution requirements**
Real PIT evidence (exchange lifecycle records fetched at the time, not
reconstructed) and a verified provider capability are required before a *real*
universe snapshot may request history. Not available in this mission;
`synthetic=True` is recorded on every snapshot this build can produce.

**Required fixtures**
`universe_snapshot_pit.json` (per-date membership: 2020-06 has BTC only; 2023-01
adds SOL; 2024 removes the delisted contract); `lifecycle_sol_2023.json`
(`active_from=2023-01-01`, `active_to=null`); `lifecycle_btc_2019.json`; a
deliberately malformed lifecycle (`active_to < active_from`) that must raise.

**Acceptance controls**
| Control | Assertion |
| --- | --- |
| `test_b7_i02_pit_universe::test_no_current_universe_back_projection` | the 2020 snapshot contains no instrument whose `active_from` is later than the query date |
| `test_b7_i02_pit_universe::test_snapshot_membership_is_persisted_by_date` | two query dates return different membership and both are retrievable |
| `test_b7_i02_pit_universe::test_lifecycle_probe_requires_explicit_flag` | a request outside the known lifecycle is refused unless `probe_uncertain_lifecycle=True` (book 01 §8 invariant 3) |
| `test_b7_i02_lifecycle_clipping::test_shard_bound_is_clipped_to_active_from` | requested 2020-06 for the 2023 contract yields `start_at = 2023-01-01`, and the pre-launch segment is `NOT_EXPECTED` |
| `test_b7_i02_lifecycle_clipping::test_post_delist_segment_is_not_expected` | after `active_to` the state is `NOT_EXPECTED`, never `KNOWN_GAP` |
| `test_b7_i02_lifecycle_clipping::test_inverted_lifecycle_is_refused` | malformed lifecycle raises |
| `test_b7_i02_not_expected::test_pre_launch_is_not_counted_as_gap` | a coverage cell over the pre-launch era reports `expected_intervals = 0` |
| `test_b7_i02_scope_audit::test_only_granted_paths_changed` | the commit's Git delta equals the manifest delta |

**Commit sequence**
1. `SENSOR-B7-I02` — `universe.py`, `backfill_universe_policy.yaml`, the three
   control modules, the scope audit, the three fixtures, `docs/01_CONTROLS.md`,
   and the `scope.py` entries.

**Canonical budget**
ESTIMATE 30–45 nodes, < 5 s.

**Blocking gates**
Before start: `I01` accepted. Before acceptance: controls green; no real lifecycle
data committed (fixtures synthetic only); `NOT_EXPECTED` proven distinct from gaps
(book 07 F3, book 06 B7-T03).

---

## I03 — Deterministic shard planner, split and merge rules

**Frozen:** book 02 §3 (shard key), §4 (sizing by sensor), §13 (calendar and
launch boundaries, `OPEN_PERIOD`), §14 (split), §15 (merge); book 01 §4, §6, §9;
book 07 F5, F8; book 06 B7-T01, Gate A.
**Obligations covered:** deterministic shard identities; ragged coverage as a
planner output; sensor-priority acquisition order.

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/shards.py
src/crypto_sensor_fabric/backfill/planner.py
config/crypto_sensor_fabric/backfill_shard_policy.yaml
tests/crypto_sensor_fabric/backfill/test_b7_i03_shard_identity.py
tests/crypto_sensor_fabric/backfill/test_b7_i03_split_merge.py
tests/crypto_sensor_fabric/backfill/test_b7_i03_open_period.py
tests/crypto_sensor_fabric/backfill/test_b7_i03_sensor_priority.py
tests/crypto_sensor_fabric/backfill/test_b7_i03_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/shard_plan_u0_2022.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i03_shard_planner/docs/01_CONTROLS.md
```

**Dependencies**
`I01`, `I02`. Read-only: `probes/planner.py` (`plan_probe_matrix`) for era/window
conventions and `config/crypto_sensor_fabric/historical_checkpoints.yaml` for the
frozen checkpoint dates. Frozen: book 02 §3 hash inputs and their order; book 01
§9 PHASE A–D ordering.

**Synthetic implementation eligibility**
YES. The planner is deterministic pure code over synthetic universe snapshots.

**Real execution requirements**
none for the planner. A *real* shard set additionally needs provider authorisation
per provider (matrix §2, `I03` row: provider authorisation and real PIT evidence
required) — not available here.

**Required fixtures**
`shard_plan_u0_2022.json`: expected keys for two instruments × two sensors ×
twelve months; a re-serialized copy of the same plan (whitespace and key order
changed) that must produce identical shard ids; a plan with one instrument whose
launch clips half of a month (`OPEN_PERIOD` boundary); a plan where a monthly shard
must split into two halves.

**Acceptance controls**
| Control | Assertion |
| --- | --- |
| `test_b7_i03_shard_identity::test_same_inputs_same_ids` | B7-T01: two runs, and a re-serialized plan, produce identical ids in identical order |
| `test_b7_i03_shard_identity::test_id_inputs_are_the_frozen_set` | changing any one of plan version, provider, venue, sensor, contract, granularity, mode, start, end changes the id |
| `test_b7_i03_shard_identity::test_calendar_boundaries_are_half_open` | day/month shards are `[00:00Z, next boundary)` and adjacent shards tile without overlap or hole (book 02 §13) |
| `test_b7_i03_split_merge::test_split_is_deterministic_halves` | a split of a month yields two equal temporal halves, stable across runs, with `parent_shard_id` retained |
| `test_b7_i03_split_merge::test_merge_is_non_destructive` | merging is logical only: every child acquisition id survives |
| `test_b7_i03_open_period::test_current_partial_month_is_open_period` | the in-progress month is `OPEN_PERIOD`, never `COMPLETE` |
| `test_b7_i03_sensor_priority::test_phase_order_is_liquidations_oi_funding` | planned order matches book 01 §9 PHASE A before B before C before D |
| `test_b7_i03_scope_audit::test_only_granted_paths_changed` | Git delta equals manifest delta |

**Commit sequence**
1. `SENSOR-B7-I03` — `shards.py`, `planner.py`, shard policy config, four control
   modules, scope audit, fixture, evidence doc, manifest entries.

**Canonical budget**
ESTIMATE 35–50 nodes, < 5 s.

**Blocking gates**
Before start: `I02` accepted. Before acceptance: B7-T01, B7-T02, B7-T03 green;
Gate A ("identical plan inputs produce identical shards") demonstrated by the
re-serialization control; no shard may exist without an `OPEN_PERIOD` or closed
boundary decision.

---

## Lane A exit conditions

1. `I01`–`I03` committed as three unsquashed commits with their own scope entries.
2. `tests/crypto_sensor_fabric/backfill/` green locally and the full suite green on
   request.
3. Every plan input that could change shard identity is versioned, so no later
   checkpoint can silently redefine an existing shard.
4. No provider was contacted, no capability was marked verified, and the provider
   registry is byte-unchanged.
