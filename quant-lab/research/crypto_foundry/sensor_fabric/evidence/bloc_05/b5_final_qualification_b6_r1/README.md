# B5 I20 final scoped operator decision package

**Mission:** `SENSOR-B5-QUALIFICATION-FINAL-B6-VERIFICATION-R1`
**Label:** `SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT`
**Target:** `B5_I20_FINAL_SCOPED_OPERATOR_DECISION_PACKAGE_READY`
**Qualification publication:** `25020de07781ef8dba95836ebcf64d91d07a5886`
**Final accepted candidate:** `12298a610d8490f1f5272c8806015faec37c3af2`
**Bloc 5 ratification / Bloc 6 plan:** `d614c8960d7aa9ec5f5f4299dab1c20ff689f54a`

This lane closes the *evidence* lane. It does not reopen the bounded Bloc 5
implementation, does not re-execute the canonical suite, does not audit
production security again and does not touch production code.

---

## 0. What changed, in one table

| Measure | At `25020de07` | Now | Evidence |
|---|---|---|---|
| Retained captures | 20 | **20, byte-identical** | `results/01_provider_evidence.json` |
| Payloads added | 0 | **1** (OKX positioning replacement) | §1, stored outside the corpus |
| Payloads modified | 0 | **0** | `06_checks.json` A-01, A-04 |
| OKX positioning scope | "not recoverable" | **population measured; request recorded** | `docs/OKX_POSITIONING_REPLACEMENT.md` |
| Contract classes populated | 0 / 20 | **20 / 20** | `results/02_coverage_matrix_v2.json` |
| Coverage contradictions | 1 | **0** | A-07 |
| Declared cells still missing | 4 | **3** (one was a contradiction, not a gap) | `missing_required_cells` |
| Methodology | 5 tiers, admitted 0 | **17 fields, 7 multipliers, 4-way evidence, admitted 0** | `results/03_methodology_field_schedule.json` |
| Authority records | 10 unsigned | **3 schema ids, 2 supported kinds, 4 named mismatches, 0 signed** | `results/04_authority_package.json` |
| Second host | NOT_MEASURED | **NOT_MEASURED** (portable handoff published) | `docs/SECOND_HOST_HANDOFF.md` |
| Probe | 11 / 11 | **20 / 20**, exit 0 | `results/06_checks.json` |
| Approved captures | 0 | **0** | A-19 |
| Admitted methodology | 0 | **0** | A-19 |
| Operator signatures | 0 | **0** | A-19 |

The eighteen normalizer executions and their native-value preservation are
**carried forward** from `25020de07`; this lane did **not** re-run them and makes
no new execution claim.

---

## 1. Targeted provider evidence

**OKX positioning — resolved by measurement, not by assertion.**
The retained capture records no request, so its scope is not recoverable from its
own bytes. It *is* identifiable by value replication: a fresh currency-scoped
request reproduces the retained series exactly at **351/351** shared timestamps,
while the instrument-scoped and top-trader series are different populations. The
replacement capture was then acquired with the request, parameters, response
headers, window and digest preserved, and the retained original left untouched.

Two consequences, both recorded rather than glossed:

* the retained row's instrument label `BTC-USDT-SWAP family` is **withdrawn** —
  the series is currency-wide, and an instrument-level claim is not supported;
* the first-party definition gives `ratio | Long/Short ratio` and nothing about
  whether the denominator counts accounts or positions, so the field is
  **PARTIAL**, not fully qualified. Partial field readiness is not complete
  semantic approval.

**Gate basis.** `basis_value == mark_price − index_price` recomputes exactly
(360.35 = 59,604.94 − 59,244.59) and is proposed for **field-level** admission as
`ABSOLUTE_PRICE`. `basis_rate` stays excluded: it read `0.082225` in both
retrievals while `basis_value` moved, so it is not a function of the observation,
and the venue publishes no formula, denominator or period.

**Kraken book.** The documented contract says bids are *sorted descending by bid
price*. The retained bytes ascend — and so does a **fresh, unauthenticated
response from the documented endpoint** (1,184 bids ascending, first level
`[1, 1332.37]`). The deviation is the **producer's**, not our capture pipeline.
A deterministic, position-independent transformation (`T_book_sort_by_price`) is
specified and corroborated by the venue's own ticker, and it stays **unadmitted**:
`SEMANTIC_CONFLICT` is retained.

