# B5 Wave 4 — pinned acceptance after the residual repair (R3)

**Mission:** `SENSOR-B5-WAVE4-FINAL-PINNED-ACCEPTANCE-R2`
**Label:** SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT
**Publication pinned:** `b9bb1dd7330789b1ef057f3122cc2d928e8a8c96`
**Canonical package commit:** `231dc0909e1a593c9c756b0c0eb615a637265235`
**Residual repair pinned:** `14eaa8f5b4a7b46b1ceb0188cada5d1cec408ea9`
**Target reported:** `B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_NOT_READY_FOR_I23`

Wave 3 was not re-audited and the Wave 1 artifact limitation was not
re-investigated; both are cited from the R1 package. This record supersedes the
R2 disposition only where the repair changed the measurement.

## 1. Pin

| Item | Value |
|---|---|
| Wave 3 publication | `8744ae6fd48a2a027ad8401191659c36c8794bd7` |
| Wave 4 publication | `b9bb1dd7330789b1ef057f3122cc2d928e8a8c96` |
| Commits after Wave 3 | 6, lineage intact (`ba714de` is an ancestor) |
| Accepted canonical bundle | `b5-wave4-r2`, measured at the publication: **GREEN**, 5,373 collected / 5,362 passed / 0 failed / 11 skipped, digest `d287fe28…` |
| Final package commit | `231dc0909`, evidence only (16 files) |
| Residual repair | `14eaa8f5b4a7b46b1ceb0188cada5d1cec408ea9` |
| Repair delta | 4 production files, 2 test files, **11 guarded Bloc 4 evidence files** |
| Repair canonical bundle | `b5-wave4-r3`, measured at the repair: **RED**, 5,390 collected / 5,371 passed / **8 failed** / 11 skipped, exit 1, digest `c86ad849…`, anchored, restoration verified |

The repair's run was still being written when this audit began (first observed at
4,283 of 5,390 nodes). The probe waited for the completed bundle and reconciled
that, not the moving file.

## 2. Canonical reconciliation — 40/40

Both bundles were recomputed from their retained bytes: universe and digest,
partition intent and execution, per-node outcomes, JUnit identity bijection
(5,373 and 5,390 cases; 0 and 8 failure elements), partition JUnit hash/bytes and
restoration. Neither bundle records a bundle-wide artifact hash table
(**R3-W4C-F1**); the computed hashes are published in `02_wave4_canonical.json`.

The accepted baseline's guard files were re-checked against the repair tree: the
drift is exactly the 11 Bloc 4 files the repair rewrote (**R3-P-F2**). The
repair's own baseline matches its tree with 0 drift over 551 guarded files.

## 3. Targeted closure — the two residuals are closed, the repair is not acceptable

At the publication, the R2 audit measured both named counterexamples succeeding.
At the repair, the same interfaces refuse:

- a true `REPLAY_RECORD_BINDING_ESTABLISHED` with no bindings returns **0 rows**
  (`REPLAY_BINDING_UNRESOLVED`, `INTEGRATION_REQUIRED`);
- the same record id with an altered `oi_native_value`, and with an altered
  native quantity, is refused by `GoldenReplayError`;
- empty collections, partial coverage, duplicate bindings, a foreign revision or
  cutoff, and binding order all behave correctly;
- the consumer hook returns `REPLAY_BLOCKED` when the integration is
  acknowledged without a per-record binding.

The 28-control targeted set (exclusions, scopes, custody order, store/entity
bindings, range-aware book law, duplicate/revision selection) passes **28/28** at
the repair tree, and the repair-specific reattack passes **12/12**.

**But the repair is canonically RED.** Eight tests that were green at the
publication fail at `14eaa8f5b`, reproduced in a clean detached worktree and
recorded in the producer's own 5,390-node run:

| Test | Assertion |
|---|---|
| `test_b5_i05_scope_audit::test_only_the_authorized_paths_were_added_since_the_i05_base` | 11 unauthorized staged Bloc 4 evidence paths |
| `test_b5_i10_scope_audit::test_only_the_i10_authorized_prefixes_carry_tracked_changes` | unauthorized staged path |
| `test_b5_p3_consumer_policy::test_the_accepting_branch_requires_the_record_binding_contract` | `REFUSE` where `ACCEPT_FIELD_BINDING` was expected |
| `test_b5_p3_consumer_rebinding::test_the_accept_row_requires_every_prerequisite` | same |
| `test_b5_p3_consumer_rebinding::test_f1_the_unresolved_binding_guard_is_executable_and_off` | same |
| `test_b5_p3_consumer_security::TestMutationControls::test_removing_rebinding_lets_swapped_bytes_through` | same |
| `test_b5_p3_consumer_security::TestMutationControls::test_removing_the_replay_gate_lets_a_blocked_record_through` | same |
| `test_b5_wave3_contracts::test_d_two_offline_replays_produce_one_digest` | `GoldenReplayError`: family fields introduced with no independently derived native evidence |

