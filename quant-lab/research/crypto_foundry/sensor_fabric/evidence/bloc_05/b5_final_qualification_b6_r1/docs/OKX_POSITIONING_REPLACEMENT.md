# OKX positioning — replacement capture and scope resolution

**Label:** `SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT`
**Retained capture:** `CAP-OKX-POSITIONING-BTC-LINEAR-001` (preserved, unmodified)
**Replacement capture:** `CAP-OKX-POSITIONING-BTC-CCY-REPLACEMENT-001`
**Acquired:** 2026-11-29T19:44:11Z, unauthenticated, HTTP 200

---

## 1. The retained capture's problem

The payload is a `[ts, ratio]` array of 576 five-minute periods
(`sha256 05aeb8e3…`, 14,358 bytes). It records no request URL and no request
parameters. Both the currency-scoped and the instrument-scoped Rubik endpoints
return the same array shape, so **the bytes alone do not identify the
population** — and a currency-level population presented as instrument-specific
would be a fabricated scope.

## 2. How the population was established

The retained series was compared, by value, with three fresh requests:

| Series | Endpoint | Params | Rows | Precision | Shared timestamps with retained | Exactly equal |
|---|---|---|---|---|---|---|
| currency-scoped | `/rubik/stat/contracts/long-short-account-ratio` | `ccy=BTC&period=5m` | 576 | 2 dp | **351** | **351** |
| instrument-scoped | `/rubik/stat/contracts/long-short-account-ratio-contract` | `instId=BTC-USDT-SWAP&period=5m` | 100 | full float | 0 | 0 |
| top-trader | `…-contract-top-trader` | `instId=BTC-USDT-SWAP&period=5m` | 100 | full float | 0 | 0 |
| top-trader by position | `…-top-trader-by-position` | `instId=…` | — | — | — | HTTP 404 |

The instrument-scoped endpoints return only the most recent 100 periods, a newer
window than the retained series, so they cannot overlap it at all; the zero
overlap is a **window** fact, not a value disagreement. What identifies the
retained series is the **351/351 exact reproduction** by the currency-scoped
request.

**This identifies the series.** It does not recover a request log: the retained
capture still contains no URL, and the report says so.

## 3. The replacement capture

| Field | Value |
|---|---|
| Method / endpoint | `GET https://www.okx.com/api/v5/rubik/stat/contracts/long-short-account-ratio` |
| Request | `?ccy=BTC&period=5m` (`begin`, `end` omitted — server default window) |
| Population scope | **currency-wide**: OKX accounts trading BTC instruments, aggregated by the venue |
| Instrument scope | none — this is not one instrument |
| Rows / interval | 576 × 300 s, newest first |
| Window | `1795981200000` → `1795808700000` |
| Bytes / digest | 14,361 / `ff6d0052e55bed472bcc3045f5b9b2f16bc19131ace1f65355fcf4b5d198d7d7` |
| Headers | stored beside the body, `sha256` computed by the probe (never asserted in data) |
| Storage | `C:\\tmp\\b5-wave3-i20\\replacements\\` — outside the corpus, addressed by digest |

The retained original is **not** replaced on disk, **not** rewritten and **not**
re-downloaded into the corpus. The replacement is an **addition** with its own
capture id; the probe re-verifies the original's digest after acquisition.

## 4. Applicable first-party definition

Source: `https://www.okx.com/docs-v5/en/`, section *Trading Statistics → Get
long/short ratio*, retrieved 2026-11-29T19:44:11Z.

> `ccy | String | Yes | Currency`
> `period | String | No | Period, the default is 5m …`
> `ratio | String | Long/Short ratio`
> `The return value array order is: [ts,ratio]`

Establishes: the field is a **dimensionless ratio**, the series is **scoped by
currency**, the request states which currency, and 5m history is capped at two
days.

Does **not** establish: whether the denominator counts **accounts or positions**,
how an account holding both sides is counted, or whether sub-accounts are folded
into the master. Those are why the field is `PARTIAL`.

## 5. A second population, recorded but not admitted

The instrument-scoped endpoint's own documentation is internally inconsistent: the
description says *"account long/short ratio of a contract"* while the field says
`longShortAcctRatio — Long/short position num ratio of all traders`. Account and
position are not the same denominator. The instrument series is therefore
recorded as a **distinct, unadmitted population**, not used to replace the
currency series and not merged with it.

## 6. Disposition

| Item | State |
|---|---|
| Retained capture | preserved, `CAPTURE_INCOMPLETE` on provenance (its request is unrecorded) |
| Replacement capture | `READY_FOR_OPERATOR_REVIEW`, field readiness **PARTIAL** |
| Instrument label | corrected `BTC-USDT-SWAP family` → `BTC currency population` |
| Unresolved field | `ratio.denominator_population_unit` |
| Admitted | nothing |
