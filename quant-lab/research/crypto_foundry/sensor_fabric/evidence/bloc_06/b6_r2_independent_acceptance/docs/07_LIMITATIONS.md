# 07 — Limitations, scope and the assurance label

SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT

This package is a **second agent's technical verification inside the same organization**.
It is not an organizational independence attestation, and no wording in it should be read
as one. The producer of Bloc 6 and this verifier share a repository, an operator and a
toolchain; the separation is procedural (fresh export, frozen oracle, independent controls,
separate lane), not institutional.

## What this package establishes

- 45 frozen-oracle controls and 55 independent controls executed against a clean export of
  `6acccb765`, with every outcome and both sides of every comparison recorded in
  `results/`.
- Oracle-versus-production agreement, disagreement, unsupported interface and
  frozen-contract limitation reported separately, per row.
- Governance state of the pin measured from `git`, plus a read-only inspection of the
  amendment that exists beyond it.
- The canonical 5,625 / 5,628 discrepancy reconciled from the raw JUnit artifact, with the
  original RED result preserved.

## What it does not establish

1. **Real-data behaviour.** Every observation used is synthetic (`SYNTH-*`). No provider
   data, no operator admission, no manifest activation and no economic composite were used
   or produced. Nothing here says whether any real provider satisfies these mechanisms.
2. **Full-suite result.** This lane ran no full regression. The canonical artefact is
   read, not re-derived. The only pytest executions were the 7 affected seal modules at the
   pin (13 failed, 186 passed) and the same modules plus the admission controls at the
   amendment (`361 passed`), each in a throwaway detached worktree that was removed.
3. **Oracle coverage beyond I01–I08.** The frozen oracle covers scope/time/health,
   independence and comparability. I09–I19 and the full chain rest on controls authored in
   this lane; they are independent of production but not of this lane's reading of the
   frozen text.
4. **Interface equivalence.** Of the 45 adapted controls, 4 could not be exercised at all
   (`I03-04`, `I06-03`, `I07-07`, `I08-05`) and 1 exposes a frozen-text limitation
   (`I02-04`). An adaptation failure was never counted as an implementation defect; each
   was diagnosed first and, where a substitute mechanism exists, tested there.
5. **Determinism of this probe end to end.** Determinism was checked where the contract
   demands it — repeated evidence generation was byte-identical (`CHAIN-03`, `I18`) — not
   by running this probe twice and diffing. The probe was executed repeatedly during
   development and gave stable verdicts, but that is not a reproducibility experiment.

## Platform

- Windows, Python 3.11.9, pydantic 2.13.4, Git Bash; single physical host.
- The candidate was imported from a `git archive` export at `C:/tmp/b6-r2/candidate`,
  pinned three ways (branch, remote branch and literal SHA all resolving to
  `6acccb765`), not from a shared worktree.
- The reference oracle was imported in place from its frozen lane
  (`…/b6_rolling_verification_r1/oracle/`); its expected outputs were not rewritten.
- No provider network access was used or required; `I17-01/02` confirm the quality plane
  itself performs none.

## Second host (I22) — NOT_MEASURED

The portable I22 slice was not executed: no already-authorized separate execution
environment is available to this lane, and it has a single physical host. The disposition
is **NOT_MEASURED** and is preserved as such. This is not a Bloc 6 implementation defect and
was deliberately not made a principal engineering task. Running it on one host and calling
it a second host would be a false assurance class.

## Hard stops honoured

No production source modification. No generalized Bloc 5 re-audit. No provider
self-ratification. No actual authority admission. No manifest activation. No unsupported
gate promotion. No economic composite generation. No production merge. No Bloc 7
advancement. No full regression launched. The only writes were this package's own files,
plus throwaway detached worktrees under `C:/tmp` that were removed.

## Scope of the verdict

The disposition in `00` is **bounded implementation acceptance with repair required** for
the six named items, on synthetic evidence, at one commit. It is not acceptance of Bloc 6
as a whole, not an I20 pass, and not authority to use the quality plane on real data.
