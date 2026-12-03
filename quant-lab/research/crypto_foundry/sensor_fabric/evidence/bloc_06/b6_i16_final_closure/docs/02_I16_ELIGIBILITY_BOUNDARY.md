# I16-06b — the strict-replay eligibility boundary

## The transferred counterexample

Retained from R4 (`docs/05_LIMITATIONS_AND_RESIDUALS.md` there), reproduced on a
verified synthetic generation:

```python
record = t1_row()                                   # every axis VERIFIED
record = record.model_copy(update={"quality": record.quality.model_copy(
    update={"source_integrity_quality": QualityDimensionState.QUARANTINED})})
assessment = run_batch_quality_pass(...).assessments[0]
assessment.quality_status     # UNUSABLE
assessment.replay_eligible    # True      <-- contradictory
assessment.data_blocked       # False
```

The same held for `time_quality`, `identity_quality` and `semantic_quality`.

## Why it was wrong

`replay_eligible` was derived from the replay axis, lineage state, normalization
status, freshness and revision state. The exhaustive classifier implemented for
`I11-02` decided the STATUS and never reached the eligibility decision, so one
object made two contradictory statements about one row. Frozen requirement:
`bloc_06/04 §5` (a failed hard gate is `UNUSABLE`) and `bloc_06/04 §21.1` ("hard
semantic failure blocks despite high other scores").

## The repair

`observation_health.strict_replay_gate_outcomes(quality)` classifies the five
applicable axes through `scoring.hard_gate_outcome` — the exact predicate
`evaluate_quality` uses. The mapping is not restated, so the two boundaries cannot
drift:

| Declared state | Hard-gate outcome |
| --- | --- |
| `VERIFIED`, `ACCEPTABLE_WITH_FLAGS` | `PASS` |
| `UNKNOWN`, `PARTIAL` | `NOT_EVALUATED` |
| `BLOCKED`, `QUARANTINED`, any member added later | `FAIL` (open-ended default) |

`replay_eligible` now requires every one of:

1. the generation is `VERIFIED` by the accepted Bloc 5 measurement;
2. no applicable axis is `FAIL`;
3. no applicable axis is `NOT_EVALUATED` — an unevaluated gate is never a pass;
4. the missingness state is not blocking;
5. lineage is complete;
6. normalization status is `NORMALIZED` or `PARTIALLY_NORMALIZED`;
7. freshness is `FRESH` or `LATE_WITHIN_TOLERANCE`;
8. the source did not mutate (`RevisionState.SOURCE_MUTATION`).

An explicit observation quarantine (`BatchRow(quarantined=True)`) is an integrity
failure even while every declared dimension reads `VERIFIED`.

## Reasons: applicable, not blanket

A failed gate names itself — `INTEGRITY_FAILED`, `TIME_ALIGNMENT_FAILED`,
`IDENTITY_UNRESOLVED`, `SEMANTIC_INCOMPATIBLE`, `REPLAY_NOT_ELIGIBLE`. An
unevaluated gate reports `HARD_GATE_NOT_EVALUATED`. Every ineligible row also
reports `REPLAY_NOT_ELIGIBLE` and is `DATA_BLOCKED`, because "ineligible" must not
be a quiet exclusion.

## Descriptive preservation

`data_blocked = not replay_eligible`, and the assessment still carries everything
`assess_observation_health` measured: `t1_record_id`, provider, venue, instrument,
`missingness`, and the descriptive `quality_status` (a `HealthStatus`). A valid
descriptive record does not disappear because strict research use is prohibited;
it is reported, refused and explained.

## What did not change

* The `PARTIAL` policy at `51cca518e` stands: `PARTIAL` is partially measured and
  therefore `NOT_EVALUATED`, not a verified pass.
* The classifier's own decisions are unchanged — only its reach.
* Freshness bands, disagreement methodology, routing policy, recovery,
  comparability registry, provider admission and unit methodology are untouched.
  The documented freshness ambiguity (`UNKNOWN_CADENCE`, `NOT_EXPECTED`) stays
  unresolved; no reading was invented.

## Evidence

The executed matrix (`STATE` × five axes) and the counterexample-specific controls
are listed in `04_CONTROLS_AND_CANONICAL_EVIDENCE.md` §3.
