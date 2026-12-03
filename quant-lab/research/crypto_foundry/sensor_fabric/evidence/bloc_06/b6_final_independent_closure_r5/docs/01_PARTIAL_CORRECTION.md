# The PARTIAL correction — accepted at the gate, not propagated

Probe: `probes/probe_gate_correction.py` → `results/04_gate_correction.json`
Candidate: `f96cf63709ee2735c77d849dc524971b84fdf183`
Correction under test: `51cca518ec92c3afde1fdecbcc5de9057219c07c`

Only the affected gate controls were reexecuted. No regression was launched.

## 1. What the correction claims

```
PASS          = {VERIFIED, ACCEPTABLE_WITH_FLAGS}
NOT_EVALUATED = {UNKNOWN, PARTIAL}
FAIL          = every other declaration, including QUARANTINED and BLOCKED,
                and any member added to the enum later
```

## 2. The gate surface: accepted (10 of 11 checks pass)

Every declared state, on every one of the five quality axes, measured straight
off the production classifier:

| Declared state | PIT (replay) | PIT (time) | IDENTITY | SEMANTIC | INTEGRITY |
| --- | --- | --- | --- | --- | --- |
| `VERIFIED` | PASS | PASS | PASS | PASS | PASS |
| `ACCEPTABLE_WITH_FLAGS` | PASS | PASS | PASS | PASS | PASS |
| `PARTIAL` | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED |
| `UNKNOWN` | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED |
| `BLOCKED` | FAIL | FAIL | FAIL | FAIL | FAIL |
| `QUARANTINED` | FAIL | FAIL | FAIL | FAIL | FAIL |

- **Distinguishable.** Every detail names the declared state, and `PARTIAL` and
  `UNKNOWN` produce different strings on every axis. A partially measured axis
  cannot be read as an unknown one, or as a verified one.
- **Ceilings.** `PARTIAL` → status `LOW`, mode ceiling `DEGRADED_PARTIAL`, no
  blocking gate. `BLOCKED` / `QUARANTINED` → `UNUSABLE` / `DATA_BLOCKED`.
- **Positives preserved.** `VERIFIED` and `ACCEPTABLE_WITH_FLAGS` still pass on
  all five axes.
- **Not stricter than the books.** The correction restores the pre-R3 treatment
  the accepted implementation already carried; it invents no provision.

## 3. The batch surface: not propagated (1 check fails)

`BatchRowAssessment.quality_status` comes from `health_of_dimension_states`,
which reads integrity, semantic, revision, freshness and normalization status —
and never consults the hard gate classifier. Measured over all six states × five
axes, these non-passing declarations are reported `HEALTHY`:

```
PARTIAL      replay, time, identity, semantic, integrity
UNKNOWN      replay, time, identity, integrity
BLOCKED      replay, time, identity
QUARANTINED  replay, time, identity
```

`BLOCKED` and `QUARANTINED` on the semantic axis map to
`SEMANTIC_REVIEW_REQUIRED`, and on the integrity axis to `INTEGRITY_FAILURE`, so
those four cases are handled. The rest are not.

The sharpest instance: a row with `identity_quality = QUARANTINED` yields

```
hard-gate assessment : IDENTITY_CONFIDENCE FAIL, quality_status UNUSABLE
batch row            : health_status HEALTHY, data_blocked false
```

That is two contradictory statements about one row, and it is the same root cause
as `I16-06b`: eligibility and health each read a subset of the axes.

## 4. What this means for the mission's requirement

> Confirm PARTIAL cannot produce a strict fully verified research claim through
> the batch interface.

**Not confirmed by the health status.** The batch row says `HEALTHY`.

**Confirmed by one field only.** `real_observation_authority` is `False` for
every batch pass this build can produce, because `ADMITTED_GENERATION_DIGESTS` is
empty (`R5-03`). So no *real historical* verification can follow from a
partially measured row — but a consumer reading `health_status` alone would be
misled about the batch surface's own judgement.

## 5. Disposition

The correction is **accepted as written** and its gate behaviour is verified. Its
propagation to the batch/observation-health surface is **carried as a material
condition**, not as a defect of the correction: the correction changed the gate
classifier, and the classifier is right. The gap is that a second surface makes
its own, weaker decision from a subset of the same inputs.

The later repair at `7d75db25` closes the *eligibility* half of this gap by
re-deriving eligibility from that same classifier, and leaves the *health* half
untouched. Rerun against the repaired candidate, this probe's
`non_passing_axes_never_report_healthy` check still fails, and the finer control
`R5B-03` shows why: the health function does not read replay, time or identity at
all, and has no `PARTIAL` branch for semantic. See
`docs/02_I16_RESIDUALS.md` §6.

Closing it is a bounded, local change to `health_of_dimension_states` (read the
replay, time and identity axes with the same exhaustive classification) and does
not require reopening any repair. It is **not** authorised by this record.
