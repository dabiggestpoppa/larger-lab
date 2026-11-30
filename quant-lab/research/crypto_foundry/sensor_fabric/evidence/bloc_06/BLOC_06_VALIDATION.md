# BLOC 06 — BOUNDED OFFLINE IMPLEMENTATION EVIDENCE

**Mission:** `SENSOR-B6-BOUNDED-OFFLINE-MASTER-BUILD-R1`
**Directive:** `AUTHORIZE_BLOC_6_BOUNDED_IMPLEMENTATION`
**Disposition:** `B6_BOUNDED_OFFLINE_IMPLEMENTATION_DELIVERED`

`PASS_BLOC_06_IMPLEMENTED` is **not** claimed. Three conditions are unmet: the Bloc 5
scope seals are red on any post-Bloc-5 branch (§5.3), real-data acceptance is blocked
(§8), and no independent acceptance of this ladder exists yet (§6).

---

## 1. Reference lock

| Role | Commit |
| --- | --- |
| Frozen planning authority | `4bb677f9e0266f4dc48405181696019f359ae49f` |
| Ratified Bloc 5 implementation | `12298a610d8490f1f5272c8806015faec37c3af2` |
| Canonical publication (branch base) | `15dbd38a00020ccfa0423bfe515650b42d350860` |
| Bounded ratification + B6 execution package | `d614c8960d7aa9ec5f5f4299dab1c20ff689f54a` |

Branch: `agent/crypto-sensor-fabric-b6-master-r1`, based on `15dbd38a0`. The frozen
Bloc 5 branch was not modified.

---

## 2. Checkpoint ladder

Every checkpoint is one commit; exact-path staging throughout.

| CP | Commit | Subject |
| --- | --- | --- |
| I01 | `1a9692b7b` | freeze the quality vocabulary and decision models |
| I02 | `98674a28c` | expectation and freshness engine |
| I03 | `8b58bd635` | layered gap detection and missingness mapping |
| I04 | `336c9f87b` | separate provider, feed and observation health |
| I05 | `1b6e4a5c7` | source dependency graph and independence collapse |
| I06 | `beb62b240` | semantic comparability eligibility engine |
| I07 | `b375c417a` | independence-aware quorum evaluation |
| I08 | `04b58f31e` | disagreement diagnostics without blind majority vote |
| I10 | `718a2baab` | scoped, reversible quarantine and impossible-value controls |
| I09 | `cc216d949` | cross-provider reconciliation and T2 eligibility |
| I11 | `73ffc06c9` | twelve-dimension scoring behind non-compensatory gates |
| I12 | `03266252b` | single authoritative operating-mode decision |
| I13 | `74fa26595` | routing and identity-preserving failover |
| I14 | `4be78fc69` | anti-flap recovery |
| I15 | `7f2e5ef26` | versioned policy bundle and cache invalidation |
| I16 | `151098609` | batch quality pass over synthetic T1 generations |
| I17 | `79d27724d` | recorded-state boundary with no provider I/O |
| I18 | `4c8855d03` | deterministic evidence summaries and canonical sensor assembly |
| I19 | `a64dfcb8d` | adversarial, property and determinism controls |
| I20 | `16bd2f354` | bounded acceptance evidence |
| I21 | branch tip (the commit adding §10) | bounded handoff and dependency inventory |

**Ordering deviation, disclosed:** I10 was authored and committed before I09 because
the quarantine mechanism depends only on I04/I05 and did not consume any I09 output.
No frozen I09 dependency was bypassed: `quarantine.py` imports nothing from
`reconciliation.py`, and the I09 commit is the only producer of `T2Eligibility`.

---

## 3. Implemented interfaces

