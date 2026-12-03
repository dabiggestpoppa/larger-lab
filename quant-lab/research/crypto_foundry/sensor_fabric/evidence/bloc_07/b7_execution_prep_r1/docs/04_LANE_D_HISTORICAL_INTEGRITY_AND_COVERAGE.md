# Lane D — historical integrity and coverage (I15–I18)

Mission `SENSOR-B6-FINAL-HEALTH-CLOSURE-B7-PREPARATION-R1`, directive
`AUTHORIZE_B6_BOUNDED_HEALTH_CORRECTION_AND_B7_EXECUTION_PREPARATION`.
**Preparation only. This document authorizes no code, no provider contact and no
acquisition.**

## 0. How to read this lane

Frozen contract (planning authority `4bb677f9e`, read in full for this lane):
`bloc_07/01` §4, §6, §7, §8, §11, §12, §14; `bloc_07/02` §3, §4, §13–§16;
`bloc_07/04` §1–§16; `bloc_07/06` §1–§4, §6, §8 Gate E/H, §9, §10;
`bloc_07/07` F3, F7, F11–F14, F17, F20, §6, §9, §18.
Independent transition matrix (`b6_final_independent_closure_r5/docs/05`) is used
as **input**: it classifies I15–I18 as implementation-eligible under the bounded
Bloc 6 acceptance with synthetic rows and no provider contact.

Two different gates are never merged:

| Gate | What it decides | State for Lane D |
| --- | --- | --- |
| **Preparatory / synthetic implementation eligibility** | May the staged commit be written and tested offline with synthetic fixtures, no provider, no credential, no network? | eligible for I15–I18, subject to an explicit Bloc 7 implementation authorization that this mission does **not** grant |
| **Actual execution authorization** | May a shard be acquired from a provider, admitted, and used to support a historical research claim? | **not granted by anything here**; needs provider authorization, real PIT evidence, replay admission, custody authorization (matrix §2) |

Every checkpoint below carries both answers. `bloc_07/07` §18
(`human_review_required = TRUE`) applies to all four.

Shared, non-negotiable implementation rules for this lane:

* Bloc 4 raw evidence is immutable; nothing here rewrites a prior blob
  (`bloc_07/04` §8, `bloc_07/07` F13).
* No state in `bloc_07/04` §1 is ever collapsed to `0`, `false` or "missing"
  (`bloc_07/04` §1, F3).
* Provider fallback never repairs a venue gap (`bloc_07/07` F11).
* Aggregators/community archives never enter the strict source count
  (`bloc_07/07` F14).
* Scope admission is **prospective**: every new source, config, test, fixture and
  evidence path in this lane must be named exactly (one path per entry, no prefix
  and no glob) in the Bloc 7 scope manifest before the commit that adds it. That
  manifest and its admission controls are a Lane-A/I01 deliverable; this document
  only states the obligation for I15–I18.

New shared directories this lane assumes (created once, in I01, not here):

```
quant-lab/src/crypto_sensor_fabric/backfill/
quant-lab/tests/crypto_sensor_fabric/backfill/
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/
quant-lab/config/crypto_sensor_fabric/           (existing)
```

The module list is `bloc_07/06` §1, stated there as a *suggested* structure. I15,
I16 and I17 land on named files from that list. I18 adds one file
(`backfill/redundancy.py`) that the suggested tree does not contain; the
justification is `bloc_07/04` §12, which freezes an independent redundancy matrix
with its own fields and its own independence rule, and the additive file is called
out here so it cannot appear as an unreviewed deviation.

---

## I15 — typed gap detection and the gap-ticket registry

**Frozen definition.** `bloc_07/04` §2 (G0–G4 taxonomy), §3 (expectation derives
gap; pre-launch is `NOT_EXPECTED`), §4 (`VALID_ZERO` vs `PROVIDER_EMPTY_CONFIRMED`
vs `SUSPICIOUS_EMPTY`), §5 (`BackfillGapTicket` + statuses), §6 (repair preference
order), §14 (stop rules and `TERMINAL_GAP_REASON`); `bloc_07/07` F3, F11, F12.

