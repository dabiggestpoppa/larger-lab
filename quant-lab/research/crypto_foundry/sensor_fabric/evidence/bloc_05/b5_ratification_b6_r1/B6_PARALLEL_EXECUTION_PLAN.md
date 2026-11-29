# Bloc 6 — parallel execution plan

**State:** planning only. No lane is authorized until `B6_EXECUTION_PACKAGE.md §7`
is satisfied.
**Doctrine:** offline synthetic fixtures, free-only, fail-closed, no-trading, no
new architecture beyond `bloc_06/01`–`07`.

Every lane below is a set of frozen checkpoints, not a new design. Paths are exact
and exhaustive: a lane may not write outside its own list.

---

## 0. Lane map and waves

```text
Wave 0   L0 vocabulary & models        (I01)            serial, blocks everything
Wave 1   L1 temporality               (I02, I03)        parallel
         L3 independence & semantics  (I05, I06)        parallel
Wave 2   L2 layer health              (I04)             needs L1
         L4 quorum & disagreement     (I07, I08, I10)   needs L3
Wave 3   L8 reconciliation & T2       (I09)             needs L4 (I06–I08)
         L5 quality/modes/failover    (I11–I14)         needs L2 + L4
Wave 4   L6 config lineage & evidence (I15, I18)        needs L5 skeleton
Wave 5   L7 integration & acceptance  (I16, I17, I19–I21) serial tail
```

Rules that hold in every lane:

* One commit per checkpoint id, never squashed; each carries its tests, fixtures,
  config and evidence note.
* Every decision object records policy, dependency-graph, comparability and T1
  generation versions (F22). A lane that cannot produce those does not merge.
* No lane may import `requests`/`httpx`, read a credential, or call a provider.
* A lane that touches a shared module (`enums.py`, `models.py`, `policy.py`)
  triggers one canonical run at its wave boundary.

---

## L0 — Vocabulary and models (I01)

| Field | Content |
|---|---|
| Authorized paths | `src/crypto_sensor_fabric/quality/__init__.py`, `enums.py`, `models.py`; `tests/crypto_sensor_fabric/quality/test_models.py` |
| Required interfaces | `contracts/enums.py` (`SensorFamily`, `QualityFlag`, `QualityState`, `MissingReason`), `normalization/models.py` (`T1Quality`, `T1BaseEnvelope`) |
| Shared dependencies | none — this lane defines what every other lane imports |
| Independent oracle | enum exhaustiveness (every frozen vocabulary member present exactly once); every decision model refuses construction without its scope key and versions; `VALID_ZERO` and the other five missingness states are distinct from `MissingReason` members and from each other; canonical serialization of two equal objects is byte-identical |
| Commit sequence | `SENSOR-B6-I01` |
| Focused verification | `PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric/quality/test_models.py -q` and `python -m ruff check src/crypto_sensor_fabric/quality tests/crypto_sensor_fabric/quality` |
| Canonical | required at wave boundary (shared vocabulary) |
| Acceptance criteria | F1, F2, F7, F13, F14, F22 object-level; G2 and G8 vocabularies exist and are non-overlapping |
| Blocking gates | none |

## L1 — Temporality (I02, I03)

| Field | Content |
|---|---|
| Authorized paths | `quality/expectations.py`, `quality/freshness.py`, `quality/gap_detection.py`; `config/crypto_sensor_fabric/quality_policy.yaml`; `tests/.../test_freshness.py`, `test_gap_detection.py` |
| Required interfaces | L0 enums/models; `T1BaseEnvelope.time`, `.source_granularity`, `.missingness_reason`; `query/models.py` `QueryAbsence` |
| Shared dependencies | L0; `SEM` for real zero semantics; `T1` lifecycle for expectations |
| Independent oracle | expectation matrix (family × granularity × lifecycle × mode) as a golden file; `VALID_ZERO` only when the synthetic provider record declares measured-zero; no-row produces `GAP_DETECTED` not zero; pre-listing produces `NOT_EXPECTED`; each gap carries its G0–G4 layer; freshness thresholds come from policy, never code literals |
| Commit sequence | `SENSOR-B6-I02`, `SENSOR-B6-I03` |
| Focused verification | `PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric/quality/test_freshness.py tests/crypto_sensor_fabric/quality/test_gap_detection.py -q` |
| Canonical | wave boundary only if `models.py`/`enums.py` changed |
| Acceptance criteria | G2, G5 (mechanism), F7, F8; scenarios G and H pass; `PROVIDER_EMPTY_CONFIRMED` distinguishable from `GAP_DETECTED` |
| Blocking gates | acceptance of a *real* provider zero claim: `SEM` |

