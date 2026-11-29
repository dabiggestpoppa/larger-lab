# B5 — bounded implementation ratification

**Decision:** `B5_BOUNDED_IMPLEMENTATION_RATIFIED`
**Directive:** `RATIFY_B5_BOUNDED_IMPLEMENTATION_ONLY`
**Mission:** `SENSOR-B5-BOUNDED-RATIFICATION-B6-PREPARATION-R1`
**Recorded:** 2026-11-29

---

## 1. What the operator ratified

**Decision A only** — bounded implementation acceptance. Decisions B, C and D are
untouched by this record and remain exactly as the independent audit left them
(`NOT_QUALIFIED`, `NOT_GRANTED`, `NOT_ELIGIBLE`).

Ratified scope, at the frozen candidate:

| Commitment | Scope |
|---|---|
| I12–I15 | sensor normalization |
| I16 | evidence-resolved lineage |
| I17 | duplicate / revision processing |
| I18 | immutable generation publication |
| I19 | canonical query boundary |
| I21 | property and adversarial controls |
| I22 | deterministic reproduction mechanism |
| — | candidate replay-binding mechanism |
| — | candidate custody-source authority mechanism |
| — | all independently accepted Wave 1–4 localized corrections |

Ratification is of the *mechanism* at this commit. Where a mechanism is described
in the implementation as "candidate", it remains a candidate: reachable, tested,
shipped off. Ratification did not switch any of them on.

## 2. Reference locks

| Role | Commit |
|---|---|
| Frozen planning authority | `4bb677f9e0266f4dc48405181696019f359ae49f` — `SENSOR-PLAN-INDEX-V0.3: mark all 12 sensor-fabric blocs frozen` |
| Final accepted implementation candidate | `12298a610d8490f1f5272c8806015faec37c3af2` |
| Final canonical publication | `15dbd38a00020ccfa0423bfe515650b42d350860` |
| Final independent acceptance | `8a1bc2d1072d5bb599ec6abce2fe85b0cf37fcb0` — `B5-WAVE4-R5: close the implementation cycle with a bounded acceptance` |

The acceptance record was read at
`evidence/bloc_05/b5_final_closure_r5/results/08_final_acceptance.json` in
`8a1bc2d`, on branch `agent/crypto-sensor-fabric-b5-wave1-audit-r2`. That commit
is **not** merged into this branch and this record does not merge it; the lock is
by commit identity, which is what the audit itself pins.

The acceptance record carries its own label: *"SECOND-AGENT TECHNICAL AUDIT - NOT
ORGANIZATIONALLY INDEPENDENT"*. Ratification inherits that label. Nothing here
upgrades it to organizational independence, and no cross-host claim is made.

## 3. Canonical accounting (as independently measured)

| Measure | Value |
|---|---|
| Collected | 5,395 |
| Executed | 5,395 |
| Passed | 5,384 |
| Failed | 0 |
| Errored | 0 |
| Skipped | 11 — all explained |
| Missing / extra / duplicate executions | 0 / 0 / 0 |
| Assurance | `ANCHORED_COMPLETE` |
| Test outcome | `GREEN` |
| Duration | 1,101 s |
| Guarded files checked | 572 |
| Guard drift | 0 |
| Restoration paths verified | 11 |
| JUnit identity bijection | true |
| Measured commit | `12298a610d8490f1f5272c8806015faec37c3af2` |

Collection digest:

```
e35d08c6b5d1209d43a3f2cccb39eb5bd6464dcd75aa07b411f095c1aef54b3a
```

## 4. Independent verification

| Item | Result |
|---|---|
| Checks passed | 105 / 106 |
| Checks failed | 0 |
| Not measured | 1 — environmental (cross-host reproduction; one host available) |
| Regressions recovered | 8 / 8 |
| Mutation controls discriminating | 2 / 2, `ACCEPT_FIELD_BINDING` under mutation and `REFUSE` unmutated |
| I22 full replay digest permutation invariance | established; ordered and permuted digest both `0bf26d34…` |
| Shipped authority state | flag `False`, admission sets empty, I08 unsigned, custody source not admitted |

## 5. What this ratification does not do

It does not ratify full I23. It does not qualify provider evidence, admit I08,
admit a replay schema, authorize a custody source, activate a manifest, promote a
gate, merge to production, or advance Bloc 6 implementation.

Specifically unchanged after this record:

| Gate | State |
|---|---|
| `LINEAGE_GATE` | `NOT_CLOSED` |
| `REPLAY_RECORD_BINDING_ESTABLISHED` | `False` |
| `DUPLICATE_REVISION_GATE` | `NOT_EARNED` |
| `REPLAY_SAFETY_GATE` | `NOT_EARNED` |
| `GOLDEN_T0_T1_GATE` | `NOT_EARNED` |
| `UNIT_GATE` | `OPEN` |
| Full I23 certification | not eligible |

## 6. Freeze

The accepted implementation is frozen at `12298a610`. No additional production
repair, security audit, canonical execution or architectural change is authorized
on Bloc 5 without a demonstrated material regression.

P3 is closed and is not reopened.

All historical bundles are preserved and none is rewritten:

| Bundle | Candidate | Outcome |
|---|---|---|
| `canonical_runs/b5-wave4-r2` | `b9bb1dd73` | GREEN 5,362 |
| `canonical_runs/b5-wave4-r3` | `14eaa8f5b` | **RED 5,371 / 8 failed** — preserved as the regression record |
| `canonical_runs/b5-wave4-r4` | `35985fe43` | GREEN 5,379 |
| `canonical_runs/b5-wave4-r5` | `12298a610` | GREEN 5,384 — ratified |
| `b5_final_canonical_r1` | `12298a610` | published R3 bundle |
| `b5_final_closure_r5` (Agent 2, `8a1bc2d`) | `12298a610` | independent bounded acceptance |

The RED bundle stays RED in the record. The failure and its recovery are part of
the provenance, not an embarrassment to be tidied away.

## 7. Authoritative pointers

| Artefact | Path |
|---|---|
| Ratified bundle | `evidence/bloc_05/b5_final_canonical_r1/` |
| Independent acceptance | `evidence/bloc_05/b5_final_closure_r5/results/08_final_acceptance.json` @ `8a1bc2d` |
| Decision package (A/B/C/D) | `evidence/bloc_05/b5_final_canonical_r1/B5_I23_FINAL_DECISION_PACKAGE.md` |
| Regression recovery record | `evidence/bloc_05/b5_final_canonical_r1/B5_REGRESSION_RECOVERY_R3.md` |
| Outstanding dependencies | `B5_OUTSTANDING_CERTIFICATION_REGISTER.md` (this package) |
| Bloc 6 execution package | `B6_EXECUTION_PACKAGE.md` (this package) |

**Verdict:** `B5_BOUNDED_IMPLEMENTATION_RATIFIED`.
Full I23 remains uncertified and is not implied by this verdict.