**Authorized paths**

```
quant-lab/src/crypto_sensor_fabric/backfill/gap_registry.py
quant-lab/config/crypto_sensor_fabric/backfill_gap_policy.yaml
quant-lab/tests/crypto_sensor_fabric/backfill/test_gap_registry.py
quant-lab/tests/crypto_sensor_fabric/backfill/test_gap_detection.py
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/gap_fixed_cadence_window.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/gap_event_stream_quiet_window.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/gap_provider_empty_response.json
```

`BackfillGapTicket` and its status enum are declared in
`backfill/models.py` (I01, `bloc_07/01` §6) — I15 adds no second model file and
must not restate the enum.

**Dependencies**

I01 (`backfill/models.py`: ticket, gap class, status, terminal reason), I02
(lifecycle → `NOT_EXPECTED`), I03 (shard boundaries), I04 (deferment reasons
`RATE_DEFERRED` / `DISK_DEFERRED` are ticket outcomes, not gaps).
Frozen: `bloc_07/04` §2–§6, §14; F3, F12.

**Synthetic implementation eligibility**

Yes. Classification runs over fixture rows and lifecycle metadata only: no
provider, no credential, no wall clock, no filesystem outside the fixture tree.
The ticket store is exercised through a temporary directory created by the test.

**Real execution requirements**

`none` to implement and test. To *close* a real ticket, three things this mission
does not grant are required: real provider boundary evidence (to separate G0 from
G1), real `PROVIDER_EMPTY_CONFIRMED` evidence (F12), and provider authorization
for the endpoints involved. No ticket may be resolved on synthetic evidence.

**Required fixtures**

| Fixture | Shape |
| --- | --- |
| `gap_fixed_cadence_window.json` | OI/funding 5-minute expectation, 12 observed intervals, one interior interval absent, cadence and tolerance explicit |
| `gap_event_stream_quiet_window.json` | liquidation event window with zero events **and** a heartbeat/source-continuity record present |
| `gap_provider_empty_response.json` | provider-empty envelope with its declared semantics, plus the expected/`NOT_EXPECTED` boundary metadata |

**Acceptance controls**

| Control | Assertion | T-group |
| --- | --- | --- |
| `test_fixed_cadence_missing_interval_becomes_known_gap` | absent interior interval → `KNOWN_GAP` ticket with `gap_class` and expected/observed intervals | B7-T15 |
| `test_event_absence_with_continuity_is_valid_zero_not_gap` | zero events + continuity → `VALID_ZERO`; no ticket | B7-T16 |
| `test_provider_empty_is_typed_three_ways` | `VALID_ZERO`, `PROVIDER_EMPTY_CONFIRMED`, `SUSPICIOUS_EMPTY` are distinct; only the last opens investigation | `bloc_07/04` §4 |
| `test_pre_launch_and_post_delist_are_not_expected_not_gap` | lifecycle clipping → `NOT_EXPECTED`; ticket count 0 | B7-T03 (shared with I02) |
| `test_ticket_status_and_terminal_reason_are_total` | every status reachable; terminal stop writes `TERMINAL_GAP_REASON` | `bloc_07/04` §5, §14 |
| `test_repair_preference_order_is_enforced` | retry → provider-native alternate → archive/API counterpart → confirm unavailable → stop | `bloc_07/04` §6 |
| `test_another_provider_does_not_close_a_venue_gap` | canonical coverage improves, venue ticket stays open | F11 / B7-T06 |

**Commit sequence**

One commit, no squash (`bloc_07/06` §6, `bloc_07/07` §14):
`SENSOR-B7-I15  gap detection / gap ticket registry` —
`backfill/gap_registry.py`, `config/.../backfill_gap_policy.yaml`,
`test_gap_registry.py`, `test_gap_detection.py`, the three fixtures, and the
additive `models.py` slice from I01 if any field was deferred there.

