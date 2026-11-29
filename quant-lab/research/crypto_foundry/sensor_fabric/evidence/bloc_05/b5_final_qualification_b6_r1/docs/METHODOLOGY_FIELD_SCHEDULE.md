# Native-unit methodology `b5-i08-units-2` — field-level schedule

**Status:** `PROPOSED_NOT_ADMITTED` (unsigned; admission is an operator act and
cannot be produced by a flag, an environment variable or a test seam)
**Label:** `SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT`
**Supersedes:** the tier-only draft in `b5_i20_qualification_r1`

---

## 1. What is proposed

The **narrowest defensible surface**: tier A native readings for the enumerated
fields, plus tier B multipliers used only through two dimension-preserving
conversions inside the same instrument. Everything outside the table refuses.

| Provider | Instrument | Native field | Native unit | Tier |
|---|---|---|---|---|
| OKX | BTC-USDT-SWAP | `oi` | CONTRACTS | A |
| OKX | BTC-USDT-SWAP | `oiCcy` | BASE_ASSET | A |
| OKX | BTC-USDT-SWAP | `oiUsd` | USD_NATIVE_FACE | A |
| OKX | BTC-USD-SWAP | `oi` | CONTRACTS | A |
| OKX | BTC-USD-SWAP | `oiUsd` | USD_NATIVE_FACE | A |
| OKX | BTC-USDT-SWAP | `book.level[1].sz` | CONTRACTS | A |
| OKX | BTC-USDT-SWAP | `trade.sz` | CONTRACTS | A |
| OKX | BTC-USDT-SWAP | `liquidation.sz` | CONTRACTS | A |
| OKX | BTC-USDT-SWAP | `funding.fundingRate` | RATE_FRACTION_PER_NATIVE_INTERVAL | A |
| Deribit | BTC-PERPETUAL | `book.level[1]` | USD_NATIVE_FACE | A |
| Deribit | BTC-PERPETUAL | `trade.amount` | USD_NATIVE_FACE | A |
| Deribit | BTC-PERPETUAL | `open_interest` | USD_NATIVE_FACE_LAGGED_8H | A |
| Gate | BTC_USDT | `funding.funding_rate` | RATE_FRACTION_PER_NATIVE_INTERVAL | A |
| Gate delivery | BTC_USDT_20261225 | `basis_value` | ABSOLUTE_PRICE | A |
| Kraken | PF_XBTUSD | `ticker.relativeFundingRate` | RATE_FRACTION_PER_HOUR | A |
| Kraken | PF_XBTUSD | `book.level[1].size` | BASE_ASSET | A |
| OKX | BTC currency population | `positioning.ratio` | DIMENSIONLESS_RATIO | A |

No field is poolable across venues under this proposal; `poolable_across_venues`
is `false` on every row.

## 2. Multipliers — four separated columns

Admitting a multiplier is not admitting a USD computation. Each multiplier is
stated with the evidence that supports it and the evidence that does not exist:

| Instrument | Value | Current metadata | Contemporaneous payload | Historical PIT | Arithmetic corroboration |
|---|---|---|---|---|---|
| OKX BTC-USDT-SWAP | 0.01 BTC | `ctVal=0.01, ctValCcy=BTC` | `oi × 0.01 == oiCcy` | **NOT ESTABLISHED** | agrees exactly (32,031.6505000001496) |
| OKX ETH-USDT-SWAP | 0.1 ETH | `ctVal=0.1` | `oi × 0.1 == oiCcy` | **NOT ESTABLISHED** | agrees (673,063.5900000014) |
| OKX BTC-USD-SWAP | 100 USD | `ctType=inverse, ctVal=100` | `oi × 100 == oiUsd` | **NOT ESTABLISHED** | agrees (679,024,400.000000067) |
| Deribit BTC-PERPETUAL | 10 USD | `contract_size=10, reversed` | `amount == contracts × 10` | **NOT ESTABLISHED** | agrees 5/5 trades |
| Deribit ETH-PERPETUAL | 1 USD | `contract_size=1` | no trade payload retained | **NOT ESTABLISHED** | not measured |
| Gate BTC_USDT | 0.0001 BTC | `quanto_multiplier=0.0001` | in the same object as `total_size` | **NOT ESTABLISHED** | not measured |
| Kraken PF_XBTUSD | 1 base unit | `contractSize=1, flexible_futures` | ticker/book identity | **NOT ESTABLISHED** | agrees |

**The arithmetic identity does not establish a validity interval.** Every
historical column stays `NOT ESTABLISHED`: a multiplier read in 2026-11 does not
prove the multiplier in force at an arbitrary earlier observation, and the
contemporaneous check only covers the observation that carries it.

## 3. Tier C and the tier D block

| Id | Rule | Dimension | Opens D? |
|---|---|---|---|
| C1 | `CONTRACTS → BASE_ASSET` via `ctVal` (linear) | base quantity, no price | **No** — a USD number would still need a price |
| C2 | `CONTRACTS → USD_NATIVE_FACE` via `ctVal` (inverse) | the contract's own quoted face value, which the venue itself publishes as `oiUsd` | **No** — this reproduces a native figure, it does not value a position |
| C3 | `BASE_ASSET → QUOTE_ASSET` | valuation | **Blocked outright** — no admitted price observation |

The relationship is therefore: **C is a change of unit inside one published
number; D is a new economic quantity.** D is refused **by field id**
(`oi_usd`, `book_notional`, `liquidation_notional`, `funding_payment`), so a field
on that list refuses even when C2 could arithmetically produce something with the
same value. Admitting a multiplier cannot implicitly activate a USD computation.

## 4. Blocked by field id

| Block | Rule |
|---|---|
| D — USD-derived values | four named field ids refuse |
| E — stablecoin conversion | USDT is not USD; no FX basis is admitted |
| Funding annualisation | rates stay per native interval (1h Kraken, 8h Deribit/Gate, OKX fundingTime-derived) |
| Kraken analytics units | `liquidity_*`, `slippage_*` keep UNKNOWN units; native preservation only |
| Positioning population | readable per record; account-vs-position denominator unresolved; not poolable |
| Gate `basis_rate` | excluded entirely; `basis_value` alone is proposed |

## 5. Controls required before any admission

1. an unknown unit token refuses;
2. a field id outside the table refuses;
3. a dimension-changing conversion refuses;
4. a D-listed field id refuses even when computable via C2;
5. an operator signature on the version — no flag, environment variable or test
   seam substitutes.

Nothing in this document is admitted. **No self-admission.**
