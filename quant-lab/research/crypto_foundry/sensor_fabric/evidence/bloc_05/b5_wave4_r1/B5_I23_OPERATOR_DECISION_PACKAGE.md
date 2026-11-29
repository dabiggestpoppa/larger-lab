# B5-I23 - operator decision package

**Target:** `B5_IMPLEMENTATION_CLOSURE_READY_FOR_I23_REVIEW`

Three decisions are separated below and must not be merged into one acceptance
declaration: **(A)** bounded implementation acceptance, **(B)** provider and
methodology admission, **(C)** full Bloc 5 certification. A yes to A is not a yes
to B or C.

---

## 1. Candidate

| Role | Commit |
|---|---|
| **Final implementation candidate (canonically tested)** | **`35985fe43ecb60e2870c910df3a1ce492a43c1fb`** |
| Residual closure: replay bypass + golden content substitution | `14eaa8f5b` |
| Protected Bloc 4 evidence restored, P3 controls aligned | `35985fe43` |
| Wave 4 candidate before the residual closure (superseded) | `b9bb1dd7330789b1ef057f3122cc2d928e8a8c96` |
| Query exclusion/absence correction | `5bfe454a3` |
| I14 range-aware sequence law | `1b1f0ac44` |
| Replay binding + custody source completion | `b458a9c32` |
| I22 full-chain reproduction | `929b455a1` |
| Governance reconciliation + raw handoff | `98127bebd` |
| Published remote head | `agent/crypto-sensor-fabric-b5-wave2-r1` |

Published implementation of record before this closure: `8744ae6fd`.

## 2. Outstanding findings and their dispositions

| Finding | Disposition | Evidence |
|---|---|---|
| W2-F1 provider uniqueness | **closed** — duplicate refuses, order and digest preserved | `test_b5_wave3_w2_repairs.py` |
| W2-F2 replay/retrospective accounting | **closed** — row-level at staging, re-derived at verification | same |
| W2-F3 typed withholding | **closed and re-opened once** — absences and record exclusions are now different facts | `test_b5_wave4_query_exclusions.py` |
| W2-F4 exact scopes | **closed**, controls re-executed after the shared-code change | same |
| W2-O1 equal knowledge times | limitation: deterministic tie-break, not temporal succession | recorded |
| W2-O2 native-only rows | corrected: opt-in, explicitly noncanonical | `test_b5_wave3_observations.py` |
| W2-O3 duplicate candidate | corrected: fails the strict research default | same |
| W2-O4 `CUTOFF_REQUIRED` | limitation: unreachable, the model refuses first | recorded |
| W2-O5 duplicate report reason | corrected with O3 | same |
| W2-O6 constant lineage disposition | limitation, evidence-derived | recorded |
| I14 bounded sequence correction | **closed** — range law, head/tail agree, tail-only fails closed | `test_b5_wave4_book_sequence.py` |
| Wave 1 JUnit / partition / guard baseline | **not retained**; two derived, one stated as unrecoverable | `B5_RAW_EVIDENCE_HANDOFF.md` |
| Replay binding V1 gaps (time, revision, lineage-bound artifact) | **closed in the candidate**; not admitted | `test_b5_wave4_bindings.py` |
| Custody source (store, operating entity, ambiguity) | **closed in the candidate**; not admitted | `test_b5_wave4_golden_chain.py` |
| I08 units methodology | **open by design** — evidence table published, nothing admitted | `B5_I08_UNITS_V1_PROVIDER_EVIDENCE_TABLE.md` |
| I22 reproduction | **complete as a mechanism**; no golden gate claim | `test_b5_wave4_golden_chain.py` |

## 3. Independent closure

Agent 2's latest local audit (`3f3cda8d5`) and the Wave 2 findings it raised are
addressed above. Independent verification of this candidate is **not yet
performed**; nothing here substitutes for it.

## 4. Canonical accounting

| Run | Tree | Universe | Result |
|---|---|---|---|
| Wave 1 | `bc53ada80` | 5,096 / `33c37400…` | 5,085 passed, 11 skips |
| Wave 3 | `ba714debd` | 5,315 / `32c18aea…` | 5,304 passed, 11 skips |
| Wave 4 first attempt | `98127bebd` | 5,373 / `d287fe28…` | **RED**, 2 governance drifts (retained) |
| Wave 4 second | `b9bb1dd733` | 5,373 / `d287fe28…` | GREEN, 5,362 passed, 1,613 s |
| Residual closure first attempt | `14eaa8f5b` | 5,390 / `c86ad849…` | **RED**, 8 (staged Bloc 4 dirt + P3 boolean controls) |
| **Accepted** | **`35985fe43`** | 5,390 / `c86ad849…` | **5,379 passed, 0 failed, 11 skips**, 1,016 s, anchored |