**Canonical budget**

`bloc_07/06` freezes no node count and no wall-clock budget for any checkpoint.
Labelled **ESTIMATE**: 18–24 collected nodes for the two modules (seven named
controls, two of them parametrized over fixture rows), well inside one serial
partition. Treat the estimate as planning input, never as an acceptance figure.

**Blocking gates**

Before start: I01/I02/I03 merged; Bloc 6 quality mechanisms accepted (bounded
acceptance, `R5B-01`…`R5B-07`); the Bloc 7 scope manifest exists and names every
path above. Before acceptance: no typed state coerced to `0`/`false`
(`bloc_07/04` §1), terminal reasons recorded, F11/F12 controls green, no provider
contact, `human_review_required = TRUE`.

---

## I16 — non-destructive source revisions and archive/API reconciliation

**Frozen definition.** `bloc_07/04` §7 (overlap verdicts `MATCH` …
`SOURCE_CONFLICT`), §8 (old blob retained, new blob appended, revision ticket, new
T1 generation only if required), §9 (severity `R0`–`R4`; `R3`/`R4` require review
before replacing a canonical T1 generation); `bloc_07/07` F13, F7;
`bloc_07/02` §7 (Binance monthly/daily archives, hard-ID dedupe), §15 (no
destructive merge at T0A).

**Authorized paths**

```
quant-lab/src/crypto_sensor_fabric/backfill/revision_registry.py
quant-lab/config/crypto_sensor_fabric/backfill_revision_policy.yaml
quant-lab/tests/crypto_sensor_fabric/backfill/test_revision_registry.py
quant-lab/tests/crypto_sensor_fabric/backfill/test_archive_api_reconciliation.py
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/revision_pair_bytes.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/archive_api_overlap_hard_ids.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/schema_drift_pair.json
```

**Dependencies**

I01 (ticket model), I15 (a revision is not a gap; the two registries cross-reference
but never share a status enum), I17 (revision count is a coverage field).
Read-only, not modified: Bloc 4 raw store, Bloc 5 `SourceRevision` and T1
generation mechanisms. Frozen: `bloc_07/04` §7–§9; F13, F7.

**Synthetic implementation eligibility**

Yes. Both fixtures are byte pairs; reconciliation compares synthetic blobs and
hard event ids offline.

**Real execution requirements**

Real acquisition to obtain the second byte set, and — for `R3`/`R4` — replay
admission before a canonical T1 generation may be replaced (`bloc_07/04` §9) plus
custody authorization to retain the superseded bytes. None of that is granted.

**Required fixtures**

| Fixture | Shape |
| --- | --- |
| `revision_pair_bytes.json` | same source boundary, two blobs differing by one value; both digests and first-seen timestamps |
| `archive_api_overlap_hard_ids.json` | monthly archive + daily REST overlap with three hard ids duplicated and one value revised |
| `schema_drift_pair.json` | same endpoint, two schema versions with a renamed field and a unit change |

**Acceptance controls**

| Control | Assertion | T-group |
| --- | --- | --- |
| `test_new_bytes_create_revision_ticket_and_retain_old_blob` | old digest still readable; new ticket `OPEN`; no rewrite | B7-T14 |
| `test_overlap_verdicts_are_total_and_distinct` | `MATCH` / `NORMALIZABLE_MATCH` / `REVISION_DETECTED` / `SEMANTIC_DIFFERENCE` / `SOURCE_CONFLICT` all reachable | `bloc_07/04` §7 |
| `test_hard_id_duplicates_are_not_doubled` | archive+API overlap yields one T1 row per hard id | B7-T17 |
| `test_semantic_conflict_is_not_silently_preferred` | disagreement produces conflict/revision evidence, never a silent winner | B7-T18 |
| `test_r3_r4_require_review_before_canonical_replacement` | `R3`/`R4` ticket blocks replacement until `review_status` set | `bloc_07/04` §9 |
| `test_revision_severity_classification_is_total` | `R0`–`R4` assigned deterministically from the diff | `bloc_07/04` §9 |

