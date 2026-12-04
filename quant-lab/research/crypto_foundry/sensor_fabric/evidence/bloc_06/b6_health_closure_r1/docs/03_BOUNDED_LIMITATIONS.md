# Bounded limitations carried forward

Mission §3: document these without redesign. None of them is a frozen-contract
violation that affects this mission, and none was reopened.

| # | Limitation | Measured status | Why it is bounded |
| --- | --- | --- | --- |
| L1 | Exact-byte membership is fail-closed: a legitimate member re-serialized through a *different* record class is refused | open, by design | membership is the stored bytes of the published member; refusing an alternate serialization refuses evidence rather than admitting unmeasured evidence, and the refusal is explicit (`ValueError` naming the record id) |
| L2 | Duplicate batch input rows are counted twice | open, by design | the pass assesses the rows it is given; a caller that submits one member twice gets two assessments. Downstream coverage MUST NOT read `row_count` as independent evidence — independence is the redundancy matrix's job (`bloc_06/01` §12), never a row count |
| L3 | Substituting the `generations` writer substitutes the evidence source | open, by design | the pass measures the bytes of whatever writer it is handed; it grants no authority, because `ADMITTED_GENERATION_DIGESTS` is empty and operator-owned |
| L4 | Freshness-band interpretations `UNKNOWN_CADENCE` and `NOT_EXPECTED` remain unresolved | open, by design | no reading was invented; both block strict use (`UNVERIFIED` / `PARTIAL` here) and neither is treated as fresh |
| L5 | Synthetic-only authority remains in effect | `ADMITTED_GENERATION_DIGESTS = frozenset()`, `real_observation_authority=False` for every pass | a deployment precondition, not an implementation defect: engineering cannot admit a generation the operator has not verified. `OPERATOR_ADMITTED` raises |

## What would reopen one of these

Only a concrete frozen-contract violation affecting the current mission. A
preference for a different posture, a restatement of the requirement, or a
documentation disagreement is not one. In particular:

* L1 does not reopen `I16-03e`: the repair binds a member to its verified content
  and refuses an altered one; refusing an alternate class is the same law applied
  strictly.
* L2 does not reopen `I16-06b`: eligibility and health are per assessed row, and
  neither claims independence.
* L3 does not reopen `I16-04b`: there is no caller proof object to forge; a
  substituted writer changes which bytes are measured, and the admission set
  stays empty.
* L4 does not change any freshness band; it records that two bands were never
  interpreted.
* L5 is the honest state of a build with no real-data authority.

## Retained evidence, outside the worktree

Artifacts a candidate produces must not be able to influence the worktree they were
collected from, so everything is retained elsewhere and inventoried.

| Artifact | Retained at | Integrity |
| --- | --- | --- |
| anchored run bundle: collection, evidence, guard baseline, JUnit, partition, stream + `SHA256SUMS.txt` | `C:\tmp\b7-health-closure-retained\b7-health-closure-r1\` | `sha256sum -c` OK on all six |
| independent R6 controls result (`R6-H01`…`R6-H09`) | `…\b7-health-closure-r1\r6-controls\01_health_condition.json` with `SHA256SUMS-r6-controls.txt` | `8a67f618b97b1b16b93b4bea814ac7bdbdbd9cddc47a177c48383a88fb7157a2` |
