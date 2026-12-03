# Bloc 7 transition dependency matrix

**Planning only. No Bloc 7 implementation is authorised by this record.**

Sources read for this matrix (frozen, at `f96cf6370`):
`bloc_06/07_BLOC_06_FREEZE_MANIFEST.md` §11 (blocking acceptance gates) and §12
(Bloc 7 handoff); `bloc_06/04_…` §4 (blocking dimensions); `bloc_07/01_HISTORICAL_BACKFILL_PROGRAM_ARCHITECTURE.md`
§1–§9; `bloc_07/07_BLOC_07_FREEZE_MANIFEST.md` F1–F20, §15 (pilot gate), §16.

## 1. The two axes that matter

Bloc 7 has two very different gates, and conflating them is how a synthetic build
gets mistaken for a licensed backfill.

- **Synthetic implementation eligibility** — may a staged implementation commit be
  written and tested with synthetic rows, offline, with no provider contact? This
  depends on the quality plane's *mechanisms* existing, which is what Bloc 6
  bounded acceptance covers.
- **Real-data execution and acceptance** — may a shard actually be acquired from a
  provider, admitted, and used to support a historical research claim? This
  depends on real operator authority, real PIT evidence, approved unit
  methodology, replay admission and custody authorisation, **and** on the quality
  plane's judgement being sound for real rows.

Bloc 6 acceptance in this record satisfies the first and does not satisfy the
second. Nothing below bypasses an explicit frozen entry gate.

## 2. Matrix

| Bloc 7 mechanism | Bounded Bloc 6 acceptance | Full Bloc 6 acceptance | Provider authorisation | Real PIT evidence | Approved unit methodology | Replay admission | Custody authorisation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `I01` models / enums / plan versions | **required** | — | — | — | — | — | — |
| `I02` PIT universe snapshot | required | — | needed to enumerate real contracts | **required** for real lifecycle | — | — | — |
| `I03` deterministic shard planner | **required** | — | required for real shards | required for real shards | — | — | — |
| `I04` resource / rate scheduler | **required** | — | **required** (real limits, F15/F16) | — | — | — | — |
| `I05` storage forecasting | **required** | — | — | — | — | — | **required** for real bytes |
| `I06` shard state / checkpoint durability | **required** | — | — | — | — | — | required for real T0 |
| `I07`–`I14` provider policies (Kraken, Gate, Binance, Bybit, OKX, Deribit, Coinalyze, Bitfinex) | **required** | — | **required per provider** (F15 free-only evidence) | required for real history | — | — | — |
| `I15` gap registry | **required** | — | required to classify real gaps | required (F12 valid zero vs missing) | — | — | — |
| `I16` source revisions / reconciliation | **required** | — | required for real bytes | — | — | **required** for revision acceptance | required for retained old bytes |
| `I17` typed coverage matrix | **required** | — | — | **required** (F3 ragged history is real) | — | — | — |
| `I18` historical redundancy matrix | **required** | — | — | — | **required** (real independence, F14) | — | — |
| `I19` incremental T0→T1→quality chain | required | **required** | required | required | required | **required** | required |
| `I20` event-window coverage / readiness | required | **required** | required | **required** | **required** | **required** | — |
| `I21` sensor-phase checkpoints | required | **required** | required | **required** | **required** | **required** | — |
| `I22` disk / deep-book controls | **required** | — | — | — | — | — | **required** (F8, U2 default off) |
| `I23` adversarial / crash suite | **required** | — | — | — | — | — | — |
| `I24` bounded pilot packet | required | **required** | **required** (§15 pilot) | **required** | **required** | **required** | **required** |
| `I25` final validation / Bloc 8 handoff | required | **required** | required | required | required | required | required |

"Required" means the frozen entry gate is not satisfied without it. "—" means the
mechanism does not depend on that gate.

## 3. Why `I19`–`I21`, `I24`, `I25` need FULL Bloc 6 acceptance

