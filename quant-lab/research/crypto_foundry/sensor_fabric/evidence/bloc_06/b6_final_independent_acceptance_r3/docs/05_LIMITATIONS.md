# 05 — Limitations

SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT

## 1. The repair candidate and the final regression are absent

This is the governing limitation. No repaired Bloc 6 candidate was published, so
the six material findings were **not** re-tested in a repaired state and the final
full regression does not exist. Task 2 and Task 3 are `NOT_MEASURED`, not
"passing". The reported disposition is withheld for that reason.

## 2. The original JUnit was not retained

`gov-r1` declares `junit_sha256`,
`junit_bytes = 1,005,986` and `junit_case_count = 5,787`, but no JUnit file is in
the retained set. The declared digest cannot be recomputed and the
JUnit-versus-stream cross-check cannot be performed. The reconciliation rests on
the result stream, the collected universe, the partition intent and the run's own
recorded verdict.

## 3. The anchor is self-recorded

`ANCHORED_COMPLETE` means the recorded universe digest matches the collected
list. It does not prove the universe was not shrunk before the run: the anchor is
produced by the same execution it anchors. Only an anchor recorded outside the
bundle would establish that, and none was supplied.

## 4. The published validation report drifted after the run

`BLOC_06_VALIDATION.md` was absent from the run commit and present as an untracked
draft when the guard baseline was taken; the published bytes differ from the
baseline. The runner's cleanliness check ignores the evidence prefix, so an
untracked evidence file is invisible to it. The report also states 61 granted
paths where the manifest and git both measure 62 (and the earlier R2 package
stated 74). These are evidence-quality findings, bounded to prose: no code,
configuration or generated evidence byte drifts.

## 5. The audit package is outside the governed grant

The exact-file grant is closed at `1324c8514`. Because the manifest equality
control counts untracked files and the I11R2 binding audit counts every tracked
`.py`, adding this package under `evidence/bloc_06/` makes six governance nodes
fail if the package is present in the measured tree. All 361 governance tests were
therefore run in a clean checkout of the publication without the package. The
package is published on a sibling audit lane and is not merged into the governed
branch; merging it would require a manifest and binding-audit re-pin first.

## 6. Scope of execution

- No full regression was launched; no provider was contacted; no capture, field,
  methodology or authority record was admitted; no production file was modified.
- The reference oracle was not re-run. A previously passing oracle is not
  evidence about the candidate, and no oracle row is counted here.
- All measurements are on one physical host, one Python (3.11.9) and one
  platform; there is no second-host reproduction for the governance run.
- The repair reattack imports the R2 counterexample modules byte-identically
  (`probes/r2_counterexamples/`), so it inherits their fixture assumptions; it
  does not independently re-derive the frozen expectations.

## 7. Not claimed

- Not an organizational independence claim: this is a second-agent technical
  audit.
- Not a provider qualification, real-data acceptance, methodology admission or
  authority grant.
- Not a Bloc 7 handoff and not a merge approval.
- No statement about the unmeasured post-repair universe, digest or outcome
  counts.