## L3 — Independence and comparability (I05, I06)

| Field | Content |
|---|---|
| Authorized paths | `quality/dependencies.py`, `quality/comparability.py`; `config/crypto_sensor_fabric/source_dependencies.yaml`, `comparability_policy.yaml`; `tests/.../test_dependencies.py`, `test_comparability.py` |
| Required interfaces | `registry/semantic_equivalence.py` (`SemanticEquivalenceRegistry`, `is_poolable`), `registry/provider_registry.py`, `contracts/enums.py` (`SemanticEquivalence`, `ContractType`, `NativeOIUnit`) |
| Shared dependencies | L0; `SEM` and `UNIT` for real registry values (synthetic entries must be labelled) |
| Independent oracle | scenario B: 3 raw / 2 independent for Binance+Bybit+Coinalyze; unknown lineage → `RX_DEPENDENCY_AMBIGUOUS` and zero quorum increment; same upstream group never counted twice; comparability is a filter, so `NOT_COMPARABLE` never reaches a numeric comparison set; sum eligibility stricter than comparison eligibility |
| Commit sequence | `SENSOR-B6-I05`, `SENSOR-B6-I06` |
| Focused verification | `PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric/quality/test_dependencies.py tests/crypto_sensor_fabric/quality/test_comparability.py -q` |
| Canonical | wave boundary if `models.py` changed |
| Acceptance criteria | G3, G4 (mechanism), G10; F4, F5, F6, F18, F20; scenarios B and E pass |
| Blocking gates | real equivalence/unit claims: `SEM`, `UNIT` |

## L2 — Layer health (I04)

| Field | Content |
|---|---|
| Authorized paths | `quality/provider_health.py`, `quality/feed_health.py`, `quality/observation_health.py`; `tests/.../test_provider_health.py`, `test_feed_health.py`, `test_observation_health.py` |
| Required interfaces | L0, L1 (freshness/gap states); `providers/readiness.py` (`build_readiness_records`, `AdapterReadinessRecord`); `providers/base/access.py` (`AssertFreeOnlyAccess`) |
| Shared dependencies | L1 for `STALE`/`GAPPED`; recorded readiness records only |
| Independent oracle | scenario A: provider DOWN with unrelated sensors HEALTHY; one failed sensor does not quarantine the provider (F21); health is scoped (F2), never a global boolean; `RATE_LIMITED` / `ACCESS_BLOCKED` derived from readiness, not inferred |
| Commit sequence | `SENSOR-B6-I04` |
| Focused verification | `PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric/quality/test_provider_health.py tests/crypto_sensor_fabric/quality/test_feed_health.py tests/crypto_sensor_fabric/quality/test_observation_health.py -q` |
| Canonical | wave boundary |
| Acceptance criteria | G1, G10; F1, F2, F21; the four-level hierarchy is visible in one fixture |
| Blocking gates | none |

## L4 — Quorum, disagreement, quarantine (I07, I08, I10)

