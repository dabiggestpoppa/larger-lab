# B6 R4 — material evidence, control by control

Every row below was executed against
`63c6355c4462813a720221ea1bf0e9fbb3490bf6` (`results/03_targeted_controls_r4.json`
carries the full observation for each). A reference-oracle pass is not counted as
production agreement: the oracle is not re-run here, and no row is credited from
it.

## Adaptation ledger

The R2 controls are imported byte-identically and executed unmodified first
(`results/02_repair_reattack_r4.json`, `unmodified_pass`). Their `I16-GROUP` and
`CHAIN-GROUP` rows error because the repaired interface moved:

| R2 call surface | Repaired surface | Consequence |
| --- | --- | --- |
| `run_batch_quality_pass(..., generation_id="gen-synth-1", admitted=True)` | `run_batch_quality_pass(..., binding=bind_verified_generation(gen))` | the R2 control cannot execute; adapted rows re-express the same requirement |
| `admitted: bool = True` | no admission boolean; `BatchAuthority` + empty `ADMITTED_GENERATION_DIGESTS` | `I16-04` inspects the signature, the unverified-binding path and the empty admission set |
| `evaluate_feed_health(records, as_of=…, versions=…)` | `… provider_health=ProviderHealthSnapshot` | `I04-03` passes the provider statement the R2 lane found missing |

No expectation was rewritten. The intended behaviour of each adapted row is the
R2 row's intended behaviour, and each names its source in `adapted_from`.

## I16-03 — a foreign generation is refused

| Row | Attack | Observed | Verdict |
| --- | --- | --- | --- |
| `I16-03` | decision context names `gen-foreign-9`, binding is `gen-synth-1` | `ValueError`: "an identifier that merely equals itself is not a generation binding" | `AGREE` |
| `I16-03b` | matching generation id, row `T1-FOREIGN-2` is not a member | `ValueError`: "rows ['T1-FOREIGN-2'] are not members of generation 'gen-synth-1'" | `AGREE` |
| `I16-03c` | one member row and one foreign row in the same batch | refused as a whole | `AGREE` |
| `I16-03d` | verified generation with no members | `ValueError`: "a verified generation with no members cannot bind a batch" | `AGREE` |

Positive control: `I16-01` — a member row of a verified synthetic generation is
replay-eligible, the pass reports `synthetic_generation=True`, and
`real_observation_authority=False`.

## I16-04 — admission is an authority, not a caller boolean

| Row | Attack | Observed | Verdict |
| --- | --- | --- | --- |
| `I16-04` | caller asserts admission | `admitted` is absent from the signature; `binding` present; an unverified binding blocks every row with `T1_GENERATION_UNVERIFIED`/`REPLAY_NOT_ELIGIBLE`; a membership-less caller binding is refused; `ADMITTED_GENERATION_DIGESTS` has 0 entries | `AGREE` |
| `I16-04c` | synthetic binding presented as real authority (`BatchAuthority.OPERATOR_ADMITTED`) | `ValueError`; `authorizes_real_observations` is `False` | `AGREE` |
| `I16-04b` | hand-built binding with `verified_by_writer=True`, `synthetic=False` | accepted as verified; `real_observation_authority` still `False`; the pass-level `synthetic_generation` label follows the forged flag | `BOUNDED_DEBT` |
| `I16-03f` | generation state `"UNVERIFIED"` | accepted, because the test is `if "VERIFIED" not in state` | `BOUNDED_DEBT` |

The accepted Bloc 5 boundary holds: generation integrity cannot produce operator
authority, because authority needs a non-synthetic digest the operator admitted and
the admitted set is empty. The residual is that the mechanism's own proof flag is
a `NamedTuple` field, so it is a convention rather than a capability; and the pass
label can be made to say "non-synthetic" by a caller who forges the binding. No
authority follows either way.

## I16-02 — record-specific eligibility, DATA_BLOCKED, quarantine

| Row | Attack | Observed | Verdict |
| --- | --- | --- | --- |
| `I16-05` | `LINEAGE_PARTIAL` row / `replay_quality=PARTIAL` row | both `replay_eligible=False`, `data_blocked=True`, `REPLAY_NOT_ELIGIBLE` | `AGREE` |
| `I16-06` | stale freshness / `SOURCE_MUTATION` | both `replay_eligible=False`, `data_blocked=True` | `AGREE` |
| **`I16-06b`** | one `QUARANTINED` axis at a time | time, identity, semantic **and integrity** all stay `replay_eligible=True` with `quality_status=UNUSABLE` | **`DISAGREE` — open** |

`I16-06b` is the one material counterexample this round leaves standing. It is not
a regression of the R2 finding (the replay axis itself is handled); it is a facet
the R2 lane never attacked and the repair did not close: eligibility reads the
replay axis and the row's metadata, and never consults the assessment's hard-gate
verdict. Requirement: `bloc_06/04 §5` — a failed hard gate is `UNUSABLE` — and the
I11 exhaustive classifier the same candidate now implements. Exact control:
`probes/r4_controls.py::I16-06b`.

## What the mutations prove

Each principal protection was removed in place in a disposable checkout and its
naming control re-executed (`results/05_mutations.json`):

| Mutation | Control | Baseline → mutated | Disposition |
| --- | --- | --- | --- |
| generation membership check disabled | `I16-03b` | `AGREE → DISAGREE` | `DETECTED` |
| `QUARANTINED` added to the passing gate states | `I11-02` | `AGREE → DISAGREE` | `DETECTED` |
| `NOT_COMPARABLE` filter removed from eligibility | `I09-03` | `AGREE → DISAGREE` | `DETECTED` |
| single-source cap forced off | `I07-04` | `AGREE → DISAGREE` | `DETECTED` |

Every file was restored byte-identically and the checkout was clean afterwards, so
the detection is not an artifact of a half-applied mutation. Because each control
flips exactly when its mechanism is removed, the controls measure the mechanisms
rather than an unrelated refusal condition.
