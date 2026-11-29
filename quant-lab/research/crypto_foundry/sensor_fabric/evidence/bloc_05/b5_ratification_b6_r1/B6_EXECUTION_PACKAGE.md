# Bloc 6 — execution package

**State:** `B6_EXECUTION_PACKAGE_READY` (planning only; implementation NOT started)
**Parent:** Bloc 5 bounded implementation, ratified (`B5_BOUNDED_IMPLEMENTATION_RATIFIED`)
**Planning authority:** `4bb677f9e` — `SENSOR-PLAN-INDEX-V0.3`
**Frozen books read:** `bloc_06/01`–`bloc_06/07`, 3,507 lines, in full

This package adds nothing to the frozen design. It reads the frozen ladder
(I01–I21), resolves each checkpoint against the accepted Bloc 5 interfaces and the
open Bloc 5 dependencies, and separates *what can be built now* from *what can be
accepted as true*.

---

## 1. What the frozen books require, in one page

Bloc 6 is a **control plane** over T0/T1 quality metadata that emits T2
*eligibility*, never T2 economics (F3, F19, G11). Its frozen commitments that
constrain execution order:

| Id | Commitment | Execution consequence |
|---|---|---|
| F1 | Provider / feed / observation / canonical-sensor health are separate | Four evaluators, one per level; no single `healthy` boolean |
| F2 | Quality is scoped by family, instrument/universe, granularity, mode, use case | Every decision object carries the full scope key or is unrepresentable |
| F4/F5 | Independence-aware redundancy; unknown lineage is conservative | `SourceDependencyGraph` with `RX_DEPENDENCY_AMBIGUOUS` that cannot add quorum |
| F6 | Four comparability classes gate use | Comparability is an eligibility filter, not a score |
| F7/G2 | `VALID_ZERO`, `PROVIDER_EMPTY_CONFIRMED`, `GAP_DETECTED`, `NOT_EXPECTED`, `UNSUPPORTED`, `HISTORY_UNAVAILABLE` distinct | New Bloc 6 missingness state; must compose with Bloc 5 `MissingReason`, not replace it |
| F8 | Five-layer gap taxonomy G0–G4 | Layer index is part of the gap record |
| F9/F10/F11 | Failover restores coverage, not identity; no silent resolution or universe downgrade | Route decisions carry `venue_id` unchanged and an explicit downgrade permission |
| F12 | Disagreement is first-class; no blind majority vote | Outlier exclusion requires diagnostics + a typed reason |
| F13 | Hard gates + 12-dimension vector, non-compensatory | PIT/integrity/semantic failure cannot be averaged away |
| F14 | Five operating modes, inherited and non-upgradable | Mode lattice with a monotonic upgrade refusal |
| F22 | Decisions carry policy/graph/registry/generation versions | No decision object is constructible without its versions |
| F23/F24 | Anti-flap recovery; historical and live policies distinct | State machine + per-mode route tables |

## 2. Accepted Bloc 5 interfaces this package builds on

Bloc 6 consumes these; it does not extend or modify them (freeze, §6 of the
ratification record).