| Field | Content |
|---|---|
| Authorized paths | `quality/quorum.py`, `quality/disagreement.py`, `quality/quarantine.py`; `config/crypto_sensor_fabric/redundancy_policy.yaml`, `quorum_policy.yaml`; `tests/.../test_quorum.py`, `test_disagreement.py`, `test_quarantine.py` |
| Required interfaces | L3 (`SourceDependencyGraph`, comparability classes), L0 vocabularies |
| Shared dependencies | L3; `UNIT` for the unit-bug scenario; `SEM` for heterogeneity classification |
| Independent oracle | `independent_count <= eligible_count <= raw_count`; R0–R3 and `RX` never inflated; scenario C → `HIGH_ECONOMIC_HETEROGENEITY` with outlier kept; scenario D → `SUSPECT_DATA_DIVERGENCE` and scoped quarantine; no blind majority vote (a 2-vs-1 split never auto-deletes); quarantined row cannot enter strict quorum |
| Commit sequence | `SENSOR-B6-I07`, `SENSOR-B6-I08`, `SENSOR-B6-I10` |
| Focused verification | `PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric/quality/test_quorum.py tests/crypto_sensor_fabric/quality/test_disagreement.py tests/crypto_sensor_fabric/quality/test_quarantine.py -q` |
| Canonical | wave boundary |
| Acceptance criteria | G3, G7; F12, F17, F18, F21; scenarios B, C, D, E pass; redundancy-class invariants as property tests |
| Blocking gates | real unit-bug adjudication: `UNIT` |

## L5 — Quality, modes, routing, recovery (I11–I14)

| Field | Content |
|---|---|
| Authorized paths | `quality/scoring.py`, `quality/operating_mode.py`, `quality/routing.py`, `quality/failover.py`, `quality/recovery.py`; `config/crypto_sensor_fabric/failover_routes.yaml`, `recovery_policy.yaml`; `tests/.../test_scoring.py`, `test_operating_modes.py`, `test_routing.py`, `test_failover.py`, `test_recovery.py` |
| Required interfaces | L2 health, L4 quorum/disagreement; `T1Quality` eight dimensions as inputs (never overwritten) |
| Shared dependencies | L2, L4; `T1` and `REPLAY` enter as dimensions and flags |
| Independent oracle | hard-gate matrix: a PIT/integrity/semantic failure cannot be averaged into a pass; mode lattice rejects any silent upgrade; scenario F: strict 5m with daily-only → `DATA_BLOCKED` unless downgrade permission is explicit; scenario I: anti-flap hysteresis holds under alternating success/failure; `venue_id` unchanged through every failover; historical and live route tables are distinct |
| Commit sequence | `SENSOR-B6-I11`, `SENSOR-B6-I12`, `SENSOR-B6-I13`, `SENSOR-B6-I14` |
| Focused verification | `PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric/quality/test_scoring.py tests/crypto_sensor_fabric/quality/test_operating_modes.py tests/crypto_sensor_fabric/quality/test_routing.py tests/crypto_sensor_fabric/quality/test_failover.py tests/crypto_sensor_fabric/quality/test_recovery.py -q` |
| Canonical | wave boundary (shared `policy.py` likely touched) |
| Acceptance criteria | G5 (mechanism), G6, G8, G9; F9–F11, F13, F14, F23, F24; scenarios A, F, I pass |
| Blocking gates | strict-historical eligibility: `REPLAY` |

## L8 — Reconciliation and T2 eligibility (I09)

| Field | Content |
|---|---|
| Authorized paths | `quality/reconciliation.py`; `tests/.../test_reconciliation.py` |
| Required interfaces | L3 comparability, L4 quorum/disagreement; `contracts/enums.py` `AggregationType`, `AggressorSide` |
| Shared dependencies | L4 (I06–I08 must be merged) |
| Independent oracle | every frozen reconciliation state reachable from a fixture; `UNIT_MISMATCH` and `SEMANTIC_MISMATCH` never silently aligned; eligible operations limited to the frozen F19 list; **no** composite value is ever produced — the output is eligibility metadata only; sum eligibility requires the stricter class |
| Commit sequence | `SENSOR-B6-I09` |
| Focused verification | `PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric/quality/test_reconciliation.py -q` |
| Canonical | wave boundary |
| Acceptance criteria | G4, G11; F19, F20; scenario J (T1 revision ambiguity) blocks strict replay |
| Blocking gates | real T2 eligibility claims: `SEM`, `UNIT` |