| Module | Public surface |
| --- | --- |
| `quality/enums.py`, `quality/models.py` | 44 frozen vocabularies, typed decision models, `canonical_decision_bytes` |
| `quality/expectations.py` | `ExpectationBook`, `expectation_state`, `classify_absent_state` |
| `quality/freshness.py` | `FreshnessPolicy`, `assess_freshness` |
| `quality/gap_detection.py` | layered gap taxonomy (expectation → confirmed empty → measurement) |
| `quality/provider_health.py` | `evaluate_provider_health`, `live_provider_health_boundary` |
| `quality/feed_health.py` | `evaluate_feed_health`, `feed_id_for` |
| `quality/observation_health.py` | `assess_observation_health`, `run_batch_quality_pass`, `BatchRow` |
| `quality/dependencies.py` | `SourceDependencyGraph`, `collapse_independence`, `independent_roots` |
| `quality/comparability.py` | `ComparabilityRegistry`, `comparability_verdict` |
| `quality/quorum.py` | `evaluate_quorum`, `source_exclusion`, `EXCLUSION_ORDER` |
| `quality/disagreement.py` | `diagnose_disagreement`, `DisagreementPolicy` |
| `quality/reconciliation.py` | `reconcile` → (`CrossProviderReconciliation`, `T2Eligibility`) |
| `quality/quarantine.py` | `QuarantineRegistry`, `apply_quarantine`, `impossible_value_diagnostics` |
| `quality/scoring.py` | `evaluate_quality`, `QualityScoringPolicy`, `coverage_is_complete` |
| `quality/operating_mode.py` | `decide_operating_mode`, `assemble_canonical_sensor_health` |
| `quality/routing.py` | `RoutingRequest`, `route_for`, `select_sources` |
| `quality/failover.py` | `plan_failover`, `candidate_replacements` |
| `quality/recovery.py` | `RecoveryPolicy`, `observe_success`, `observe_failure` |
| `quality/policy.py` | `load_policy_bundle`, `cache_is_valid`, `invalidated_carriers` |
| `quality/evidence.py` | `CSV_SCHEMAS`, row builders, `write_evidence_bundle` |

Configuration (seven frozen files) lives in `config/crypto_sensor_fabric/`:
`quality_policy`, `redundancy_policy`, `source_dependencies`, `comparability_policy`,
`quorum_policy`, `failover_routes`, `recovery_policy`. Every one declares
`synthetic: true`; the loader refuses a bundle that does not.

---

## 4. Focused verification

Suite: `tests/crypto_sensor_fabric/quality` — **230 passed** at `a64dfcb8d`
(`PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric/quality -q`).

Progression: 101 (I04) → 124 (I05/I06) → 155 (I07/I08/I10) → 203 (I09/I11–I14) →
213 (I15) → 230 (I16–I19). Each checkpoint's own tests were run before its commit.

Coverage of the frozen scenarios: A (provider down, sensor survives), B
(aggregator: raw 3 / eligible 3 / independent 2), C (high legitimate dispersion),
D (unit bug → `SUSPECT_DATA_DIVERGENCE` with diagnostic), E–J (freshness, revision
conflict, semantic mismatch, dependency ambiguity, stale replay, T2 boundary).

## 5. Canonical verification

Executed at `a64dfcb8d` after I19:

- Command: `python -m pytest tests/crypto_sensor_fabric -q -p no:cacheprovider -p no:randomly --junitxml=<external>/junit.xml`
- Environment: `PYTHONHASHSEED=0`, `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`,
  `MKL_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`; one worker; no pytest cache.
- **Universe recollected** in this worktree: **5,625 nodes** (5,395 pre-existing
  Bloc 1–5 nodes + 230 Bloc 6 nodes). Bloc 5's node count was not inherited.
- Result: **5,600 passed, 14 skipped, 14 failed**, 1,080 s.
- Artifacts (external, outside the repository): `/c/tmp/b6-canonical/i20/`
  `junit.xml`, `pytest.log`, `status.txt`, `SHA256SUMS.txt`.

### 5.1 The 14 failures are Bloc 5 scope seals, not Bloc 6 behaviour

All 14 live in Bloc 5 governance audits (`test_b5_i05_scope_audit`,
`test_b5_i05_i06_replay_safety`, `test_b5_i09_scope_audit`, `test_b5_i09_semantics`,
`test_b5_i10_scope_audit`, `test_b5_i11_scope_audit`, `test_i11r2_binding_audit`).
They assert that `quant-lab/src` and `quant-lab/config` are **byte-identical to a
Bloc 5 base commit**, allowing only the prefixes Bloc 5 itself authorised. The Bloc 6
tree is exactly such a change, so the seals reject any post-Bloc-5 branch that
implements Bloc 6. Their failure message names the 22 new modules and the seven new
config files, i.e. the authorised Bloc 6 additions.