**Commit sequence**

One commit: `SENSOR-B7-I16  source revisions / archive-API reconciliation` —
`backfill/revision_registry.py`, policy yaml, both test modules, three fixtures.

**Canonical budget**

No frozen number. Labelled **ESTIMATE**: 20–26 nodes.

**Blocking gates**

Before start: I15 merged; Bloc 4/5 byte immutability and `SourceRevision`
mechanisms accepted and unchanged. Before acceptance: old blob provably retained,
no destructive merge, `R3`/`R4` review gate enforced, no provider contact,
§18 human review.

---

## I17 — typed coverage matrix and exact coverage accounting

**Frozen definition.** `bloc_07/04` §10 (the 16 coverage-cell fields), §11 (a ratio
may be computed only where expected cadence is defensible; event streams need
occupancy-caveat handling and a versioned sensor-specific methodology), §13
(heatmaps are convenience; typed state is authoritative); `bloc_07/07` F3, F18;
`bloc_07/01` §11 (never a binary has-data table).

**Authorized paths**

```
quant-lab/src/crypto_sensor_fabric/backfill/coverage.py
quant-lab/config/crypto_sensor_fabric/backfill_coverage_policy.yaml
quant-lab/tests/crypto_sensor_fabric/backfill/test_coverage_matrix.py
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/coverage_cells_ragged.json
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/coverage_event_stream_occupancy.json
```

`backfill_coverage_policy.yaml` carries `coverage_methodology_version` and the
per-sensor-class ratio admissibility table; `bloc_07/04` §11 requires the
methodology to be versioned, so the version is a policy field, not a constant in
code.

**Dependencies**

I02 (lifecycle → `NOT_EXPECTED`), I03 (period/granularity identity), I15 (gap
counts, largest gap), I16 (`revision_count`). Frozen: `bloc_07/04` §10–§11, §13;
F3, F18.

**Synthetic implementation eligibility**

Yes. Cell construction is pure data transformation over fixture rows.

**Real execution requirements**

Real ragged history and real PIT lifecycle evidence to publish a real matrix
(`bloc_07/07` F3; matrix §2). Synthetic cells may never be presented as provider
coverage.

**Required fixtures**

| Fixture | Shape |
| --- | --- |
| `coverage_cells_ragged.json` | four cells: complete, partial, known-gap, `HISTORY_UNAVAILABLE`; one pre-launch period that must stay `NOT_EXPECTED` |
| `coverage_event_stream_occupancy.json` | event-stream cell with quiet sub-intervals and a proven continuity record |

**Acceptance controls**

| Control | Assertion | T-group |
| --- | --- | --- |
| `test_ragged_states_survive_without_rectangle` | all four states present; no padding row invented | B7-T25 |
| `test_every_cell_carries_all_sixteen_fields` | §10 field set complete, `expected_intervals` never hidden | `bloc_07/04` §10 |
| `test_ratio_only_where_cadence_defensible` | fixed-cadence cell gets a ratio; event-stream cell gets occupancy with the caveat and no bare ratio | `bloc_07/04` §11 |
| `test_not_expected_is_not_a_gap_and_not_a_zero` | pre-launch cell excluded from gap count and from ratio denominator | F3 / B7-T03 |
| `test_heatmap_labels_are_derived_from_typed_state` | every displayed colour maps back to one typed state | `bloc_07/04` §13 |
| `test_coverage_methodology_version_is_required` | missing version raises | `bloc_07/04` §11 |

**Commit sequence**

One commit: `SENSOR-B7-I17  coverage matrix / typed ragged states` —
`backfill/coverage.py`, policy yaml, test module, two fixtures.

**Canonical budget**

No frozen number. Labelled **ESTIMATE**: 22–30 nodes (the field-set control is
parametrized over cells).

**Blocking gates**

Before start: I15/I16 merged. Before acceptance: F3 coercion control green, no
ratio without defensible cadence, methodology version recorded, §18 human review.

