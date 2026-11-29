# B5 I20 / I08 — provider evidence qualification package

**Mission:** `SENSOR-B5-I20-I08-QUALIFICATION-CLOSEOUT-R1`
**Label:** `SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT`
**Target:** `B5_I20_I08_OPERATOR_QUALIFICATION_PACKAGE_READY`
**Accepted implementation:** `8a1bc2d1072d5bb599ec6abce2fe85b0cf37fcb0`
**Accepted candidate:** `12298a610d8490f1f5272c8806015faec37c3af2`
**Final canonical publication:** `15dbd38a00020ccfa0423bfe515650b42d350860`

This lane qualifies **evidence**, not implementation. It does not reopen the
bounded implementation acceptance, does not rerun the canonical suite, and does
not audit production security again. Production code is untouched.

---

## 0. Measured result in one table

| Measure | Before (r5) | Now | Evidence |
|---|---|---|---|
| Retained captures | 20 | **20** (byte-identical) | `results/01_inventory.json` |
| Executed through a production normalizer | 12 | **18** | `results/03_reexecution.json` |
| Native values preserved | 12 | **18** | `results/03_reexecution.json` |
| Native-unit semantics documented | 0 | **18** | `results/02_docs_index.json` |
| Authenticated (operator-ratified) | 0 | **0** | `results/06_authority_records.json` |
| `READY_FOR_OPERATOR_REVIEW` | 0 | **17** | `results/04_coverage_matrix.json` |
| `SEMANTIC_CONFLICT` | 0 | **1** | Kraken book ordering |
| `CAPTURE_INCOMPLETE` | 1 | **1** | OKX positioning provenance |
| `UNSUPPORTED` | 1 | **1** | Deribit board summary |
| Admitted methodology | none | **none** | `results/05_methodology_proposal.json` |
| Signed authority records | 0 | **0** | `results/06_authority_records.json` |

**`READY_FOR_OPERATOR_REVIEW` is not `APPROVED`.** No fixture is ratified, no
methodology entry is written, no authority record is signed, no manifest exists
or changed.

Probe: **11/11 checks pass** (`results/08_checks.json`). Reproduce with
`probes/probe_qualification_r1.py` and the environment in §9.

---

## 1. Updated evidence inventory — `results/01_inventory.json`

Twenty captures, 20/20 present and hash-identical to the reviewed digests. No
payload was added and none was re-downloaded into the corpus. Composition is
unchanged: 13 payloads in the `C:\tmp\b5r2\raw` authorised store, 6 in
`C:\tmp\b5-wave3-i20\raw`, and 1 in-repo fixture
(`CAP-KRAKEN-BOOK-METRIC-BTC-INVERSE-001`).

The corpus is deliberately **not committed**: raw provider bytes stay in the
external approved store and are addressed by SHA-256, exactly as in the r5
disposition. Only the manifests, digests and derived tables are tracked here.

---

## 2. First-party documentation index — `results/02_docs_index.json`

Twenty semantic rows, each carrying the official source URL, the retrieval
instant (`2026-11-29T19:10:00Z`), the exact field definition quoted from the
document, the instrument or contract class it governs, the digest of the
artefact that was read, the limitations, and whether the definition actually
governs the retained payload.

Nine public instrument-metadata artefacts were read and pinned by digest:
OKX `BTC-USDT-SWAP` / `BTC-USD-SWAP` / `ETH-USDT-SWAP`, Deribit
`BTC-PERPETUAL` / `ETH-PERPETUAL`, Gate delivery `BTC_USDT_20261225`, Kraken
instruments and Kraken hourly funding history.

No community post, no inferred arithmetic and no other exchange's convention is
used as a definition anywhere. Two rows are explicitly marked
**inapplicable to the payload** (`OKX-POS-01`, `KRKN-METRIC-01`) because the
first-party document does not settle the question the retained bytes raise.

**Current documentation is kept separate from historical PIT contract
metadata.** Every multiplier row carries a `limitation` saying a value read on
2026-11-29 does not establish the value in force at an arbitrary historical
instant, and that the contemporaneous check is the payload's own published
quantities (§5).

---

## 3. Production-execution results — `results/03_reexecution.json`

