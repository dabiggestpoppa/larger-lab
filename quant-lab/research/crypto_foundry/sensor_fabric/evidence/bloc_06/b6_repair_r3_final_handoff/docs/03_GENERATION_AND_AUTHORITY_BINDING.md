# Generation and authority binding — what `BatchGenerationBinding` establishes

Mission: `SENSOR-B6-REPAIR-R3-FINAL-HANDOFF`, section 4.
Code: `src/crypto_sensor_fabric/quality/observation_health.py` (R1/R2,
`e7bc01721`), `src/crypto_sensor_fabric/quality/models.py`.

## 1. The binding object

`BatchGenerationBinding` is a five-field record. It is neither an identifier nor
a flag:

```text
generation_id      : str             which generation the pass speaks about
content_digest     : str             the verified content digest of that generation
record_ids         : tuple[str, ...] the EXACT record membership of that generation
synthetic          : bool            whether the generation is a test fixture
verified_by_writer : bool            set by the minting function
```

`bind_verified_generation(verified_generation, *, synthetic=True)` is the
package's minter. It refuses to bind unless:

- the generation object's own `state` text contains `VERIFIED` — an unverified
  generation never binds;
- the generation exposes at least one member record — an empty generation cannot
  bind a batch;
- the generation exposes **both** a `generation_id` and a `content_digest` — its
  own message gives the reason: "an identifier alone is not a binding".

It then sets `verified_by_writer=True`. The governed evidence producer
(`tests/crypto_sensor_fabric/quality/generate_evidence.py`) also constructs a
`BatchGenerationBinding` literal directly for its synthetic fixture; that is
exactly the constructor-level residual in section 4 below, not a second
admission path.

## 2. How each required property is established

| Property | Mechanism | Refusal if absent |
| --- | --- | --- |
| Published generation identity | `binding.generation_id` compared for **equality** with `versions.t1_generation` | `ValueError`: "an identifier that merely equals itself is not a generation binding" |
| Content integrity | `binding.content_digest`, taken from the verified generation object, not from the caller | the binding cannot be minted without it |
| Actual record membership | every `row.record.t1_record_id` must be in `binding.record_ids` | `ValueError` naming the foreign rows |
| Applicable lineage | `LINEAGE_COMPLETE` (or `VERIFIED`) required; any text containing `PARTIAL`, `NONE` or `UNKNOWN` is refused | `LINEAGE_NOT_VERIFIED`, row `data_blocked` |
| Individual replay eligibility | binding verified ∧ non-blocking missingness ∧ lineage verified ∧ normalization `NORMALIZED`/`PARTIALLY_NORMALIZED` ∧ `replay_quality` in `_REPLAY_READY` ∧ freshness `FRESH`/`LATE_WITHIN_TOLERANCE` ∧ revision not `SOURCE_MUTATION` | `REPLAY_NOT_ELIGIBLE`, row `data_blocked` |
| Synthetic versus real authority | `synthetic` plus `authorizes_real_observations`, which additionally requires the digest to be in `ADMITTED_GENERATION_DIGESTS` | `real_observation_authority` stays `False` |

An ineligible row is not quietly set aside: it is reported with
`data_blocked=True` and its reasons, so a strict historical replay-ineligible
row surfaces as `DATA_BLOCKED` rather than vanishing from the counts.

## 3. A digest or a writer proof is not operator admission

Two things are easy to conflate and the code keeps them apart:

- **`verified_by_writer`** — engineering's statement that the writer verified
  integrity and membership. Sufficient for a *synthetic* pass.
- **`ADMITTED_GENERATION_DIGESTS`** — the operator's admission of a real
  generation for strict claims. In this build it is **empty** (`frozenset()`):
  engineering cannot admit a generation the operator has not verified.

`authorizes_real_observations` is the conjunction of writer-verified,
non-synthetic and operator-admitted. Since no digest is admitted,
`BatchQualityPass.real_observation_authority` is `False` for every pass this
build can produce. That is the intended state: **no batch pass here can
authorise a real historical observation claim.**

`run_batch_quality_pass` raises when a caller asks for
`BatchAuthority.OPERATOR_ADMITTED` with a synthetic or unadmitted binding, so
authority cannot be asserted merely by naming it.

## 4. Can the binding be manufactured by caller-controlled fields?

The old interface could: it took `generation_id` from the caller plus an
`admitted` boolean defaulting to `True`, so saying the right words obtained
admission. That interface is gone: `binding` is a required keyword and no
admission boolean exists on the pass.

The residual, stated rather than claimed away:

- `BatchGenerationBinding` is a `NamedTuple`, so Python does not prevent a
  caller from constructing one directly with `verified_by_writer=True` and a
  `record_ids` tuple that happens to contain the rows handed over. Against
  ordinary *fields* (`generation_id`, `synthetic`, `admitted`) forgery is
  impossible; against deliberate object construction it is a type-system
  limitation, not a field-level one.
- The producer cited in section 1 is already a working example of the literal
  form: it declares `synthetic=True` and `real_observation_authority` stays
  `False`.
- Such a forgery still cannot grant **strict historical eligibility**. Replay
  eligibility is not authority: `real_observation_authority` requires the digest
  to be in the empty admission set, so a forged binding yields at most a
  synthetic pass whose authority is `False`. The claim it cannot make is the one
  that matters — that a real historical observation was authorised.
- Closing the constructor path (a frozen dataclass with a private minting token,
  or a capability object) would change the authority boundary rather than repair
  this finding, so it is not attempted. It is recorded as a residual in
  `05_EVIDENCE_HANDOFF_AND_FREEZE.md`.

## 5. The valid synthetic positive path is preserved

The end-to-end fixtures and the evidence producer bind a synthetic generation
through `bind_verified_generation`, or through the explicit literal form above.
That path is green: membership holds, rows are replay eligible, and the pass
reports `synthetic_generation=True` with `real_observation_authority=False`.
Positive and negative controls stay paired on the same code path:

| Case | Result |
| --- | --- |
| verified binding + member rows | eligible (positive) |
| foreign `generation_id` | refused |
| foreign member row | refused |
| binding not writer-verified | every row `data_blocked`, `T1_GENERATION_UNVERIFIED` |
| synthetic binding asked for operator authority | refused |
