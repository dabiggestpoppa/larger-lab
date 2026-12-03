# B6 R4 — closure record

SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT

Candidate `63c6355c4462813a720221ea1bf0e9fbb3490bf6`, publication
`56ebee773bd5a3ac391422444a38536c94dbad03`, on
`agent/crypto-sensor-fabric-b6-repair-r3`. The branch tip later advanced to
`51cca518e` (a descendant of the publication); that commit is **not** covered by
the grant — see G.

**Disposition: `B6_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE` — granted
for the six material findings, with `I16-06b` transferred forward as an explicit
condition and strict-replay eligibility of quarantined batch rows NOT accepted.**

---

## A. The six material findings

All six are closed on controls executed against the candidate. 30 adapted rows
were executed: 25 `AGREE`, 3 `BOUNDED_DEBT`, 1 `DISAGREE`, 1 `OBSERVATION`,
0 `ERROR`. Every finding also has a retained positive control.

| Finding | R2 attack | Repaired behaviour observed | Controls |
| --- | --- | --- | --- |
| **I16-03** foreign generation | the pass wrote the caller's `generation_id` without comparing it | a generation id that differs from the bound verified generation is refused; a row outside the bound membership is refused, including in a mixed batch; an empty generation cannot bind | `I16-03`, `I16-03b`, `I16-03c`, `I16-03d` — all `AGREE` |
| **I16-04** caller-controlled admission | admission was `admitted: bool = True` | the boolean is gone; `binding: BatchGenerationBinding` replaces it; an unverified binding blocks every row; `OPERATOR_ADMITTED` on a synthetic binding is refused; the operator admission set is empty | `I16-04`, `I16-04c` — `AGREE`; `I16-04b` — `BOUNDED_DEBT` (see B) |
| **I11-02** quarantined hard gates | PIT, identity and semantic gates tested only `BLOCKED` and the unmeasured set | exhaustive classification: `QUARANTINED` and `BLOCKED` fail all five axes, `UNKNOWN` is `NOT_EVALUATED`, status `UNUSABLE` | `I11-02`, `I11-02c`, `I11-02d`, `I11-03` — all `AGREE` |
| **I09-03** incompatible observation eligibility | eligibility was built from the caller's exclusion flag, so `NOT_COMPARABLE` stayed in the set | the eligible set is built from the observation's own semantic class; `NOT_COMPARABLE` leaves it with `SEMANTIC_INSUFFICIENT`; numeric permissions refer only to the remaining eligible pair; the flag is subtractive only | `I09-03`, `I09-03b`, `I09-03c` — all `AGREE` |
| **I04-03** feed healthier than its provider | `evaluate_feed_health` took no provider state, so a DOWN provider yielded a HEALTHY feed | the provider snapshot is mandatory for a pass: `PROVIDER_DOWN` caps the feed and adds `PROVIDER_UNAVAILABLE`; no statement fails closed at `UNVERIFIED`; another provider's state is refused; a later outage adds no axis | `I04-03`, `I04-03b`, `I04-03c` — all `AGREE` |
| **I13-08** healthy redundancy as degradation | any non-preferred role forced `DEGRADED_REDUNDANT`, and a second mode producer existed beside I12 | standby yields `FULL` with `STANDBY_REDUNDANCY_AVAILABLE`; an actually activated fallback yields `DEGRADED_REDUNDANT` with `PARTIAL_COVERAGE`; the mode is capped by the authoritative I12 decision on both the normal and the granularity-refusal path | `I13-08`, `I13-08b` — `AGREE` |

Adjacent corrections re-verified in the same pass: RX ambiguity is a quorum
refusal (`I07-01` `AGREE`), a single independent source is an explicit
research-only cap in both the quorum result and the mode (`I07-04` `AGREE`), and
a whitespace-only identity is refused on all four fields (`I19-01` `AGREE`).

Adaptations are disclosed rather than hidden. The R2 controls could not execute
unmodified: `I16-GROUP` and `CHAIN-GROUP` error because the repaired interface no
longer accepts `generation_id=`, `admitted=` or `synthetic_generation=`. Those
errors are interface moves, not findings, and are never counted as closure; each
adapted row names the R2 control it stands for and states exactly what moved
(`adapted_from`, `adaptation` in `results/03_targeted_controls_r4.json`).