**Kraken analytics.** `liquidity_*` and `slippage_*` keep **UNKNOWN** units. The
fixture may be reviewed for native preservation; the metrics are not numerically
poolable and the row says so.

## 2. Corrected accounting

The r5 matrix marked `CAP-OKX-OI-BTC-INVERSE-001` `READY` **and** declared
`OKX_SWAP|MECHANICAL_OPEN_INTEREST|INVERSE_PERPETUAL` `COVERAGE_CELL_ABSENT`.
`BTC-USD-SWAP` is `ctType=inverse`, so the capture *is* that cell: the matrix had
counted an instrument label and a contract class as two different things. The
contradiction is resolved to `AVAILABLE_NOT_APPROVED`, and the probe now asserts
that **no cell is both measured and declared absent**.

All 20 `inherited_contract_class` values were null; they are now populated from
first-party instrument metadata, with the source URL per row.

Cell states are separated explicitly — required frozen fixtures, 23 optional
provider×family combinations, one measured unsupported combination, three
declared-but-missing cells, and every measured cell listed as available but
unapproved. The frozen requirement is quoted (`SENSOR-B5-I20 — provider golden
semantic fixtures`): it mandates **no Cartesian product**, so no corpus expansion
was performed to fill one.

## 3. Methodology — field-level, versioned, unadmitted

`b5-i08-units-2` is narrowed from five tiers to a **field-and-instrument
schedule**: 17 fields, 7 multipliers, each multiplier carrying four separated
columns (current metadata, contemporaneous payload, historical PIT validity,
arithmetic corroboration). No multiplier has an established historical interval;
arithmetic agreement is corroboration, not a validity period.

Tier C does not open tier D: C1 yields a base quantity, C2 reproduces the venue's
own quoted USD face value under a distinct field id, and C3 (base→quote) is
blocked outright because no price is admitted. D, E, funding annualisation, the
Kraken analytics units, the positioning denominator and `basis_rate` are blocked
**by field id**, not by arithmetic feasibility.

## 4. Authority package

The package separates what the code **already defines** from what an operator
might wish to sign. Three schema identifiers exist
(`b5-replay-evidence-record-binding-2`, `b5-operator-custody-source-authority-1`,
manifest schema `b5-i09p2a-1`), and the implementation supports exactly **two**
record kinds: `TRADE` and `LIQUIDATION`. All eight measured families are
therefore *not* presented as replay-bindable.

Four exact mismatches are named — six families have no record kind, the corpus
spans three stores but a grant names one, raw T0 captures carry no T1 record
identity to bind, and both admission sets are code constants that a signature
alone cannot change. The shipping manifest root
(`3d707c59…`, `artifacts == {}`) approves nothing.

## 5. Second host

**NOT_MEASURED.** One physical host; two worktrees, two temporary roots or two
virtual environments on one machine are not a second host. A checksum-pinned
portable handoff for the accepted I22 slice is published with the exact expected
digests; the 5,395-node canonical suite is not repeated.

---

## 6. Reproducing this package

```bash
cd evidence/bloc_05/b5_final_qualification_b6_r1
export B5_I20_R3=<repo>/quant-lab/.../b5_final_acceptance_r3/results/04_i20_execution.json
export B5_REPL=C:\\tmp\\b5-wave3-i20\\replacements
python probes/probe_final_r1.py       # 20/20 checks, exit 0
```

The replacement capture is re-fetched, unauthenticated, with a research user
agent:

```bash
curl -s -A 'senate-research/1.0' \
  'https://www.okx.com/api/v5/rubik/stat/contracts/long-short-account-ratio?ccy=BTC&period=5m'
```

Live values move; the request, the fields and the population do not.

## 7. What this package is not

Not an approval, a signature, an admission, a manifest, a gate promotion, a merge
or Bloc 6 advancement. Not a corpus expansion beyond the one specified
replacement. Not a cross-host reproducibility claim. Not organizationally
independent.