The material invariant they are meant to protect holds: relative to `15dbd38a0`,
**no file under `quant-lab/src` outside `quality/` changed**, and under
`quant-lab/config` only the seven new Bloc 6 files were added. No Bloc 1–5 production
source and no protected Bloc 5 evidence was modified by this branch.

### 5.2 Required prospective amendment (governance)

The Bloc 5 seals encode a scope window, not a permanent invariant. To close them the
Bloc 5 owner must either re-base each seal's comparison commit/allowlist to include
the Bloc 6 path roots, or issue a Bloc 6 scope audit that supersedes them. The directive
authorised the four Bloc 6 path roots, so implementation proceeded; the seals were
**not** edited, weakened or skipped here.

### 5.3 Verified restoration

The canonical run's own generators rewrote 12 protected evidence files under
`evidence/bloc_04/` (11) and `evidence/bloc_05/BLOC_05_I06_SCOPE_AUDIT.json` (1).
They were restored with `git checkout --` and the worktree verified clean:

```
$ git status --porcelain      # empty
$ git rev-parse HEAD          # a64dfcb8d
```

SHA256 inventory: 62 entries (21 modules, 18 test files + conftest + generator,
7 config files, 10 evidence files, 3 external artifacts) in
`/c/tmp/b6-canonical/i20/SHA256SUMS.txt`. Key digests:

| Artifact | SHA256 |
| --- | --- |
| `junit.xml` | `713e14d5c74c7eb9e24915bc476fdaa44eb2d3375aa3b02a6d2bff8f7ee26a62` |
| `pytest.log` | `7e646a3cf47ebaf211c4150943ae5709375d74527983152ae31061d000a0bc6e` |
| `status.txt` (=1, expected while seals are red) | `4355a46b19d348dc2f57c046f8ef63d4538ebb936000f3c9ee954a27460dd865` |

---

## 6. Independent acceptance status

`BOUNDED_ACCEPTANCE_PENDING`. Agent 2's rolling mechanism verification was not
available during this build, so no independent acceptance of the ladder exists yet.
The independent package referenced by the directive (`8a1bc2d10`, `25020de07`)
predates this branch and cannot certify it. Evidence authored here stays in the
`evidence/bloc_06/` namespace; no audit artifact was overwritten.

---

## 7. Frozen gate-by-gate disposition

Status vocabulary: `PASS_BOUNDED_OFFLINE` = mechanism implemented and proven on
synthetic fixtures; `BLOCKED_REAL_DATA` = the remaining condition is real-data
authority, which this directive does not grant.

| Gate | Status | Evidence |
| --- | --- | --- |
| G1 provider/sensor separation | PASS_BOUNDED_OFFLINE | I04: provider DOWN while family healthy; a failed feed does not quarantine the provider (`test_provider_health`, `test_feed_health`, `test_quarantine`) |
| G2 explicit missingness | PASS_BOUNDED_OFFLINE | I02/I03: `VALID_ZERO` ≠ `PROVIDER_EMPTY_CONFIRMED` ≠ gap ≠ unsupported ≠ not expected ≠ blocked (`test_gap_detection`, `test_freshness`) |
| G3 independence-aware redundancy | PASS_BOUNDED_OFFLINE | I05/I07 scenario B: raw 3 / eligible 3 / independent 2; ambiguous lineage = RX with no unit |
| G4 semantic comparability | PASS_BOUNDED_OFFLINE | I06/I09: pooling requires `EXACT_EQUIVALENT`; `CORROBORATION_ONLY` never earns numeric operations |
| G5 PIT preservation | PASS_BOUNDED_OFFLINE / BLOCKED_REAL_DATA | I11 replay gate + I16 unadmitted/stale rows blocked; real historical coverage blocked (§8) |
| G6 failover provenance | PASS_BOUNDED_OFFLINE | I13: selected sources keep their own `venue_id`; the failed source cannot replace itself |
| G7 no blind majority vote | PASS_BOUNDED_OFFLINE | I08: quarantine disposition requires a diagnostic; outliers stay in the eligible set |
| G8 explicit degraded modes | PASS_BOUNDED_OFFLINE | I12: five modes, deterministic ordering, inheritance as a ceiling |
| G9 non-compensatory hard gates | PASS_BOUNDED_OFFLINE | I11: failed gate forces `UNUSABLE`; HIGH beside a non-PASS gate is unrepresentable |
| G10 scope awareness | PASS_BOUNDED_OFFLINE | I01 scope keys; quorum/health/mode/routes all scope-matched, mismatched policy refused |
| G11 T2 boundary | PASS_BOUNDED_OFFLINE | `T2Eligibility` has no numeric cross-venue field (asserted); `reconcile` emits eligibility only |
| G12 versioned decisions | PASS_BOUNDED_OFFLINE | I15: five carriers on every scoped decision; any carrier change invalidates a cached decision |

