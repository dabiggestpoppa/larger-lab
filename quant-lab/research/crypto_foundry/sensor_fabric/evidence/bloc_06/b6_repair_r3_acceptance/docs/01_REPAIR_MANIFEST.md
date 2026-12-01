# B6 R3 — material repair manifest

Mission: `SENSOR-B6-MATERIAL-REPAIR-EXECUTION-R3` under
`AUTHORIZE_B6_BOUNDED_MATERIAL_FINDING_CLOSURE`.
Target: `B6_BOUNDED_CANONICAL_GREEN_AWAITING_INDEPENDENT_ACCEPTANCE`.

Base: `f937a7e4ea2eaf87fe2f20874024ea06bdd24ad6` (published implementation and
governance evidence). Branch: `agent/crypto-sensor-fabric-b6-repair-r3`,
worktree `.worktrees/b6-repair`.

The governance-tested candidate `1324c8514b69d8db09c7d3c32da70e099ea3ac4e`
and its anchored baseline (5,787 collected / 5,776 passed / 0 failed / 11
explained skips / ANCHORED_COMPLETE / GREEN) are untouched. No governance
recovery was repeated.

## Repair commits

Every repair is a distinct immutable commit. Parent of the first is `f937a7e4`.

| Finding | Commit | Subject |
| --- | --- | --- |
| R3 — I11 hard gates | `f0cb3442e61fee50ecd0c14b6a3ebe435d674a7a` | quality: hard gates fail on QUARANTINED and BLOCKED axes (B6 R3) |
| R4 — I09 reconciliation | `df6deed1aaec33a0958fa5aefc3183f41902059e` | quality: NOT_COMPARABLE leaves the reconciliation eligible set (B6 R4) |
| R5 — I04 feed health | `07cd23bfa136b40bdd70c96a8e40832da71d64fe` | quality: a feed is never healthier than its provider (B6 R5) |
| R6 — I13 routing | `d64f302a5f27bbf37891a81987d09a3dbcd72a30` | quality: standby redundancy is not degraded coverage; routing obeys its ceiling (B6 R6) |
| R1/R2 — I16 generation and authority | `e7bc01721351c9a2249814d55067e8371fd0fbe6` | quality: bind batch assessments to the verified generation (B6 R1/R2) |
| Adjacent bounded corrections | `63c6355c4462813a720221ea1bf0e9fbb3490bf6` | quality: resolve RX independence, single-source and blank-identity inconsistencies |

Frozen candidate for the canonical regression: `63c6355c4462813a720221ea1bf0e9fbb3490bf6`.

## What each repair changed

### R1/R2 — I16 generation and authority (`observation_health.py`, `models.py`)

`run_batch_quality_pass` no longer takes a caller-supplied generation id plus
an `admitted` flag defaulting to `True`. It takes a `BatchGenerationBinding`
minted by `bind_verified_generation(...)`, carrying the generation id, the
content digest, the record membership, a synthetic flag and a
`verified_by_writer` proof. The pass refuses (a) a binding whose generation
differs from the assessment versions, (b) rows that are not members of the
bound generation. A row whose lineage is not complete is not replay eligible,
and a strict historical replay-ineligible row now reports `DATA_BLOCKED`
instead of being quietly set aside. Operator admission is an empty
`ADMITTED_GENERATION_DIGESTS`, so `real_observation_authority` is `False`: the
synthetic positive path is preserved but cannot authorise real observations.

### R3 — I11 hard gates (`scoring.py`)

Replay, time, identity and semantic gates classified a state as withheld only
for an explicit deny-list, so `QUARANTINED` and `BLOCKED` could reach `PASS`.
`_gate_outcome()` now classifies exhaustively: `VERIFIED`,
`ACCEPTABLE_WITH_FLAGS` and `PARTIAL` pass; `UNKNOWN` is `NOT_EVALUATED`; every
other state (including `QUARANTINED` and `BLOCKED`) fails, and `_worst()`
aggregates non-compensatorily.

### R4 — I09 reconciliation (`reconciliation.py`)

The eligible set is built from the observations themselves, not from
caller-declared exclusion flags. `NOT_COMPARABLE` observations are excluded and
emitted as `ExcludedSource` with `ExclusionReason.SEMANTIC_INSUFFICIENT`, so
numeric permissions correspond to the actually eligible, independently verified
inputs.

### R5 — I04 feed health (`feed_health.py`)

`evaluate_feed_health` takes an optional `ProviderHealthSnapshot`. It must name
the same provider as the readiness rows and, when it declares a sensor scope,
must cover the family — otherwise the call is refused. When the snapshot
describes the assessment instant its status enters `health_precedence`, and
`PROVIDER_DOWN` adds `PROVIDER_UNAVAILABLE`. With no provider statement the feed
fails closed at `UNVERIFIED`. A snapshot recorded **after** `as_of` adds no axis
at all, so a later outage cannot retroactively degrade an observation already
acquired.

### R6 — I13 routing (`routing.py`)

`select_sources` distinguishes a configured fallback that is merely *available*
from one that is *actually activated*: standby yields `FULL` with
`STANDBY_REDUNDANCY_AVAILABLE`, while an activated fallback degrades. Venue
identity is preserved and the resulting mode is capped by the authoritative I12
decision through `weaker_mode`, including on the granularity-refusal path.

### Adjacent bounded corrections (`enums.py`, `quorum.py`, `operating_mode.py`, `models.py`)

- RX independence ambiguity now fails quorum (`INDEPENDENCE_RESOLVABLE` is
  unmet) instead of coexisting with `quorum_met=True`.
- A single independent source sets `single_source_research_only`, adds
  `R1_SINGLE_SOURCE_RESEARCH_ONLY`, and caps the operating mode at
  `RESEARCH_ONLY` with an explicit blocker.
- `SourceCandidate` refuses whitespace-only `source_id`, `provider_id`,
  `venue_id` and `independence_group_id`, which `min_length=1` admitted while
  comparing unequal to every real identity.

## Focused positive and negative controls

The quality plane is the control surface: `tests/crypto_sensor_fabric/quality/`
collects 330 nodes, all green. Eleven controls were added:

| Finding | Control |
| --- | --- |
| R1/R2 | `test_a_foreign_generation_id_is_refused`, `test_a_row_outside_the_bound_generation_is_refused`, `test_a_synthetic_pass_cannot_authorize_real_observations`, and `test_an_unverified_binding_produces_data_blocked` (replacing the old caller-flag test) |
| R3 | `test_a_quarantined_axis_fails_its_hard_gate` — all four axes fail `QUARANTINED` and still pass `VERIFIED`, and the assessment is `UNUSABLE` |
| R4 | `test_a_not_comparable_observation_leaves_the_eligible_set` |
| R5 | `test_a_provider_down_caps_its_feeds`, `test_a_feed_cannot_borrow_another_providers_state`, `test_a_later_outage_does_not_invalidate_history` |
| R6 | `test_a_healthy_configured_fallback_is_redundancy_not_degradation`, `test_routing_cannot_exceed_the_authoritative_mode` |
| Adjacent | `test_a_whitespace_only_identity_is_refused` (four identity fields) |

Positive controls are retained throughout: every negative case is paired with
the passing case on the same path (verified binding passes; `VERIFIED` axis
passes; genuinely activated fallback still degrades; comparable pairs are still
aligned and summable).
