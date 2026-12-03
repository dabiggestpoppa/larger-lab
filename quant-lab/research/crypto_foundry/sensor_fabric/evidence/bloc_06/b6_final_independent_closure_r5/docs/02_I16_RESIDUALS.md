# I16 residuals — final targeted reattack

Probes: `probes/probe_i16_r5.py` (→ `results/05_i16_reattack.json`),
`probes/r5_controls.py`
Candidate: `f96cf63709ee2735c77d849dc524971b84fdf183`

## 1. The positive path is a real one

The mission requires actual verified-generation positives through the existing
Bloc 5 mechanism, and says a fixture object labelled `VERIFIED` is not evidence.

`r5_controls.py` therefore publishes and verifies a generation in the same
process:

```
assemble_lineage -> stage_generation -> T1GenerationWriter.publish
                 -> T1GenerationWriter.verify -> GenerationIntegrityReport
```

and hands `bind_verified_generation` a join of **that report** with the rows it
holds. Every attribute the binding reads — `state`, `generation_id`,
`content_digest` — is copied off the real report; nothing writes the string
`VERIFIED` into the object the production binding consumes.

Observed (`R5-01`):

```
writer_report.state              VERIFIED
writer_report.checked_partitions 1
binding.generation_id            gen-1
binding.content_digest           3146b8db…35373
verified_by_writer               True
replay_eligible                  True
```

The integration works when the verification is real. `R5-02` preserves the
`ACCEPTABLE_WITH_FLAGS` positive on the replay axis. `R5-03` confirms the empty
admission set: `ADMITTED_GENERATION_DIGESTS == frozenset()`,
`authorizes_real_observations == False`, and `OPERATOR_ADMITTED` raises.

## 2. Control results

| Control | Verdict | What it measures |
| --- | --- | --- |
| `R5-01` | AGREE | real verified generation binds; member replay-eligible |
| `R5-02` | AGREE | `ACCEPTABLE_WITH_FLAGS` positive preserved |
| `R5-03` | AGREE | empty operator admission fails closed |
| `R5-04` | **DISAGREE** | quarantined/blocked axes stay replay-eligible |
| `R5-05` | **DISAGREE** | `UNVERIFIED` / `NOT_VERIFIED` bind (substring) |
| `R5-06` | BOUNDED_DEBT | caller-built binding accepted; synthetic label follows flag |
| `R5-07` | BOUNDED_DEBT | pass does not re-derive content; writer catches tamper |
| `R5-08` | BOUNDED_DEBT | altered content with identical record ID accepted |
| `R5-09` | AGREE | foreign generation and foreign member refused |
| `R5-10` | AGREE | fabricated object grants no authority; unverified blocks all |
| `R5-11` | AGREE | caller-created non-synthetic binding cannot be a real pass |

## 3. The material one — `I16-06b`

**Frozen requirement.** `bloc_06/04_QUALITY_SCORING_DEGRADED_MODES_AND_CONTINUATION_POLICY.md`
§4 (blocking dimensions: `INTEGRITY = failed`, `PIT_VALIDITY = failed`,
`IDENTITY_CONFIDENCE = unresolved`, `SEMANTIC_CONFIDENCE = incompatible`, and
these "cannot be averaged away") and `bloc_06/07_BLOC_06_FREEZE_MANIFEST.md` F13
("PIT/integrity/semantic hard failures cannot be averaged into a pass"), with
§5 making a failed hard gate `UNUSABLE`.

**Reproducible control.** `probe_i16_r5.py --candidate <tree> --label <commit>`,
control `R5-04`. One real verified generation, one member row, one axis set to
`QUARANTINED` or `BLOCKED`, everything else valid so nothing else can refuse.

**Observed.** Eight state/axis combinations are `replay_eligible=True` while the
same assessment is `UNUSABLE` with a `FAILED` hard gate:

```
BLOCKED      time, identity, semantic, integrity
QUARANTINED  time, identity, semantic, integrity
```

Only the replay axis is honoured, because `replay_eligible` reads
`quality.replay_quality` and never the other axes:

```python
replay_eligible = (
    binding_verified
    and missingness not in _BLOCKING_MISSINGNESS
    and lineage_verified
    and row.record.normalization_status in (…)
    and row.record.quality.replay_quality in _REPLAY_READY   # only this axis
    and row.freshness.state in (…)
    and row.record.source_revision_state is not RevisionState.SOURCE_MUTATION
)
```

**Why it is material.** A strict replay consumer filtering on `replay_eligible`
pulls quarantined or blocked evidence into a strict claim. The row itself says
the opposite in the same record. The mission's own instruction is decisive: do not
grant unqualified acceptance while a material strict-replay eligibility
contradiction remains.

**Disposition.** OPEN, material. Strict replay eligibility is **not granted**.

## 4. The three bounded residuals

### `I16-03f` — substring acceptance of `UNVERIFIED` (control `R5-05`)

`bind_verified_generation` tests `if "VERIFIED" not in state`. `VERIFIED` is a
substring of `UNVERIFIED` and `NOT_VERIFIED`, so a generation whose own state
says it was *not* verified still binds. The real writer's states (`VERIFIED`,
`FILE_MISSING`, `UNREADABLE`, `DIGEST_MISMATCH`, `PARTITION_*`) never contain the
substring, so real writer output is unaffected; and `VERIFICATION_PENDING` is
correctly refused, which is what makes the mutation `M2` in
`docs/03_MUTATION_VERIFICATION.md` a clean discriminator.

Bounded because no operator authority ever follows: the admitted set is empty, so
even a bound unverified generation can only produce a synthetic pass.
`state is GenerationIntegrity.VERIFIED` is the honest test.

