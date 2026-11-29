# B5 — outstanding certification dependency register

**Status at:** candidate `12298a610`, publication `15dbd38a0`, acceptance `8a1bc2d`
**Scope:** what Decision D still needs. Nothing in this register is an
implementation defect, and no item here may be closed by engineering alone.

A dependency is listed with the exact frozen requirement, the evidence that
exists, the evidence that does not, the owner, the operator action, whether any
code is actually required, and the gate it holds.

---

## D-1 — I20 provider evidence qualification

| Field | Content |
|---|---|
| Frozen requirement | Provider evidence must be classified per capture before any provider claim is usable (`bloc_05`, I20 matrix; `bloc_06` G2 relies on it for `VALID_ZERO`). Audit finding `R5-I20-F1`. |
| Current evidence | 20 captures inventoried; 12 execute; **0 operator-ready**; 18 need a native-unit decision; 1 payload incomplete; 1 unsupported metadata. Bundle: `b5_final_closure_r5/results/07_i20.json`. |
| Missing evidence | A signed native-unit determination per capture, one completed payload, and an operator disposition for the unsupported metadata. |
| Responsible party | **Agent 2** (provider evidence lane). |
| Operator action | Admit, admit a scalar-only subset, or defer — and sign the unit determination. |
| Implementation required? | **No.** The classifier and matrix exist and run. This is evidence classification plus authority. |
| Gate affected | `UNIT_GATE` (`OPEN`); `GOLDEN_T0_T1_GATE`; `T2 eligibility` for real panels. |

## D-2 — I08 methodology admission

| Field | Content |
|---|---|
| Frozen requirement | No normalization methodology may be treated as authoritative without operator ratification (`B5_I08_UNITS_V1` is `UNADMITTED`). |
| Current evidence | Evidence table published; `i08: UNSIGNED`, `units: UNRESOLVED` in `08_final_acceptance.json` F-10. |
| Missing evidence | A signed methodology admission naming exact methodology ids and versions. |
| Responsible party | Operator. |
| Operator action | Sign or refuse each methodology id; refusing is a valid outcome and keeps `UNIT_GATE` open. |
| Implementation required? | **No.** |
| Gate affected | `UNIT_GATE`; blocks D and any unit-bearing T2 eligibility claim. |

## D-3 — Replay schema admission

| Field | Content |
|---|---|
| Frozen requirement | `REPLAY_RECORD_BINDING_ESTABLISHED` must be operator-set, and only versions in `OPERATOR_ADMITTED_BINDING_VERSIONS` may bind. Shipped: `False` / `frozenset()`. |
| Current evidence | Binding contract implemented and tested (`b5-replay-evidence-record-binding-2`); replay surface `b5-i22-golden-replay-3`; permutation invariance established; both mutation controls discriminating. |
| Missing evidence | A signature on the exact schema version, plus the decision that the record-binding surface is the intended one. |
| Responsible party | Operator. |
| Operator action | Admit `b5-replay-evidence-record-binding-2` (or refuse), then flip the flag in a reviewed commit. |
| Implementation required? | **No.** Implementing more would be reopening P3, which is forbidden. |
| Gate affected | `LINEAGE_GATE`; `REPLAY_SAFETY_GATE`; `DUPLICATE_REVISION_GATE`; Bloc 6 `G5` for strict historical mode. |

## D-4 — Custody-source authority admission

| Field | Content |
|---|---|
| Frozen requirement | A custody source is admissible only when its exact record digest is operator-admitted (`ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS`, currently `frozenset()`). |
| Current evidence | Candidate authority mechanism implemented; guard tested both directions; no source admitted (`custody_source: NOT_ADMITTED`). |
| Missing evidence | A signed custody-source record and its digest. |
| Responsible party | Operator. |
| Operator action | Produce and sign the record; supply only its digest to the code. |
| Implementation required? | **No.** |
| Gate affected | `LINEAGE_GATE`; `IDENTITY_CONFIDENCE` in Bloc 6; D only. |

## D-5 — Second-host reproduction

| Field | Content |
|---|---|
| Frozen requirement | Independent reproduction requires a second physical host. Audit limitation `R5-I22-L1`; `all_checks_not_measured: 1`. |
| Current evidence | One host; two independent roots on it are not a second host. |
| Missing evidence | A reproduction run on different hardware/kernel with a recorded environment. |
| Responsible party | Operator (provisioning), then Agent 2 (execution). |
| Operator action | Supply a second host, or formally waive the requirement for D — waiving must be explicit and recorded, not assumed. |
| Implementation required? | **No.** Environmental. |
| Gate affected | D only. |

## D-6 — Full I23 certification

| Field | Content |
|---|---|
| Frozen requirement | A is not B, C or D; certification requires B and C decided and D-5 resolved (`I23` §A–D). |
| Current evidence | A `GRANTED`; B `NOT_QUALIFIED`; C `NOT_GRANTED`; D `NOT_ELIGIBLE`. |
| Missing evidence | The union of D-1 … D-5. |
| Responsible party | Operator, on Agent 2's evidence. |
| Operator action | Decide B and C, resolve D-5, then issue the certification. |
| Implementation required? | **No.** |
| Gate affected | All five Bloc 5 gates; entry to any production use. |

## D-7 — Sensor-family binding coverage limitations

| Field | Content |
|---|---|
| Frozen requirement | `GOLDEN_T0_T1_GATE` and `DUPLICATE_REVISION_GATE` need a ratified I20 corpus per sensor family; specialist families must not be forced into numeric equivalence (`bloc_06` F17). |
| Current evidence | Mechanisms proven on synthetic per-family fixtures; no family has a ratified corpus. Specialist families (Deribit liquidation-tagged trades) are corroboration-only by design; aggregator lineage is not fully documented. |
| Missing evidence | Per-family ratified corpus; documented upstream composition for aggregators; an explicit classification of each specialist family as corroboration-only. |
| Responsible party | Agent 2 for corpus documentation; operator for ratification. |
| Operator action | Ratify per family, or record families as permanently corroboration-only. |
| Implementation required? | **No.** Implementation is complete for every family the corpus covers; the gap is corpus authority. |
| Gate affected | `GOLDEN_T0_T1_GATE`; `T2 eligibility` (`CROSS_VENUE_CONSENSUS`, `NOTIONAL_SUM`). |

---

## Summary

| Dep | Owner | Code needed | Blocks |
|---|---|---|---|
| D-1 I20 provider qualification | Agent 2 / operator | no | `UNIT_GATE`, T2 real-panel claims |
| D-2 I08 methodology | operator | no | `UNIT_GATE`, D |
| D-3 replay schema | operator | no | `LINEAGE_GATE`, `REPLAY_SAFETY_GATE`, B6 `G5` |
| D-4 custody authority | operator | no | `LINEAGE_GATE`, D |
| D-5 second host | operator / Agent 2 | no | D |
| D-6 full I23 | operator | no | everything production |
| D-7 family coverage | Agent 2 / operator | no | `GOLDEN_T0_T1_GATE`, sum eligibility |

**Zero of the seven dependencies require implementation work.** All are authority,
evidence or environment. Treating any of them as a defect would invite exactly the
Bloc 5 reopening the freeze forbids.

Bloc 6 may begin its bounded, offline mechanism implementation against synthetic
inputs without any of D-1 … D-7 being closed. What it may not do is claim a
provider-qualified, unit-approved, replay-eligible or production-ready result
while they are open. See `B6_EXECUTION_PACKAGE.md` §4.