| Interface | Path | Role for Bloc 6 |
|---|---|---|
| `T1BaseEnvelope`, `T1Quality`, `T1LineageRef`, `T1VersionContext` | `src/crypto_sensor_fabric/normalization/models.py` | The row Bloc 6 assesses; the eight T1 quality dimensions are inputs, never overwritten |
| `SensorFamily`, `QualityFlag`, `QualityState`, `MissingReason` | `src/crypto_sensor_fabric/contracts/enums.py` | Frozen upstream vocabulary. Bloc 6 adds missingness *states* and composes with `MissingReason`; `VALID_ZERO` does **not** exist upstream and must not be faked by reusing a flag |
| `query_t1`, `T1Query`, `T1QueryRow`, `QueryAbsence`, `T1QueryResult` | `src/crypto_sensor_fabric/normalization/query/boundary.py`, `query/models.py` | The only authorized read path for T1; absences arrive typed |
| `TrustConsumerPolicy`, `ConsumerRequest`, `ConsumerVerdict` | `normalization/consumer/policy.py`, `consumer/models.py` | Verdicts Bloc 6 must respect; a REFUSE cannot be re-read as healthy |
| `PublishedGenerationReader`, `T1GenerationRecord`, `T1PartitionManifest` | `normalization/generation/writer.py`, `generation/models.py` | Generation identity for F22 versioning and determinism |
| `resolve_lineage`, `lineage_gate_disposition` | `normalization/lineage/evidence.py` | `LINEAGE_GATE` state inherited into identity confidence |
| `ProviderRegistry`, `load_provider_registry` | `registry/provider_registry.py` | Provider identity, capabilities, free-only validation |
| `SemanticEquivalenceRegistry`, `is_poolable` | `registry/semantic_equivalence.py` | Seed for the comparability registry |
| `SensorPriorityRegistry`, `CRITICAL_SENSOR_STATES` | `registry/sensor_priority.py` | Frozen critical-redundancy goals (`bloc_06/07 §7`) |
| `MethodologyRegistry` | `registry/methodology_registry.py` | `UNIT_GATE` visibility per methodology |
| `build_readiness_records`, `AccessDecision`, `assert_free_only_access` | `providers/readiness.py`, `providers/base/access.py` | The I17 boundary; no network calls |

Two facts from this inventory matter for eligibility: the upstream missingness
vocabulary has **no** `VALID_ZERO` member (so G2 requires a new Bloc 6 enum mapped
onto `MissingReason`), and `registry/semantic_equivalence.py` already exists (so
I06 seeds from it rather than inventing a registry format).

## 3. Checkpoint dependency graph

Dependency classes:

| Code | Dependency |
|---|---|
| `T1` | Fully certified T1 observations |
| `SEM` | Ratified provider semantics |
| `UNIT` | Approved unit methodology (I08) |
| `REPLAY` | Replay eligibility (admitted binding version) |
| `CUSTODY` | Actual custody-source authority |
| `SYNTH` | Constraint: synthetic offline inputs only (no network, free-only) |

Eligibility columns:

* **Impl** — may this checkpoint be built now against synthetic inputs?
* **Accept** — may its acceptance claim be certified now?
  `ELIGIBLE` = mechanism claim on synthetic fixtures.
  `MECHANISM_ONLY` = the mechanism may be accepted, the real-data claim may not.
  `BLOCKED` = the checkpoint's own claim needs a closed dependency.

