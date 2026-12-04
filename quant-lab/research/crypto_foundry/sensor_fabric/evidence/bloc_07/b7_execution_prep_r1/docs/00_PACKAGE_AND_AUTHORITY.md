# Bloc 7 execution package — authority, scope and reading guide

**Mission:** `SENSOR-B6-FINAL-HEALTH-CLOSURE-B7-PREPARATION-R1`
**Directive:** `AUTHORIZE_B6_BOUNDED_HEALTH_CORRECTION_AND_B7_EXECUTION_PREPARATION`
**Frozen planning authority:** `4bb677f9e0266f4dc48405181696019f359ae49f`
**Status:** preparatory implementation package. **No Bloc 7 implementation is
authorized by this document.** It is the plan a later authorization would execute.

## 1. What this package is

A checkpoint-by-checkpoint execution ladder for the **25 staged implementation
checkpoints** of the frozen Bloc 7 plan, grouped into the six lanes the mission
names:

| Lane | Checkpoints | Document |
| --- | --- | --- |
| A — planning and point-in-time universe | `I01`–`I03` | `01_LANE_A_PLANNING_AND_PIT_UNIVERSE.md` |
| B — resource and execution durability | `I04`–`I06` | `02_LANE_B_RESOURCE_AND_EXECUTION_DURABILITY.md` |
| C — provider-specific backfill policies | `I07`–`I14` | `03_LANE_C_PROVIDER_BACKFILL_POLICIES.md` |
| D — historical integrity and coverage | `I15`–`I18` | `04_LANE_D_HISTORICAL_INTEGRITY_AND_COVERAGE.md` |
| E — incremental validation and readiness | `I19`–`I21` | `05_LANE_E_INCREMENTAL_VALIDATION_AND_READINESS.md` |
| F — operational safeguards and pilot | `I22`–`I25` | `06_LANE_F_SAFEGUARDS_AND_PILOT.md` |
| all | dependency, budget and gate matrix | `07_CHECKPOINT_MATRIX_AND_BUDGETS.md` |
| all | handoff protocol from Bloc 7 onward | `08_HANDOFF_PROTOCOL.md` |
| all | six authorization tiers, reconciled 11/8/4/2 accounting, executable order | `09_AUTHORIZATION_TIERS_AND_ACCOUNTING.md` |
| all | historical feasibility, asset priorities, capability-probe requirements | `10_FEASIBILITY_AND_ASSET_PRIORITIES.md` |
| all | counting-unit contract for every coverage, completeness and quorum figure | `11_COUNTING_UNIT_CONTRACT.md` |
| all | measured prerequisites, dependency graph, lanes, verification schedule, operator grants | `12_VERIFICATION_SCHEDULE_AND_OPERATOR_AUTHORIZATION.md` |

Every checkpoint section carries the nine fields the mission requires: exact
authorized paths, dependencies, synthetic implementation eligibility, real
execution requirements, required fixtures, acceptance controls, commit sequence,
canonical budget, blocking gates.

## 2. The two axes — never conflated

| Axis | Question | What satisfies it |
| --- | --- | --- |
| **Synthetic implementation eligibility** | May the checkpoint be written and tested offline, with synthetic rows, no provider contact? | the Bloc 6 quality *mechanisms*, which bounded acceptance already covers |
| **Real execution and acceptance** | May a shard be acquired, admitted and used to support a historical research claim? | real operator authority, real PIT evidence, approved unit methodology, replay admission, custody authorization — **and** the quality plane's judgement being sound for real rows |

This package says, for every checkpoint, which axis it is on. All 25 are
synthetic-eligible except the pilot *run* inside `I24`, which is explicitly
`SYNTHETIC_PILOT_DRY_RUN` when built from fixtures.

`I18`–`I21`, `I24` and `I25` consume the quality plane's **judgement**, not only its
mechanisms. Their real variants therefore additionally require **full** Bloc 6
acceptance of the batch surfaces — in particular `quality_status`, whose carrier
condition (`I16-06b/health`) is now closed: nine of nine independent adaptive
controls (`R6-H01`…`R6-H09`) pass against a clean worktree at the published tip
`fd4f3ed8`, with 0 of 30 matrix cells reproducing the pre-correction baseline
(`b6_health_closure_r1/docs/02_CANONICAL_RECOLLECTION.md` §7). Closure makes the
quality-dependent checkpoints *buildable*; it does not make them *trustworthy over
real rows*, which stays behind tiers B–F. Their synthetic variants carry
`real_observation_authority=False` and cannot be mistaken for a historical claim.

## 3. What is explicitly not authorized

No provider contact or acquisition of any kind. No credential. No real-data,
replay, custody or methodology admission. No manifest activation. No production
merge. No Bloc 7 production implementation, no historical acquisition, no Bloc 8.
`human_review_required = TRUE` remains in force per `bloc_07/07` §18.

The dependency matrix in the independent R5 record
(`b6_final_independent_closure_r5/docs/05_BLOC_07_TRANSITION_DEPENDENCY_MATRIX.md`)
was used as an input, as was the independent R6 package
`1172e8287bdd3f943f644b8a52acf23cf976f4d4`: its six authorization tiers, its
feasibility inventory, its fourteen pilot oracles and its counting-unit contract are
adopted here and cited by name rather than recreated. Nothing from it is a substitute
for the frozen contract: every requirement below cites the book section or freeze
clause it answers to.

