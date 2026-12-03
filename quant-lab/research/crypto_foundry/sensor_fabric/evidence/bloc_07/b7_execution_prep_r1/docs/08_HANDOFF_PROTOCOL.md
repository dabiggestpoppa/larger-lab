# Checkpoint handoff protocol — Bloc 7 onward

Normative for every Bloc 7 checkpoint. The same protocol is recorded for Bloc 6 in
`evidence/bloc_06/b6_health_closure_r1/docs/05_HANDOFF_PROTOCOL.md`; if the two ever
differ, this file governs Bloc 7 and the difference is a defect to be fixed, not a
choice.

## 1. The seven required items

Every handoff — producer → independent verifier, and verifier → operator — contains
these, in order:

| # | Item | Accepted form |
| --- | --- | --- |
| 1 | Exact immutable candidate SHA | full 40-character commit; never "the tip" |
| 2 | Actual remote branch and verified remote equality | `git ls-remote origin refs/heads/<branch>` quoted verbatim and equal to `git rev-parse <branch>` at the moment of the claim |
| 3 | Candidate-to-publication delta | `git diff --stat` and `--name-status`; only additive evidence or explicitly authorized scope entries |
| 4 | Retained artifact location and full hashes | absolute path outside the governed worktree, plus `SHA256SUMS.txt` verified against the retained bytes |
| 5 | Exact independent acceptance scope | named controls, verdicts, and the frozen clause each answers |
| 6 | Explicit unresolved dependencies | carried conditions, bounded limitations, and what would reopen each |
| 7 | Actual next authorization | the decision the operator must make, not a plan |

A handoff missing one of the seven is a status report.

## 2. Workspaces

* **Producer workspace:** a clean, immutable candidate worktree. It holds the
  candidate and nothing generated during execution.
* **Audit workspace:** a separate tree (own worktree, detached at the candidate, or
  its own clone) plus a separate evidence directory outside every governed worktree.
  The verifier writes probes, results and notes there and never into the candidate.
* **Generated evidence** (run directories, bundles, probe output) is written outside
  the governed candidate worktree during execution. Only additive, reviewed documents
  enter a governed branch afterwards.

The producer may run the independent verifier's instruments as a sanity check; that
is never this record's independent closure.

## 3. Prospective exact-file scope admission

1. The checkpoint that first needs a governed path **declares it in the same commit**
   that creates the file.
2. A later documentation-only change may **modify** an admitted file; it may not add
   one. Equal-grant checks compare the manifest against the Git-added set, so an
   added file after the manifest is written fails by construction.
3. An evidence package whose root is **outside** the governed roots must not be
   committed into a governed branch at all. Bloc 7's own package is the worked
   example: `evidence/bloc_07/` is outside the Bloc 6 roots, and the Bloc 5 scope
   audits refuse it in the Bloc 6 branch, so it is published from its own branch and
   workspace.

Discovering such a conflict at the end of a checkpoint is a governance failure.
Check it before creating the first file.

## 4. Execution and budget discipline

* one worker, thread caps of one, the established serial runner;
* a 3,600-second partition timeout — never the older 900-second default;
* a fresh external universe anchor measured **before** execution whenever source or
  tests change; no anchor reused across a source change;
* full regression only when source or tests changed; documentation-only publications
  reuse the anchor and say so explicitly;
* no failed or incomplete attempt is discarded — it is retained and reported with the
  successful ones.

## 5. What the verifier must be able to do

1. Demonstrate one **valid positive** path through the production interface — not a
   fixture that declares itself valid.
2. Demonstrate the actual refusal of every named counterexample.
3. Show the positive path is not obtained by refusing everything.
4. Reconcile any anchored run from its retained bytes, recomputing counts and digests
   instead of reading the claim.

## 6. Freeze

No handoff in Bloc 7 reopens Bloc 5, grants provider or real-data authority, activates
a manifest, merges to production, or authorizes Bloc 7 production implementation or
historical acquisition. `human_review_required = TRUE` stays in force.