The first Wave 4 run failed on two governance rows because four new test files
were untracked when the I11R2 audit was last published; committing them moved the
tracked-Python count from 1,148 to 1,152. Commit `b9bb1dd73` republished the audit
mechanically (one line). The failed run is kept as evidence that the canonical
check detects drift.

The residual-closure attempt `14eaa8f5b` was RED for two reasons that the
canonical check named precisely: a blanket stage had swept eleven regenerable
Bloc 4 artifacts into the tree, and four P3-era tests still reached an acceptance
by flipping the global boolean. Both were repaired in `35985fe43`, and the second
of them is the bypass this closure exists to remove.

The 11 skips are the same nine POSIX/symlink/privilege controls and two opt-in
controls as the earlier waves; no Wave 2, 3 or 4 assertion is suppressed.

## 4b. Residual closure (R2)

The per-record replay requirement is now absolute: no bindings, an empty
collection, partial coverage, duplicate bindings, a foreign artifact or a wrong
revision/cutoff all refuse, and the global flag is no longer read at the query
boundary or in the consumer hook. The golden chain now preserves every validated
envelope field by digest, requires native evidence for family fields, runs the
duplicate and revision engines for real, and refuses a query that answers over a
generation other than the one it reproduced. The full record, including every
control, is in `B5_WAVE4_R2_RESIDUAL_CLOSURE.md`.

## 5. I20 coverage and limits

- No ratified I20 corpus exists in this repository, and this closure did not
  create one.
- The twenty retained provider captures were **not available** in this
  workspace, so none was processed. Their five-way classification is fixed in
  `B5_WAVE4_R2_RESIDUAL_CLOSURE.md` section 4, and nothing about them is claimed
  here.
- The I22 reproduction runs over synthetic fixtures and can accept
  `PARTIAL_PROVIDER` inputs, but only a `RATIFIED_GOLDEN` outcome could support
  `GOLDEN_T0_T1_GATE`, and none was produced.
- Consequences: no provider semantics are claimed authoritative; `oi_usd` and
  other USD-derived fields stay typed blocked values.

## 6. I22 reproduction evidence

`test_b5_wave4_golden_chain.py` exercises: retained T0 bytes → projection →
normalization → lineage assembly → identity → duplicate/revision measurement →
generation publish and verify → canonical query, with the input digest, native
projection digest and preservation flag, identities, exclusion/absence content,
authority states and refusals bound into one replay digest. A factory cannot
substitute a validated identity; a reproducible refusal is recorded as a refusal.

## 7. Gate by gate

| Gate | Status | Why |
|---|---|---|
| `LINEAGE_GATE` | `NOT_CLOSED` | facts unchanged; binding not admitted |
| `REPLAY_RECORD_BINDING_ESTABLISHED` | `False` | candidate implemented, admission set empty |
| `DUPLICATE_REVISION_GATE` | `NOT_EARNED` | no ratified corpus |
| `REPLAY_SAFETY_GATE` | `NOT_EARNED` | above |
| `GOLDEN_T0_T1_GATE` | `NOT_EARNED` | no ratified golden corpus |
| `UNIT_GATE` | `OPEN` | `B5_I08_UNITS_V1` unadmitted |
| Provider / custody authority | not granted | no operator record |

## 8. Decisions requested

### A. Bounded implementation acceptance

Accept `b9bb1dd73` as the Bloc 5 implementation baseline: the four Wave 2
repairs, the I14 range law, the two completed candidate contracts, the I22 chain
and the governance reconciliation, on the canonical accounting in section 4.

### B. Provider and methodology admission

1. `OPERATOR_ADMITTED_BINDING_VERSIONS` — add a schema version, or keep empty.
2. `ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS` — publish a signed source record,
   then its digest.
3. `B5_I08_UNITS_V1` — choose A (admit), B (scalar-only subset) or C (defer).
   Engineering recommends **C** until provider evidence is reviewed.

### C. Full Bloc 5 certification

Requires A plus B plus a ratified I20 corpus plus independent reproduction of the
canonical digest on a second host. None of B or C is claimed here.

## 9. Exact operator actions

1. Review section 4 and confirm or reject A.
2. Decide the three items in B, with signature and date for any admission.
3. Authorise the I20 corpus work if C is intended; it is the only path to the
   duplicate/revision, replay-safety and golden gates.
4. Direct Agent 2 to verify the Wave 4 bundle with the command in
   `B5_RAW_EVIDENCE_HANDOFF.md`.
5. State whether a second-host reproduction is required before certification.

Until 1-3 are answered, the correct recorded state is
`B5_IMPLEMENTATION_CLOSURE_READY_FOR_I23_REVIEW`, `LINEAGE_GATE` `NOT_CLOSED`, and
no provider evidence authoritative.