## 4. How the package was built, and what it could not ground

Read in full at the frozen authority: `bloc_07/01`–`07` (about 56 KB). Read as
input: the independent transition matrix. Read for inherited provider restrictions:
`bloc_02/02` §5–§19 and `bloc_02/06` F2.8 with its E0–E5 claim ladder. Read for
existing mechanisms the checkpoints consume: `providers/*`, `storage/*`,
`quality/*`, `probes/*` at the accepted Bloc 6 candidate.

Five honest gaps, stated rather than papered over:

1. **The books freeze no test-node or wall-clock budget.** Every `Canonical budget`
   in this package is labelled `ESTIMATE`, derived from the measured canonical
   execution (5,954 nodes / 2,040 s) and the measured quality subtree. No estimate
   may be used as an acceptance figure.
2. **`backfill/scope.py` is an addition, not a frozen clause.** Mission §6 requires
   prospective exact-file admission; the books have no Bloc 7 counterpart to the
   Bloc 6 manifest. It is modelled on `quality/scope.py` and delivered first (`I01`)
   so no later checkpoint has to discover an inherited scope conflict.
3. **The implementation tree is "suggested", not dictated** (`bloc_07/06` §1). File
   splits beyond the twelve the book lists are inferred from repository convention.
   An authorized implementation may choose different names if the grant says so.
4. **No provider capability is verified.** All eight providers are `CANDIDATE` /
   `UNVERIFIED` with `historical_access_verified: false`, so the endpoint and
   historical restrictions inherited from Bloc 2 are inherited as *claimed*
   restrictions. No policy may treat one as verified, and this mission authorizes no
   request that could change that.
5. **Four providers have no Bloc 3 acquisition adapter** in the accepted tree
   (Binance, Bybit, Coinalyze, Bitfinex are probe-only; only Kraken, Gate, OKX and
   Deribit have requests/parsers). Their real paths are blocked twice — no adapter
   and no authorization — and are recorded as unresolved dependencies rather than
   assumed away.

## 5. Reading order for an authorizing operator

1. `09_AUTHORIZATION_TIERS_AND_ACCOUNTING.md` — the six tiers, the reconciled
   11/8/4/2 accounting and the executable order.
2. `12_VERIFICATION_SCHEDULE_AND_OPERATOR_AUTHORIZATION.md` — measured
   prerequisites, dependency graph, parallel lanes, verification schedule and the
   exact grants required.
3. `10_FEASIBILITY_AND_ASSET_PRIORITIES.md` — what the evidence set contains, the
   asset priorities, and the capability probes ETH, SOL and XRP still need.
4. `11_COUNTING_UNIT_CONTRACT.md` — the four units every coverage, completeness and
   quorum figure must use.
5. `07_CHECKPOINT_MATRIX_AND_BUDGETS.md` — the ladder, its gates and its budgets.
6. `08_HANDOFF_PROTOCOL.md` — how each checkpoint must be handed over.
7. The lane document for whichever checkpoint is being authorized.
8. The frozen book section each field cites, before accepting any claim.

## 6. Governance consequence of this branch (read before running the suite)

This package is published on its own branch
`agent/crypto-sensor-fabric-b7-execution-prep`, cut from the Bloc 6 health
publication commit. Its evidence root
`research/crypto_foundry/sensor_fabric/evidence/bloc_07/` is **outside** the Bloc 6
exact-file grant, and this mission forbids modifying Bloc 5 governance.

Measured consequence on this branch: the eight governance surfaces report
**397 passed, 2 failed**, both refusing the Bloc 7 documents by name —
`test_b5_i05_scope_audit.py::test_only_the_authorized_paths_were_added_since_the_i05_base`
and `test_b5_i10_scope_audit.py::test_only_the_i10_authorized_prefixes_carry_tracked_changes`.
Nothing else fails. The same eight surfaces are **389 passed, 0 failed** on the
Bloc 6 branch this package descends from.

How to read it: this is a **planning artifact branch**, not a governed
implementation candidate. The two failures are the audits doing their job, not a
defect in the package.

What the first Bloc 7 implementation mission must do — one of:

1. publish Bloc 7 evidence under a root the audits already admit, declaring each
   file in the same commit that creates it (prospective exact-file admission); or
2. obtain an explicit, separately authorized amendment to the two Bloc 5 scope
   audits that adds the Bloc 7 evidence root. That is a Bloc 5 change and needs its
   own authorization.

Do **not** "fix" the audits by widening the Bloc 6 manifest, and do not create a
Bloc 7 file in a governed branch before deciding which of the two applies. This is
the exact conflict the handoff protocol's §3 exists to prevent.

## 7. What the first authorization should be

The smallest coherent step is **Lane A plus `I04`–`I06`** — models, PIT universe,
deterministic planner, rate/storage budgets and the durable shard state machine —
because every provider policy and every coverage mechanism depends on them, and all
of them are synthetic-eligible with no real-data gate. `I07`–`I14` follow provider
by provider, each independently authorized, because a provider policy is where an
unverified capability claim would do the most damage.
