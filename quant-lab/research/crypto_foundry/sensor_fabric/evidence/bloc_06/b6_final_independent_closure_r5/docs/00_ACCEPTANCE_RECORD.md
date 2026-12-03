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

The mission authorised the production agent to repair them *and* required waiting
for an immutable published repair SHA before claiming closure. This record was
assembled against the candidate it was given, where none of the four was repaired:
the residual file was byte-identical to the last accepted candidate.

```
git diff --name-only 63c6355c4462813a720221ea1bf0e9fbb3490bf6 f96cf6370... \
    -- quant-lab/src/crypto_sensor_fabric/quality/observation_health.py
<nothing>
```

| Residual | Kind | Reproduce at `f96cf6370` | Disposition there |
| --- | --- | --- | --- |
| `I16-06b` | **material** | `probe_i16_r5.py` control `R5-04` | OPEN |
| `I16-03e` | bounded debt | controls `R5-07`, `R5-08` | OPEN |
| `I16-03f` | bounded debt | control `R5-05` | OPEN |
| `I16-04b` | bounded debt | controls `R5-06`, `R5-11` | OPEN |

### The repair landed, and all four are now closed

While this record was being assembled, `7d75db2560e5b2745cd68e0c0dd9cce94b110472`
("quality: strict replay eligibility reuses the hard-gate classifier and the batch
pass measures its generation") was published. It is exactly the immutable repair
SHA the mission said to wait for, so it was reattacked — by this record's own
controls, re-expressed against the repaired interface (`probes/r5b_controls.py`),
not by the producer's tests.

| Residual | Reproduce at `7d75db25` | Disposition there |
| --- | --- | --- |
| `I16-06b` | `R5B-02` — 30 published members, one per axis and state | **CLOSED** |
| `I16-03e` | `R5B-04` — altered content, same record id | **CLOSED** |
| `I16-03f` | `R5B-06` — the string test no longer exists | **CLOSED** |
| `I16-04b` | `R5B-06` — the binding type no longer exists | **CLOSED** |

The repair is structural, not cosmetic: the caller-built `BatchGenerationBinding`
and `bind_verified_generation` are **removed**, the pass takes the Bloc 5 writer
plus a generation id and measures the generation's stored bytes, membership is
content-bound, and eligibility is re-derived from the shared hard-gate classifier.
There is no string to substring-match and no tuple to construct, which is why
`R5B-06` reports `AGREE` for two residuals at once.

**And `7d75db25` is the accepted final candidate**, because its own anchored
execution was published while this record was being assembled and this record then
reconciled it rather than taking the claim on trust
(`results/10_repaired_anchored_run.json`):

| Item | Measured |
| --- | --- |
| Bundle | `C:/tmp/b6-i16-closure-r5-retained/b6-i16-closure-r5-final` (run `b6-i16-closure-r5-final`) |
| Runner mirror inside the candidate worktree | byte-identical to the retained copy for all six artifacts |
| Run's owned commit | `7d75db25` = the candidate, from the receipt itself |
| Collected / executed / passed / failed / skipped | 5,876 / 5,876 / 5,865 / 0 / 11 |
| Collection digest | `ee51ef5c6206dbf0f41c1979a5c4d7f62aa9b2fb75ef3457d0868068f2fc8dc8` |
| Reconciler | 17/17 checks, 0 limitations, figures recomputed from the raw stream |
| Provenance | 10/10 (sentinel, exit, JUnit bijection, restoration, 6/6 inventory digests) |
| Governance | 8/8, **76** admitted paths at candidate and publication, grant == Git-added 76/76 |
| Publication delta | one evidence `.md`; `src`/`tests`/`config` identical to the candidate |

These are the *same* instruments that reconciled `final5`, run against a different
bundle: nothing was relaxed for the repaired candidate. The node universe is 5,876
rather than 5,819 because the repair changed source and tests — the earlier anchor
was not inherited, which is what made the newer anchor necessary.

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
while a material strict-replay eligibility contradiction remains. One did, at the
pinned candidate, and one still does on a different surface:

- **Closed at `7d75db25`.** A row whose time, identity, semantic or integrity axis
  is `BLOCKED` or `QUARANTINED` was `replay_eligible=True` while the same
  assessment was `UNUSABLE` with a `FAILED` hard gate (`R5-04`, eight axes). The
  repair makes all 30 axis/state cells agree with the classifier (`R5B-02`).
- **Still open.** The descriptive health surface does not read the replay, time or
  identity axes at all — 14 axis/state cells reproduce the baseline health exactly
  — and has no `PARTIAL` branch for semantic, which rises above the baseline to
  `HEALTHY` (`R5B-03`). Eligibility was repaired; the surface a consumer reads was
  not.

A second surface contradicting the gates is a material contradiction, not a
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

1. The batch/observation-health surface as a faithful carrier of the corrected
   gate policy (`R5B-03` still disagrees).
2. Any real-data, provider, admission, activation or custody authority.

## 5. What this changes for a consumer

A consumer may rely on the gate classifier, the manifest, the anchored execution,
and — from `7d75db25` — on `replay_eligible` agreeing with the hard gates.
A consumer must **not** treat the batch row's `health_status` as evidence that
every hard gate passed, and must **not** infer real-data authority from any field:
`real_observation_authority` is `False` for every pass this build can produce,
because `ADMITTED_GENERATION_DIGESTS` is empty.

That last point is a deployment precondition, not an implementation defect. It is
recorded in `docs/06_CARRIED_CONDITIONS.md` §3.
