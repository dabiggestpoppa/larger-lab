# Lane C — Provider-specific backfill policies (I07–I14)

**Status:** PREPARATORY EXECUTION PACKAGE. **No provider request is authorized in
this mission.** These are policy modules and synthetic controls only.

**Frozen authority:** `4bb677f9e0266f4dc48405181696019f359ae49f`:
`bloc_07/02_PROVIDER_BACKFILL_PLAYBOOKS_AND_SHARDING.md` §5–§12,
`bloc_07/06_…` §1, §2, §4, §6, `bloc_07/07_…` §4, §5, §14, and the inherited
capability restrictions of `bloc_02/02_PROVIDER_PROBE_PLAYBOOK.md` §5–§12 plus
`bloc_02/06_BLOC_02_FREEZE_MANIFEST.md` F2.8 (historical boundary is verified, not
assumed) and its claim-evidence ladder
`E0 CLAIM_ONLY < E1 DOC_CONTRACT_VERIFIED < E2 LIVE_RECENT_VERIFIED <
E3 HISTORICAL_CHECKPOINT_VERIFIED < E4 MULTI_ERA_VERIFIED < E5
REPRODUCIBLE_COVERAGE_VERIFIED`.

## 0. The inherited restriction that governs this whole lane

`config/crypto_sensor_fabric/provider_registry.yaml` declares **all eight**
providers as:

```
status: CANDIDATE
access_class: UNVERIFIED
historical_access_claimed: true
historical_access_verified: false
```

and every capability entry is `verified: false`. The registry's own header states
that a `claimed` capability is a planning claim only. `bloc_02/02` §19 closes with
`implementation_authorized = FALSE`. Therefore, in Bloc 7:

* a policy may be written against a **claimed** capability, but must not treat it
  as verified;
* the correct default for a claimed-but-unverified capability is `UNSUPPORTED` /
  `HISTORY_UNAVAILABLE` with `capability_verified=false` recorded, never an
  optimistic shard;
* `I07`–`I14` do **not** modify the registry, `provider_semantics/approval_manifest.json`,
  `live_probe_contracts.yaml` or `provider_probe_endpoints.yaml`. Verification is
  Bloc 2's authority and this mission grants none of it.

### 0.1 Bloc 3 adapter availability, measured in the accepted tree

| Provider | Adapter modules present | Consequence for the Bloc 7 policy |
| --- | --- | --- |
| Kraken | `adapter.py`, `requests.py`, `parsers.py`, `capabilities.py`, `errors.py`, `probe.py`; `tests/…/providers/kraken/` | policy may bind to the existing request builder |
| Gate | same set; `tests/…/providers/gate/` | same |
| OKX | same set; `tests/…/providers/okx/` | same |
| Deribit | same set; `tests/…/providers/deribit/` | same |
| Binance | `probe.py` only | **no acquisition adapter**: policy is written against the declared acquisition port and its real path is blocked on a Bloc 3 adapter |
| Bybit | `probe.py` only (archive characterisation) | same |
| Coinalyze | `probe.py` only | same |
| Bitfinex archive | `probe.py` only | same |

A "declared acquisition port" is the Bloc 7 side of the boundary: the policy
returns a `BackfillAcquisitionRequest` and the orchestrator hands it to whichever
adapter exists. Writing a policy for a provider whose adapter is absent is
**implementation-eligible** (policy + synthetic port) but its **real execution is
blocked twice**: no adapter, and no provider authorisation.

## 0.2 Shared paths and shared controls for every provider checkpoint

Every provider checkpoint creates exactly:
```
src/crypto_sensor_fabric/backfill/providers/__init__.py
src/crypto_sensor_fabric/backfill/providers/<provider>.py
config/crypto_sensor_fabric/backfill_provider_policies.yaml   (one section, added in place)
config/crypto_sensor_fabric/schema_snapshots/BackfillProviderPolicy.schema.json  (I07 only)
tests/crypto_sensor_fabric/backfill/test_b7_iNN_<provider>_policy.py
tests/crypto_sensor_fabric/backfill/test_b7_iNN_<provider>_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/<provider>_*.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_iNN_<provider>/docs/01_CONTROLS.md
```
Each commit adds its own paths to `src/crypto_sensor_fabric/backfill/scope.py`.
`backfill_provider_policies.yaml` and the schema snapshot are created once in `I07`
and extended in place by `I08`–`I14`; the scope audit for each checkpoint asserts
the *delta*, not the whole file, so in-place extension is admitted prospectively
and visibly.