| # | Checkpoint | Prereq | Dep classes | Impl | Accept |
|---|---|---|---|---|---|
| I01 | enums / core models / modes | — | `SYNTH` | ELIGIBLE | ELIGIBLE |
| I02 | expectation + freshness | I01 | `SEM` `T1` `SYNTH` | ELIGIBLE | MECHANISM_ONLY |
| I03 | layered gap detection | I02 | `SEM` `T1` `REPLAY` `SYNTH` | ELIGIBLE | MECHANISM_ONLY |
| I04 | provider / feed / observation health | I01–I03 | `SEM` `SYNTH` | ELIGIBLE | MECHANISM_ONLY |
| I05 | dependency graph + collapse | I01 | `SEM` `SYNTH` | ELIGIBLE | MECHANISM_ONLY |
| I06 | semantic comparability | I05 | `SEM` `UNIT` `SYNTH` | ELIGIBLE | MECHANISM_ONLY |
| I07 | quorum + redundancy classes | I05, I06 | `SEM` `SYNTH` | ELIGIBLE | MECHANISM_ONLY |
| I08 | disagreement diagnostics | I06, I07 | `UNIT` `SEM` `SYNTH` | ELIGIBLE | MECHANISM_ONLY |
| I09 | reconciliation + T2 eligibility | I06–I08 | `SEM` `UNIT` `REPLAY` `SYNTH` | ELIGIBLE | MECHANISM_ONLY |
| I10 | quarantine + invariants | I06, I08 | `UNIT` `SYNTH` | ELIGIBLE | MECHANISM_ONLY |
| I11 | quality vector + hard gates | I04, I07, I08 | `T1` `REPLAY` `SYNTH` | ELIGIBLE | MECHANISM_ONLY |
| I12 | operating-mode policy | I11 | `SYNTH` | ELIGIBLE | ELIGIBLE |
| I13 | routing + failover | I04, I12 | `SEM` `T1` `SYNTH` | ELIGIBLE | MECHANISM_ONLY |
| I14 | recovery / anti-flap | I13 | `SYNTH` | ELIGIBLE | MECHANISM_ONLY |
| I15 | config + version lineage | I01 | `T1` `SYNTH` | ELIGIBLE | ELIGIBLE |
| I16 | T1 integration + batch quality pass | I11–I15 | `T1` `REPLAY` `SYNTH` | ELIGIBLE | **BLOCKED** |
| I17 | live provider-health boundary | I04, I13 | `SYNTH` | ELIGIBLE | ELIGIBLE (boundary only) |
| I18 | evidence / reporting | I11–I17 | `SYNTH` | ELIGIBLE | ELIGIBLE |
| I19 | adversarial / property / determinism | I01–I18 | `SYNTH` | ELIGIBLE | ELIGIBLE |
| I20 | full Bloc 6 acceptance | I19 | `T1` `SEM` `UNIT` `REPLAY` `SYNTH` | ELIGIBLE | MECHANISM_ONLY |
| I21 | Bloc 7 handoff packet | I20 | `T1` `UNIT` `CUSTODY` `SYNTH` | ELIGIBLE | **BLOCKED** |

`CUSTODY` appears only at I21 and only as inherited provenance: no Bloc 6
mechanism consumes custody authority directly, and none is permitted to infer it.
`T1` at I16 and I21 means *certified* T1; at I02/I03/I11/I13/I15 it means *some*
T1 generation, which synthetic fixtures supply.

### Reading the graph

* **Nothing is blocked from implementation.** Every checkpoint can be built and
  proven on synthetic fixtures today.
* **Two checkpoints are blocked from acceptance**: I16 (a real historical quality
  pass over a real panel) and I21 (a handoff packet asserting actual coverage).
  Both would otherwise assert facts about data that is not certified.
* **Thirteen checkpoints are mechanism-only**: they may be accepted as mechanisms
  while the provider-semantics, unit, replay or T1 inputs they consume remain
  unadmitted. This distinction is the whole point of separating implementation
  eligibility from acceptance eligibility.
* Six checkpoints (I01, I12, I15, I17, I18, I19) carry no open dependency at all,
  because their claims are about internal structure and determinism.

## 4. Why no checkpoint needs a closed B5 dependency to be built

Bloc 6 is a *decision* layer. Each dependency enters through a versioned input:

| Dep | How it enters Bloc 6 | What is synthetic now | What cannot be claimed |
|---|---|---|---|
| `T1` | a `T1GenerationRecord` + rows from the reader | fixture generations produced by the Bloc 5 writer | that the quality pass describes real history |
| `SEM` | `comparability_policy.yaml`, `source_dependencies.yaml` | explicit synthetic registry entries labelled `SYNTHETIC` | that a real provider's zero means measured zero |
| `UNIT` | `unit_quality` on the row, `UNIT_NATIVE_ONLY` flag, methodology id | fixture rows carrying declared native units | that a unit transformation is authorized |
| `REPLAY` | `replay_quality` dimension and the binding flag | `REPLAY_ONLY`-free fixtures | strict-historical eligibility on unadmitted bindings |
| `CUSTODY` | `identity_quality`, `lineage_state` inherited | fixture lineage | that identity rests on authorized custody |

The frozen contract is satisfied by making the input version explicit and refusing
the downstream claim, not by refusing to build. `bloc_06` G5 requires PIT
preservation under the configured policy; a policy that names an unadmitted
replay version is precisely the case where Bloc 6 must emit `DATA_BLOCKED`.

