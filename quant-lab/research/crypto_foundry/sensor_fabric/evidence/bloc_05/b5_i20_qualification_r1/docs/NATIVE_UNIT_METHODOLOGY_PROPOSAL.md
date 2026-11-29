# B5_I08_UNITS_V2 — native-unit methodology proposal

**Status: `PROPOSED_NOT_ADMITTED`. This document prepares an operator decision
and makes none.**

Supersedes `b5-i08-units-1`, which was never admitted. Label:
`SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT`.

Machine-readable twin: `results/05_methodology_proposal.json`.

---

## 0. What changed since the V1 decision package

V1 recommended *Option C (defer)* because no provider field had first-party
documentation behind it. The provider documentation now exists, and eighteen
fixtures preserve their native values under it. What has **not** changed is the
absence of a signature, so `UNIT_GATE` stays **OPEN** and every derived USD
field stays a typed blocked value.

V1's objection — "admitting a field table whose evidence is a single capture
freezes a snapshot as a definition" — is answered structurally, not verbally:
every multiplier in tier B ships with an identity check that the retained payload
reproduces (§B.3). A field table whose rows each reproduce the bytes they are
applied to is not a snapshot frozen into a definition.

---

## A. Documented native-unit readings

Admissible as **native** readings. None of these is a conversion.

| Provider | Field | Native unit | Documented by |
|---|---|---|---|
| OKX | `oi` | `CONTRACTS` | "Open interest in number of contracts" |
| OKX | `oiCcy` | `BASE_ASSET` | "Open interest in number of coin" |
| OKX | `oiUsd` | `USD` | "Open interest in number of USD" |
| OKX | book `level[1]` | `CONTRACTS` | "number of contracts for derivatives" |
| OKX | trade `sz` | `CONTRACTS` | "For FUTURES / SWAP / OPTION, the unit is contract" |
| OKX | liquidation `details[].sz` | `CONTRACTS` | "For FUTURES/SWAP, the unit is contract" |
| OKX | `fundingRate` | `RATE_FRACTION` per interval | "Current funding rate" + interval rule |
| Deribit | book `level[1]` | `USD` | amount units + `contract_size` |
| Deribit | trade `amount` | `USD` | "For perpetual and inverse futures the amount is in USD units" |
| Deribit | `open_interest` | `USD`, **8-hour lagged** | same sentence + lag sentence |
| Gate | `funding_rate` | `RATE_FRACTION` per `funding_interval` | "Current funding rate" / "Funding application interval, unit in seconds" |
| Gate | `basis_value` | `ABSOLUTE_PRICE` | "Fair basis value" |
| Kraken | `relativeFundingRate` | `RATE_FRACTION` per 1 h | "The current relative funding rate" + per-hour specification |
| Kraken | book `level[1]` | `BASE_ASSET` | `contractSize: 1`, base BTC, ticker definitions |

**Interval rule (OKX), quoted from the venue:** "users should focus on the
difference between `fundingTime` and `nextFundingTime` fields to determine the
funding fee interval of a contract." The 28,800 s interval in both retained OKX
funding captures is therefore a *documented derivation*, not an assumption, and
it is cross-checked against `fundingTime − prevFundingTime`.

**Deliberately excluded from tier A:** OKX Rubik positioning (scope
unrecoverable), Gate `basis_rate` (convention undocumented), Kraken analytics
`liquidity_*` and `slippage_*` (units undocumented), and every annualized
funding rate.

---

## B. Contract multiplier interpretation

Proposed rule, exactly as the venue states it:

```
linear : notional_quote = CONTRACTS x ctVal x markPx      (ctVal in base asset)
inverse: notional_usd   = CONTRACTS x ctVal               (ctVal in USD, fixed)
```

### B.1 Values proposed for admission (seven instruments)

