# Historical feasibility, asset priorities and capability-probe requirements

**Planning only. No provider was contacted for this document, and no request was
performed. Archive existence is not continuous coverage.**

Source: independent R6 feasibility inventory
(`b6_final_health_acceptance_b7_readiness_r1/docs/03_HISTORICAL_FEASIBILITY.md`,
`results/02_feasibility_inventory.{json,csv}`), built from
`bloc_02/08_HISTORY_BOUNDARIES.csv` (35 rows),
`bloc_02/13_FINAL_PROVIDER_ROLE_MATRIX.csv` (34),
`bloc_02/02_PROVIDER_COVERAGE_MATRIX.csv` (34),
`bloc_03/FINAL_ADAPTER_READINESS_MATRIX.csv` (17); authority
`c9a91470232f3a44c9497da06bd982a1225bce15`.

---

## 1. What the evidence set actually contains

| Asset | Status | Rows | Verified windows | Earliest verified |
| --- | --- | --- | --- | --- |
| BTC | `EVIDENCE_PRESENT` | 34 | 21 | `2021-06-15` |
| ETH | `EVIDENCE_PRESENT` | 1 | 1 | `2024-06-15` |
| SOL | `NO_EVIDENCE` | 0 | 0 | — |
| XRP | `NO_EVIDENCE` | 0 | 0 | — |

Two facts decide the plan more than any other:

- **The 2020-06 program horizon is not covered by anything.** Every verified window
  in the evidence set begins 2021-06 or later.
- **ETH has one instrument, one sensor, one provider**: Kraken `PI_ETHUSD` open
  interest, `2024-06-15 → 2026-08-23`. There is no verified ETH liquidation,
  funding, trade or book coverage on any provider — and the frozen research
  consumer `LF14` is built on liquidation sign-mechanics.

Thirteen of the 35 rows carry no verified window; six of those are `GEO_BLOCKED`
from the operator region and are recorded as hazards, never worked around.

---

## 2. The claim this inventory does and does not make

| Claim | What was measured | Consequence |
| --- | --- | --- |
| archive existence (every `ERA_BOUNDARY_VERIFIED` window) | a file or endpoint existed and answered at the sampled era boundaries | depth is *plausible*; nothing follows about continuity between boundaries |
| continuous coverage (`AVAILABLE_COMPLETE` / `AVAILABLE_PARTIAL`) | row-by-row presence across the whole span | **not established for any row** |
| live sample (single-point 2026-08 windows) | one endpoint answer, schema parsed | the adapter works; no depth at all |

A boundary-verified window from `2021-06-15` to `2026-06-15` does not assert that
June 2022 — or any hour of it — can be retrieved. Coverage state for every such span
stays `AVAILABLE_PARTIAL` or `UNKNOWN` until a pilot acquires it. The inventory has
21 "verified windows" for BTC and **zero** verified continuous spans.

Three dimensions come back `NOT_RECORDED` on all 35 rows, and a pilot plan that
assumed otherwise would be inventing history:

| Field | Status | Consequence |
| --- | --- | --- |
| unit clarity | `NOT_RECORDED` 35/35 | normalized-unit semantics must be established per sensor before tier C |
| pagination quality | `NOT_RECORDED` 35/35 | archive-vs-API pagination behaviour is unmeasured |
| semantic equivalence class | `NOT_RECORDED` 35/35 | cross-provider comparability is unclassified; quorum must not assume it |

Access classes: 30 `PUBLIC_REST` (6 geo-blocked), 4 `FREE_API_KEY` (Coinalyze only,
`CORROBORATOR`), 1 `COMMUNITY_ARCHIVE` (Bitfinex, corroboration only). No paid or
premium source appears — consistent with frozen `F15`, but a property of the
evidence set rather than a guarantee about future terms.

---

## 3. Acquisition priorities — planning order, not admission