## B. Adjacent bounded debt

| Control | Evidence | Why it is bounded |
| --- | --- | --- |
| `I16-03e` tampered content | a row mutated after binding is still `replay_eligible`; the pass never re-derives bytes | the writer re-derives (`content_digest_of` vs `record.content_digest`, raising `GenerationIntegrityError`), and no operator authority follows |
| `I16-03f` substring state test | `if "VERIFIED" not in state` accepts `UNVERIFIED` and `NOT_VERIFIED` | real `GenerationIntegrity` states never contain the substring, and authority still needs an admitted digest; enum equality is the honest test |
| `I16-04b` forgeable binding | `BatchGenerationBinding` is a `NamedTuple`, so `verified_by_writer`/`synthetic` are caller-writable; a forged binding is accepted | `authorizes_real_observations` still requires non-synthetic AND an operator-admitted digest (empty), so no authority; only the pass-level `synthetic_generation` label follows the forged flag |
| **`I16-06b` quarantined eligibility** | a `QUARANTINED` time, identity, semantic or integrity axis is `replay_eligible=True` while the same assessment reports `quality_status=UNUSABLE` | **not accepted as bounded** — this is the transferred condition (see F) |

Mutation detection confirms the three principal protections are load-bearing
rather than masked: removing generation membership, the exhaustive gate
classifier, semantic eligibility or the single-source cap each flips its naming
control from `AGREE` to `DISAGREE` (`results/05_mutations.json`, 4/4 `DETECTED`,
all files restored byte-identically, worktree clean).

## C. Governance integrity

The R3 governance acceptance is **not reopened**. Only the affected additions and
the final manifest were measured:

* authorized paths: **62** at the candidate, **66** at the publication — measured
  from `scope.py`, not inherited from the historical 61/62/74 discrepancy;
* the grant equals the set of paths Bloc 6 actually added, derived from Git at
  both commits; exact files only; no globs, no directory prefixes, inside the
  four authorized roots;
* the publication's only `src` change is `scope.py`, and it is purely additive:
  four evidence documents, nothing removed;
* the in-repo admission control passes at the publication: **91 passed**
  (`test_b6_scope_admission_controls.py`, clean checkout of `56ebee7`);
* no tested quality mechanism changed between the candidate and the publication.

## D. Canonical reconciliation

Run `b6-repair-r3-final3`, owned by `63c6355c4` on
`agent/crypto-sensor-fabric-b6-repair-r3`, verdict `COMPLETE /
ANCHORED_COMPLETE / GREEN`. Recomputed from the retained bytes, no regression
relaunched:

| Measure | Expected | Recomputed |
| --- | --- | --- |
| collected / executed | 5,800 | 5,800 / 5,800 |
| passed / failed / errored / skipped | 5,789 / 0 / 0 / 11 | 5,789 / 0 / 0 / 11 |
| collection digest | `7a19ecb7…d6d046f` | matches |
| JUnit SHA-256 | `0f332d6c…f218c5a` | matches, bytes present |
| missing / extra / duplicates | 0 / 0 / 0 | 0 / 0 / 0 |
| guarded paths restored | 11 | 11, all re-hash verified |

17/17 aggregate checks pass with no limitation, and 10/10 provenance checks pass:
the JUnit XML is not merely present but in exact node-by-node bijection with the
5,800 executed node ids, the stream carries exactly one `session_end` sentinel
reporting 17,398 phase rows and 5,800 nodes, the partition exited 0 with no
accounting error, and every retained artifact re-hashes to the published
inventory.

One provenance distinction is recorded rather than glossed: the bundle's
`universe_anchor` is **self-recorded** (the run writes the count and digest it was
anchored to into its own evidence file). Equality between it and the collection is
internal consistency. The external anchor in this acceptance is the count and
digest stated in the mission, which matches the recomputed value.

## E. Bounded implementation acceptance

