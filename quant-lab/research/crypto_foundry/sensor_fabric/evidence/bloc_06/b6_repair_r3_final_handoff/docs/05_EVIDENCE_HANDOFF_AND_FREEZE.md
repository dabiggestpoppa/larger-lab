# Evidence handoff, residuals and freeze

Mission: `SENSOR-B6-REPAIR-R3-FINAL-HANDOFF`, sections 2 and 6.
Target: `B6_REPAIRED_CANDIDATE_PUBLISHED_AND_INDEPENDENT_HANDOFF_COMPLETE`.

## 1. What is frozen, and for whom

| Object | Commitment |
| --- | --- |
| `63c6355c4462813a720221ea1bf0e9fbb3490bf6` | Final tested candidate. Carries the anchored canonical regression `b6-repair-r3-final3` (5,800 / 5,789 / 0 / 0 / 11, `ANCHORED_COMPLETE`, `GREEN`). |
| `51cca518ec92c3afde1fdecbcc5de9057219c07c` | Gate-policy correction (section 3 of `02_GATE_POLICY_CLARIFICATION.md`). Frozen with it, because the anchored run above predates it. |
| `56ebee773bd5a3ac391422444a38536c94dbad03` | Acceptance publication (four docs + four manifest entries; no mechanism, test or config change). |
| This package | Handoff documentation and five manifest entries; no behavioural change. |

The candidate is frozen for Agent 2. **Only a demonstrated material
counterexample may reopen the repaired code.** A difference of opinion about a
conservative posture choice, a documentation wording, or a count is not a
counterexample; a case that shows a repair not holding is.

## 2. Checks measured at this head

| Check | Command | Result |
| --- | --- | --- |
| Quality plane | `pytest tests/crypto_sensor_fabric/quality/` | **340 passed** |
| Bloc 6 admission controls | `pytest tests/crypto_sensor_fabric/quality/test_b6_scope_admission_controls.py` | **96 passed** |

Both were run after the manifest gained the five handoff-doc paths and after the
gate correction, so they cover the tree being frozen. The admission controls
derive the added-path set from Git independently of the manifest and require
exact equality — which is why they fail if a manifest entry has no file, and
why they passed only once all five documents existed.

## 3. Evidence equivalence for documentation-only changes

The frozen contract permits evidence equivalence for changes that cannot alter
behaviour. Applied here as follows:

- Commits that change **only** evidence markdown, or **only** exact-file
  manifest literals naming those documents, are evidence-equivalent and do not
  require a new canonical execution.
- Any commit that changes quality code, a test expectation or a configuration
  semantic requires a new anchored run at that commit.
- The universe itself is a function of the manifest, so **adding an authorized
  path changes the collection anchor**. An anchor recorded before a manifest
  change does not describe the tree after it. This is not decay; it is the
  admission surfaces faithfully adding one case per authorized path.

That last point is not theoretical: a run launched at `51cca518e` with the
`63c6355c4` anchor (`count 5800`, `digest 7a19ecb7…d046f`) completed **`GREEN`**
over its own 5,809-node universe but reported `assurance:
SELF_CONSISTENT_COMPLETE` and `anchored: false`, because the universe had grown
by nine (eight publication parametrizations plus the new control). It is
disclosed here rather than discarded: a self-consistent complete run is not an
anchored one, and the two must not be conflated.

## 4. Residuals and open items handed to Agent 2

1. **Constructor-level binding forgery.** `BatchGenerationBinding` is a
   `NamedTuple`; a caller can construct one literal with
   `verified_by_writer=True`. It cannot reach real authority (the admission set
   is empty), so it cannot authorise a real historical observation. Closing it
   would change the authority boundary, not repair a finding. See
   `03_GENERATION_AND_AUTHORITY_BINDING.md` section 4.
2. **Freshness interpretations.** The unresolved freshness readings identified
   before this mission stay unresolved and documented. No repair invented a
   resolution; where freshness feeds a gate, an unclassified state does not
   pass.
3. **`PROVIDER_DOWN` versus `UNVERIFIED` precedence.** A feed with no provider
   statement fails closed at `UNVERIFIED`; a feed whose provider statement is
   `PROVIDER_DOWN` inherits that severity. Requiring a provider statement at all
   is a deliberate conservative choice of the R5 repair, recorded as a policy
   judgement.
4. **Single-source cap.** A single independent source caps the mode at
   `RESEARCH_ONLY` with an explicit blocker. Deliberately stronger than
   "flag and continue"; consumers that relied on single-source `FULL` readings
   will see a lower mode.
5. **Gate posture.** `PARTIAL` is a non-pass, so a partially measured axis caps
   the mode at `DEGRADED_PARTIAL`. That is the conservative reading of the
   frozen blocker law, not a discovery of it.
6. **Incomplete attempts are not retained.** `b6-repair-r3-final` and
   `b6-repair-r3-final2` are disclosed by disposition only; their bundles were
   discarded, not reconstructed. See
   `01_PUBLICATION_AND_EVIDENCE_HANDOFF.md` section 3.
7. **The accepted bundle is not committed.** It is regenerated output; committing
   it would change the tree the anchor describes. It is retained on disk in two
   verified locations instead.

## 5. What Agent 2 is asked to do

1. **Targeted reattack** of the six repairs and the gate correction against
   `63c6355c4` and `51cca518e`. Report any residual counterexample against those
   SHAs, never against this document.
2. **Independent acceptance** of the `b6-repair-r3-final3` bundle using the
   digests in `01_PUBLICATION_AND_EVIDENCE_HANDOFF.md`, including the eleven
   explained skips (unchanged from the governance baseline).
3. **Interpretation review** of the three conservative posture choices —
   fail-closed feed health, the single-source `RESEARCH_ONLY` cap, and the
   exhaustive gate classification with `PARTIAL` as a non-pass.

## 6. Not done, by directive

No Bloc 5 reopening. No provider approval. No methodology admission. No actual
replay or custody admission. No manifest activation. No production merge. No
gate promotion. No Bloc 7 work.