`PASS_BLOC_06_IMPLEMENTED` requires all twelve plus Bloc 5 certification and real-data
authority; each is absent, so the bounded disposition stands.

---

## 8. Synthetic versus real-data acceptance

Every fixture is synthetic, offline and deterministic: fixed epoch `2026-01-01Z`,
synthetic provider identifiers, synthetic T1 generations (`gen-synth-1`), synthetic
registry entries marked `SYNTHETIC`, and config files declaring `synthetic: true`.
The AST control in I19 proves no quality module imports a network client, and I17 runs
the pipeline with socket construction, connection and DNS resolution replaced by
raising guards.

No provider call, credential, subscription, admission activation or data-source
approval was performed. No real provider semantics are asserted. No economic composite
was generated: `T2Eligibility` carries allowed operations only.

Outstanding Bloc 5 authority and evidence dependencies:

1. Real-data admission and provider-data approval — not granted, not requested.
2. Real T1 corpus with verified point-in-time lineage — absent; all batches are
   synthetic and say so.
3. Bloc 5 canonical acceptance for a real historical window — still bounded; its
   `BLOCKED` real-data eligibility gate stands.
4. Bloc 5 scope-seal re-basing (§5.2) — required before a green canonical run is
   possible on this branch.

---

## 9. Recorded deviations from the planning package

1. **`QuorumResult` carries no `operating_mode`** (planning package `bloc_06/02` §10
   lists it). One authoritative mode object (`OperatingModeDecision`, I12) prevents
   two mode computations disagreeing. No information is lost: the mode is a pure
   function of quorum, quality, coverage and permissions.
2. **`ExclusionReason` gained `UNIT_MISMATCH`** and **`TIME_ALIGNMENT_FAILED`**.
   The frozen §11 list had no member for a unit-normalisation refusal, so a unit
   mismatch would have had to be reported as a semantic or PIT refusal — a false
   diagnosis. Both are frozen states elsewhere in Bloc 6 (`UNIT_MISMATCH`,
   `TIME_ALIGNMENT_FAILED`), so the vocabulary is reused, not invented.
3. **`QualityVector.score()` maps dimension to field explicitly.** Two frozen
   dimension names (`PIT_VALIDITY`, `IDENTITY_CONFIDENCE`) do not follow the
   `*_score` pattern; a mechanical transform raised.

---

## 10. Bounded handoff (I21)

### 10.1 Handoff contract

Bloc 6 hands T2 exactly one object per window: `T2Eligibility`, and it carries the
five F22 version carriers with it. A consumer may:

- read `eligible_source_ids` / `eligible_independent_groups` to know **which**
  evidence is usable and how much of it is independent;
- read `allowed_operations` to know **what arithmetic** the set supports
  (`VENUE_LOCAL_FEATURES`, `CROSS_VENUE_BREADTH`, `CROSS_VENUE_CONSENSUS`,
  `CROSS_VENUE_DISPERSION`, `NOTIONAL_SUM`, `WEIGHTED_AGGREGATION`,
  `CORROBORATION_ONLY`);
- read `reconciliation_state`, `semantic_compatibility` and `quality_mode` to know
  the reason for any restriction.

A consumer may **not** recover a cross-venue value from Bloc 6: no numeric
cross-venue field exists in `T2Eligibility`, `CrossProviderReconciliation` or any
other Bloc 6 decision model. `NOTIONAL_SUM` is a permission, not a number.

### 10.2 Remaining-dependency inventory