Eighteen of twenty fixtures now run the **accepted** production normalizers
(`normalize_open_interest`, `normalize_funding`, `normalize_book_snapshot`,
`normalize_book_metric`, `normalize_trade`, `normalize_liquidation`,
`normalize_basis`) from candidate `12298a610`. All eighteen preserve the native
value. **No record carries a methodology version** — the canonical block stays
empty because no entry is admitted, which is the intended fail-closed state.

Two production contract laws were observed enforcing themselves, not merely
described:

* `LiquidationObservationInput` **refused** a `liquidation_event_id` on an
  aggregate scope: no single underlying event may be invented from a bucket.
* `TradeObservationInput` emitted `quantity_base` blocked under
  `B5_I04B_CONVERSION_V1` and `notional_usd` blocked under `B5_I08_UNITS_V1`.

`UNEXECUTED` is a measured result, not an error: each of the two carries its
exact blocking artefact and remediation in `results/03_reexecution.json`.

---

## 4. Coverage matrix — `results/04_coverage_matrix.json`

Every fixture carries exactly one classification, and the matrix is built from
provider × sensor family × instrument cells rather than from provider counts.
Twenty measured cells and **29 missing cells** are enumerated explicitly,
including cells such as Deribit linear open interest, Kraken open interest and
Gate basis on a perpetual. Resolving existing fixtures was prioritised over
expanding the corpus; the absent cells are stated so nobody mistakes 20 captures
for coverage.

---

## 5. Why the definitions are trusted on *these* bytes

A definition is only evidence if it reproduces the payload it is applied to.
Every identity below was recomputed from the retained bytes and **agrees
exactly** (`results/04_coverage_matrix.json` → `definition_payload_identities`):

| Capture | Identity | Result |
|---|---|---|
| OKX OI BTC linear | `oi × ctVal(0.01 BTC) == oiCcy` | 32,031.6505000001496 = 32,031.6505000001496 |
| OKX OI ETH linear | `oi × ctVal(0.1 ETH) == oiCcy` | 673,063.5900000014 = 673,063.5900000014 |
| OKX OI BTC inverse | `oi × ctVal(100 USD) == oiUsd` | 679,024,400.000000067 = 679,024,400.000000067 |
| Deribit trade BTC inverse | `amount == contracts × contract_size(10 USD)` | holds for all 5 trades |
| Kraken book BTC | `max-price bid == ticker bid/bidSize` | [59,900, 0.1867] = [59,900, 0.1867] |
| Gate delivery basis | `basis_value == mark_price − index_price` | 360.35 = 59,604.94 − 59,244.59 |

This is why a *current* multiplier is usable here without pretending it is a
historical one: the payload itself contains the contemporaneous check.

---

## 6. Corrections to the r5 operator-action matrix

Six claims in `b5_final_closure_r5/results/07_i20.json` were **contradicted by
the retained bytes**. The corrections are recorded, not silently applied
(`results/08_checks.json` → `corrections`).

1. **Gate basis was never capture-incomplete.** The retained delivery payload
   carries `basis_rate: "0.082225"` and `basis_value: "360.35"`, and
   `basis_value` is exactly `mark_price − index_price`. The r5 claim that "the
   captured contract detail carries no basis field at all" is false. A fresh
   retrieval of the same endpoint returns the same key set, confirming both are
   native fields.
2. **The Gate funding interval was not assumed.** The retained contract document
   carries `funding_interval: 28800` and `funding_next_apply: 1795852800`.
3. **The Gate multiplier was not in another endpoint.** The retained ticker
   carries `quanto_multiplier: "0.0001"` in the same object as `total_size`.
4. **The Kraken book *is* price-ordered.** The r5 claim that its "field
   semantics are unresolved" misread a real resting order (price 1, size 140) as
   a broken sort. Asks ascend as documented; bids ascend **against** the
   document; the contemporaneous ticker resolves which end is the best bid.
5. **Kraken `PF_XBTUSD` is not an inverse contract.** First-party instrument
   metadata says `type: flexible_futures` (multi-collateral, `contractSize: 1`,
   base BTC) — the inherited `INVERSE_PERPETUAL` label is wrong. This also
   dissolves the r5 open interest reading: 2,049.3655 is base-currency units,
   not a contract count of USD face.