### `I16-03e` — tampering after membership binding (controls `R5-07`, `R5-08`)

The pass checks *which* generation it serves and *which* rows are members, and
never re-derives content bytes. A binding minted before a tamper keeps passing its
rows. The writer does catch it: rewriting one published partition blob leaves
`verify` at `PARTITION_DIGEST_MISMATCH` (and restoring the bytes returns it to
`VERIFIED`), so the attribution is a boundary property rather than a silent
failure. The same shows at the record level: altering a member's `native_values`
while keeping its `t1_record_id` passes membership (`R5-08`).

Bounded because the frozen contract locates content integrity at the writer, the
writer implements it, and no authority follows.

### `I16-04b` — caller-forged binding (controls `R5-06`, `R5-11`)

`BatchGenerationBinding` is a `NamedTuple`, so `verified_by_writer` and
`synthetic` are caller-writable. A hand-built binding is consumed exactly like a
writer-minted one, and the pass-level `synthetic_generation` label follows the
forged flag, so synthetic evidence can be relabelled non-synthetic in the report.

Bounded because real-observation authority needs a non-synthetic binding **and**
an operator-admitted digest, and the admitted set is empty: `R5-11` shows a
caller-created non-synthetic binding asking for `OPERATOR_ADMITTED` still refused.

## 5. Why no closure is claimed *at this candidate*

The mission says to wait for an immutable published repair SHA before claiming
closure, and not to treat a dirty producer worktree as an accepted candidate. At
`f96cf6370` no SHA repairs these bytes: `observation_health.py` is identical to
`63c6355c4`. Claiming closure there would be claiming a repair that does not
exist in any published commit.

## 6. The repair landed: all four closed at `7d75db25`

`7d75db2560e5b2745cd68e0c0dd9cce94b110472` was published while this record was
being assembled, so the controls were re-expressed against it
(`probes/r5b_controls.py`, driver `probes/probe_repaired_candidate.py`,
`results/09_repaired_candidate.json`).

Two things changed and one did not.

**The interface moved.** There is no `BatchGenerationBinding`, no
`bind_verified_generation`, no `verified_by_writer` and no verification-state
string. The pass signature is now:

```
run_batch_quality_pass(rows, *, scope, versions, generations, generation_id,
                       authority=SYNTHETIC_TEST)
```

and it calls `generations.verify(generation_id)` itself, then reads each member's
stored content digest from the writer's own blob store.

**Adapting the controls had one consequence worth stating.** Because membership
is content-bound, a control can no longer mutate a published member's quality
field and hand the same id back. Each eligibility cell therefore publishes its own
real generation containing that declared state — 30 published, verified members.
That is stricter than the R5 controls, not looser.

| Control | Verdict | What it decides |
| --- | --- | --- |
| `R5B-01` | AGREE | a real published+verified generation passes a member; no real authority |
| `R5B-02` | **AGREE** | eligibility agrees with the classifier in all 30 cells → **`I16-06b` closed** |
| `R5B-03` | **DISAGREE** | the descriptive health surface is unchanged → condition carried |
| `R5B-04` | **AGREE** | altered content with the same record id is refused → **`I16-03e` closed** |
| `R5B-05` | AGREE | foreign member and foreign generation refused |
| `R5B-06` | **AGREE** | no caller-built proof exists at all → **`I16-03f`, `I16-04b` closed** |
| `R5B-07` | AGREE | empty operator admission still fails closed |

`R5B-06` is the strongest form of repair available: both residuals are closed by
**removal**. There is no substring test to get wrong and no tuple for a caller to
construct, so the two R5 mutation discriminators (`M2`, `M4`) no longer have a
target.

**`R5B-03` in detail.** `health_of_dimension_states` is byte-unchanged. Compared
against the unmodified member's baseline health (`DEGRADED`, which the generation's
own `semantic = ACCEPTABLE_WITH_FLAGS` produces):

- 14 non-passing cells reproduce the baseline exactly — every `PARTIAL`, `UNKNOWN`,
  `BLOCKED` and `QUARANTINED` case on replay, time and identity, plus
  `PARTIAL`/`UNKNOWN` on integrity. Those axes are simply not read.
- one cell rises *above* the baseline: `PARTIAL`/semantic reports `HEALTHY`,
  because the function has no `PARTIAL` branch for the semantic axis.
- the integrity and semantic failure branches do work
  (`INTEGRITY_FAILURE`, `SEMANTIC_REVIEW_REQUIRED`), which is why the earlier R5
  fifteen-cell list is not reproduced verbatim here.

**`7d75db25` does have its own anchored run, and it was reconciled here.** When this
section was first written no bundle named that commit; one was published shortly
afterwards (`b6-i16-closure-r5-final`, artifacts retained at
`C:/tmp/b6-i16-closure-r5-retained/`), and this record reconciled it instead of
accepting the claim:

| Item | Measured |
| --- | --- |
| Owned commit in the receipt | `7d75db25` |
| Collected / passed / failed / errored / skipped | 5,876 / 5,865 / 0 / 0 / 11 |
| Collection digest | `ee51ef5c6206dbf0f41c1979a5c4d7f62aa9b2fb75ef3457d0868068f2fc8dc8` |
| Reconciler / provenance / governance | 17/17 / 10/10 / 8/8 |
| Retained copy vs runner mirror | identical for all six artifacts |
| Admitted paths, candidate and publication | 76 and 76, grant == Git-added |

So the counterexamples are closed **and** the candidate is anchored. The repair is
accepted as the final candidate; what stays open is the health surface above, not
the candidacy.
