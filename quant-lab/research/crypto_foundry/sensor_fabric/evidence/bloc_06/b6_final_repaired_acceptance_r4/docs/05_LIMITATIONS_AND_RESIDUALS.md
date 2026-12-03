# B6 R4 — limitations, residuals and what is not claimed

SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT

## Status

`B6_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE` — granted for the six
material findings on `63c6355c4`, with one material counterexample transferred
forward as an explicit condition.

Not granted, and not implied by the disposition: strict-replay eligibility of
quarantined batch rows; any real observation authority; provider admission;
methodology or authority admission; manifest activation; production merge; Bloc 7.

## The one open material counterexample

`I16-06b` — a quarantined observation is replay-eligible.

```
probes/r4_controls.py::I16-06b
```

Reproduction, on a verified synthetic generation:

```python
record = t1_row()                                   # every axis VERIFIED
record = record.model_copy(update={"quality": record.quality.model_copy(
    update={"source_integrity_quality": QualityDimensionState.QUARANTINED})})
binding = bind_verified_generation(VerifiedGeneration("gen-synth-1", [record]))
assessment = run_batch_quality_pass(
    [BatchRow(record=record, expectation=expectation, freshness=good_freshness)],
    scope=scope, versions=versions, binding=binding,
).assessments[0]

assessment.quality_status     # UNUSABLE
assessment.replay_eligible    # True        <-- contradictory
assessment.data_blocked       # False
```

The same holds when the quarantined axis is `time_quality`, `identity_quality` or
`semantic_quality`. `run_batch_quality_pass` derives `replay_eligible` from the
replay axis, lineage state, normalization status, freshness and revision state, and
never consults the assessment's hard-gate verdict — so the exhaustive classifier
the same candidate implements (`I11-02`) does not reach the eligibility decision.

**Frozen requirement.** `bloc_06/04 §5`: status follows the hard gates and a
failed hard gate is `UNUSABLE`; `bloc_06/04 §21.1`: "hard semantic failure blocks
despite high other scores". A row whose assessment is `UNUSABLE` cannot be
replay-eligible for a strict historical claim.

**Why this does not block the bounded acceptance.** No operator authority exists in
this build (`ADMITTED_GENERATION_DIGESTS` is empty), the pass reports each row's
`quality_status` beside its eligibility, and the six named findings do not depend
on it. **Why it does block strict replay.** `replay_eligible` is the field a strict
replay consumer is meant to filter on, and it says `True` about evidence the same
object calls `UNUSABLE`. It must be repaired before any real evidence is admitted.

## Bounded debt (reported, not accepted as risk-free)

| Control | Residual | Bound |
| --- | --- | --- |
| `I16-03e` | tampering with a member's content after binding is not re-derived by the pass | the writer re-derives every record digest and raises `GenerationIntegrityError`; no authority follows |
| `I16-04b` | `BatchGenerationBinding` is a `NamedTuple`, so `verified_by_writer`/`synthetic` are caller-writable; a forged binding is accepted | `authorizes_real_observations` still requires a non-synthetic operator-admitted digest, and that set is empty; only the pass-level label follows the forged flag |
| `I16-03f` | `if "VERIFIED" not in state` accepts `"UNVERIFIED"` / `"NOT_VERIFIED"` | real `GenerationIntegrity` states never contain the substring; enum equality would close it |

## Policy judgements carried forward

Each was disclosed by the repairing agent as a conservative choice, not a frozen
law. This acceptance records them for operator review and does not upgrade them to
requirements:

1. **Feed health fails closed** without a provider statement (`UNVERIFIED`).
2. **A single independent source caps at `RESEARCH_ONLY`** — stronger than
   "flag and continue"; consumers that relied on single-source `FULL` readings now
   see a lower mode.
3. **`PARTIAL` passes the gate classifier** on PIT, identity and semantic, and
   stops at `NOT_EVALUATED` on integrity. The books list the state and require
   hard-gate passage for `FULL` without mapping `PARTIAL`; the distinction between
   "passes the classifier" and "eligible for strict canonical research" is
   preserved (`I11-02b`, `I16-05`).
4. **Freshness bands are unresolved.** `UNKNOWN_CADENCE` and `NOT_EXPECTED` remain
   unmeasured; no reading was invented to close the ambiguity.

## Scope of this verification

* **Organizationally independent: no.** This is a second-agent technical
  verification. It ran against the production branch's own commits; it is not an
  external audit.
* **Not a full regression.** No suite was re-run. The canonical bundle is
  recomputed from its retained bytes.
* **Governance not reopened.** The R3 acceptance stands; only the additions and the
  final manifest were measured.
* **No real data.** No provider was contacted, no capture was read, no credential
  or network access occurred. Every identifier in the controls is fictional and
  every number is invented.
* **Carrier branch.** This package is audit evidence on its own branch. It is not
  part of the governed candidate, and merging it would require an exact-file
  admission amendment plus a manifest re-pin. Until then the in-repo admission
  control fails on any tree that carries these files untracked — which is why the
  control was executed in a clean checkout of the publication, not in this one.
* **The branch tip is not what was accepted.** After this verification was
  pinned and published, the production lane advanced
  `agent/crypto-sensor-fabric-b6-repair-r3` from `56ebee7` to `51cca518e`, a commit
  that reverses the `PARTIAL` policy examined at `I11-02b`. There is no anchored
  canonical run for that commit and no reattack of it here, so it is reported and
  not accepted; the grant is commit-pinned to `63c6355c4` and to the
  `b6-repair-r3-final3` bundle. See `docs/00_CLOSURE_RECORD.md` G.
* **Two disclosed invalidated attempts.** The production agent's
  `b6-repair-r3-final` and `-final2` are infrastructure failures
  (`INCOMPLETE_INFRA`), explicitly not test verdicts; the accepted run is the third
  attempt and is not presented as a first.
