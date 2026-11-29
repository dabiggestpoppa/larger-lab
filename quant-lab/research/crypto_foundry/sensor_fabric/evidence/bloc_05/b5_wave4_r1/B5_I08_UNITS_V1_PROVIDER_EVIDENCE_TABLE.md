# B5_I08_UNITS_V1 - provider, unit and methodology evidence table

**Status: evidence inventory for a LATER decision. Nothing here admits anything.**

This table lists exactly what would have to be evidenced for a scoped admission
of `B5_I08_UNITS_V1`. Every row is currently `NO_RATIFIED_EVIDENCE`: no provider
capture has been ratified, so no field's native unit is admitted and every
USD-derived value stays a typed blocked value.

Engineering has not filled any evidence cell from memory, provider websites or a
single unratified capture. An empty cell is the finding.

---

## 1. Fields whose native unit is a pure scalar

| Family | Canonical field | Native unit candidate | Conversion needed | Evidence reference | State |
|---|---|---|---|---|---|
| OI | `value_native` (contracts) | `CONTRACTS` | none (scalar) | — | `NO_RATIFIED_EVIDENCE` |
| OI | `value_native` (base asset) | `BASE_ASSET` | none (scalar) | — | `NO_RATIFIED_EVIDENCE` |
| Book | `quantity_native` | `BASE_ASSET` / `CONTRACTS` / `QUOTE_ASSET` | none (scalar) | — | `NO_RATIFIED_EVIDENCE` |
| Positioning | `value_native` (ratio) | `RATIO` | none (scalar) | — | `NO_RATIFIED_EVIDENCE` |
| Funding | `rate_native` | `RATE` per interval | none (scalar) | — | `NO_RATIFIED_EVIDENCE` |
| Basis | `value_native` | `PRICE` / `BPS` | none (scalar) | — | `NO_RATIFIED_EVIDENCE` |

## 2. Fields that would need a methodology to become USD

| Derived field | Depends on | Methodology entry required | Evidence reference | State |
|---|---|---|---|---|
| `oi_usd` | contracts × contract multiplier × price | `B5_I08_UNITS_V1` contract-multiplier table | — | `BLOCKED` |
| USD notional from a rate | rate × notional basis | funding-interval and notional-basis definitions | — | `BLOCKED` |
| Quote-asset conversion | quote asset × FX basis | FX basis and quote-asset table | — | `BLOCKED` |

## 3. Per-provider capture requirements

For each provider (`BINANCE_USDM`, `OKX`, `DERIBIT`, `BYBIT`, `KRAKEN`, `GATE`)
the admission needs, at minimum:

1. one ratified capture per field, with the raw bytes retained and hashed;
2. the provider's own unit documentation, quoted and versioned;
3. the exact native token the adapter reads, and the reading it maps to;
4. a linear case and an inverse case for every contract type used;
5. a negative case: a field whose unit the documentation does not state, which
   must stay `UNKNOWN` and blocked.

No row above has 1-5. That is the whole reason Option C (defer) is recommended.

## 4. What the operator's later decision must contain

```
methodology_version:  b5-i08-units-<n>
fields_admitted:      <family>.<field> -> <unit reading>, per provider
conversions_admitted: <derived field> -> <rule id>
evidence_refs:        <capture ids, hashes, doc versions>
excluded:             <fields deliberately left UNKNOWN>
signed_by / signed_at: <operator, instant>
```

Until that exists, `UNIT_GATE` stays `OPEN` and every row in section 2 stays a
typed blocked value. No new conversion architecture is proposed or needed: the
primitives and the refusal surface already exist; what is missing is evidence and
a signature.