| Priority | Asset | Why it is in this position | What it can support today |
| --- | --- | --- | --- |
| 1 | **BTC** | the only multi-provider, multi-sensor asset; the calibration target and the only asset that can carry the initial multi-provider pilot | liquidation, OI and funding across Kraken, Deribit, OKX (Gate for recent windows), from 2021-06 |
| 2 | **ETH** | required major-asset extension; without it the frozen "BTC + ETH + one alt" pilot breadth cannot be met | one OI instrument (Kraken, 2024-06); no liquidation |
| 3 | **SOL** | initial *proposed* altcoin | nothing measured on any provider or sensor |
| 4 | **XRP** | secondary *proposed* altcoin | nothing measured on any provider or sensor |

These are engineering planning priorities. **None is a universe admission**, none is
evidence of availability, and no priority may be quoted as coverage. Asset
eligibility (tier C admission) and asset priority are different questions with
different grants.

---

## 4. Capability probes required before ETH, SOL or XRP can be planned

Nothing below has been performed. Each row is a *requirement for a future probe*,
runnable only under tier B (operator authorization), and each names the evidence
that would make the answer usable. Probe design follows the counting-unit contract
(`11_COUNTING_UNIT_CONTRACT.md`): a probe asks for distinct window cells, not rows.

### ETH — the gap that blocks the pilot gate

| # | Question | Providers to ask | Evidence that would satisfy it | Fails if |
| --- | --- | --- | --- | --- |
| `P-ETH-01` | does a liquidation series exist with usable depth? | Kraken, Deribit, OKX, Gate | per-window presence for a contiguous month, schema parsed | only a live sample is available |
| `P-ETH-02` | does funding/OI history reach before 2024-06? | Deribit, OKX, Gate | boundary + interior sample at 2021/2022/2023 | only the 2024-06 Kraken row extends |
| `P-ETH-03` | pagination behaviour for the archive vs the REST API | same | measured page sizes, cursor stability, truncation | pagination is capped without an archive path |
| `P-ETH-04` | is `PI_ETHUSD` semantically comparable to venue perpetuals? | Kraken vs Deribit/OKX | declared unit and contract spec per sensor | units differ and are undocumented |

`P-ETH-01` is the blocking one: without an ETH liquidation series, `LF14` has no
ETH input and the pilot's ETH leg is nominal.

### SOL and XRP — unmeasured on every provider and sensor

| # | Question | Providers to ask | Evidence that would satisfy it | Fails if |
| --- | --- | --- | --- | --- |
| `P-SOL-01` | does SOL perpetual history exist at all, and from when? | Binance USD-M, Bybit, OKX, Gate, Deribit | one verified window per provider with an interior sample | archive existence only, no interior retrieval |
| `P-SOL-02` | which sensors are carried (liquidation, funding, OI, trade, book)? | same | sensor × provider presence table | a sensor is assumed because BTC has it |
| `P-SOL-03` | instrument and unit semantics per venue | same | declared contract spec, unit, tick/lot | units undocumented |
| `P-XRP-01` | does XRP perpetual history exist at all, and from when? | Binance USD-M, Bybit, OKX, Gate | verified window with interior sample | archive existence only |
| `P-XRP-02` | which sensors are carried? | same | sensor × provider presence table | inference from another asset |
| `P-XRP-03` | independence of any aggregator row (Coinalyze) from the venue it re-publishes | Coinalyze + venue | resolved source root | two labels counted as two sources |

### Rules for these probes

1. One asset is not evidence about another: a BTC instrument on a venue says
   nothing about that venue's SOL or XRP history.
2. A probe that returns "archive exists" answers `P-*-01` partially and none of the
   sensor, unit or continuity questions.
3. The probe result is recorded per window cell; a count of successful requests is
   not a coverage measurement.
4. No probe may be run under tier A. They are tier B work, and this mission performs
   none of them.

---

## 5. What this document does not decide

- It does not admit SOL or XRP, and it does not select either as a universe member.
- It does not relax the pilot gate's ETH breadth; it records that current evidence
  cannot meet it and leaves the choice (acquire ETH coverage, or explicitly narrow
  the gate) to the operator.
- It does not convert any archive-existence window into a coverage claim, and it
  does not treat the 2020-06 horizon as reachable.
