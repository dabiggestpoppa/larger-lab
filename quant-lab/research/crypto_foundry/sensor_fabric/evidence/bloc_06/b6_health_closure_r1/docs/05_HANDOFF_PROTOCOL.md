# Checkpoint handoff protocol, Bloc 7 onward

Mission §6. This protocol is normative for every checkpoint from Bloc 7 onward and
is retro-applied to the B6 records it cites so the same questions are answerable
in the same order.

## 1. The seven required items

Every checkpoint handoff — producer to independent verifier, and verifier to
operator — carries exactly these, in this order:

| # | Item | Form |
| --- | --- | --- |
| 1 | Exact immutable candidate SHA | full 40-character commit, never a branch tip |
| 2 | Actual remote branch and verified remote equality | `git ls-remote origin refs/heads/<branch>` output equal to `git rev-parse <branch>` at the moment of the claim |
| 3 | Candidate-to-publication delta | `git diff --stat` and `--name-status`; only additive evidence or explicitly authorized scope entries may appear |
| 4 | Retained artifact location and full hashes | absolute path outside the governed worktree, plus a `SHA256SUMS.txt` verified against the retained bytes |
| 5 | Exact independent acceptance scope | named controls, their verdicts, and the frozen clause each answers |
| 6 | Explicit unresolved dependencies | conditions carried, bounded limitations, and what would reopen them |
| 7 | Actual next authorization | what the operator must authorize next, stated as a decision, not as a plan |

A handoff missing any of the seven is not a handoff; it is a status report.

## 2. Workspaces

* **Producer workspace** — a clean, immutable candidate worktree. It contains the
  candidate and nothing generated during execution.
* **Audit workspace** — a separate directory outside every governed worktree.
  The independent verifier writes its probes, results and evidence there and never
  into the candidate.
* **Evidence placement** — generated evidence (run directories, bundles, probe
  output) is written OUTSIDE the governed candidate worktree during execution, and
  only additive, reviewed documents enter a governed branch afterwards.

This separation is what made the current mission's reconciliation possible: the
retained bundle and the in-worktree originals are byte-identical, so the independent
verifier could check both instead of trusting either.

## 3. Prospective exact-file scope admission

Bloc 6's grant is exact file: the manifest in `quality/scope.py` must equal the
set of paths Git added, measured at the commit being tested. The rule for Bloc 7:

1. the checkpoint that first needs a governed path **declares it in the same
   commit** that creates the file;
2. a later documentation-only change may **modify** an admitted file but must not
   add one — equal-grant checks run against the Git-added set, so an added file
   after the manifest is written fails by construction;
3. an evidence package that is **outside** the governed roots must not be committed
   into a governed branch at all. This mission is the worked example: the Bloc 7
   execution package sits under `evidence/bloc_07/`, which is outside the Bloc 6
   authorized roots, and the Bloc 5 scope audits refuse it in the Bloc 6 branch.
   It is therefore published on its own branch from its own workspace.

Discovering such a conflict at the end of a checkpoint is a governance failure, not
a documentation problem. Check it before creating the first file.

## 4. Per-checkpoint budget discipline

* one worker, thread caps of one, the established serial runner;
* a 3,600-second partition timeout, never the old 900-second default;
* a fresh external anchor measured **before** execution whenever source or tests
  change, and no anchor reuse across a source change;
* full regression only when the candidate's source or tests changed; a
  documentation-only publication reuses the anchor and says so;
* no failed or incomplete attempt is deleted — it is retained and reported.

## 5. What the verifier must be able to reproduce

For every checkpoint the independent verifier must be able to:

1. demonstrate one **valid positive** path through the production interface (not a
   fixture that declares itself valid);
2. demonstrate the actual refusal of each named counterexample;
3. show that the positive path is not obtained by refusing everything;
4. reconcile any anchored run from its retained bytes, recomputing counts and
   digests rather than reading them from the claim.

## 6. Freeze

Bloc 6 freezes at this boundary. Nothing in this protocol reopens Bloc 5, grants
provider or real-data authority, activates a manifest, merges to production, or
authorizes Bloc 7 production implementation.
