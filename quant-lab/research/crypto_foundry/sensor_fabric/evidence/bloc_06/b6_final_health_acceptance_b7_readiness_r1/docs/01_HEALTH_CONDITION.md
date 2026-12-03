# The only carried material condition: `I16-06b/health`

**Status: CLOSED at `abddc569234bc7971b94f67c47fe455abd63a380`** — nine of nine
controls pass (`results/01_health_condition.json`).
Reproduce: `probes/r6_health_controls.py` (nine controls, `R6-H01`…`R6-H09`),
run unchanged in its expectations against the corrected candidate.

---

## 1. What the condition is

`health_of_dimension_states` maps a T1 row onto the observation-level health
status a batch consumer reads. It receives

```python
(integrity, semantic, revision, freshness, status, quarantined)
```

and nothing else. It does not receive the replay, time or identity axis at all.

Two consequences follow, and they are the whole condition:

1. **An axis that is not read cannot be reported.** Declaring replay, time or
   identity `BLOCKED`, `QUARANTINED`, `UNKNOWN` or `PARTIAL` changes nothing,
   because the function never looks. The row keeps whatever health the *other*
   axes imply.
2. **Semantic `PARTIAL` is treated as a pass.** There is no `PARTIAL` branch for
   semantic, so it falls through to the final `return HealthStatus.HEALTHY`,
   while `ACCEPTABLE_WITH_FLAGS` — a *better* state — is caught earlier and
   returns `DEGRADED`. The partially measured state reports better health than a
   passing-with-flags state.

This survived the `7d75db25` repair untouched. That repair fixed **strict replay
eligibility** (which rows a strict historical claim may use); it did not touch the
**descriptive health** surface (what health a row is reported to have). Those are
different questions, and the repair's description — "its descriptive health is
preserved beside it" — is accurate as written.

---

## 2. What was measured before the correction

Recorded because it is the baseline the correction had to move, measured at
`7d75db25` (identical at `83bf4e0f6` and `00ab61b7`).

| Control | Requirement | Result at `7d75db25` |
| --- | --- | --- |
| `R6-H01` | replay, time and identity are consumed | **FAIL** — all three axes return one value across all six declared states |
| `R6-H02` | semantic `PARTIAL` does not improve health | **FAIL** — `PARTIAL` → `HEALTHY`, `ACCEPTABLE_WITH_FLAGS` → `DEGRADED` |
| `R6-H03` | `UNKNOWN` is distinguishable and never healthy | **FAIL** — `UNKNOWN` on replay/time/identity is indistinguishable from `VERIFIED`; `UNKNOWN` on integrity reads `HEALTHY` |
| `R6-H04` | `BLOCKED`/`QUARANTINED` are restricted on every axis | **FAIL** — restricted on integrity and semantic only; replay, time and identity read `HEALTHY` |
| `R6-H05` | integrity precedes semantic precedes staleness | PASS — `INTEGRITY_FAILURE` > `SEMANTIC_REVIEW_REQUIRED`, both orders |
| `R6-H06` | diagnostics remain available | PASS — `integrity_state`, `semantic_state`, `quality_status`, `reason_codes`, `t1_quality` are all on the snapshot |
| `R6-H07` | strict replay eligibility still decided by the hard-gate classifier | PASS — 30/30 axis-state cells, `FAIL` only for declared failures, never for `VERIFIED`/`ACCEPTABLE_WITH_FLAGS` |
| `R6-H08` | a healthy observation still reports `HEALTHY` | PASS — every axis `VERIFIED` → `HEALTHY` |
| `R6-H09` | no non-passing cell reproduces the baseline | **FAIL** — 15 cells do |

The 15 identical cells are `PARTIAL`, `UNKNOWN`, `BLOCKED` and `QUARANTINED` on
replay, time, identity and (for `PARTIAL`) source integrity, plus
`BLOCKED`/`QUARANTINED` semantic handled by their own branches. The R5 version of
this measurement (`R5B-03`, against the conftest envelope whose baseline is
`DEGRADED`) reported 14 plus one cell *above* baseline; the difference is the
baseline, not the defect.

---

## 2b. The correction, and what it measured

`abddc569` ("descriptive health reads all five hard-gate axes") replaces the
five-state descriptor with the whole declared quality object:

