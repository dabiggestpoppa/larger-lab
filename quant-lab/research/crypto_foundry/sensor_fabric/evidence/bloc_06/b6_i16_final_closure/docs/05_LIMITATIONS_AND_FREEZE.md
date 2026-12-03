# Limitations, residuals and freeze

## What this package does not claim

* **No independent acceptance.** This is the repairing agent's evidence. Agent 2's
  targeted closure and the operator's ratification decide the grant.
* **No real data.** No provider was contacted, no capture read, no credential or
  network access occurred. Every identifier is fictional and every number is
  invented.
* **No real observation authority.** `ADMITTED_GENERATION_DIGESTS` is empty, so
  every batch pass is `synthetic_generation=True` with
  `real_observation_authority=False`.
* **No admission of any kind.** No replay, custody, methodology, provider or
  manifest admission. No real-data gate promotion.
* **No Bloc 5 change.** The accepted generation writer, query boundary and
  consumer are untouched; the I16 pass reads them.
* **No production merge, no Bloc 7 work, no Bloc 5 reopening.**
* **No acceptance.** The anchored run for the tested candidate is recorded in
  `04_CONTROLS_AND_CANONICAL_EVIDENCE.md` §7 (`COMPLETE` / `ANCHORED_COMPLETE` /
  `GREEN`). That is canonical green for the candidate only; independent acceptance
  and operator ratification remain outstanding.

## Remaining residuals

| Residual | Status | Why it is not a reopening |
| --- | --- | --- |
| Substituting the `generations` argument substitutes the evidence source | disclosed, not hidden | it is not a verification flag; it replaces the bytes measured, and it grants no operator authority because the admission set is empty and operator-owned |
| `I16-03e` tampering of the stored blob after publication | bounded | the blob store is content-addressed and `verify()` re-derives every partition digest; a mutated blob is `DIGEST_MISMATCH`, not a silent pass |
| Freshness bands `UNKNOWN_CADENCE` / `NOT_EXPECTED` | unresolved by design | no reading was invented; they are not strict-replay readiness and block strict use |
| Three conservative posture choices from R3 (fail-closed feed health, single-source `RESEARCH_ONLY`, `PARTIAL` not a gate pass) | carried forward for operator review | policy judgements, not frozen law; the `PARTIAL` question was corrected at `51cca518e` and remains |

## Freeze

Bloc 6 is frozen at this boundary. In this state:

* no code path in this build can authorize a real historical observation;
* no caller object can assert generation verification;
* no member can inherit verification by record ID alone;
* no failed or unevaluated hard gate can produce strict replay eligibility;
* an ineligible row is reported and explained, never dropped.

Reopening requires a demonstrated material counterexample — a debug reproduction or
an independently executed control that shows one of those five statements false.
Documentation, restatement or preference is not a counterexample.