Every provider checkpoint reuses these three controls, asserted against its own
policy, in addition to the provider-specific ones below:

| Shared control | Assertion |
| --- | --- |
| `test_b7_iNN_<provider>_policy::test_unverified_capability_fails_closed` | with the registry entry unchanged (`verified: false`), a shard for that provider/sensor resolves to `HISTORY_UNAVAILABLE` or `UNSUPPORTED`, never to `READY` |
| `…::test_no_network_import` | the policy module imports no transport (`requests`, `httpx`, `urllib`, socket) and constructs no URL string |
| `…::test_policy_is_declarative` | the module exposes a frozen policy object with the fields the orchestrator reads; it performs no I/O |

---

## I07 — Kraken Futures backfill policy

**Frozen:** book 02 §5 (roles, preference order, special checks, per-metric
absence), §13; book 07 §4; `bloc_02/02` §5 (XBT/BTC identity, per-analytics
history, `since/to` semantics, precomputed methodology opacity).

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/providers/__init__.py
src/crypto_sensor_fabric/backfill/providers/kraken.py
config/crypto_sensor_fabric/backfill_provider_policies.yaml
config/crypto_sensor_fabric/schema_snapshots/BackfillProviderPolicy.schema.json
tests/crypto_sensor_fabric/backfill/test_b7_i07_kraken_policy.py
tests/crypto_sensor_fabric/backfill/test_b7_i07_kraken_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/kraken_analytics_families.json
tests/crypto_sensor_fabric/fixtures/backfill/kraken_xbt_btc_identity.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i07_kraken/docs/01_CONTROLS.md
```

**Dependencies** `I06` (state machine/orchestrator port). Read-only:
`providers/kraken/{requests,capabilities,parsers}.py`,
`config/crypto_sensor_fabric/provider_registry.yaml` §KRAKEN_FUTURES. Frozen:
book 02 §5 preference order (verified analytics endpoint → native time windows →
smallest request count).

**Synthetic implementation eligibility** YES — policy object plus synthetic port
stub; the existing `KrakenAnalyticsRequestBuilder` is exercised read-only through a
fake transport.

**Real execution requirements** Kraken provider authorisation (matrix §2 `I07` row)
and `historical_access_verified: true` per analytics family; F15 free-only
evidence. None is available.

**Required fixtures** `kraken_analytics_families.json` (six analytics families ×
three eras, each with its own `earliest_verified_history: null`);
`kraken_xbt_btc_identity.json` (the same contract spelled `XBTUSD` and `BTCUSD`
across eras, which must map to one contract identity or be refused).

**Acceptance controls** (in addition to §0.2)
| Control | Assertion |
| --- | --- |
| `test_b7_i07_kraken_policy::test_metric_history_is_per_metric` | an absent analytics family yields `HISTORY_UNAVAILABLE` for that family only; sibling families keep their own state (book 02 §5) |
| `test_b7_i07_kraken_policy::test_xbt_btc_identity_is_one_contract_or_refused` | alias mapping resolves to one `contract_instance_id`, or the shard is refused, never two identities |
| `test_b7_i07_kraken_policy::test_precomputed_analytics_are_not_raw_books` | a Kraken liquidity metric can never be declared `MECHANICAL_BOOK_SNAPSHOT` |
| `test_b7_i07_kraken_policy::test_interval_field_is_declared` | the policy must name whether a metric's timestamp is interval start or end; a policy with `None` is refused |

**Commit sequence** `SENSOR-B7-I07` — provider package init, `kraken.py`, the two
config files (created here), one control module, scope audit, two fixtures,
evidence doc, manifest entries.

**Canonical budget** ESTIMATE 30–40 nodes, < 5 s.

**Blocking gates** Before start `I06` accepted. Before acceptance: book 02 §5
per-metric absence and XBT/BTC handling demonstrated; no capability marked
verified; registry byte-unchanged.

---

## I08 — Gate Futures backfill policy

**Frozen:** book 02 §6 (contract statistics, long/short semantics, USD fields,
interval boundaries, migrations); book 07 §4; `bloc_02/02` §6.

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/providers/gate.py
tests/crypto_sensor_fabric/backfill/test_b7_i08_gate_policy.py
tests/crypto_sensor_fabric/backfill/test_b7_i08_gate_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/gate_contract_stats_windows.json
tests/crypto_sensor_fabric/fixtures/backfill/gate_long_short_fields.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i08_gate/docs/01_CONTROLS.md
```
(plus the shared in-place entries in `backfill_provider_policies.yaml` and the
scope manifest)