| Dependency | Owner | State |
| --- | --- | --- |
| Bloc 5 scope seals re-based or superseded by a Bloc 6 audit | Bloc 5 owner | open — blocks a green full-suite run (§5.2) |
| Independent acceptance of this ladder | Agent 2 / acceptance owner | pending — no package exists |
| Real-data admission and provider-data approval | operator | not granted |
| Real T1 corpus with verified PIT lineage | Bloc 5 | absent; all batches synthetic |
| Bloc 5 real historical acceptance (`BLOCKED` gate) | Bloc 5 owner | unchanged |
| Cache-warming / persistence of quality decisions | Bloc 6 follow-on | not authorised; decisions are pure and recomputable |

### 10.3 Explicit non-authorisations

This build does **not** authorise: Bloc 7 work, live trading or capital authority,
economic composite construction, provider network access, credential use, data-source
approval, admission activation, or any claim of real historical coverage. It also does
not reopen accepted Bloc 5 mechanisms; no Bloc 1–5 production source changed.

### 10.4 How to reproduce

```bash
cd quant-lab
PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric/quality -q          # 230 passed
PYTHONPATH=src python tests/crypto_sensor_fabric/quality/generate_evidence.py   # rewrites the 9 CSVs
python -m pytest tests/crypto_sensor_fabric/quality/test_end_to_end_quality.py -q -k evidence
# canonical (external artifacts, one worker, thread caps at 1)
PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  PYTHONPATH=src python -m pytest tests/crypto_sensor_fabric -q -p no:cacheprovider \
  --junitxml=/c/tmp/b6-canonical/i20/junit.xml
```
---

## 11. Governance closure — `SENSOR-B6-GOVERNANCE-R1`

Commit `1324c8514b69d8db09c7d3c32da70e099ea3ac4e`, authorized by
`AUTHORIZE_B6_PROSPECTIVE_SCOPE_RECONCILIATION_AND_BOUNDED_REPAIR`.

### 11.1 Accounting reconciliation, from the retained artifacts

The delivery report gave 5,625 collected against 5,600 passed + 14 failed + 14 skipped.
Those outcomes sum to 5,628, three more than the universe. Measured from `junit.xml`
(5,628 `testcase` elements), the collected universe (5,625 node ids) and `pytest.log`:

- 5,625 collected test nodes; 5,628 JUnit `testcase` elements; the collected set is a
  strict subset of the recorded set, with **0 collected nodes unrecorded**.
- The three surplus elements carry an empty `classname` and name a module, not a test:
  `storage/test_i11r1_defect_reproduction.py`, `test_i11r1_evidence.py` and
  `test_i11r1_postgres_integration.py` each record a module-level
  `pytest.skip(allow_module_level=True)` entry.
- The 14 skips are therefore **11 real skipped tests plus those 3 module-level
  records**. Nothing is missing and nothing double-counted: 5,600 + 14 + 14 = 5,628
  over 5,625 real nodes.
- Independent confirmation: the canonical runner counts only real nodes and reports
  **11 skipped** for the same tree (§11.5). The earlier "5,625 vs 5,628" gap was a
  vocabulary error in the report, not a hidden outcome.

### 11.2 The seven reconciled surfaces

| Surface | Row(s) repaired | Mechanism |
| --- | --- | --- |
| `normalization/test_b5_i05_scope_audit.py` | staged / unstaged / untracked admission | predicate gains the manifest; the I11R2 republish row re-measured |
| `normalization/test_b5_i05_i06_replay_safety/test_b5_i06_replay_safety.py` | src delta, config freeze, two regeneration rows | manifest for src and the seven configs; artifacts republished |
| `normalization/test_b5_i09_scope_audit.py` | SEM-A04 sealed trees vs the I09 base | changed paths filtered against the manifest |
| `normalization/test_b5_i09_semantics.py` | SEM-32 Bloc 1 registry/config custody | manifest configuration set |
| `normalization/test_b5_i10_scope_audit.py` | sealed trees; tracked-change admission | manifest for both |
| `normalization/test_b5_i11_scope_audit.py` | sealed trees vs the I11 base | changed paths filtered against the manifest |
| `storage/test_i11r2_binding_audit.py` | measured-and-committed row | artifact republished; `.py` count re-measured |

