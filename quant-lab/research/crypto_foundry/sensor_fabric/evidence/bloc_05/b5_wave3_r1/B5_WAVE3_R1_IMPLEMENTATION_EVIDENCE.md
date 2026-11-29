# B5 Wave 3 R1 - implementation evidence

**Mission:** `SENSOR-B5-WAVE3-INTEGRATION-AND-WAVE2-CLOSURE-R2`
**Directive:** `AUTHORIZE_BOUNDED_WAVE2_REPAIR_AND_WAVE3_CONTINUATION`
**Head:** `ba714debd6bfb454fdb6461232fcb9e2c5980235` (`agent/crypto-sensor-fabric-b5-wave2-r1`)
**Repair checkpoint:** `9aaeedbe58f3818edbf350e4492c3679e61871f6`

Delivered as implementation. Acceptance is Agent 2's; admissions are the
operator's. Neither is claimed here.

---

## 1. Publication

`git ls-remote` on the pushed branch resolves to
`9aaeedbe58f3818edbf350e4492c3679e61871f6` for the repair checkpoint and to the
Wave 3 head above; local and remote agree. The checkpoint ladder below the head
was not rewritten: seven Wave 2 commits, the Wave 1 canonical publication
`3cb0c6677`, the repair commit and the Wave 3 commit are all intact and in
order.

The raw canonical bundle was never a transport blocker: the Wave 1 package is
7.7 MB across three files, largest 3.1 MB, and pushed as-is over the existing
remote. No history was rewritten, no evidence deleted, and the raw artefacts are
retained outside the tree.

## 2. W2-F1 - partition provider uniqueness

**Defect.** `_partition_laws` compared `set(providers)` with itself, so the
predicate was true for every input including duplicates.

**Repair.** The uniqueness invariant is asserted on the declared sequence:
duplicate provider names refuse with a typed partition law failure, while
deterministic ordering and the existing digest semantics are untouched.

**Controls (all passing).** One provider; several distinct providers; a repeated
provider refused; distinct providers in a permuted order keep their declared
order; contradictory bounds and counts above the partition refused.

## 3. W2-F2 - replay and retrospective accounting

**Defect.** The check required both counts to be positive and treated that as
overlap evidence, so two genuinely disjoint groups were indistinguishable from
one double-counted record, and the "no overlap" case could not be expressed.

**Repair.** The law now runs on the row classifications, not on the aggregates:

- at staging, `CONTRADICTORY_REPLAY_CLASSIFICATION` refuses a row classified
  into both mutually exclusive buckets;
- at verification, `_partition_accounting` recomputes the counts from the rows
  and reports `PARTITION_ACCOUNTING_MISMATCH` when the manifest's self-declared
  aggregates disagree.

Aggregates alone cannot witness disjointness, so they are re-derived rather than
trusted. No arithmetic restriction simulates it: `row_count=5`,
`replay_eligible_count=2`, `retrospective_only_count=2` is valid and verifies
when the four records are distinct.

**Controls (all passing).** Disjoint groups; both groups in one partition; one
record in both; tampered manifest counts; counts above `row_count`; empty
partition; partially classified partition.

## 4. W2-F3 - typed historical withholding

**Defect.** Withheld later revisions were excluded correctly but their reason was
lost, so a withheld revision was indistinguishable from a scope that never had
records.

**Repair.** `_scope_absences` now emits per-record typed reasons and record ids,
`REVISION_NOT_YET_KNOWN` included, and only a scope with no observed eligible and
no withheld record is reported absent. A scope with one eligible row and one
withheld later revision is reported as observed, with the withheld row typed. No
future value, future identifier or future-derived metadata is exposed: the
withheld entry carries the type and the record id only, under the frozen PIT
policy.

**Controls (all passing).** Eligible earlier revision; later revision withheld;
both in one scope; whole scope withheld; exact cutoff equality; missing
availability as `TIME_BLOCKED` rather than withheld; deterministic accounting
across repeated runs.

## 5. W2-F4 - exact coverage scopes

**Defect.** Scopes were built as a Cartesian product of independently observed
provider and venue sets, inventing pairings that were never published.

**Repair.** Scopes are derived from the published partitions' own scope tuples.
An explicitly requested but unobserved scope produces a typed absence; an
unrequested and unpublished pair is not reported at all. The completeness
denominator counts the published partitions examined, not the product.

**Controls (all passing).** OKX/OKX and Binance/Binance; several venues under one
provider; two providers in one venue as two scopes; an explicitly requested
unobserved scope typed; an unrequested unpublished scope absent from the
response; mixed eligible and withheld rows keep both facts; permuted partition
order yields identical scopes; `partitions_examined` equals the published count.

## 6. Wave 3 contracts

### A. `REPLAY_EVIDENCE_RECORD_BINDING_V1` (candidate)

The frozen replay evidence carries no record identity, provider, kind or
artifact, so an eligible row could be presented for any record. The candidate
requires every axis to be present and to agree with the record it is presented
for. `OPERATOR_ADMITTED_BINDING_VERSIONS` is empty, so every bind reports
`CANDIDATE_IMPLEMENTED_NOT_ADMITTED`; `REPLAY_RECORD_BINDING_ESTABLISHED` stays
`False`. Negatives covered: a row from another record, the same record under
another provider, the same artifact under another kind, a row from another
artifact, a matching id with a mismatched artifact digest, and a binding missing
a required field.

