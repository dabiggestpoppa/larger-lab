# Bloc 7 checkpoint matrix, budgets and gates

One row per frozen checkpoint. Detail lives in the lane document named in
`00_PACKAGE_AND_AUTHORITY.md` §1; this file is the ladder seen at once.

**Legend.** `Synth` = synthetic implementation eligibility (offline, fixtures, no
provider). `Real blocked on` = what a real execution would additionally require;
`none` means the checkpoint has no real-execution path of its own. `Budget` is an
`ESTIMATE` of added collected nodes — the frozen books publish no numbers, so no
figure here is an acceptance value.

Authorization classes are reconciled in `09_AUTHORIZATION_TIERS_AND_ACCOUNTING.md`
§2: **11** directly offline (`I01`–`I06`, `I15`–`I17`, `I22`, `I23`), **8** offline
provider-policy (`I07`–`I14`), **4** quality-dependent (`I18`–`I21`), **2** pilot or
final acceptance (`I24`, `I25`). A checkpoint can be synthesizable (tier A) and still
be quality-dependent for trust; the two columns answer different questions.

## 1. The ladder

| # | Checkpoint | Depends on | Synth | Real blocked on | Budget (est.) | Start gate | Acceptance gate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| I01 | models, enums, immutable plan versions, `backfill/scope.py` | — (root) | yes | none | 45–60 | Bloc 6 health condition closed | admission controls; no provider import in `backfill/` |
| I02 | PIT universe snapshot, lifecycle clipping | I01 | yes | real PIT lifecycle evidence, verified capability | 30–45 | I01 accepted | F3 `NOT_EXPECTED` ≠ gap; synthetic-only fixtures |
| I03 | deterministic shard planner, split/merge | I01, I02 | yes | provider authorization, real PIT | 35–50 | I02 accepted | B7-T01/T02/T03; Gate A |
| I04 | resource budgets, provider rate scheduler | I01, I03 | yes | verified provider limits (F15/F16) | 55–70 | I03 accepted | B7-T07/T08/T09/T23; Gates D, J; `RATE_POLICY_UNVERIFIED` until verified |
| I05 | storage forecasting, pilot estimator | I04 | yes | custody authorization for real bytes | 40–55 | I04 accepted | B7-T10/T11/T24; forecast stays `LOW_CONFIDENCE` without a measured sample |
| I06 | shard state machine, durable checkpoints, idempotence, recovery | I01, I03, I05 | yes | real T0 bytes, custody | 60–80 | I05 accepted | B7-T04/T05/T12/T13; Gates C, E; `COMPLETE` unreachable from HTTP status |
| I07 | Kraken Futures policy | I06 | yes | Kraken authorization, `historical_access_verified` | 30–40 | I06 accepted | book 02 §5 absences; registry byte-unchanged |
| I08 | Gate Futures policy | I07 | yes | Gate authorization, `contract_stats` depth | 25–35 | I07 accepted | interval/funding restriction controls |
| I09 | Binance USD-M archive/API policy | I06, I05 | yes | **Bloc 3 adapter** + authorization + archive checksums | 35–45 | I08 accepted | archive order/dedupe/no-liquidation controls |
| I10 | Bybit Linear policy | I03, I06 | yes | **Bloc 3 adapter** + authorization | 30–40 | I09 accepted | cursor termination, launch clipping |
| I11 | OKX Swap historical/book policy | I05, I06 | yes | authorization + custody + forecast | 35–45 | I10 accepted | granularity matrix, book gate, no invented cursor direction |
| I12 | Deribit sequence/history policy | I06 | yes | authorization, verified traversal cost | 30–40 | I11 accepted | marker/family/sequence controls |
| I13 | Coinalyze corroboration policy | I06 | yes | free API key (credential), verified tier limits | 30–40 | I12 accepted | quorum-inflation counterexample; no credential literal |
| I14 | Bitfinex community archive policy | I06, I13 | yes | archive licence, pinned release, custody | 30–40 | I13 accepted | local-hash provenance; no sole dependency |
| I15 | typed gaps, gap-ticket registry | I01–I04 | yes | real boundary + `PROVIDER_EMPTY_CONFIRMED` evidence | 18–24 | I01–I03 merged; Bloc 6 bounded acceptance | F3/F12; no typed state coerced to 0/false |
| I16 | non-destructive revisions, archive/API reconciliation | I01, I15, I17 | yes | second byte set, replay admission (`R3`/`R4`), custody | 20–26 | I15 accepted; Bloc 4/5 immutability accepted | old blob retained; no destructive merge; review gate |
| I17 | typed coverage matrix, exact accounting | I15, I16, I02, I03 | yes | real ragged history + real PIT | 22–30 | I15/I16 accepted | F3/F18; no ratio without cadence; methodology version |
| I18 | independence-aware redundancy | I17 + Bloc 6 dependency graph | yes (build); **Q** to trust | real provider evidence, resolved graph, trustworthy quality plane (`I16-06b/health` closed 9/9) | 16–22 | I17 accepted | F14; aggregation/community classes separated; no zero-fill |
| I19 | incremental T0→T1→quality | I03, I06, I15, I17 | yes | **full** Bloc 6 acceptance + provider + PIT + methodology + replay + custody | 24–32 | chain inputs accepted; batch health independently accepted before the real variant | F9, F17; Gates F, G; no silent drop |
| I20 | event-window coverage, scope readiness | I17, I18, I19 | yes | **full** Bloc 6 acceptance (incl. `quality_status`) + real coverage/independence + methodology + replay + custody | 26–34 | I17–I19 accepted | F18/F19; Gate I; no imputation, no global boolean |
| I21 | sensor-phase checkpoints | I15–I20 | yes | real evaluated rows per family, real redundancy, methodology, replay, custody | 20–26 | I15–I20 accepted | F20; Gates G, H; sentinel coverage; no synthetic checkpoint published |
| I22 | disk limits, deep-book restrictions | I04, I05, I06 | yes | real measurements + custody; ten preconditions of `bloc_07/03` §9 | 18–24 | I04–I06 accepted | F8/F16; Gate D; no deletion path |
| I23 | crash and adversarial verification | I06, I07–I14, I15–I17, I19, I22 | yes | none (live smoke tests are separately opt-in and **not** authorized) | 30–40 | prerequisites merged | F10; Gates C, D, E; zero network; determinism across two runs |
| I24 | bounded pilot packet | I01–I23 | **partly** (packet code yes; a fixture-built packet is `SYNTHETIC_PILOT_DRY_RUN`) | every real gate: provider, PIT, methodology, replay, custody, disk; `bloc_07/07` §15 scope | 20–28 (packet only; the pilot run is set by the operator from the I05 forecast) | I01–I23 merged and green | §15 scope; Gates A–J decided or deferred with reasons; F15 per endpoint; §18 |
| I25 | final validation, Bloc 8 handoff | I01–I24 | yes for the evaluator (a `PASS` over fixtures validates the evaluator, not Bloc 7) | real chain evidence (I19–I21) + accepted pilot (I24) + methodology/replay/custody | 20–26 | I01–I24 merged; I23 green; I24 pilot accepted | Gates A–J decided; §9 failures enumerated; §18; no merge, no Bloc 8 |