## L6 — Config lineage and evidence (I15, I18)

| Field | Content |
|---|---|
| Authorized paths | `quality/policy.py`, `quality/evidence.py`; `tests/.../test_quality_lineage.py`; `evidence/bloc_06/*.csv`, `BLOC_06_VALIDATION.md` |
| Required interfaces | every L0–L5 model; `normalization/generation/writer.py` (`generation_fingerprint_of`, `PublishedGenerationReader`) |
| Shared dependencies | all mechanism lanes |
| Independent oracle | no decision object constructible without policy/graph/registry/generation versions; two identical inputs produce identical CSV bytes; a version bump invalidates cached decisions rather than silently reusing them |
| Commit sequence | `SENSOR-B6-I15`, `SENSOR-B6-I18` |
| Focused verification | `PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric/quality/test_quality_lineage.py -q` |
| Canonical | wave boundary |
| Acceptance criteria | G12; F22; the ten frozen CSV summaries exist and reconcile with the fixtures |
| Blocking gates | none |

## L7 — Integration and acceptance (I16, I17, I19–I21)

| Field | Content |
|---|---|
| Authorized paths | `tests/.../test_end_to_end_quality.py`; `quality/__init__.py` exports only; `evidence/bloc_06/` |
| Required interfaces | all lanes; `query/boundary.py` `query_t1`; `providers/readiness.py` for the I17 boundary |
| Shared dependencies | all lanes merged |
| Independent oracle | scenarios A–J end to end; determinism: identical T1 generation + policy + graph + registry → byte-identical health, exclusions, quorum, mode, route and flags; I16 batch pass over a synthetic generation in strict historical policy emits `DATA_BLOCKED` wherever `replay_quality` is not eligible; I17 boundary accepts recorded readiness records and performs no I/O |
| Commit sequence | `SENSOR-B6-I16`, `SENSOR-B6-I17`, `SENSOR-B6-I19`, `SENSOR-B6-I20`, `SENSOR-B6-I21` |
| Focused verification | `PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric/quality -q` then the full canonical runner |
| Canonical | **required** at I19 and I20, with a recollected universe |
| Acceptance criteria | G1–G12; `PASS_QUALITY_GATES`, `PASS_INDEPENDENCE_GATES`, `PASS_FAILOVER_GATES`, `PASS_DEGRADED_MODE_GATES` earnable; `PASS_T2_ELIGIBILITY_BOUNDARY` mechanism-only; `PASS_BLOC_06_IMPLEMENTED` requires all of the above |
| Blocking gates | I16/I21 acceptance: `T1`, `UNIT`, `CUSTODY`; full production claim: all of D-1 … D-7 |

---

## Verification and canonical doctrine

| Level | Command | When |
|---|---|---|
| Lane commit | `PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric/quality/<lane> -q` | every commit |
| Lane close | lane suite + `python -m ruff check` on lane files | before lane merge |
| Wave boundary | one canonical run with a **recollected** universe | only if shared modules changed |
| Bloc acceptance | full canonical run, `--workers 1`, recovery verified, restoration verified | I19 and I20 |

The canonical universe is recollected at every run. It is never inherited from
Bloc 5's 5,395, and no earlier count or digest may be quoted for a Bloc 6 run.

## What would make this plan wrong

* A frozen requirement that cannot be satisfied on synthetic inputs. None found:
  every `bloc_06` gate is a statement about decision logic, which fixtures can
  exercise.
* A checkpoint whose acceptance claim is inseparable from real provider data. Two
  exist — I16 and I21 — and they are marked `BLOCKED` for acceptance rather than
  quietly re-scoped.
* Reopening Bloc 5 to make a Bloc 6 gate pass. Forbidden. If a Bloc 6 mechanism
  needs a Bloc 5 capability that does not exist, the correct output is a recorded
  blocker, not an edit to the frozen implementation.
