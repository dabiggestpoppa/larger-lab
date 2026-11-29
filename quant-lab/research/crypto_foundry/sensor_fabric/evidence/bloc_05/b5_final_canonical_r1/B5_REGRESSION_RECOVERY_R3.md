# B5 Wave 4 R3 - regression recovery and determinism closure

**Mission:** `SENSOR-B5-WAVE4-R3-REGRESSION-RECOVERY`
**Directive:** `AUTHORIZE_BOUNDED_REGRESSION_AND_DETERMINISM_CLOSURE`
**Candidate:** `12298a610d8490f1f5272c8806015faec37c3af2`
**State:** `B5_FINAL_CANONICAL_GREEN_AWAITING_INDEPENDENT_ACCEPTANCE`

## 1. The eight failed nodes

The referenced inventory file `b5_final_acceptance_r3/results/03b_repair_tests.json`
is not present in this workspace. The eight nodes below are the failures recorded
in `canonical_runs/b5-wave4-r3/junit_0.xml`, and they match the brief's
description exactly: two scope audits, three consumer acceptance/binding controls,
two consumer mutation controls, one golden replay contract.

| Node | Failure at r3 | Disposition now |
|---|---|---|
| `i05_scope_audit::test_only_the_authorized_paths_were_added_since_the_i05_base` | eleven regenerable Bloc 4 artifacts had been committed | **passes**; protected evidence restored to `231dc0909` |
| `i10_scope_audit::test_only_the_i10_authorized_prefixes_carry_tracked_changes` | same staged paths | **passes** |
| `p3_consumer_policy::test_the_accepting_branch_requires_the_record_binding_contract` | accepted on a boolean flip | **passes**; now asserts refuse-then-accept on real evidence |
| `p3_consumer_rebinding::test_the_accept_row_requires_every_prerequisite` | same | **passes**; positive path reconstituted |
| `p3_consumer_rebinding::test_f1_the_unresolved_binding_guard_is_executable_and_off` | same | **passes**; fourth claim shown establishable |
| `p3_consumer_security::test_removing_rebinding_lets_swapped_bytes_through` | mutation masked by missing binding | **passes**; mutation now visibly opens the door |
| `p3_consumer_security::test_removing_the_replay_gate_lets_a_blocked_record_through` | same | **passes** |
| `wave3_contracts::test_d_two_offline_replays_produce_one_digest` | factory without native evidence | **passes**; supplies family evidence |

All eight pass against `12298a610` (8 passed). The 257 files under
`evidence/bloc_04/` are byte-identical to `231dc0909`; none was admitted into the
Bloc 5 scope.

## 2. Positive and mutation controls, reconstituted

Changing ACCEPT to REFUSE would have kept the suite green while deleting the
positive control, so the consumer surface now carries the candidate binding:

* `ConsumerRequest.replay_record_binding` and
  `ConsumerRequest.replay_verified_artifacts`, both optional and both judged per
  record by `_bind_replay`. They are inputs to a verdict, never an admission.
* The artifact evidence is derived from the record's own lineage refs and blob
  hashes (`verified_artifacts_for`); a caller mapping cannot mint it.

What the controls now prove:

| Control | Evidence |
|---|---|
| Valid synthetic evidence reaches the positive branch | binding + artifacts + explicitly patched admission → `ACCEPT_FIELD_BINDING` |
| Swapped evidence refuses | `FlipCustody` swap → `REFUSE`, and removing `_rebind` → `ACCEPT` (mutation visible) |
| Invalid replay eligibility refuses | blocked interval → `REFUSE`, and forcing the gate eligible → `ACCEPT` (mutation visible) |
| Removing a security control is detectable | both mutation controls reach the forbidden branch only after the mutation |
| Production admission sets remain empty | `frozenset()` for binding versions and custody digests; flag `False` |

The admission patch is per-test and visible; nothing persistent admits the
contract. No historical security coverage was weakened: each mutation control
still demonstrates a forbidden acceptance, reached only when its guard is removed.

## 3. I22 input-order determinism

**What Agent 2 measured (I22-06).** Generation digest unchanged under
permutation, replay digest changed, `input_order_invariant` still `True`. The flag
compared only the writer's content digest, so it described one stage and not the
reproduction.

**What changed** (`b5-i22-golden-replay-3`):

* A projection is carried in the same tuple as the envelope it was derived from,
  and is keyed by the record id it assembled into. It is never held in a parallel
  list that a permutation can desynchronise.
* Every unordered collection in the payload is canonicalised: assembled record
  ids, identity digests, duplicate candidates, query row ids, input evidence
  digests, and the native projection digest (sorted `(record id, projection
  digest)` pairs, so the association is part of the sort key).
* `input_order_invariant` is now computed by rebuilding the whole payload from a
  permuted replication and comparing digests, and it also requires the generation
  writer's digest to agree. The flag describes the complete reproduction.

**Controls** (`test_b5_wave4_golden_chain.py`, 21 tests):

| Control | Result |
|---|---|
| Same input order, repeated | equal digests |
| Reversed order | equal digests, `input_order_invariant` true |
| All six permutations of three rows | one digest |
| Distinct records, different native values | projection stays with its record; swapping values changes the digest |
| Mixed preassembled + captured inputs | supported; only captured rows carry projections |
| Altered economic content | refused (envelope/family evidence) |
| Altered source evidence | input digest and replay digest change |

Content-substitution protections are unchanged and still exercised.

## 4. Freeze

Exact-path staging only: seven files (three sources, four tests). No blanket
staging after test execution. Verified at the candidate: protected evidence
restored byte-for-byte, empty admission sets, `REPLAY_RECORD_BINDING_ESTABLISHED`
`False`, I08 unadmitted, no custody-source authorization, no gate promotion.

## 5. Canonical execution

`b5-wave4-r5` on `12298a610`: 5,395 collected / 5,395 executed / 5,384 passed /
0 failed / 0 errored / 11 explained skips / 0 missing / 0 extra / 0 duplicates,
1,101 s, restoration verified over 11 guarded paths, tree clean after,
`ANCHORED_COMPLETE`. The collection was recollected, not inherited.

The previous RED bundle (`b5-wave4-r3`) and the earlier green bundles are
untouched; this bundle is additive.
