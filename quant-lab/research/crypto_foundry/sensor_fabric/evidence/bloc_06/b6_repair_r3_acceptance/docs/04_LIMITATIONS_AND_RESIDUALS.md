# B6 R3 — limitations, residual counterexamples, and what is not claimed

## Status

`B6_BOUNDED_CANONICAL_GREEN_AWAITING_INDEPENDENT_ACCEPTANCE`.

This package claims a bounded material closure: the six material findings are
repaired, each by a distinct commit, with focused positive and negative
controls, and one hardened anchored canonical regression on the frozen
candidate. It does **not** claim independent acceptance.

Explicitly not done, per the directive: no Bloc 5 reopening, no provider
approval, no methodology admission, no actual replay or custody admission, no
manifest activation, no production merge, no Bloc 7 work.

## Retained policy limitations

- **Freshness interpretations.** The unresolved freshness readings identified
  before this mission are retained as documented policy limitations. The frozen
  contract does not settle them, and no repair here invents a resolution. Where
  freshness feeds a gate, the gate stays conservative: an unclassified
  freshness state does not pass.
- **`PROVIDER_DOWN` versus `UNVERIFIED` ordering.** A feed with no provider
  statement fails closed at `UNVERIFIED`; a feed whose provider statement is
  `PROVIDER_DOWN` inherits that severity. Which of the two governs a *live*
  claim when both could apply is a precedence question the frozen vocabulary
  already answers (`health_precedence` is worst-first); the policy choice to
  require a provider statement at all is recorded here as a deliberate,
  conservative decision of this repair.
- **Single-source cap.** A single independent source now caps the mode at
  `RESEARCH_ONLY`. This is deliberately stronger than "flag it and continue";
  consumers that previously relied on single-source `FULL` readings will see a
  lower mode and an explicit blocker reason.

## Residual counterexamples considered

| Considered attack | Result |
| --- | --- |
| Supply a foreign generation id and hope equality is checked against another caller value | Refused: the binding is compared to the assessment versions, and membership of every row is checked against the binding |
| Use the synthetic positive path to license a real historical claim | `real_observation_authority` is `False` for a synthetic binding, and operator admission is empty |
| Get a `QUARANTINED` axis through a hard gate by it not being on the deny-list | Exhaustive classification: only `VERIFIED`, `ACCEPTABLE_WITH_FLAGS` and `PARTIAL` pass |
| Reintroduce a `NOT_COMPARABLE` observation through a caller exclusion flag | The eligible set is built from observation state; the flag is not consulted |
| Attribute another provider's outage to this feed, or a later outage to history | Provider identity and sensor scope are validated; a snapshot after `as_of` adds no axis |
| Read healthy configured redundancy as degraded coverage | Standby yields `FULL` with `STANDBY_REDUNDANCY_AVAILABLE`; only actual activation degrades |
| Exceed the authoritative I12 mode from routing | `weaker_mode` caps every return path, including the granularity refusal |
| Distinguish a source by a whitespace-only identity | Refused for all four identity fields |

## Open items handed to Agent 2

1. **Targeted reattack** of the six repairs against the frozen candidate
   `63c6355c4462813a720221ea1bf0e9fbb3490bf6`. Any residual counterexample is
   to be reported against that SHA, not against this document.
2. **Independent acceptance** of the bundle in `02_CANONICAL_REGRESSION.md`,
   including the eleven explained skips (the same count as the governance
   baseline; no skip was added or removed by these repairs).
3. **Interpretation review** of the three conservative posture choices above
   (fail-closed feed health, single-source `RESEARCH_ONLY`, exhaustive gate
   classification). Each is a policy judgement made under this authorization,
   not a discovery of the frozen contract.

## Evidence-integrity notes

- The canonical bundle is retained on disk at the path in
  `02_CANONICAL_REGRESSION.md` with the digests in `03_SHA256_INVENTORY.txt`.
  It is not committed: the bundle is regenerated output, and committing it would
  change the tree that the anchor describes.
- Two prior canonical attempts were invalidated by operational causes (operator
  interference; a partition budget too small for a serial universe). Their
  dispositions are `INCOMPLETE_INFRA`, which is explicitly *not* a test
  verdict. They are disclosed rather than deleted, so the accepted run is not
  presented as a first attempt.
- The guarded evidence snapshot was restored and re-hash verified in the
  accepted run (11 paths), and the worktree was clean afterwards with no
  untracked additions.
