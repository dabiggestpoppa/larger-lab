# Acceptance record — R6

**Label:** SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT
**Target:** `B6_FINAL_BOUNDED_ACCEPTANCE_B7_INDEPENDENT_READINESS_READY`
**Verdict:** `B6_BOUNDED_ACCEPTANCE_HELD_ON_HEALTH_CONDITION_B7_READINESS_READY`
— **the target is withheld, not granted.**

## 1. Why the target is withheld

The mission asks this record to close one carried condition and then publish the
unqualified target. The condition is not closed, and no correction exists to
close it.

`health_of_dimension_states` at every published commit reachable in this mission
(`7d75db25`, `83bf4e0f6`, `00ab61b7`) still takes

```python
(integrity, semantic, revision, freshness, status, quarantined)
```

— no replay, time or identity input. Five of the nine controls fail:

- `R6-H01` all three axes return one value across all six declared states;
- `R6-H02` semantic `PARTIAL` → `HEALTHY` while `ACCEPTABLE_WITH_FLAGS` → `DEGRADED`;
- `R6-H03` `UNKNOWN` on replay/time/identity is indistinguishable from `VERIFIED`;
- `R6-H04` `BLOCKED`/`QUARANTINED` are unrestricted on those three axes;
- `R6-H09` fifteen non-passing cells reproduce the baseline exactly.

Four controls pass, and they matter as much: the severity order is intact
(`R6-H05`), the diagnostics survive (`R6-H06`), strict replay eligibility is still
decided by the hard-gate classifier across 30/30 cells (`R6-H07`), and a healthy
row still reads `HEALTHY` (`R6-H08`).

Nothing here reopens Bloc 6's accepted mechanisms. The gate classifier, the
eligibility boundary, the lineage and the diagnostics are all sound. What is
missing is one function's input set and one branch — a reporting contradiction,
not a broken quality plane.

The control set is **adaptive**: it reads the function signature at runtime and
will grade a corrected function (either explicit per-axis parameters or one
mapping parameter) without being rewritten. Closing the condition requires no new
probe, only the correction.

## 2. A. The condition

See `01_HEALTH_CONDITION.md`. Status: **OPEN**, candidate
`7d75db25`, correction present: **no**.

## 3. B. Candidate and canonical reconciliation

Inherited, not re-derived:

| Item | Value |
| --- | --- |
| Accepted final candidate | `7d75db2560e5b2745cd68e0c0dd9cce94b110472` |
| Anchored run | `b6-i16-closure-r5-final` — 5,876 collected / 5,865 passed / 0 failed / 0 errored / 11 skipped, digest `ee51ef5c…`, reconciled 17/17 + 10/10 + 8/8 in R5 |
| Canonical publication | `83bf4e0f656e8371e57967dd55eeb297a94896a9` |
| Production tip seen | `00ab61b77b2b9d8c0e0149c7d537838218c5747d` |

**No regression was launched, and none is needed**: this mission changed no
production file, so the previously accepted green evidence still describes the
code. Where a future correction lands, its own anchored run is required before its
candidate can be accepted — the R5 rule, unchanged.

## 4. C. Bounded Bloc 6 implementation acceptance

Stands as granted in R5, with its carried conditions updated:

| Condition | State |
| --- | --- |
| strict replay eligibility (`I16-06b`) | **CLOSED** at `7d75db25` |
| observation-health surface (`I16-06b/health`) | **OPEN** |
| real-data authority | **NOT GRANTED** — `ADMITTED_GENERATION_DIGESTS` is empty; a deployment precondition, not a defect |

## 5. D. Bloc 7 dependency matrix

`02_BLOC_07_AUTHORIZATION_TIERS.md` separates six authorizations that must not be
treated as interchangeable: offline synthetic mechanism implementation (granted),
real acquisition, real T1 normalization/admission, real research-readiness claims,
pilot acceptance, full historical sweep (all withheld). Nine of the twenty-five
staged commits are writable today; five need the health correction before their
outputs can be trusted; two need the operator.

An addendum is appended to the previous matrix
(`b6_final_independent_closure_r5/docs/05_…` §6) rather than editing it, so the R5
record stays as published.

## 6. E. Historical feasibility

`03_HISTORICAL_FEASIBILITY.md`, generated from existing Bloc 2/3 evidence — no
provider contacted. BTC: 34 rows, 21 verified, earliest `2021-06-15`. ETH: one
instrument, one sensor (`PI_ETHUSD` open interest from `2024-06-15`). SOL and XRP:
no rows at all, `UNMEASURED` everywhere. The 2020-06 horizon is covered by nothing,
and unit clarity, pagination quality and semantic equivalence class are
`NOT_RECORDED` on all 35 rows.

## 7. F. Pilot oracles

`04_PILOT_ORACLES.md`: fourteen controls, one per requirement the mission named,
each with a discriminator that must fail and a false-pass guard. 7/7 structural
audit. Nothing implemented, no data acquired.

## 8. G. Operator requirements and counting units

`05_OPERATOR_REQUIREMENTS.md`. The duplicate-counting limitation is measured, not
quoted: the same member four times gives `row_count = 4` with one distinct
observation. The contract fixes the four counting units (acquired records, unique
observations, coverage windows, independent sources) and forbids deriving
coverage, completeness or quorum from row arithmetic. Bloc 6's row-count semantics
are unchanged.

## 9. What would make this record grant the target

1. A published health correction whose immutable SHA is on a branch.
2. `r6_health_controls.py` against that candidate returning `condition: CLOSED`
   (all nine controls PASS, including `R6-H07` and `R6-H08` — the correction must
   not trade away eligibility or degrade healthy rows).
3. Its own anchored canonical execution, reconciled the way R5 reconciled
   `7d75db25`.

Then the target is grantable without further negotiation, because the controls
already exist and are already the acceptance criterion.

## 10. Scope

No production change, no Bloc 5 reopening, no generalized audit expansion, no
provider collection, no methodology admission, no authority activation, no
production merge, no Bloc 7 implementation. The six original findings, the four
I16 residuals and the anchored execution are accepted from R5 and were not
re-audited.
