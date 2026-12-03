# Bloc 7 authorization tiers and the updated dependency matrix

**Planning only. No Bloc 7 implementation is authorised by this record.**

Frozen sources re-read for this update: `bloc_07/07_BLOC_07_FREEZE_MANIFEST.md`
F1–F20, §3 universe policy, §4 provider role map, §6 shard states, §15 pilot gate,
§16 checklist; `bloc_07/01` §1–§15; `bloc_07/06` §7–§10 (B7-T01…T25, Gates A–J);
`bloc_07/05` §4–§12.

This supersedes the tier discussion of
`b6_final_independent_closure_r5/docs/05_BLOC_07_TRANSITION_DEPENDENCY_MATRIX.md`
by **addition**: an addendum (§6) is appended there, and this document restates the
matrix with the current state of the quality plane.

---

## 1. Six authorizations that are not interchangeable

| Tier | Authorization | Grantable by | Current state |
| --- | --- | --- | --- |
| **A** | Offline synthetic mechanism implementation | this record — **GRANTED** | Bloc 7 code may be written and tested against checked-in fixtures with no provider contact |
| **B** | Real historical acquisition | operator | **NOT GRANTED** — no provider authorization, no rate/storage budget signed |
| **C** | Real T1 normalization and admission | operator | **NOT GRANTED** — `ADMITTED_GENERATION_DIGESTS` is empty |
| **D** | Real research-readiness claims | operator | **NOT GRANTED** — needs B + C + approved unit methodology |
| **E** | Pilot acceptance | operator, on evidence | **NOT GRANTED** — pilot has not been run; its oracles are prepared (§`04_PILOT_ORACLES.md`) |
| **F** | Full historical sweep | operator, after E | **NOT GRANTED** — expressly forbidden before pilot acceptance (`bloc_07/07` §15) |

Tier A is the only one this record can grant, and it grants it conditionally: the
mechanisms may be *built and tested offline*. It does not license a single live
request, and it does not license a claim about real history.

**The health condition bears on tier C and above.** A consumer that reads
`quality_status` over real historical rows would inherit the reporting
contradiction described in `01_HEALTH_CONDITION.md`; therefore tier A stands,
tiers B–F stay unauthorised, and the unqualified target of this mission is
withheld until the correction lands. The distinction is that the *mechanisms* are
acceptable for synthetic implementation while the *reporting surface* is not yet
acceptable for real research use.

---

## 2. Matrix: staged commits against the current quality plane

`S` = satisfiable with synthetic fixtures now (tier A) · `Q` = additionally needs
the health correction · `O` = additionally needs operator authority.

| Staged commit | Scope | Needs | Note |
| --- | --- | --- | --- |
| `B7-I01` models / plan versioning | schemas, enums | S | |
| `B7-I02` PIT universe snapshot | lifecycle clipping | S | needs Bloc 5 lifecycle registry, already accepted |
| `B7-I03` deterministic shard planner | keys, ordering | S | oracle `R6-O01` |
| `B7-I04` budgets / rate scheduler | quotas | S | oracle `R6-O05`; live behaviour is tier B |
| `B7-I05` storage forecast | pilot estimator | S | oracle `R6-O06`; forecast *accuracy* needs B |
| `B7-I06` state machine / checkpoints | resume | S | oracles `R6-O02`, `R6-O04` |
| `B7-I07`–`B7-I14` provider policies | orchestration only | S | acquisition itself is tier B |
| `B7-I15` gap detection / tickets | typed gaps | S | oracle `R6-O08` |
| `B7-I16` revisions / archive-API reconciliation | revision registry | S | oracle `R6-O09` |
| `B7-I17` coverage matrix | typed ragged states | S | oracle `R6-O08` |
| `B7-I18` redundancy / independence | quorum | **Q** | oracle `R6-O12`; reads Bloc 6 judgement |
| `B7-I19` incremental T0→T1→quality | validation chain | **Q** | oracle `R6-O11`; the chain consumes health |
| `B7-I20` event-window coverage / readiness | readiness | **Q** | oracles `R6-O13`, `R6-O14` |
| `B7-I21` sensor-phase checkpoints | reports | **Q** | checkpoint reports quote quality states |
| `B7-I22` disk pressure / deep-book controls | resource safety | S | oracle `R6-O06`; thresholds are local |
| `B7-I23` adversarial + crash suite | tests | S | oracle set `R6-O01`…`R6-O14` |
| `B7-I24` pilot evidence packet | pilot run | **Q + O** | tier E; needs real acquisition |
| `B7-I25` final validation / Bloc 8 handoff | closeout | **Q + O** | inherits the pilot's evidence |

Reading the matrix: nine of the twenty-five staged commits can be written today;
five need the health correction before their *outputs* can be trusted; two need
the operator; the rest are provider policies whose implementation is offline but
whose exercise is not.

---

## 3. Where the frozen gates land now

| Gate (`bloc_07/06` §8) | Satisfied by synthetic work? | Blocked by |
| --- | --- | --- |
| A deterministic planning | yes — `R6-O01` | — |
| B PIT lifecycle | yes — `R6-O07` | — |
| C durable / resumable | yes — `R6-O02`, `R6-O04` | — |
| D resource safety | yes — `R6-O05`, `R6-O06` | live quota behaviour needs tier B |
| E raw integrity | yes — `R6-O10` | — |
| F normalization chain | structurally yes — `R6-O11` | trustworthy output needs **Q** |
| G quality / redundancy | structurally yes — `R6-O12` | trustworthy output needs **Q** |
| H ragged coverage truth | yes — `R6-O08` | — |
| I research readiness | structurally yes — `R6-O14` | real readiness claim needs **Q + D** |
| J free-only | yes — policy assertion | enforcement under load needs tier B |

---

## 4. What tier A does not authorise

- Any HTTP request to a provider.
- Any admission of a generation into `ADMITTED_GENERATION_DIGESTS`.
- Any statement that historical data exists, is complete, or is research-ready.
- Any use of a provider label as an independent source.
- Any storage or rate budget commitment on the operator's machine.

The one-line rule: **tier A may build the machine; it may not switch it on.**