**Dependencies** `I07` (provider policy contract, schema snapshot). Read-only:
`providers/gate/{requests,capabilities,parsers}.py`. Frozen: book 02 §6.

**Synthetic implementation eligibility** YES.

**Real execution requirements** Gate provider authorisation and verified
`contract_stats` history depth; F15 evidence. None available.

**Required fixtures** `gate_contract_stats_windows.json` (1h interval only, three
eras, a deep-history window that must be refused when the declared retention is
shorter); `gate_long_short_fields.json` (long/short liquidation size, base vs USD
fields, missing multiplier metadata).

**Acceptance controls** (in addition to §0.2)
| Control | Assertion |
| --- | --- |
| `test_b7_i08_gate_policy::test_only_evidence_backed_interval_is_planned` | `contract_stats` shards plan only `1h`; any other granularity is refused before acquisition (`_CONTRACT_STATS_INTERVAL_BY_GRANULARITY` in `providers/gate/requests.py` has exactly one entry) |
| `test_b7_i08_gate_policy::test_funding_is_record_surface` | funding plans carry no bar interval and are not resampled (book 02 §6; `_validate_funding_granularity`) |
| `test_b7_i08_gate_policy::test_contract_quantity_without_multiplier_is_unresolved` | a contract-denominated field without multiplier metadata yields `quantity_semantics: UNRESOLVED`, never a silent USD value |
| `test_b7_i08_gate_policy::test_migration_splits_shard` | a contract migration inside a window forces a split, not a merged series |

**Commit sequence** `SENSOR-B7-I08` — `gate.py`, one control module, scope audit,
two fixtures, evidence doc, manifest + YAML section.

**Canonical budget** ESTIMATE 25–35 nodes, < 5 s.

**Blocking gates** `I07` accepted; interval and funding restrictions proven by
control; registry byte-unchanged.

---

## I09 — Binance USD-M archive and API policy

**Frozen:** book 02 §7 (bulk archives over REST, monthly → daily → REST order,
checksums, `isBuyerMaker`, duplicate handling, no assumed liquidation history);
book 03 §11, §13, §14; book 07 F7, F11; `bloc_02/02` §7.

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/providers/binance.py
tests/crypto_sensor_fabric/backfill/test_b7_i09_binance_policy.py
tests/crypto_sensor_fabric/backfill/test_b7_i09_binance_archive_order.py
tests/crypto_sensor_fabric/backfill/test_b7_i09_binance_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/binance_monthly_and_daily.json
tests/crypto_sensor_fabric/fixtures/backfill/binance_checksum_manifest.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i09_binance/docs/01_CONTROLS.md
```

**Dependencies** `I06` (partial download, checksum, idempotence), `I05`
(streaming). Read-only: `providers/binance/probe.py`
(`ARCHIVE_BASE_URL = https://data.binance.vision/data/futures/um/daily`,
`aggressor_side_from_is_buyer_maker`). **Blocked on a Bloc 3 adapter** — the policy
may only emit acquisition requests through the declared port.

**Synthetic implementation eligibility** YES.

**Real execution requirements** Binance provider authorisation, verified archive
availability and checksums, and a Bloc 3 adapter. All absent; F15 free-only gate.

**Required fixtures** `binance_monthly_and_daily.json` (one month present as both
monthly and daily, with overlapping events); `binance_checksum_manifest.json`
(matching, mismatched and absent checksum cases).