### B. `OPERATOR_CUSTODY_SOURCE_AUTHORITY_RECORD_V1` (candidate)

The approval manifest names no custody source, so artifact approval could not
authorize one. The candidate binds source, kind, provider, scope, revocation and
expiry per record. `ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS` is empty, so even a
complete record reports `INTEGRATION_REQUIRED`. Negatives covered: unlisted
source, kind outside the grant, provider outside the grant, revoked, expired,
record under another manifest root, identity digest disagreement, and the
impossibility of constructing a wildcard grant.

### C. `B5_I08_UNITS_V1`

See `B5_I08_UNITS_V1_DECISION_PACKAGE.md`. Three options, a recommendation to
defer, a required-control list and an unsigned decision block. It admits
nothing and edits no registry.

### D. I22 offline golden replay

`query/golden_replay.py` runs assemble, stage, publish and query in one call over
a T0 slice and binds the outcome into a single digest, so a reproduction either
matches or names what moved. Two replays of the same slice produce one digest; a
tampered chain cannot produce a golden result. It is a mechanism only:
`GOLDEN_T0_T1_GATE` does not close without ratified I20 fixtures and independent
reproduction.

### E. I21 end-to-end controls

The I21 end-to-end path exercises the repaired query boundary and the new replay
mechanism together, including the native-only and duplicate-candidate cases
below.

## 7. W2-O1..O6 dispositions

| Observation | Disposition |
|---|---|
| O1 equal knowledge timestamps | recorded limitation: the tie-break is deterministic by revision id and is **not** claimed to be temporal succession |
| O2 native-only rows | corrected: native-only rows are opt-in, carry explicit noncanonical classification, and do not satisfy strict research consumers |
| O3 soft-fingerprint duplicate candidate | corrected in the query boundary: it no longer passes the strict research default |
| O4 `CUTOFF_REQUIRED` | recorded limitation: declared on the refusal enum but unreachable because the model refuses before the boundary |
| O5 missing revision reason in duplicate reports | corrected alongside O3 |
| O6 constant lineage disposition | recorded limitation: `LINEAGE_GATE` cannot close while the binding gate is `False`; the disposition stays evidence-derived |

No six extra repair projects: one repair commit, one bounds test per finding.

## 8. Canonical verification (Wave 3 head, own result)

| Field | Value |
|---|---|
| Tested commit | `ba714debd6bfb454fdb6461232fcb9e2c5980235` |
| Collected / executed | 5,315 / 5,315 |
| Passed / failed / errored / skipped | 5,304 / 0 / 0 / 11 |
| Missing / extra / duplicates | 0 / 0 / 0 |
| Universe digest | `32c18aea3b9aa4aeb6717f2950f01074d55e989d063ccbc92bceb40d8c50cb21` |
| Verdict | `ANCHORED_COMPLETE` / `GREEN`, `COMPLETE` |
| Wall clock | 941 s, one worker, one partition |
| Restoration | verified over 11 guarded paths; tree clean before and after |
| Independent re-verification | from another worktree, `--require-anchor`, exit 0, anchor digest checked |

The 11 skips are the same nine POSIX/symlink/privilege controls and two opt-in
controls (`SENSOR_POSTGRES_TEST_DSN`, `SENSOR_NETWORK_SMOKE`) as Wave 1. No Wave
2 or Wave 3 assertion is suppressed.

This is a Wave 3 result, not an inheritance: the Wave 1 universe was 5,096 and
its digest was different. The base-universe accounting 4,968 − 1 retired
parametrization case + 129 Wave 1 nodes = 5,096 (and +219 Wave 2/3 nodes = 5,315)
is documented in the handoff file.

## 9. Gates

```
LINEAGE_GATE                        NOT_CLOSED
REPLAY_RECORD_BINDING_ESTABLISHED   False
DUPLICATE_REVISION_GATE             NOT_EARNED
REPLAY_SAFETY_GATE                  NOT_EARNED
GOLDEN_T0_T1_GATE                   NOT_EARNED
UNIT_GATE                           OPEN
```

Nothing here promotes a gate. The two Wave 3 contracts are candidates with empty
admission sets; the units package is an unsigned proposal.

## 10. Remaining I23 acceptance requirements

1. Agent 2's independent audit of this checkpoint (W2-F1..F4 closure, Wave 3
   contract negative controls, observation corrections).
2. Operator signature on `B5_I08_UNITS_V1` (or an explicit deferral, which is
   the current state).
3. A populated `OPERATOR_ADMITTED_BINDING_VERSIONS` and matching
   `ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS` from the operator, plus a real
   provider evidence corpus and a manifested custody source.
4. Ratified I20 fixtures before `GOLDEN_T0_T1_GATE` can be evaluated.
5. Independent reproduction of the canonical digest on a second host.

Until all five exist, the correct disposition is
`B5_WAVE3_INTEGRATION_IMPLEMENTATION_DELIVERED`, not `B5_WAVE3_ACCEPTED`, and
`LINEAGE_GATE` stays `NOT_CLOSED`.