Every historical base SHA (`745b3797b`, `32a897436`, `1f7a0fa6a`, `8fc2ba00f`,
`82e44cf0e`), every predicate and every sealed byte is preserved. The amendments only
extend a disjunction; no row was narrowed, skipped or deleted.

### 11.3 One manifest, so the grant cannot drift

`src/crypto_sensor_fabric/quality/scope.py` carries **61 exact paths** (22 modules
including itself, 7 configuration files, 21 test files including its own controls, and
10 evidence files). Membership is *equality*: no prefix, no glob, nothing outside the
four authorized roots.

`tests/crypto_sensor_fabric/quality/test_b6_scope_admission_controls.py` (**87 tests**)
closes both failure modes of a shared grant:

- **drift**: it re-derives the added set from `git` (`--diff-filter=A` plus untracked
  files) and fails on a one-entry difference in either direction;
- **restatement**: it requires each amended surface and both producers to read the
  manifest rather than re-list modules.
- **positive controls** admit every authorized file individually;
- **negative controls** still refuse a new module, a `.bak`/`.orig` sibling, a new YAML,
  a new test file, a new evidence CSV, a modified historical source file, a modified
  historical audit and a bare directory prefix.

### 11.4 Artifacts republished by their own producers (disclosed cascade)

Amending the audits changes the digests they contribute to the I05/I06 producers'
SHA-256 inventories, which is the same mechanical cascade every Bloc 5 checkpoint
disclosed. Each artifact was regenerated by its own producer, and the earlier pins are
retained in place as the historical record.

| Artifact | Change | New SHA-256 |
| --- | --- | --- |
| `bloc_05_time_validation.json` | one inventory line | `68c1952c258d930abf2d3b99f9d3576f057368fb05da1fc2f603a32df66ef94b` |
| `bloc_05_semantic_validation.json` | SEM-32 row now passes (35/35) | `0b7fb505cce03f6386cd8b2d7b56d316587f42a295a83f9c386a6377277be66e` |
| `BLOC_05_I06_SCOPE_AUDIT.json` | 8/8 rows pass under the amended predicate | republished |
| `bloc_05_replay_safety_validation.json` | inventory of the amended inputs, 14/14 | republished |
| `BLOC_04_I11R2_GOVERNANCE_BINDING_AUDIT.json` | `python_files_scanned` 1152 → 1197, one line only | republished |

No sealed byte of a Bloc 1–5 production module was touched: the branch still changes
nothing under `quant-lab/src` outside `quality/`.

### 11.5 Anchored canonical execution on the final candidate

`canonical_runner.py` (hardened, anchored) at `1324c8514`, one worker, thread caps at
one, external artifacts, universe recollected in-worktree and anchored at run time:

| Measure | Result |
| --- | --- |
| Collected universe | **5,787** nodes, digest `02046d97…` (0 duplicates, 0 malformed, 0 collection errors) |
| Executed | 5,787 — 0 missing, 0 extra, 0 duplicate executions |
| Outcomes | **5,776 passed, 0 failed, 0 errored, 11 skipped** |
| Guidance restoration | attempted and **verified**, 11 guarded paths, 0 failures |
| Tree after | clean, no untracked additions |
| Disposition | `COMPLETE` / `ANCHORED_COMPLETE` / `GREEN` |

Artifacts retained outside the repository in `/c/tmp/b6-canonical/gov-r1/retained/` —
`universe.json`, `collection.json`, `partition_0.json`, `results_0.jsonl`,
`guard_baseline.json`, `evidence.json` — with `SHA256SUMS.txt` over all six, and the
bundle independently re-evaluated by `canonical_runner.py verify`.

Disclosed operational note: the first attempt (`b6-gov-r1`) used the runner's default
900 s partition cap and stopped at 4,680 of 5,787 nodes with **0 test failures**; that
verdict was `INCOMPLETE_INFRA`, not red. The re-run above raised the partition budget
to 3,600 s.

### 11.6 Disposition

`B6_BOUNDED_CANONICAL_GREEN_AWAITING_INDEPENDENT_ACCEPTANCE`.

`PASS_BLOC_06_IMPLEMENTED` is still **not** claimed: independent acceptance of this
ladder is outstanding, and no real-data authority (admission, provider approval, real
PIT corpus) has been granted. Nothing here authorises Bloc 7.