| Instrument | Class | Multiplier |
|---|---|---|
| OKX `BTC-USDT-SWAP` | linear | `ctVal = 0.01 BTC`, `ctValCcy = BTC` |
| OKX `BTC-USD-SWAP` | inverse | `ctVal = 100 USD`, `ctValCcy = USD`, settles in BTC |
| OKX `ETH-USDT-SWAP` | linear | `ctVal = 0.1 ETH` |
| Deribit `BTC-PERPETUAL` | reversed | `contract_size = 10 USD` |
| Deribit `ETH-PERPETUAL` | reversed | `contract_size = 1 USD` |
| Gate `BTC_USDT` | direct | `quanto_multiplier = 0.0001 BTC` |
| Kraken `PF_XBTUSD` | `flexible_futures` | `contractSize = 1`, base-unit quantity |

### B.2 What a multiplier may not be used for

A multiplier read on 2026-11-29 is **current documentation**, not historical
PIT contract metadata. It may not be applied to an observation from an arbitrary
past instant. Where the observation must be converted, the multiplier must come
from a contract-terms snapshot contemporaneous with that observation, or from the
payload's own published quantities.

### B.3 The contemporaneous check that licenses these rows

Each multiplier was validated against the retained bytes and agrees exactly:

```
OKX oi x 0.01        == oiCcy      (32,031.6505000001496)
OKX oi x 0.1         == oiCcy      (673,063.5900000014)
OKX oi x 100         == oiUsd      (679,024,400.000000067)
Deribit amount       == contracts x 10 USD   (all 5 retained trades)
```

A future multiplier change would break these identities on new captures. That
break is the control: the row fails loudly instead of silently rescaling.

---

## C. Dimension-preserving conversion

Only three conversions are proposed, and each preserves or explicitly changes
dimension under a named rule:

1. `CONTRACTS → BASE_ASSET` via `ctVal`, **linear only** (`quote == USD*`).
2. `CONTRACTS → USD` via `ctVal`, **inverse only** (fixed USD face).
3. `BASE_ASSET → QUOTE_ASSET` **only** with an admitted price observation whose
   instant and availability are recorded; no implicit "latest price".

A conversion that would change dimension without one of these rules is refused
by the existing `BLOCKED_CONVERSION` surface, which this proposal does not modify.

---

## D. USD-derived values — BLOCKED

`oi_usd`, book notional, liquidation notional and funding payment stay typed
blocked values. Reasons, not defaults:

* `oiUsd` and `DERIBIT.open_interest` are **already USD** and are read as native
  USD — they are not derived here, and must not be re-derived.
* A derived USD figure for any other field needs a price basis with a stated
  instant, and no such basis is proposed.
* Deribit `open_interest` is an 8-hour-lagged reading whose lagged reference
  instant the venue does not publish; any USD use must carry a delayed-observation
  convention that does not yet exist.

---

## E. Stablecoin conversion — BLOCKED

No FX basis is admitted. `USDT` is **not** treated as `USD`. Gate `USDT`-settled
notional cannot be called USD on this evidence.

---

## F. The narrowest defensible surface

> **Tier A for the fourteen enumerated fields, plus Tier B for the seven
> enumerated instruments, with Tier D and Tier E blocked, and every unresolved
> field named rather than defaulted.**

That is deliberately smaller than "admit `B5_I08_UNITS_V1`": it admits readings
and multipliers, and admits **no** derived dollar figure.

---

## G. Controls required before any admission

1. An unknown unit token refuses.
2. A field outside the tier-A table refuses.
3. A dimension-changing conversion without a tier-C rule refuses.
4. A derived USD field refuses while tier D is blocked.
5. An operator signature on the version. No engineering artefact, flag,
   environment variable or test seam may stand in for it.

Controls 1–4 already exist in the frozen primitive layer and were not modified.
Control 5 is the only one outstanding, and it cannot be supplied by this lane.

---

## H. Decision record — to be completed by the operator

```
decision:             <A | B | C on the V1 framing, restated for V2>
methodology_version:  <b5-i08-units-2 | NONE>
tiers_admitted:       <A, B, C, D, E subset actually admitted>
fields_admitted:      <list, or NONE>
instruments_admitted: <list, or NONE>
excluded:             <fields deliberately left UNKNOWN>
decided_by:           <operator identity>
decided_at:           <instant>
valid_until:          <instant or NONE>
notes:                <conditions, review date>
```

Until that block is filled and signed, the answer to "may a derived USD value
exist" is **no**, and the code says so with a typed refusal.
