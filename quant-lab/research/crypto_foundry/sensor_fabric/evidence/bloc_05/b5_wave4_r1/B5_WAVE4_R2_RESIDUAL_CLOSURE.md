# B5 Wave 4 R2 - residual closure record

**Mission:** `SENSOR-B5-WAVE4-FINAL-RESIDUAL-CLOSURE-R2`
**Accepted candidate:** `35985fe43ecb60e2870c910df3a1ce492a43c1fb`
**Target state:** `B5_IMPLEMENTATION_CLOSURE_READY_FOR_I23_REVIEW`

This record covers only the two counterexamples left open after Wave 4, and what
was deliberately left alone.

---

## 1. Replay boolean bypass - closed

**The counterexample.** The boundary executed per-record verification only when a
binding collection was supplied. The fallback then refused on
`not REPLAY_RECORD_BINDING_ESTABLISHED`, so a `True` flag with no bindings met
neither branch and every row passed.

**The law now.** `require_replay_eligibility` is absolute. The boundary builds an
index from the supplied bindings and decides row by row; the global flag is no
longer read there at all, so it cannot authorize anything. A row with no binding,
two bindings, a foreign artifact or a wrong revision/cutoff is excluded with a
typed reason and the result reports `INTEGRATION_REQUIRED`.

**Consumer entry point.** Once the integration is acknowledged, evidence without
a `record_binding` is `REPLAY_BLOCKED` with an explicit message. The frozen
`ReplayEvidence` schema cannot carry that field, so in this build the H02 hook
refuses rather than accepting on the flag.

**Controls executed** (`test_b5_wave4_bindings.py`, 26 tests):

| Control | Result |
|---|---|
| No bindings, flag False | refuse, `INTEGRATION_REQUIRED` |
| No bindings, flag True | refuse - the bypass |
| Empty binding collection, flag True | refuse |
| Partial coverage | only bound rows returned |
| Duplicate bindings for one record | `DUPLICATE_BINDINGS`, refused |
| Valid synthetic per-record binding | row returned, `bound=True` |
| Binding naming another record's artifact | refused, artifact not in the record's lineage |
| Wrong revision / wrong cutoff | `SOURCE_REVISION_MISMATCH` / `CUTOFF_MISMATCH` |
| Consumer hook, flag True, no binding | `REPLAY_BLOCKED` |

The positive control needs a local family-to-kind mapping because the shipped map
covers trade and liquidation only; the mapping is applied by a test fixture and
the production map is unchanged. Both admission sets remain empty.

## 2. Golden content substitution - closed

**The counterexample.** The factory guard compared `t1_record_id`. The
deterministic identity excludes economic values by design, so a factory could
keep the identity and rewrite the price, quantity or lineage.

**The law now.** Every field the chain validated is compared by canonical digest
before and after the factory: a changed provider, lineage, source revision,
timestamp, native value or quality is refused. Fields the factory legitimately
adds for its family model must match independently derived native evidence keyed
by record id; unverified extras are refused, and a missing field is refused.
The protection no longer depends on the optional `project_record` hook - that
hook still reports `native_values_preserved`, which is now supplementary.

**Duplicate and revision execution.** `registration_for` / `group_duplicates` /
`select_as_known_then` run on the replicated records, and the evidence records
`duplicate_group_count`, `duplicate_classes` and `revision_selection_states` from
their output. A contradictory payload for one identity is refused by the
generation before publication (`DUPLICATE_RECORD_ID`) and named directly by
`RecordIdentityConflict`; a contradictory grouping is refused as well.

**Generation binding.** The query result must carry the published generation id
and content digest, or the replay refuses - a replay that answers over another
generation proves nothing about this one.

**Controls executed** (`test_b5_wave4_golden_chain.py`, 17 tests): altered value
with the same identity, changed lineage, changed provider, changed source
revision, legitimate adaptation, missing native evidence, contradictory
duplicate, wrong query generation, and a deterministic positive replay.

## 3. Retained unchanged

`QueryRecordExclusion` and the absence/exclusion split, the range-aware sequence
law, the custody-source ambiguity refusal, and the temporal and revision binding
fields were not rewritten. Agent 2 evaluates them independently.

## 4. Captured provider fixtures - not processed

The twenty retained provider captures were not available in this workspace: no
capture directory, manifest or raw file exists under the worktree, so nothing was
normalized and no provider value was asserted. Working through them requires
Agent 2 to hand over the retained bytes plus their capture metadata.

The classification the run would record, per capture, is fixed in advance:

| State | Meaning |
|---|---|
| `EXACT_T0_CAPTURE` | bytes preserved, digest recorded, no reinterpretation |
| `NATIVE_NORMALIZATION_OK` | the production normalizer ingested it and the native values survived |
| `BLOCKED_CANONICAL_SEMANTICS` | native values present, canonical meaning refused (typed refusal recorded) |
| `UNAPPROVED_METHODOLOGY` | a methodology the registry does not approve is required |
| `MISSING_DOCUMENTATION` | the capture cannot be tied to a documented provider behaviour |

A capture that normalizes natively but cannot produce a canonical value is
reported in the third state, not forced into a value: native normalization is
demonstrated by the native values, not by inventing canonical ones. Nothing in
this process ratifies provider evidence on its own.

## 5. Canonical execution

`b5-wave4-r4` on `35985fe43`: 5,390 collected, 5,379 passed, 0 failed, 11
explained skips, 1,016 s, restoration verified, tree clean, anchor checked.
Hashes and the superseded runs are in `B5_WAVE4_CANONICAL_PROVENANCE.md`.

## 6. What did not change

No architecture was reopened, no provider evidence was approved, no manifest was
activated, no custody was authorized, no gate was promoted, and Bloc 6 was not
advanced. `LINEAGE_GATE` `NOT_CLOSED`, `REPLAY_RECORD_BINDING_ESTABLISHED`
`False`, `DUPLICATE_REVISION_GATE` / `REPLAY_SAFETY_GATE` / `GOLDEN_T0_T1_GATE`
`NOT_EARNED`, `UNIT_GATE` `OPEN`.