**Acceptance controls** (in addition to §0.2)
| Control | Assertion |
| --- | --- |
| `test_b7_i09_binance_archive_order::test_monthly_preferred_daily_fallback` | completed months plan `BULK_MONTHLY_ARCHIVE`; the current/open month plans `BULK_DAILY_ARCHIVE`; REST is planned only for gap repair |
| `test_b7_i09_binance_archive_order::test_archive_hole_is_a_gap` | a missing day inside a completed month becomes a typed gap ticket, not a silent skip |
| `test_b7_i09_binance_policy::test_duplicate_overlap_is_one_event` | monthly+daily overlap yields one T1 candidate per hard event id, no doubling (book 02 §7; book 06 B7-T17) |
| `test_b7_i09_binance_policy::test_liquidation_is_not_assumed` | a liquidation plan for Binance is refused unless a verified capability exists (`capabilities.liquidations.claimed: false` in the registry) |
| `test_b7_i09_binance_policy::test_maker_flag_is_not_aggressor_side` | the policy consumes the existing `aggressor_side_from_is_buyer_maker` mapping rather than re-deriving side |

**Commit sequence** `SENSOR-B7-I09` — `binance.py`, two control modules, scope
audit, two fixtures, evidence doc, manifest + YAML section.

**Canonical budget** ESTIMATE 35–45 nodes, < 5 s.

**Blocking gates** `I08` accepted; archive ordering, dedupe and no-liquidation
demonstrated; **real path blocked** on a Bloc 3 adapter and provider authorisation,
recorded as an explicit unresolved dependency.

---

## I10 — Bybit Linear backfill policy

**Frozen:** book 02 §8 (OI from symbol launch, cursor termination, ordering, funding
cadence, renames/migrations), §13 launch clipping; `bloc_02/02` §8.

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/providers/bybit.py
tests/crypto_sensor_fabric/backfill/test_b7_i10_bybit_policy.py
tests/crypto_sensor_fabric/backfill/test_b7_i10_bybit_cursor.py
tests/crypto_sensor_fabric/backfill/test_b7_i10_bybit_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/bybit_cursor_pages.json
tests/crypto_sensor_fabric/fixtures/backfill/bybit_symbol_rename.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i10_bybit/docs/01_CONTROLS.md
```

**Dependencies** `I03` (lifecycle clipping), `I06`. Read-only:
`providers/bybit/probe.py` (`ARCHIVE_BASE_URL = https://public.bybit.com/trading`,
`archive_file_url`, `characterize_archive`). **Blocked on a Bloc 3 adapter.**

**Synthetic implementation eligibility** YES.

**Real execution requirements** Bybit authorisation and verified OI/funding history
to symbol launch; Bloc 3 adapter. Absent.

**Required fixtures** `bybit_cursor_pages.json` (a cursor chain that terminates,
and one that repeats its final page forever); `bybit_symbol_rename.json` (one
economic contract under two historical symbols).

**Acceptance controls** (in addition to §0.2)
| Control | Assertion |
| --- | --- |
| `test_b7_i10_bybit_policy::test_oi_start_clipped_to_symbol_launch` | requested 2020 for a 2023 symbol plans from launch with `NOT_EXPECTED` before it |
| `test_b7_i10_bybit_cursor::test_repeated_final_page_terminates` | the repeating-page fixture stops with `HISTORY_UNAVAILABLE`/`FAILED_FINAL` rather than looping (book 06 §3 scenario 4) |
| `test_b7_i10_bybit_policy::test_rename_keeps_one_contract` | the rename fixture maps to one `contract_instance_id` with a recorded identity interval |
| `test_b7_i10_bybit_policy::test_linear_inverse_mismatch_refused` | an inverse contract cannot satisfy a linear plan |

**Commit sequence** `SENSOR-B7-I10` — `bybit.py`, two control modules, scope audit,
two fixtures, evidence doc, manifest + YAML section.

**Canonical budget** ESTIMATE 30–40 nodes, < 5 s.

**Blocking gates** `I09` accepted; cursor termination and launch clipping proven;
real path blocked on adapter + authorisation.

---

## I11 — OKX Swap historical and book policy