These are the mechanisms that consume the quality plane's *judgement* rather than
its mechanisms:

- `bloc_06/07` §12 item 9 requires "Bloc 6 quality evaluation after each
  shard/window", and `bloc_07/07` F9 states that "every shard flows through
  T0→T1→quality" and that "HTTP success alone cannot produce COMPLETE".
- F17/F18 require incremental validation and scope-aware readiness, which is
  `I20`, and F20 requires the historical truth report, which `I25` produces.
- §15 forbids a full historical sweep before pilot acceptance, and the pilot must
  prove "source independence", "ragged coverage" and "quality/readiness".

Consuming a quality decision means relying on `replay_eligible` and on the batch
row's `health_status`. Today both can be true for a row whose hard gate failed:
`I16-06b` (eligibility) and the batch health surface (fifteen state/axis pairs).
A real readiness claim built on those fields would inherit the contradiction, and
a readiness claim is exactly what `I20` and `I25` emit.

So the honest position is: a **real** `I19`–`I21`, `I24`, `I25` waits for the
carried conditions in `docs/06_CARRIED_CONDITIONS.md` to be repaired. A
**synthetic** implementation of them does not — it can be written and tested
offline, because a synthetic pass carries `real_observation_authority=False` and
cannot be mistaken for a historical claim.

## 4. What Bloc 7 may start on, if authorised later

These are implementation-eligible under this record's bounded acceptance, with
synthetic rows and no provider contact:

`I01`, `I03`, `I04`, `I05`, `I06`, `I15`, `I16`, `I17`, `I18`, `I22`, `I23`, and
the *synthetic* portions of `I19`–`I21`.

Not eligible: any real acquisition, any provider contact, any real admission, and
any readiness claim over real rows.

## 5. Explicit non-authorisations

- No Bloc 7 implementation is authorised by this package.
- No provider collection of any kind.
- No manifest activation, no admission, no production merge.
- `human_review_required = TRUE` remains in force for Bloc 7, per its own freeze
  manifest §18.
- This matrix is a dependency reading, not a gate waiver. If a later mission
  authorises Bloc 7, `bloc_06/07` §11 and `bloc_07/07` §15 still have to be met on
  their own terms.

---

## 6. Addendum — state after the I16 repair (SENSOR-B6-…-B7-READINESS-R1)

Added, not rewritten, so §1–§5 stand as published.

**What changed since §1–§5 was written.** Strict replay eligibility is now closed
at `7d75db25` (accepted in R5, with its own anchored run reconciled there). The
historical quality consumer therefore no longer inherits the *eligibility*
contradiction.

**What did not change.** The descriptive health surface still does not consume the
replay, time or identity axis, and semantic `PARTIAL` still reads `HEALTHY`. No
correction has been published. So the row of §1 that said the quality plane's
judgement is not yet sound enough for real rows **still holds**, for a narrower
reason: not because eligibility is wrong, but because the surface a consumer reads
is incomplete.

**Six authorizations, not two.** §1's two axes are refined into the tiers used by
`bloc_06/b6_final_health_acceptance_b7_readiness_r1/docs/02_BLOC_07_AUTHORIZATION_TIERS.md`:
A offline synthetic implementation (`OFFLINE_IMPLEMENTATION_ELIGIBLE` — eligibility,
not operator-granted authority), B real acquisition, C real T1
normalization and admission, D real readiness claims, E pilot acceptance, F full
sweep (all withheld). Nine of the twenty-five staged commits are writable under A;
five (`I18`–`I21`) produce outputs that must not be trusted until the health
correction lands; `I24`–`I25` need the operator as well.

**Reading §3 again.** The reason `I19`–`I21`, `I24`, `I25` need *full* acceptance
is unchanged and now more precise: they quote quality states into reports and
readiness answers, so a surface that can report `HEALTHY` for a declared
non-passing axis would put that error into a research artifact rather than into a
logged debug value.