```python
health_of_dimension_states(*, quality: T1Quality, revision, freshness, status,
                           quarantined=False) -> HealthStatus
```

The omission is no longer *expressible*: there is no parameter set that says
"replay, time and identity are not read". Classification reuses
`strict_replay_gate_outcomes` → `scoring.hard_gate_outcome`, the same exhaustive
reading the eligibility boundary consumes, so the two surfaces cannot hold
different opinions about one declared state.

| Control | Requirement | At `abddc569` |
| --- | --- | --- |
| `R6-H01` | replay, time and identity consumed | **PASS** |
| `R6-H02` | semantic `PARTIAL` does not improve health | **PASS** |
| `R6-H03` | `UNKNOWN` distinguishable, never healthy | **PASS** |
| `R6-H04` | `BLOCKED`/`QUARANTINED` restricted on every axis | **PASS** |
| `R6-H05` | integrity precedes semantic precedes staleness | **PASS** |
| `R6-H06` | diagnostics remain available | **PASS** |
| `R6-H07` | strict eligibility unchanged, 30/30 cells | **PASS** |
| `R6-H08` | a healthy row still reads `HEALTHY` | **PASS** |
| `R6-H09` | no non-passing cell reproduces the baseline | **PASS** — 0 of 30 cells |

The control needed no change in expectations. It accepted a third surface shape
(`quality: T1Quality`) by inspecting the signature — the same adapter that graded
the defective version graded the corrected one, which is what makes the two
measurements comparable.

**`R6-H07` in detail.** The 30-cell matrix was re-asserted cell by cell against the
frozen expected outcome, not merely checked for a failure direction: 10 cells
`PASS` (`VERIFIED`, `ACCEPTABLE_WITH_FLAGS` × 5 axes), 10 `NOT_EVALUATED`
(`PARTIAL`, `UNKNOWN` × 5), 10 `FAIL` (`BLOCKED`, `QUARANTINED` × 5), 0 mismatches,
and full-matrix eligibility true for exactly the two passing states.

**`R6-H08` in detail.** The correction did not achieve closure by degrading
everything: an all-`VERIFIED`, fresh, normalized row still reports `HEALTHY`, and
`ACCEPTABLE_WITH_FLAGS` still reports `DEGRADED` rather than a failure.

**`R6-H06` in detail.** `integrity_state`, `semantic_state`, `quality_status`,
`reason_codes` and `t1_quality` are all still carried on the snapshot, so a
consumer can see *which* axis moved the status rather than only that it moved.

## 3. What closure requires — and what it must not do

A localized correction has to make these true at once:

- replay, time and identity are **inputs** to the health decision, so a declared
  non-passing state on any of them can affect the reported status;
- semantic `PARTIAL` is not better than `ACCEPTABLE_WITH_FLAGS`;
- `UNKNOWN` on any axis is distinguishable from a pass and is never `HEALTHY`;
- `BLOCKED`/`QUARANTINED` on any axis produce a restriction;
- the frozen severity order (integrity → semantic → staleness → normalization →
  flags) is unchanged;
- the snapshot keeps its diagnostics;
- strict replay eligibility is untouched;
- a genuinely healthy row still reports `HEALTHY`.

**Descriptive health and strict eligibility are not the same question, and the
correction must not merge them.** A row may be ineligible for a strict historical
claim while its health is legitimately `DEGRADED` rather than `INTEGRITY_FAILURE`
— for example a `PARTIAL` replay axis with everything else verified. What is
forbidden is a *silent* one: health may differ from eligibility, but it may not
hide that the axis was declared non-passing.

The control set is written to accept either implementation shape: explicit
per-axis parameters, or one mapping parameter (`axes` / `dimensions` /
`gate_axes`). It detects the shape at runtime from the function signature, so the
same file grades the corrected function without being rewritten.

---

## 4. Why this is not an unqualified block

Nothing here says the Bloc 6 mechanisms are unsound. The gate classifier is
correct (`R6-H07`), eligibility is correct, the diagnostics exist, and a healthy
row is healthy. The defect is confined to one function's input set and one missing
branch, and its effect is a *reporting* contradiction: a consumer that reads
`quality_status` can be told a row is fine when a declared axis says it is not.

That is why the acceptance in R5 was **bounded** rather than refused, and why this
record withholds only the unqualified target: the correction is a one-file change
whose success or failure is already decided by controls that exist.