**Frozen:** book 02 §9 (download jobs, 50/400/5000 depth, snapshot vs delta,
expiry, checksum, storage estimate first, U0-only richest depth), book 03 §9–§10;
`bloc_02/02` §9.

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/providers/okx.py
tests/crypto_sensor_fabric/backfill/test_b7_i11_okx_policy.py
tests/crypto_sensor_fabric/backfill/test_b7_i11_okx_book_gate.py
tests/crypto_sensor_fabric/backfill/test_b7_i11_okx_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/okx_book_depths.json
tests/crypto_sensor_fabric/fixtures/backfill/okx_download_job_expiry.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i11_okx/docs/01_CONTROLS.md
```

**Dependencies** `I05` (storage forecast, deep-book gate), `I06`. Read-only:
`providers/okx/requests.py` — trade accepts `RAW_EVENT` only, funding accepts `1h`
only, book accepts `BOOK_SNAPSHOT` only, and the `after`/`before` cursor direction
is explicitly **UNRESOLVED**, so no continuation value may be invented.

**Synthetic implementation eligibility** YES.

**Real execution requirements** OKX authorisation, verified free historical book
availability and download-job behaviour, custody authorisation for real bytes, and
a storage forecast. Absent.

**Required fixtures** `okx_book_depths.json` (50/400/5000 level descriptors with
snapshot vs delta form and cadence); `okx_download_job_expiry.json` (a job whose
link expires before download).

**Acceptance controls** (in addition to §0.2)
| Control | Assertion |
| --- | --- |
| `test_b7_i11_okx_policy::test_granularity_matrix_is_the_adapter_matrix` | trade `RAW_EVENT`, funding `1h`, book `BOOK_SNAPSHOT`, `None` accepted; any other granularity refused before transport |
| `test_b7_i11_okx_policy::test_no_invented_cursor_continuation` | a policy that supplies `after`/`before` without evidence-backed direction is refused |
| `test_b7_i11_okx_book_gate::test_depth_is_u0_only_by_default` | U1/U2 book plans above the coarse level are refused unless policy explicitly permits |
| `test_b7_i11_okx_book_gate::test_storage_estimate_precedes_download` | no book job may be planned without a forecast record for that depth |
| `test_b7_i11_okx_book_gate::test_expired_job_is_not_evidence` | an expired download produces `HISTORY_UNAVAILABLE`, never a partial T0 commit |

**Commit sequence** `SENSOR-B7-I11` — `okx.py`, two control modules, scope audit,
two fixtures, evidence doc, manifest + YAML section.

**Canonical budget** ESTIMATE 35–45 nodes, < 5 s.

**Blocking gates** `I10` accepted; granularity matrix and book gate proven; no book
plan without forecast; real path blocked on authorisation + custody.

---

## I12 — Deribit sequence and history policy

**Frozen:** book 02 §10 (sequence pagination, `M`/`T`/`MT` markers, inverse
denomination, options excluded from the perpetual family, taker vs position side);
`bloc_02/02` §10.

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/providers/deribit.py
tests/crypto_sensor_fabric/backfill/test_b7_i12_deribit_policy.py
tests/crypto_sensor_fabric/backfill/test_b7_i12_deribit_liquidation_markers.py
tests/crypto_sensor_fabric/backfill/test_b7_i12_deribit_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/deribit_liquidation_markers.json
tests/crypto_sensor_fabric/fixtures/backfill/deribit_sequence_pages.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i12_deribit/docs/01_CONTROLS.md
```

**Dependencies** `I06`. Read-only: `providers/deribit/requests.py` — trade and
liquidation accept `RAW_EVENT`, funding `1h`, book `BOOK_SNAPSHOT`; timestamps are
epoch **milliseconds** (`_ms_epoch`).

**Synthetic implementation eligibility** YES.

**Real execution requirements** Deribit authorisation and verified deep-history
traversal cost; sequence pagination feasibility. Absent.

**Required fixtures** `deribit_liquidation_markers.json` (`M`, `T`, `MT` and an
absent marker, with position side and taker direction distinct);
`deribit_sequence_pages.json` (contiguous sequence, a one-update gap, and a
repeated boundary).

