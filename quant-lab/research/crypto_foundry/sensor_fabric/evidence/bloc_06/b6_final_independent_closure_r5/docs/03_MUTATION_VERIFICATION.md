# Targeted mutation verification

Probe: `probes/probe_mutations_r5.py` → `results/06_mutations.json`
Candidate: `f96cf63709ee2735c77d849dc524971b84fdf183`

Four mutations, each applied in place to the candidate's own source, each run in
a **fresh interpreter** so the mutated module is the one actually imported, and
each restored byte-identically afterwards.

The R4 run's four successful mutations remain historical evidence; this is a new,
independent set aimed at the residuals still open.

## 1. Results

| Mutation | Defect introduced | Target control | Outcome |
| --- | --- | --- | --- |
| `M1` | omitted hard-gate eligibility predicate | `R5-04` | **DETECTED** |
| `M2` | substring verification-state acceptance | `R5-05` | **DETECTED** |
| `M3` | record-ID-only membership, removed entirely | `R5-09` | **DETECTED** |
| `M4` | caller-forged verification acceptance | `R5-11` | **DETECTED** |

`not_detected: []`, `masked: []`, `all_restored: true`, and the suite re-run after
the last restore reproduces the baseline verdicts exactly.

## 2. Each mutation and its discriminator

### `M1` — omitted hard-gate eligibility predicate

```diff
-            and row.record.quality.replay_quality in _REPLAY_READY
+            and _REPLAY_READY
```

`_REPLAY_READY` is a non-empty frozenset, so the conjunct becomes vacuous and the
replay axis stops gating eligibility. `R5-04` observes the predicted change: the
two replay-axis entries join the set of failing axes that stay eligible, which
they are not in the baseline.

This is the mutation that would mask the difference between "eligibility consults
one axis" and "eligibility consults none". The control distinguishes them, which
is why `I16-06b` can be stated precisely rather than as a general unease.

### `M2` — substring verification-state acceptance

```diff
-        if "VERIFIED" not in state:
+        if "VERIF" not in state:
```

`R5-05` predicts `VERIFICATION_PENDING` binds. Baseline refuses it; the mutated
tree accepts it. The predicate is exact: it requires the baseline to refuse *and*
the mutation to accept, so an unrelated refusal cannot be counted as detection.

### `M3` — record-ID-only membership

```diff
-            if row.record.t1_record_id not in binding.record_ids
+            if False
```

The foreign-member check becomes a no-op. `R5-09` predicts the foreign member is
accepted: baseline raises `ValueError: rows ['T1-R5-OUTSIDER'] are not members of
generation 'gen-1'`, the mutated tree accepts it. The foreign-generation half of
`R5-09` is unaffected, which confirms the mutation reached only the membership
predicate.

### `M4` — caller-forged verification acceptance

```diff
         if authority is BatchAuthority.OPERATOR_ADMITTED and (
             binding.synthetic
-            or binding.content_digest not in ADMITTED_GENERATION_DIGESTS
         ):
```

Dropping the admission-set requirement means a caller-created non-synthetic
binding can be consumed as an `OPERATOR_ADMITTED` pass. `R5-11` predicts exactly
that and observes it; the baseline refuses with a `ValueError` naming the missing
operator-admitted digest.

## 3. Not masked by downstream refusal

For every mutation the target control's setup keeps everything else valid: a
binding minted from a really verified generation, `versions.t1_generation` equal
to the bound generation, and every row a real member. Nothing else is in a
position to refuse, so the observed change is caused by the mutation.

Two guards make this checkable rather than asserted:

- The predicate for each mutation requires a **difference** from the baseline, not
  merely an "accepted" or "refused" outcome, so a control that fails earlier in
  both runs cannot register as detection.
- A control that errors is classified `MASKED`, never `DETECTED`. The result file
  reports `masked: []`.

The result file also lists, per mutation, every other control whose verdict or
observed payload changed, so the blast radius of each mutation is visible rather
than assumed.

## 4. Restoration

Each mutation records `digest_before` and `digest_after`; all four are equal, so
the tree the record describes is the tree it leaves behind. `git status` in the
candidate checkout is clean after the run, and the suite's post-restore verdicts
match the baseline.

## 5. What the later repair does to this evidence

These results describe `f96cf6370`, which is the candidate this record was asked
to reconcile. The repair at `7d75db25` removes both targets of `M2` and `M4`: there
is no verification-state string to widen and no caller-built binding to accept. A
mutation cannot weaken a check that no longer exists, which is the strongest form
of the repair rather than a gap in the evidence. The R4 run's four mutations and
this run's four remain historical evidence for the interfaces they were written
against.