6. **OKX positioning is capture-incomplete, not documentation-incomplete.** The
   documentation *does* distinguish the currency and contract Rubik scopes; what
   is missing is the capture's own request scope, and both endpoints return the
   same `[ts, ratio]` shape so the bytes cannot recover it.

None of these change a code path. They change what the operator is being asked
to decide.

---

## 7. Methodological boundaries this lane held

* **Native preservation ≠ authenticated semantics.** 18 fixtures preserve bytes;
  **0** carry a ratified unit reading.
* **Provisional readings are labelled, not promoted.** `CONTRACTS`, `USD`,
  `RATE_FRACTION` and `BASE_ASSET` are labels on preserved values.
* **Kraken analytics units stay unresolved.** The schema publishes the band and
  size labels in the *field names* and states no unit, currency or denominator
  for either series. They were not inferred from magnitude.
* **Gate `basis_rate` stays undocumented.** It reads `0.082225` in both the
  retained and a fresh capture while `basis_value` moved 360.35 → 355.11, so it
  is not a function of the observation; its annualization and denominator are
  unstated and were not derived. `basis_value` alone is proposed for admission.
* **No USD-derived value exists.** `oi_usd`, notional, liquidation notional and
  funding payment remain typed blocked values.
* **The retained capture is never edited.** Where a payload was really
  deficient (OKX positioning scope), the original is preserved and a replacement
  is specified, not fabricated.

---

## 8. Method, authority and remaining work

* `results/05_methodology_proposal.json` + `docs/NATIVE_UNIT_METHODOLOGY_PROPOSAL.md`
  — `b5-i08-units-2`, five tiers A–E, proposed **not admitted**, with the
  narrowest defensible surface and the five controls required before admission.
* `results/06_authority_records.json` + `docs/AUTHORITY_DECISION_RECORDS.md`
  — ten operator decisions, each stating what it **authorizes** and what it
  keeps **prohibited**. **0 of 10 granted.** No operator identity, signature,
  store id, entity or manifest root is invented; each record names exactly which
  missing detail blocks it.
* `results/07_remaining.json` — six unresolved semantics with their resolution
  path, the second-host reproduction requirement (**NOT MEASURED**: one physical
  host), and the seven exact actions for full I23 certification.

---

## 9. Reproducing this package

```bash
export B5_LAB=<worktree at 12298a610>/quant-lab
export B5_I20_R3=<this repo>/.../b5_final_acceptance_r3/results/04_i20_execution.json
export B5_META=<dir containing meta/*.json>
export B5_OUT=<output dir>
python probes/probe_qualification_r1.py      # 11/11 checks, exit 0
```

The nine metadata artefacts are **not committed** (same policy as the raw
corpus) and are addressed by digest. Re-fetch them from the documented public
endpoints, unauthenticated, with a research user agent:

```bash
curl -s "https://www.okx.com/api/v5/public/instruments?instType=SWAP&instId=BTC-USDT-SWAP"
curl -s "https://www.okx.com/api/v5/public/instruments?instType=SWAP&instId=BTC-USD-SWAP"
curl -s "https://www.okx.com/api/v5/public/instruments?instType=SWAP&instId=ETH-USDT-SWAP"
curl -s "https://www.deribit.com/api/v2/public/get_instrument?instrument_name=BTC-PERPETUAL"
curl -s "https://www.deribit.com/api/v2/public/get_instrument?instrument_name=ETH-PERPETUAL"
curl -s "https://api.gateio.ws/api/v4/delivery/usdt/contracts/BTC_USDT_20261225"
curl -s "https://futures.kraken.com/derivatives/api/v3/instruments"
curl -s "https://futures.kraken.com/derivatives/api/v3/historical-funding-rates?symbol=PF_XBTUSD"
```

Live values move; the *fields* and the definitions do not. A re-fetched
multiplier must be re-checked against §5 before reuse.

---

## 10. What this package is not

* Not an operator grant, a signature, a manifest, a gate promotion, a merge, or
  Bloc 6 advancement.
* Not a provider approval or a corpus expansion.
* Not a claim of cross-host reproducibility.
* Not organizationally independent: it is a second-agent technical verification.