`B6_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE` is granted for the six
material findings on the repaired synthetic mechanisms of `63c6355c4`, with the
anchored canonical run reconciled.

Granted: the six repairs behave as claimed on executed controls; the positive path
survives in each; the protections are mutation-detectable; the canonical bundle
reconciles; the final manifest is exact and additive.

Not granted: strict-replay eligibility of quarantined batch rows; any real
observation authority (`ADMITTED_GENERATION_DIGESTS` is empty); provider
admission; methodology or authority admission; manifest activation; production
merge; Bloc 7.

## F. Outstanding dependencies

1. **`I16-06b` — transferred condition.** `run_batch_quality_pass` derives replay
   eligibility from the replay axis, lineage, normalization status, freshness and
   revision state only. A row quarantined on time, identity, semantics or
   integrity is therefore `replay_eligible=True` beside
   `quality_status=UNUSABLE`. Frozen requirement: `bloc_06/04 §5` (a failed hard
   gate is `UNUSABLE`) and the I11 exhaustive classification. Exact control:
   `probes/r4_controls.py::I16-06b`. This must be repaired before any strict-replay
   consumer reads per-row `replay_eligible` for real evidence; it does not block
   the synthetic mechanisms accepted here because no operator authority exists in
   this build.
2. **Carrier branch.** This audit package is not part of the governed candidate.
   Merging audit evidence into the governed branch requires an exact-file admission
   amendment and a re-pin of the manifest control.
3. **Operator authority.** Real observations need a non-synthetic generation
   digest the operator has admitted; the set is empty by design.
4. **Real data.** No provider collection, replay or custody admission was
   performed and none is claimed.
5. **Policy review.** Three conservative posture choices disclosed by the
   repairing agent (fail-closed feed health, single-source `RESEARCH_ONLY`,
   `PARTIAL` passing the gate classifier) are policy judgements, not frozen law.
   The documented freshness-band ambiguity is preserved; no resolution was
   invented.
6. **Branch tip moved after the pin.** See G.

---

## G. Post-pin branch movement (recorded, not accepted)

While this record was being published, the production lane resolved remote
publication and then **advanced the branch past the pinned candidate**:

| Field | Value |
| --- | --- |
| branch | `agent/crypto-sensor-fabric-b6-repair-r3` |
| remote tip | `51cca518ec92c3afde1fdecbcc5de9057219c07c` |
| parent | `56ebee773` (the pinned publication) |
| committed | `2026-12-03T09:27:45-05:00` |
| subject | `quality: PARTIAL is partially measured, not a verified hard-gate pass (B6 R3)` |
| delta | `quality/scoring.py` (hard-gate classification) and `quality/test_scoring.py` (tests) |

The tie is linear: `63c6355` and `56ebee7` are both ancestors of the tip, so the
delta is exactly this one commit. Its subject reverses the policy this record
examined at `I11-02b`: `PASS` becomes `VERIFIED`/`ACCEPTABLE_WITH_FLAGS` only,
`PARTIAL` and `UNKNOWN` become `NOT_EVALUATED`, and `QUARANTINED`/`BLOCKED` still
fail.

**This acceptance does not cover the tip.** Run `b6-repair-r3-final3` was executed
on `63c6355`, there is no canonical bundle for `51cca518e`, the commit changes a
hard-gate mechanism this round verified, and no second full regression was
authorised. The tip is therefore *reported*, not accepted: it is a descendant of
the accepted commit whose own evidence has not been produced. The reversal is a
static reading of the diff only — it was not executed here.

Before the branch tip can be called accepted it needs: a new anchored canonical
run on `51cca518e`; a targeted reattack of `I11-02` and the `PARTIAL` question on
that commit; and confirmation that `QUARANTINED` and `BLOCKED` still `FAIL` under
the new classifier (the R4 mutation `M2` targets the old bytes, so it is pinned to
`63c6355` and does not carry forward). Details: `results/09_post_pin_movement.json`.

What still stands: the grant is **commit-pinned** to `63c6355c4` and to the
`b6-repair-r3-final3` bundle, which is exactly what the mission asked this
verification to judge.