**Acceptance controls** (in addition to §0.2)
| Control | Assertion |
| --- | --- |
| `test_b7_i12_deribit_policy::test_granularity_matrix_is_the_adapter_matrix` | trade/liquidation `RAW_EVENT`, funding `1h`, book `BOOK_SNAPSHOT` only |
| `test_b7_i12_deribit_liquidation_markers::test_markers_preserved` | `M`, `T`, `MT` and absent are four distinct values; none is coerced |
| `test_b7_i12_deribit_policy::test_option_instrument_cannot_enter_perpetual_plan` | an option instrument is refused for a perpetual sensor plan |
| `test_b7_i12_deribit_policy::test_inverse_denomination_is_declared` | an inverse contract plan records `denomination: INVERSE` and cannot be planned as linear |
| `test_b7_i12_deribit_policy::test_sequence_gap_is_a_ticket` | a missing sequence number creates a gap ticket at the exact boundary |

**Commit sequence** `SENSOR-B7-I12` — `deribit.py`, two control modules, scope
audit, two fixtures, evidence doc, manifest + YAML section.

**Canonical budget** ESTIMATE 30–40 nodes, < 5 s.

**Blocking gates** `I11` accepted; marker, instrument-family and sequence controls
green; real path blocked on authorisation.

---

## I13 — Coinalyze corroboration policy