Two causes are distinct and both matter: the repair rewrote guarded evidence
outside its scope, and its new "acknowledged but unbound" / introduced-field
rules change behaviour that the accepted baseline's tests require. The repair's
own four Wave 4 suites still pass (75/75); the regressions are in the surrounding
contracts, which is why a focused pass did not see them.

## 4. I20 — production-execution qualification

20/20 captures are byte-identical to the reviewed ones. 12 execute through a
production normalizer and 12 preserve the native value; 18 are
`DOCUMENTATION_INCOMPLETE`, 1 `CAPTURE_INCOMPLETE`, 1 `UNSUPPORTED`, and **0** are
`READY_FOR_OPERATOR_REVIEW`.

The Kraken book-metric units remain unresolved and were not inferred: the
liquidity series has no stated size unit (executed as `CONTRACTS` only as a
labelled reading) and the slippage series has no stated currency and 1,857 of
2,000 points null. Six captures still need a documented contract multiplier or a
payload that carries the learned field.

## 5. I22 — 14 passed / 1 failed / 1 not measured

Two independent roots reproduce one digest; retained T0 bytes resolve, normalize,
publish and query with native preservation; duplicate and revision processing
actually runs (2 groups, 2 revision groups, named classes and states); the query
answers the generation the replay reproduced; a query for another generation
raises deterministically; duplicate identity, tampered chains and generation
rewrites are refused.

Failed: the replay digest is still input-order sensitive even though the
generated content digest is order-invariant. Not measured: a second host (none
available).

## 6. Disposition

**A. Bounded implementation acceptance — NOT GRANTED.** The publication still
carries R2-F1 and R2-F2. The repair closes both but is RED on eight
previously-green tests, so there is no commit that is both correct on the two
residuals and green on the accepted universe.

**B. Remaining provider evidence — 18 documentation-incomplete fixtures, one
incomplete capture and one unsupported metadata capture.** Each fixture needs an
operator-ratified native-unit reading (I08) plus, for six captures, a documented
contract multiplier or a payload that carries the field; the Gate basis capture
needs a payload that actually carries basis. The Kraken book-metric units stay
unresolved rather than guessed.

**C. Remaining operator authority — I08, custody, replay admission.** The shipped
flag is `False`, the admitted binding-version set is empty, no custody source
record is admitted, and the units decision is unsigned. Engineering cannot close
these.

**D. I23 certification — NOT ELIGIBLE.** Implementation (R3-F1), evidence
(R3-P-F1, R3-P-F2, R3-W4C-F1), authority (I08) and one environmental limitation
(no second host).

## Reproduce

```
git worktree add --detach .worktrees/b5-wave4-r3-pin 14eaa8f5b
B5_REPO=<repo> B5_BUNDLES=<pin>/.../canonical_runs \
  B5_W4R3_RAW=<producer worktree>/.../canonical_runs/b5-wave4-r3 \
  python probes/probe_pin_r3.py
B5_W4_RAW=<pin>/.../b5-wave4-r2 B5_W4R3_RAW=<...>/b5-wave4-r3 B5_W4_TREE=<pin> \
  python probes/probe_w4_canonical.py                       # 40/40
B5_WAVE2_LAB=<pin>/quant-lab B5_PRIOR=<probe_wave2.py.txt> \
  python probes/probe_repair_r3.py                          # 12/12
B5_PIN_WT=<pin> python probes/probe_repair_tests.py         # 3/3, 8 failed
B5_WAVE2_LAB=<pin>/quant-lab B5_I20_MATRIX=../../b5_final_acceptance_r1/results/08_i20_matrix.json \
  python ../../b5_final_acceptance_r2/probes/probe_i20_execution_r2.py
B5_WAVE2_LAB=<pin>/quant-lab B5_PRIOR=<probe_wave2.py.txt> \
  python probes/probe_i22_r3.py                             # 14/16
B5_WAVE2_LAB=<pin>/quant-lab python probes/probe_final_r3.py
```

## Non-claims

No production change, provider approval, manifest activation, authority
admission, gate promotion, merge or Bloc 6 advancement. No fixture is ratified;
every capture remains `NOT_REVIEWED` for operator purposes.
