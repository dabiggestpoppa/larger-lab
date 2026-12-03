# Gate policy clarification — what the frozen law says about PARTIAL

Mission: `SENSOR-B6-REPAIR-R3-FINAL-HANDOFF`, section 3.
Applies to: the hard gates in `src/crypto_sensor_fabric/quality/scoring.py`.

## 1. The exact frozen provisions

There is no frozen provision that admits `PARTIAL` at any hard gate. Two frozen
texts bound the question, and neither one grants it.

**`bloc_06/04_QUALITY_SCORING_DEGRADED_MODES_AND_CONTINUATION_POLICY.md` §4
"Blocking dimensions"** enumerates the hard blockers by *failure value*:

```text
ACCESS = invalid/paid-blocked
INTEGRITY = failed
PIT_VALIDITY = failed
IDENTITY_CONFIDENCE = unresolved
SEMANTIC_CONFIDENCE = incompatible
REVISION_STATE = ambiguous under strict policy
```

and requires `HARD_GATES + SOFT_QUALITY_VECTOR` rather than weighted averaging.

**`bloc_06/07_BLOC_06_FREEZE_MANIFEST.md` F13** states the same law positively:

```text
PIT/integrity/semantic hard failures cannot be averaged into a pass.
```

`VERIFIED`, `ACCEPTABLE_WITH_FLAGS`, `PARTIAL`, `UNKNOWN`, `BLOCKED` and
`QUARANTINED` are the six per-dimension states frozen by
`bloc_05/05_T1_LINEAGE_DUPLICATES_QUALITY_AND_STORAGE.md` §10. The blocker law
names `failed`, `unresolved` and `incompatible`; it does not name "partially
measured", and it does not authorise `PARTIAL` to pass either. It is a blocker
list, not a pass list.

Consequently the only lawfully derived treatment of `PARTIAL` at a hard gate is
the one the accepted pre-repair implementation already carried: **not a pass and
not a failure** — `NOT_EVALUATED`, which caps the status at `LOW` and therefore
the mode at `DEGRADED_PARTIAL`. No gate-specific provision permits `PARTIAL` to
`PASS`, so there is no gate-specific law to document: the rule is uniform across
`PIT_VALIDITY`, `IDENTITY_CONFIDENCE` and `SEMANTIC_CONFIDENCE`.

## 2. The contradiction found, and its localized correction

R3 (`f0cb3442e`) classified gate states exhaustively — correct, and preserved —
but also placed `PARTIAL` in the pass set:

```text
accepted pre-repair : NOT_EVALUATED = {UNKNOWN, PARTIAL}
after R3            : PASS          = {VERIFIED, ACCEPTABLE_WITH_FLAGS, PARTIAL}
```

That widening has no frozen basis. It promoted "partially measured" to
"verified" and relaxed the gate without a provision. Corrected in
`51cca518ec92c3afde1fdecbcc5de9057219c07c`:

```text
PASS          = {VERIFIED, ACCEPTABLE_WITH_FLAGS}
NOT_EVALUATED = {UNKNOWN, PARTIAL}
FAIL          = every other state, including QUARANTINED and BLOCKED,
                and any member added to the enum later
```

The exhaustive fail-closed default, the non-compensatory `_worst()`
aggregation and the `UNUSABLE`-on-failure rule are untouched. One failed axis
still makes the assessment `UNUSABLE` regardless of its peers.

No scoring formula, threshold, weight, vector coordinate or compensatory
mechanism was redesigned: the change is the pass set and the detail strings.

## 3. The six categories are distinguishable in the record

Every gate result names the declared state for all three outcomes, so no state
can be read as another in an evidence row or a downstream report.

| Category | Declared state | Gate outcome | Quality status | Mode ceiling | Detail |
| --- | --- | --- | --- | --- | --- |
| Fully verified | `VERIFIED` | `PASS` | from the vector | `FULL` | `replay VERIFIED; time VERIFIED` |
| Acceptable under explicit policy | `ACCEPTABLE_WITH_FLAGS` | `PASS` | from the vector | `FULL` | `identity ACCEPTABLE_WITH_FLAGS` |
| Partially measured | `PARTIAL` | `NOT_EVALUATED` | `LOW` | `DEGRADED_PARTIAL` | `identity PARTIAL: not fully resolved` |
| Unknown | `UNKNOWN` | `NOT_EVALUATED` | `LOW` | `DEGRADED_PARTIAL` | `replay UNKNOWN; time VERIFIED: not fully determined` |
| Blocked | `BLOCKED` | `FAIL` | `UNUSABLE` | `DATA_BLOCKED` | `semantic BLOCKED: not a pass` |
| Quarantined | `QUARANTINED` | `FAIL` | `UNUSABLE` | `DATA_BLOCKED` | `identity QUARANTINED: not a pass` |

`ACCEPTABLE_WITH_FLAGS` is the one state that passes *under explicit policy*: it
is the frozen "known limitation, disclosed by flags" state and has always passed
in the accepted implementation. It is named in its own detail so it is not read
as fully verified either.

## 4. Preserved quality restrictions

- A `PARTIAL` axis scores `0.5` in the quality vector (`STATE_SCORES`), never
  `1.0`, so it cannot contribute a verified coordinate.
- A `PARTIAL` axis never appears in `blocking_dimensions`: it is not a hard
  failure, so it does not force `UNUSABLE`. It stops the result at `LOW`.
- `NOT_EVALUATED` caps the mode ceiling at `DEGRADED_PARTIAL` through
  `mode_ceiling_for`. A partially measured observation can never carry `FULL`.
- The `INTEGRITY` gate never admitted `PARTIAL` (it consumes `_ACCEPTED` =
  `{VERIFIED, ACCEPTABLE_WITH_FLAGS}`). That asymmetry is deliberate — integrity
  is the stricter gate — and this correction does not touch it.

## 5. Controls

Added by `51cca518e` in `tests/crypto_sensor_fabric/quality/test_scoring.py`:

`test_a_partial_axis_is_partially_measured_not_verified`

- **negative**: for each of `replay_quality`, `time_quality`,
  `identity_quality`, `semantic_quality`, `PARTIAL` yields `NOT_EVALUATED` and
  the detail contains `PARTIAL`;
- **positive**: the same axis `VERIFIED` still yields `PASS`, and the detail
  contains `VERIFIED` rather than a generic "verified";
- **aggregate**: a `PARTIAL` replay axis gives status `LOW`, no blocking gate,
  and mode ceiling `DEGRADED_PARTIAL`.

Retained and green from R3: `test_a_quarantined_axis_fails_its_hard_gate` (all
four axes fail `QUARANTINED`, still pass `VERIFIED`) and
`test_an_unevaluated_gate_caps_the_status_at_low`.