## 5. Acceptance gates and where they can be earned

| Gate | Earnable offline on synthetic? | Needs a closed B5 dep? |
|---|---|---|
| G1 provider/sensor separation | yes | no |
| G2 explicit missingness + valid zero | mechanism yes | `SEM` for the *real-provider* zero claim |
| G3 independence-aware redundancy | yes | no (graph is versioned input) |
| G4 semantic comparability | mechanism yes | `SEM`, `UNIT` for real equivalence claims |
| G5 PIT preservation | mechanism yes | `REPLAY` for strict historical eligibility |
| G6 failover provenance | yes | no |
| G7 no blind majority vote | yes | no |
| G8 deterministic degraded modes | yes | no |
| G9 non-compensatory hard gates | yes | no |
| G10 scope awareness | yes | no |
| G11 T2 boundary (eligibility only) | yes | `SEM`/`UNIT` for real eligibility |
| G12 versioned decisions | yes | no |

Therefore `PASS_BLOC_06_IMPLEMENTED` is reachable without closing D-1 … D-7, while
`PASS_T2_ELIGIBILITY_BOUNDARY` on real panels is not. The package records both
statements so that a later green run is not misread as provider readiness.

## 6. Frozen ladder (unchanged)

```text
I01 enums/models/modes            I08 disagreement diagnostics    I15 config/version lineage
I02 expectations/freshness        I09 reconciliation/T2            I16 T1 integration
I03 layered gap detection         I10 quarantine/invariants        I17 live health boundary
I04 provider/feed/obs health      I11 quality vector/hard gates    I18 evidence/reporting
I05 source dependency graph       I12 operating-mode policy        I19 adversarial/property/determinism
I06 semantic comparability        I13 routing/failover             I20 full acceptance
I07 quorum/redundancy             I14 recovery/anti-flap           I21 Bloc 7 handoff
```

No squashing during staged review. Every commit carries tests, fixtures, an
evidence note or a manifest update (`bloc_06/06 §10`).

## 7. Next implementation authorization

Bloc 6 implementation does **not** start under this package. It starts when the
operator issues an authorization naming:

1. **Directive id** — e.g. `AUTHORIZE_BLOC_6_BOUNDED_IMPLEMENTATION`.
2. **Branch** — a new `agent/crypto-sensor-fabric-b6-*` branch from `15dbd38a0`;
   the Bloc 5 branch is frozen and must not receive Bloc 6 code.
3. **Lane authorization** — which lanes of `B6_PARALLEL_EXECUTION_PLAN.md` are
   opened, in which wave.
4. **Path allowlist** — exactly `src/crypto_sensor_fabric/quality/`,
   `config/crypto_sensor_fabric/`, `tests/crypto_sensor_fabric/quality/`,
   `evidence/bloc_06/`. Nothing else is writable, and no Bloc 5, Bloc 4 or Bloc 1
   file may be edited.
5. **Fixture doctrine** — synthetic only, deterministic, derived from frozen
   Bloc 2–5 payload shapes. No network, no live provider call, no credential.
6. **Doctrine confirmation** — free-only, fail-closed, no-trading; every
   `SYNTHETIC` registry entry stays labelled and is never promoted to real.
7. **Canonical budget** — focused tests per commit; one canonical run at each wave
   boundary that changed shared modules, and one at I19/I20.
8. **Explicit non-authorizations** — no provider approval, no methodology
   admission, no replay admission, no custody authorization, no manifest
   activation, no gate promotion, no production merge, no Bloc 7 implementation.

Without those eight items, this package remains planning. With them, lanes L0–L7
can execute in the order given, and no checkpoint in §3 requires a dependency
that is still open.

**Verdict for this document:** `B6_EXECUTION_PACKAGE_READY`.
`human_review_required = TRUE`.
Implementation authorization: **NOT GRANTED**.