**Frozen:** book 02 §11 (free key, call limits, finite intraday history, daily vs
intraday separation, dependency graph, no quorum inflation); book 04 §12 (no
redundancy inflation); book 07 F14; `bloc_02/02` §11.

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/providers/coinalyze.py
tests/crypto_sensor_fabric/backfill/test_b7_i13_coinalyze_policy.py
tests/crypto_sensor_fabric/backfill/test_b7_i13_coinalyze_dependency.py
tests/crypto_sensor_fabric/backfill/test_b7_i13_coinalyze_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/coinalyze_daily_vs_intraday.json
tests/crypto_sensor_fabric/fixtures/backfill/coinalyze_dependency_graph.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i13_coinalyze/docs/01_CONTROLS.md
```

**Dependencies** `I06`; read-only `providers/coinalyze/probe.py`
(`free_key_prereq_status`, latest-only sensors probed at `1d`, others at `1h`),
`quality/dependencies.py` (`independent_roots`, `redundancy_class_for`) and
`config/crypto_sensor_fabric/source_dependencies.yaml`.

**Synthetic implementation eligibility** YES.

**Real execution requirements** a free API key (a credential, therefore not
authorised here), verified free-tier call limits, and a resolved dependency graph.
Absent; the policy must plan nothing that requires the key.

**Required fixtures** `coinalyze_daily_vs_intraday.json` (daily history reaching
2020, intraday reaching only 2024, both for the same series);
`coinalyze_dependency_graph.json` (Coinalyze declared as an aggregate of Binance +
Bybit, and one unresolved composition).

**Acceptance controls** (in addition to §0.2)
| Control | Assertion |
| --- | --- |
| `test_b7_i13_coinalyze_policy::test_missing_free_key_blocks_planning` | with no key configured the plan is `ACCESS_BLOCKED`, not a deferred retry loop |
| `test_b7_i13_coinalyze_policy::test_evidence_class_is_corroboration` | planned evidence class is `CORROBORATION_ONLY`/`FREE_LIMITED_AUTOMATED`, never `EXACT_EQUIVALENT` |
| `test_b7_i13_coinalyze_dependency::test_daily_and_intraday_are_separate_cells` | two coverage cells with different states for one series |
| `test_b7_i13_coinalyze_dependency::test_aggregator_cannot_raise_quorum` | with the dependency graph declaring Binance+Bybit upstream, the strict independent source count is unchanged (book 07 F14) |
| `test_b7_i13_coinalyze_dependency::test_unresolved_composition_is_excluded` | an unresolved-composition aggregator contributes zero independent units |

**Commit sequence** `SENSOR-B7-I13` — `coinalyze.py`, two control modules, scope
audit, two fixtures, evidence doc, manifest + YAML section.

**Canonical budget** ESTIMATE 30–40 nodes, < 5 s.

**Blocking gates** `I12` accepted; quorum-inflation counterexample green; no key or
credential committed (`test_no_credentials` asserts no secret-shaped literal).

---

## I14 — Bitfinex community liquidation archive policy

**Frozen:** book 02 §12 (provenance pinned, checksum local, originals preserved in
T0A, extractor version, claimed vs observed range, never sole dependency); book 04
§15 (no proxy laundering); `bloc_02/02` §12.

**Authorized paths**
```
src/crypto_sensor_fabric/backfill/providers/bitfinex_archive.py
tests/crypto_sensor_fabric/backfill/test_b7_i14_bitfinex_policy.py
tests/crypto_sensor_fabric/backfill/test_b7_i14_bitfinex_provenance.py
tests/crypto_sensor_fabric/backfill/test_b7_i14_bitfinex_scope_audit.py
tests/crypto_sensor_fabric/fixtures/backfill/bitfinex_archive_manifest.json
tests/crypto_sensor_fabric/fixtures/backfill/bitfinex_vs_first_party.json
research/crypto_foundry/sensor_fabric/evidence/bloc_07/b7_i14_bitfinex/docs/01_CONTROLS.md
```

**Dependencies** `I06`, `I13` (evidence-class vocabulary). Read-only:
`providers/bitfinex_archive/probe.py` — note it records that **no upstream
`checksums.txt` is assumed**; integrity evidence is a local hash, not a provider
checksum.

**Synthetic implementation eligibility** YES.

**Real execution requirements** archive availability, licence verification, a pinned
commit/release, and custody authorisation for the retained originals. Absent.

**Required fixtures** `bitfinex_archive_manifest.json` (pinned commit sha, license
ref, claimed range 2019-01→2022-12, observed range 2020-03→2021-11, local hash);
`bitfinex_vs_first_party.json` (archive total differs from a Gate interval total for
the same day).

**Acceptance controls** (in addition to §0.2)
| Control | Assertion |
| --- | --- |
| `test_b7_i14_bitfinex_policy::test_pinned_release_required` | an unpinned archive (no commit/release) is refused |
| `test_b7_i14_bitfinex_policy::test_evidence_class_is_community` | planned class is `COMMUNITY_RECONSTRUCTED`; it cannot be `FIRST_PARTY_EXCHANGE` |
| `test_b7_i14_bitfinex_policy::test_cannot_be_sole_critical_source` | a plan whose only liquidation source is this archive is `RESEARCH_LOCAL_ONLY` at best, and marked single-source |
| `test_b7_i14_bitfinex_provenance::test_claimed_and_observed_range_both_recorded` | both ranges stored; the gap between them is not silently presented as coverage |
| `test_b7_i14_bitfinex_provenance::test_local_hash_is_the_integrity_evidence` | no provider checksum is expected; the locally computed hash is the evidence and mismatch quarantines |
| `test_b7_i14_bitfinex_provenance::test_disagreement_is_preserved` | a disagreement with first-party evidence produces conflict evidence, not a preference |

**Commit sequence** `SENSOR-B7-I14` — `bitfinex_archive.py`, two control modules,
scope audit, two fixtures, evidence doc, manifest + YAML section.

**Canonical budget** ESTIMATE 30–40 nodes, < 5 s.

**Blocking gates** `I13` accepted; provenance and no-sole-dependency proven; real
path blocked on authorisation and custody.

---

## Lane C exit conditions

1. Eight policy modules, one YAML section each, no transport import, no URL
   construction, no credential.
2. Every policy fails closed while the registry says `verified: false`; a policy
   cannot promote its own capability.
3. The inherited restrictions are encoded and controlled, not restated in prose:
   Gate 1h/record-only, OKX and Deribit granularity matrices and the unresolved OKX
   cursor, Binance archive order and no-liquidation assumption, Bybit launch
   clipping and cursor termination, Coinalyze daily/intraday split and dependency
   non-inflation, Bitfinex pinned provenance and community evidence class.
4. Real execution for **four** providers (Binance, Bybit, Coinalyze, Bitfinex) is
   additionally blocked on a Bloc 3 adapter that does not exist in the accepted
   tree; that is an explicit unresolved dependency in the Bloc 7 handoff, not a
   defect in the policy.
5. `provider_registry.yaml`, `provider_probe_endpoints.yaml`,
   `live_probe_contracts.yaml` and `provider_semantics/approval_manifest.json` are
   byte-unchanged.
