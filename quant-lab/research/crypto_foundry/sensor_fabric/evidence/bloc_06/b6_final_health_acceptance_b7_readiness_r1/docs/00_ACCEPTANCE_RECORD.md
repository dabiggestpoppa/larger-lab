# Acceptance record — R6

**Label:** SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT
**Target:** `B6_FINAL_BOUNDED_ACCEPTANCE_B7_INDEPENDENT_READINESS_READY`
**Verdict:** `B6_HEALTH_CONDITION_CLOSED_CANONICAL_RECONCILIATION_PENDING`
— the health condition is **closed**; the corrected candidate's own anchored run
is the single remaining gate, and this record does not launch one.

## 1. The condition closed; one gate remains

The carried material condition is now closed by an independently measured
correction, and the only thing between this record and the unqualified target is
the corrected candidate's canonical execution — which Agent 1 owns and has not
published at the time of writing. The disposition builder refuses the target until
that file exists, so the gate is in code, not in prose (`remaining_gates`).

**Before:** `health_of_dimension_states(integrity, semantic, revision, freshness,
status, quarantined)` read no replay, time or identity input; five of nine
controls failed (15 cells reproducing the baseline, `PARTIAL` semantic above it).

**After `abddc569`:** the descriptor takes the whole declared `T1Quality`, so the
omission is not expressible, and all nine controls pass — including the four that
already passed before. The four that must survive a correction survived it:
severity order (`R6-H05`), diagnostics (`R6-H06`), strict eligibility across 30/30
cells (`R6-H07`), and a healthy row still reading `HEALTHY` (`R6-H08`).

Nothing here reopens Bloc 6's accepted mechanisms. The gate classifier, the
eligibility boundary, the lineage and the diagnostics are all sound. What is
missing is one function's input set and one branch — a reporting contradiction,
not a broken quality plane.

The control set is **adaptive**: it reads the function signature at runtime and
will grade a corrected function (either explicit per-axis parameters or one
mapping parameter) without being rewritten. Closing the condition requires no new
probe, only the correction.

## 2. A. The condition

See `01_HEALTH_CONDITION.md`. Status: **CLOSED** at
`abddc569234bc7971b94f67c47fe455abd63a380`, 9/9 controls, 0 of 30 cells
reproducing the healthy baseline. The control file's expectations were not
changed to obtain this: it accepted the new surface shape by signature inspection.

## 3. B. Candidate and canonical reconciliation

Inherited, not re-derived:

| Item | Value |
| --- | --- |
| Accepted final candidate | `7d75db2560e5b2745cd68e0c0dd9cce94b110472` |
| Anchored run at `7d75db25` | `b6-i16-closure-r5-final` — 5,876 collected / 5,865 passed / 0 failed / 0 errored / 11 skipped, digest `ee51ef5c…`, reconciled 17/17 + 10/10 + 8/8 in R5 |
| Correction candidate | `abddc569234bc7971b94f67c47fe455abd63a380` |
| Anchored run for the correction | **not published** at the time of writing — the remaining gate |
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
treated as interchangeable: offline synthetic mechanism implementation
(**`OFFLINE_IMPLEMENTATION_ELIGIBLE`** — an engineering eligibility finding, not
operator-granted implementation authority), real acquisition, real T1
normalization/admission, real research-readiness claims, pilot acceptance, full
historical sweep (all withheld).

Checkpoint accounting against the actual matrix: **11** directly offline
mechanisms (`I01`–`I06`, `I15`–`I17`, `I22`, `I23`), **8** offline provider-policy
mechanisms (`I07`–`I14`), **4** quality-dependent mechanisms (`I18`–`I21`), and
**2** pilot/final acceptance checkpoints (`I24`, `I25`). All frozen dependency-order
restrictions are retained: provider policies are written offline but exercised
only under tier B, quality-dependent mechanisms are trusted only after the health
correction, and the pilot checkpoints await `bloc_07/07` §15.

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

## 9. What remains before the target is granted

Two of the three conditions are met.

1. ~~A published health correction whose immutable SHA is on a branch.~~
   `abddc569234bc7971b94f67c47fe455abd63a380`.
2. ~~`r6_health_controls.py` against that candidate returning `condition: CLOSED`.~~
   9/9 PASS, `results/01_health_condition.json`.
3. **Outstanding:** the correction's own anchored canonical execution, reconciled
the way R5 reconciled `7d75db25` (bundle identity, reconciler, provenance,
governance, mirror). The producer document
`b6_health_closure_r1/docs/02_CANONICAL_RECOLLECTION.md` is currently a template
whose §5 defers to "the publication commit", and no retained bundle exists yet.

Measured while waiting, and recorded so the reconciliation step is a single
verification rather than a new investigation:

| Check | Value |
| --- | --- |
| Admitted paths at `abddc569` | **81** (was 76), grant == Git-added 81/81, 8/8 governance checks |
| Scope delta | +5, all under `evidence/bloc_06/b6_health_closure_r1/docs/` |
| Source delta | `quality/observation_health.py`, `quality/scope.py`, two test files |

When the run lands, `probes/probe_repair_anchored.py` reconciles it against this
same 81-path tree and `build_disposition.py` grants the target only if that
returns `ANCHORED_RECONCILED`.

## 10. Scope

No production change, no Bloc 5 reopening, no generalized audit expansion, no
provider collection, no methodology admission, no authority activation, no
production merge, no Bloc 7 implementation. The six original findings, the four
I16 residuals and the anchored execution are accepted from R5 and were not
re-audited.

---

## 11. Append-only correction (R7)

**Nothing above this line has been edited.** This section records a contradiction
that existed inside this document and supersedes exactly one cell of it.

### 11.1 The stale cell

§4's table reads, as written when the R6 package was published:

| Condition | State (as written) |
| --- | --- |
| observation-health surface (`I16-06b/health`) | **OPEN** |

That line was correct when it was written and became false eleven minutes later,
when `abddc569234bc7971b94f67c47fe455abd63a380` landed. It contradicts §1, §2 and §9
of this same document, which report the condition CLOSED with 9/9 controls, and it
contradicts `results/05_disposition.json`, which reports
`A_health_condition.status = CLOSED`.

### 11.2 The superseding value

| Condition | Authoritative state | Evidence |
| --- | --- | --- |
| observation-health surface (`I16-06b/health`) | **CLOSED** at `abddc569` | `results/01_health_condition.json` — 9/9 controls, 0 of 30 cells reproducing the healthy baseline |

No other row of §4 changes: strict replay eligibility remains CLOSED at `7d75db25`,
and real-data authority remains NOT GRANTED.

### 11.3 Which statements are authoritative

For any future reader reconciling this record:

1. `results/05_disposition.json` is the machine-readable truth.
2. §1, §2, §9 and this §11 agree with it.
3. **§4's health cell is the single known stale statement in this document**, and it
   is stale by supersession, not by silence — this section names it explicitly.
4. §10 (scope) is unaffected.

The contradiction is machine-checked: `probes/check_record_consistency.py` asserts
that the human-readable record and the disposition agree, that §4's stale cell is
present *and* named by this section, and that no other "OPEN" claim about the health
condition survives anywhere in the file. Its output is
`results/08_record_consistency.json`; a failure there withholds the final target.

### 11.4 Why append-only

Editing §4 would have produced a document that reads as if it had always been
consistent, which is precisely the property this project's acceptance records are
not allowed to have. A record that silently rewrites its own earlier claim cannot
be used to audit the earlier claim. The cost is one visibly superseded cell; the
benefit is that the sequence — claim, correction, supersession — is inspectable.
