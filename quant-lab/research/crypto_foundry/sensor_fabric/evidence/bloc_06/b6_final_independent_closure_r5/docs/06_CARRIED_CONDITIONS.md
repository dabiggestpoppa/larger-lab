# Carried conditions, and what is not a defect

## 1. The conditions this acceptance carries

Each is reproducible from a named control, and each is stated with the frozen
requirement it answers to. None is a difference of opinion about posture.

### C1 — `I16-06b`: strict replay eligibility — CLOSED at `7d75db25`

- **Reproduce:** `probe_i16_r5.py` control `R5-04` (open at `f96cf6370`);
  `r5b_controls.py` control `R5B-02` (closed at `7d75db25`)
- **Statement (pinned candidate):** a row whose time, identity, semantic or
  integrity axis is `BLOCKED` or `QUARANTINED` was `replay_eligible=True` while the
  same assessment was `UNUSABLE` with a `FAILED` hard gate. Eight pairs reproduced.
- **Closed:** the repair re-derives eligibility from the shared hard-gate
  classifier, and all 30 axis/state cells now agree with it. Strict replay
  eligibility is granted **from `7d75db25`**, not for the pinned candidate.
- **Frozen:** `bloc_06/04` §4 blocking dimensions + §5 (`UNUSABLE`); `bloc_06/07`
  F13 (no averaging of hard failures).

### C2 — `I16-06b/health`: the batch surface does not carry the gate policy (material)

- **Reproduce:** `probe_gate_correction.py`, check
  `non_passing_axes_never_report_healthy`
- **Statement:** `PARTIAL`, `UNKNOWN`, `BLOCKED` and `QUARANTINED` are reported
  `HEALTHY` by `BatchRowAssessment.quality_status` on the replay, time and
  identity axes — fifteen state/axis pairs. For `identity_quality = QUARANTINED`
  the batch row says `HEALTHY, data_blocked false` while the gate says
  `IDENTITY_CONFIDENCE FAIL, UNUSABLE`.
- **Frozen:** `bloc_06/04` F13 non-compensation; F22 versioned decision (a
  decision surface that contradicts the gates is not replayable as one decision).
- **Granted?** The batch health surface is **not accepted** as a faithful carrier
  of the corrected policy.

Both C1 and C2 have the same root cause — each surface reads a subset of the
axes — and a single bounded change to eligibility and to
`health_of_dimension_states` would close both. That change is **not authorised**
by this record.

### C3 — `I16-03e`: content tampering after binding (bounded, CLOSED at `7d75db25`)

- **Reproduce:** controls `R5-07`, `R5-08`
- **Statement:** the pass never re-derives content bytes; the writer does, and
  reports `PARTITION_DIGEST_MISMATCH` on a tampered partition.
- **Frozen:** `bloc_06/04` §6 provenance.
- **Bounded because** integrity is located at the writer by contract, the writer
  implements it, and no authority follows.

### C4 — `I16-03f`: substring verification-state acceptance (bounded, CLOSED at `7d75db25`)

- **Reproduce:** control `R5-05`
- **Statement:** `UNVERIFIED` and `NOT_VERIFIED` bind; real writer states never
  contain the substring, and `VERIFICATION_PENDING` is refused.
- **Frozen:** `bloc_06/04` F13.
- **Bounded because** the admitted set is empty, so a bound unverified generation
  still yields only a synthetic pass.

### C5 — `I16-04b`: caller-forged binding label (bounded, CLOSED at `7d75db25`)

- **Reproduce:** controls `R5-06`, `R5-11`
- **Statement:** a hand-built `BatchGenerationBinding` is indistinguishable from a
  writer-minted one, and `synthetic_generation` follows the caller's flag.
- **Frozen:** `bloc_06/04` F22 + §6.
- **Bounded because** real authority needs a non-synthetic binding *and* an
  operator-admitted digest, and the admitted set is empty.

## 2. What would close them

Nothing here requires reopening a repair, and this record does not authorise any
change. For a later mission, the smallest closures are:

| Condition | Smallest closure | State |
| --- | --- | --- |
| C1 | derive `replay_eligible` from the same exhaustive classification the gates use | done at `7d75db25` |
| C2 | have `health_of_dimension_states` read the replay, time and identity axes, and give semantic a `PARTIAL` branch | **outstanding** |
| C3 | measure member content from the generation's own stored bytes | done at `7d75db25` |
| C4 | remove the verification-state string test | done at `7d75db25` (by removal) |
| C5 | remove the caller-constructible binding | done at `7d75db25` (by removal) |

C2 is the only condition left, and it is the same one-file change it always was.
None of the five was a redesign.

## 3. What is *not* a defect

### Missing real operator authority

`ADMITTED_GENERATION_DIGESTS` is `frozenset()`. Every batch pass this build can
produce reports `real_observation_authority=False`, and `OPERATOR_ADMITTED`
raises (`R5-03`). This is the correct engineering posture — engineering cannot
admit a generation the operator has not verified — and it fails closed. It is a
**deployment precondition**, not an implementation defect, and it is not counted
against Bloc 6 acceptance.

The mission says as much, and this record follows it: an empty admission set is
the honest state of a system that has not been given real data authority yet.

### Absent provider, methodology and custody authority

No provider was contacted, no unit methodology exists, and no custody
authorisation has been granted. All absent by directive. Recorded in
`docs/05_BLOC_07_TRANSITION_DEPENDENCY_MATRIX.md` as real-data gates, not as
implementation debt.

### The bundle is not committed

It is generated output; committing it would change the tree the anchor describes.
It is retained on disk in two verified, byte-identical locations instead.

## 3b. The one thing the repair did not touch

`health_of_dimension_states` is byte-unchanged at `7d75db25`. The pass now
*measures* rather than trusts, eligibility now agrees with the gates, and a
consumer reading `replay_eligible` is safe. A consumer reading `health_status`
is not: the replay, time and identity axes are not inputs to that function at all,
and `PARTIAL` semantic reports `HEALTHY`.

That is why the acceptance stays bounded even though all four residuals closed.
It is also why the repair's own description — "its descriptive health is preserved
beside it" — is accurate as written: the health is *descriptive*, and it is not
the gate verdict.

## 4. Scope of this record

No production modification. No Bloc 5 reopening. No generalised audit expansion.
No provider collection. No admission, activation or manifest merge. No Bloc 7
implementation. The R2, R3 and R4 audits were not repeated.

Label: `SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT`.
This is a second-agent technical verification, not an organisational independence
claim, and it must not be cited as one.