## 2. Budget and sequencing consequences

* **Added universe:** roughly **744–997** collected nodes across all 25 checkpoints
  (sum of the per-checkpoint estimates). At the measured rate of the accepted
  canonical execution (5,954 nodes in 2,040 s), that is roughly **4.3–5.7 minutes**
  of added test time if every checkpoint lands — but a canonical run costs the whole
  suite, so the cost that matters is per-run, not per-checkpoint.
* **Per-checkpoint canonical policy:** a full anchored regression whenever the
  checkpoint changes source or tests, with a fresh external anchor measured before
  execution; a documentation-only publication reuses the anchor and says so. One
  worker, thread caps of one, 3,600-second partition timeout, the established serial
  runner, retained artifacts outside the governed worktree.
* **Lane A + B first.** I01–I06 is the smallest coherent authorization: nothing
  downstream can be built without the models, the PIT universe, the planner, the
  budgets and the durable state machine, and none of them has a real-data gate.
* **Provider lanes are independent.** I07–I14 have no dependency on each other's
  internals beyond the policy contract; each may be authorized, implemented and
  accepted separately, which is the cheapest way to keep unverified capability
  claims from spreading.
* **Lane E is the real-data wall.** I18–I21 may be implemented synthetically now and
  must not emit a real readiness claim until full Bloc 6 acceptance, provider
  authorization, real PIT evidence, approved methodology, replay admission and
  custody authorization all exist.
* **Coverage and quorum figures must use the counting-unit contract**
  (`11_COUNTING_UNIT_CONTRACT.md`). `row_count`, `replay_eligible_count` and
  `len(assessments)` are properties of the call, not of the market: one observation
  presented four times yields four rows and one distinct observation.
* **I24 is the only checkpoint whose real execution is a program, not a test.** Its
  budget cannot be estimated from the books; the operator sets it from the I05
  forecast and `bloc_07/03` §7 samples.

## 3. Gates, as the late checkpoints use them

`I23` and `I24` decide Gates A–J. Each is a demonstrated statement, not a checklist
tick:

| Gate | Statement |
| --- | --- |
| A | identical plan inputs produce identical shards (re-serialization control) |
| B | PIT clipping: no pre-launch or post-delisting window is ever planned |
| C | crash injection cannot skip committed work |
| D | disk pressure defers, never deletes, and the deferment is resumable |
| E | archives and responses are T0-committed with checksum/revision rules |
| F | a quality refusal becomes a typed gap or quarantine, never a silent drop |
| G | every shard flows T0→T1→quality; HTTP success alone cannot produce `COMPLETE` |
| H | redundancy counts independent origins only; aggregation cannot inflate it |
| I | readiness is scope-specific and never a global boolean |
| J | no rate policy exceeds an unverified limit and none claims a verified one |

## 4. What this matrix is not

It is not an authorization, not a schedule commitment, and not a substitute for the
frozen contract. Where the books are silent (budgets, some file names), the row says
so. Where a real path is blocked, the blocking dependency is named.