---

## I18 — independence-aware historical redundancy

**Frozen definition.** `bloc_07/04` §12 (`raw_sources`, `independent_sources`,
`venues`, `first_party_sources`, `corroboration_sources`, `quality_mode`,
`coverage_state`; "do not inflate quorum from aggregators/community archives"),
§15 (no proxy laundering), §16 (truth report names single-source evidence);
`bloc_07/07` F14, F20; `bloc_07/02` §11 (Coinalyze dependency graph), §12
(Bitfinex community archive is `COMMUNITY_RECONSTRUCTED`, never first-party).

**Authorized paths**

```
quant-lab/src/crypto_sensor_fabric/backfill/redundancy.py
quant-lab/config/crypto_sensor_fabric/backfill_redundancy_policy.yaml
quant-lab/tests/crypto_sensor_fabric/backfill/test_redundancy_matrix.py
quant-lab/tests/crypto_sensor_fabric/backfill/fixtures/aggregator_dependency_graph.json
```

Read-only inputs: `config/crypto_sensor_fabric/source_dependencies.yaml` and the
accepted Bloc 6 dependency-graph mechanism. This lane does not modify either.

**Dependencies**

I17 (coverage state per cell), Bloc 6 dependency graph (accepted). Frozen:
`bloc_07/04` §12, §15; F14, F20.

**Synthetic implementation eligibility**

Yes: the matrix is computed from fixture source sets plus the existing dependency
graph.

**Real execution requirements**

Real provider evidence and a *resolved* dependency graph to claim real
independence (matrix §2, F14). An unresolved dependency must reduce the strict
count, never raise it.

**Required fixtures**

| Fixture | Shape |
| --- | --- |
| `aggregator_dependency_graph.json` | BTC OI 2022 with two first-party venues, one aggregator whose composition is known, one community archive whose composition is unknown |

**Acceptance controls**

| Control | Assertion | T-group |
| --- | --- | --- |
| `test_aggregator_does_not_increase_strict_quorum` | strict count = first-party independent sources only | B7-T19 |
| `test_unresolved_dependency_is_not_counted` | unknown composition → 0 independent contribution, labelled unknown | F14 / `bloc_07/02` §11 |
| `test_community_archive_is_corroboration_only` | Bitfinex-class source appears in `corroboration_sources` only | `bloc_07/02` §12 |
| `test_matrix_fields_are_complete_and_typed` | all seven §12 fields present, none inferred | `bloc_07/04` §12 |
| `test_no_proxy_laundering` | price/volume substitutes are refused as repaired evidence | `bloc_07/04` §15 |

**Commit sequence**

One commit: `SENSOR-B7-I18  historical redundancy / independence report` —
`backfill/redundancy.py` (additive to the suggested tree; see §0),
`config/.../backfill_redundancy_policy.yaml`, test module, fixture.

**Canonical budget**

No frozen number. Labelled **ESTIMATE**: 16–22 nodes.

**Blocking gates**

Before start: I17 merged; Bloc 6 dependency graph accepted and read-only. Before
acceptance: F14 control green, community/aggregator classes provably separated,
no zero-fill or proxy substitution, §18 human review.

---

## Lane D exit conditions

1. Four commits, in order I15 → I16 → I17 → I18, unsquashed.
2. Every frozen state set (`bloc_07/04` §1, §5, §7, §9) implemented as a total,
   enumerated mapping — no free strings and no `bool` substitutes.
3. No provider, credential, network or wall-clock dependency in any test
   (`bloc_07/06` §4).
4. Every new path named exactly in the Bloc 7 scope manifest before its commit.
5. No claim over real rows: synthetic authority only, `real_observation_authority`
   remains `False`, operator admission stays empty.

**Actual next authorization.** Only an operator directive that names Bloc 7
implementation and its scope roots may start I15–I18. This package is planning
evidence; matrix §5 and `bloc_07/07` §18 still have to be satisfied on their own
terms.
