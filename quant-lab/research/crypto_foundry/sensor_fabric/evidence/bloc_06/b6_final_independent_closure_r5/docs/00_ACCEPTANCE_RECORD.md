# Acceptance record — Bloc 6 final closure (R5)

**Label:** `SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT`
**Target:** `B6_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE`
**Verdict:** `GRANTED_BOUNDED_WITH_CARRIED_CONDITIONS`

## 1. The six original findings

| Finding | Disposition | Where decided |
| --- | --- | --- |
| `I16-03` | CLOSED | R4, against `63c6355c4` |
| `I16-04` | CLOSED | R4, against `63c6355c4` |
| `I11-02` | CLOSED | R4, against `63c6355c4` |
| `I09-03` | CLOSED | R4, against `63c6355c4` |
| `I04-03` | CLOSED | R4, against `63c6355c4` |
| `I13-08` | CLOSED | R4, against `63c6355c4` |

The mission forbids repeating that audit, and this record does not. What it does
is confirm that nothing since then could have disturbed the closure: the whole
source delta from `63c6355c4` to `f96cf6370` is three files.

```
src/crypto_sensor_fabric/quality/scope.py        +9     manifest literals only
src/crypto_sensor_fabric/quality/scoring.py     +47/-14 gate state sets, details
tests/crypto_sensor_fabric/quality/test_scoring.py +51  the correction's controls
```

No mechanism any of the six repairs depends on changed. The closure therefore
stands, and it is not re-litigated. The R5 controls that exercise the same
machinery — generation membership (`R5-09`), the verified binding (`R5-01`),
unverified blocking (`R5-10`) — all still agree.

## 2. The final I16 residuals

Zero of the four are closed. The mission authorised the production agent to
repair them *and* required waiting for an immutable published repair SHA before
claiming closure; no such SHA exists. The residual file is byte-identical to the
last accepted candidate:

```
git diff --name-only 63c6355c4462813a720221ea1bf0e9fbb3490bf6 f96cf6370... \
    -- quant-lab/src/crypto_sensor_fabric/quality/observation_health.py
<nothing>
```

| Residual | Kind | Reproduce | Disposition |
| --- | --- | --- | --- |
| `I16-06b` | **material** | `probe_i16_r5.py` control `R5-04` | OPEN |
| `I16-03e` | bounded debt | controls `R5-07`, `R5-08` | OPEN |
| `I16-03f` | bounded debt | control `R5-05` | OPEN |
| `I16-04b` | bounded debt | controls `R5-06`, `R5-11` | OPEN |

`docs/02_I16_RESIDUALS.md` gives the exact reproducible control and frozen
requirement for each.

## 3. The PARTIAL correction

Accepted on the surface it was written for. `PARTIAL` is `NOT_EVALUATED` on all
five axes, `UNKNOWN` likewise, `BLOCKED` and `QUARANTINED` fail, both positives
are preserved, every detail names the declared state, and a `PARTIAL` axis caps
the status at `LOW` and the mode ceiling at `DEGRADED_PARTIAL`.

But the correction does not reach the batch interface. `PARTIAL`, `UNKNOWN`,
`BLOCKED` and `QUARANTINED` all arrive there as `HEALTHY` on the replay, time and
identity axes. See `docs/01_PARTIAL_CORRECTION.md`.

## 4. Why the acceptance is bounded

The mission's own condition is explicit: do not grant unqualified acceptance
while a material strict-replay eligibility contradiction remains. It does:

- A row whose time, identity, semantic or integrity axis is `BLOCKED` or
  `QUARANTINED` is `replay_eligible=True` while the same assessment is `UNUSABLE`
  with a `FAILED` hard gate (`R5-04`, eight reproducing axes).
- The batch interface reports such a row `HEALTHY` and not blocked
  (`probe_gate_correction.py`, fifteen reproducing state/axis pairs).

Two contradictory statements about one row is a material contradiction, not a
posture choice. Accordingly:

**Granted (bounded)**

1. The six original repairs, closed at `63c6355c4` and undisturbed.
2. The PARTIAL gate-policy correction in `quality/scoring.py`.
3. The exact-file governance manifest, measured at 71 entries, with the grant
   equal to the Git-added set at both the candidate and the publication.
4. The anchored final5 execution, reconciled independently from retained bytes.
5. The R1/R2 generation-binding behaviour that still holds under a real verified
   generation.

**Not granted**

1. Strict replay eligibility of any row with a failing non-replay axis.
2. The batch/observation-health surface as a faithful carrier of the corrected
   gate policy.
3. Closure of `I16-03e`, `I16-03f`, `I16-04b`.
4. Any real-data, provider, admission, activation or custody authority.

## 5. What this changes for a consumer

A consumer may rely on the gate classifier, the manifest, and the anchored
execution. A consumer must **not** treat `replay_eligible` or the batch row's
`health_status` as evidence that every hard gate passed, and must **not** infer
real-data authority from any field: `real_observation_authority` is `False` for
every pass this build can produce, because `ADMITTED_GENERATION_DIGESTS` is empty.

That last point is a deployment precondition, not an implementation defect. It is
recorded in `docs/06_CARRIED_CONDITIONS.md` §3.
