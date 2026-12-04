# Authorization tiers, reconciled accounting and executable order

**Planning only. Nothing in this document authorises a live request, an admission,
a manifest activation or a production merge.**

Sources re-read rather than recreated: independent R6 package
`1172e8287bdd3f943f644b8a52acf23cf976f4d4`, docs `02_BLOC_07_AUTHORIZATION_TIERS.md`
and `04_PILOT_ORACLES.md`; frozen `bloc_07/06` §7–§10, `bloc_07/07` F1–F20 / §15.

---

## 1. Six authorizations that are not interchangeable

| Tier | Authorization | Grantable by | State at this package |
| --- | --- | --- | --- |
| **A** | Offline synthetic mechanism implementation | engineering eligibility finding | **`OFFLINE_IMPLEMENTATION_ELIGIBLE`** — build and test against checked-in fixtures, no provider contact |
| **B** | Real historical acquisition | operator | **NOT GRANTED** — no provider authorization, no rate/storage budget |
| **C** | Real T1 normalization and admission | operator | **NOT GRANTED** — `ADMITTED_GENERATION_DIGESTS` is empty |
| **D** | Real research-readiness claims | operator | **NOT GRANTED** — needs B + C + approved unit methodology |
| **E** | Pilot acceptance | operator, on evidence | **NOT GRANTED** — oracles prepared, pilot not run |
| **F** | Full historical sweep | operator, after E | **NOT GRANTED** — forbidden before pilot acceptance (`bloc_07/07` §15) |

Tier A is an *eligibility finding*, not a grant: it says the 25 mechanisms may be
written and tested offline. It licenses no request, no claim about real history and
no admission. Technical eligibility is not authorization — the two are kept apart in
every row of §3.

The health condition bore on tier C and above; with `I16-06b/health` closed 9/9
(`b6_health_closure_r1/docs/02` §7) the quality-dependent mechanisms are no longer
held by a reporting contradiction. They remain held by tiers B–F.

---

## 2. Reconciled checkpoint accounting

| Class | Count | Checkpoints |
| --- | --- | --- |
| Directly offline mechanisms | **11** | `I01`–`I06`, `I15`, `I16`, `I17`, `I22`, `I23` |
| Offline provider-policy mechanisms | **8** | `I07`–`I14` |
| Quality-dependent mechanisms | **4** | `I18`–`I21` |
| Pilot / final acceptance checkpoints | **2** | `I24`, `I25` |
| **Total** | **25** | |

This reconciles `07_CHECKPOINT_MATRIX_AND_BUDGETS.md` with the R6 matrix by moving
`I18` (historical redundancy and independence) from "offline, reads Bloc 6
judgement" to **quality-dependent**: its mechanism is offline-testable, but its
output is a quorum over quality verdicts, so it may be built at tier A and must not
be trusted for a real claim before tier D. The classification is about what may be
*built*, never about what may be *run*.

---

## 3. Per-checkpoint tier, oracle and gate

`build` = tier needed to write and test the mechanism. `trust` = tier needed before
its output may support a real claim.

| Checkpoint | Scope | Build | Trust | Oracle | Gate |
| --- | --- | --- | --- | --- | --- |
| `B7-I01` | models, plan versioning, enums | A | A | `R6-O01` | A |
| `B7-I02` | PIT universe snapshot, lifecycle clipping | A | B (real universe) | `R6-O07` | B |
| `B7-I03` | deterministic shard planner | A | A | `R6-O01` | A |
| `B7-I04` | budgets, rate scheduler | A | B (live quotas) | `R6-O05` | D |
| `B7-I05` | storage forecast | A | B (accuracy) | `R6-O06` | D |
| `B7-I06` | state machine, checkpoints, resume | A | A | `R6-O02`, `R6-O04` | C |
| `B7-I07`–`I14` | eight provider policies (orchestration only) | A | B | `R6-O03`, `R6-O10` | J |
| `B7-I15` | gap detection, typed tickets | A | A | `R6-O08` | H |
| `B7-I16` | revision registry, archive-API reconciliation | A | A | `R6-O09` | E |
| `B7-I17` | coverage matrix, ragged states | A | B (real cells) | `R6-O08` | H |
| `B7-I18` | historical redundancy, independence, quorum | A | D | `R6-O12` | G |
| `B7-I19` | incremental T0→T1→quality chain | A | D | `R6-O11` | F |
| `B7-I20` | event-window coverage, readiness | A | D | `R6-O13`, `R6-O14` | I |
| `B7-I21` | sensor-phase checkpoints and reports | A | D | `R6-O11` | F, I |
| `B7-I22` | disk pressure, deep-book controls | A | A | `R6-O06` | D |
| `B7-I23` | adversarial and crash suite | A | A | `R6-O01`…`R6-O14` | all |
| `B7-I24` | pilot evidence packet | E | E | all 14, submitted | E |
| `B7-I25` | final validation, Bloc 8 handoff | E | F | all 14, inherited | E, F |

Fourteen oracles, fourteen distinct discriminators, no oracle requiring provider
access (`authorization_scope = A_offline_synthetic` for all of them). The oracle
registry is the R6 registry; this package cites it rather than restating it, and
`04_LANE_D` / `05_LANE_E` name which oracle each mechanism must satisfy.

---

## 4. Executable order, derived from measured prerequisites

The order is not the checkpoint number. It follows from what is measurably present
(§`12_VERIFICATION_SCHEDULE.md` §1): the quality plane, the manifest and the
governance surfaces exist; no admission, no provider authorization and no real PIT
evidence exist.

1. **Wave 1 — foundation (serial, tier A):** `I01` → `I02` → `I03` → `I06`.
   Nothing else can be keyed, clipped or resumed before these.
2. **Wave 2 — execution durability and historical surface (parallel with wave 3
   provider policies):** `I04`, `I05`, `I22`, `I15`, `I16`, `I17`, and the `I18`
   mechanism once `I17` cells exist.
3. **Wave 3 — provider policies (parallel lanes, tier A build only):**
   `I07`–`I14`, eight independent files, no cross-dependency, all blocked from
   execution by tier B.
4. **Wave 4 — quality-dependent trust:** `I18` → `I19` → `I20` → `I21`, in that
   order for *trust*, because readiness (`I20`) consumes the chain (`I19`), which
   consumes the quorum (`I18`); `I21` reports all three. `I18`'s mechanism is built
   in wave 2 — its quorum is only trustworthy after `I17` cells exist and the
   quality plane's judgement is sound.
5. **Wave 5 — adversarial suite:** `I23` runs continuously from wave 1 onward but
   closes only when `I01`–`I22` exist.
6. **Wave 6 — acceptance:** `I24` after tier E, `I25` after the pilot.

Waves 2 and 3 are the only genuinely concurrent pair; wave 4 is serial by data
dependency, not by policy.

---

## 5. What tier A does not authorise

- any HTTP request to a provider;
- any admission into `ADMITTED_GENERATION_DIGESTS`;
- any statement that historical data exists, is complete or is research-ready;
- any provider label treated as an independent source;
- any storage or rate commitment on the operator's machine.

The one-line rule stands: **eligible to build the machine, never licensed to switch
it on.**
