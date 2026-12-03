# I16-03e / I16-03f / I16-04b — generation verification, exact state, content membership

Three residuals of the same I16 boundary. None is a new architecture.

## The removed surface

```python
class BatchGenerationBinding(NamedTuple):     # removed
    generation_id: str
    content_digest: str
    record_ids: tuple[str, ...]
    synthetic: bool
    verified_by_writer: bool                  # caller-writable "proof"
```

* `I16-04b`: the binding was a `NamedTuple`, so a caller-constructed object with
  `verified_by_writer=True` was accepted as verification.
* `I16-03f`: `bind_verified_generation` tested `if "VERIFIED" not in state`, and
  `"VERIFIED"` is a substring of `"UNVERIFIED"` and `"NOT_VERIFIED"`.
* `I16-03e`: membership was a tuple of record IDS, and the pass never re-derived
  content, so a row that reused a member's ID while changing its values inherited
  the member's verification.

The replacement does not introduce another boolean, sentinel token or unverified
metadata object. `run_batch_quality_pass` no longer takes a caller proof at all.

## The replacement: the pass measures the generation

```
run_batch_quality_pass(
    rows, *, scope, versions,
    generations: T1GenerationWriter,     # the accepted Bloc 5 boundary
    generation_id: str,
    authority: BatchAuthority = BatchAuthority.SYNTHETIC_TEST,
)
```

Execution order, per call:

1. `generations.verify(generation_id)` — the accepted Bloc 5 measurement over the
   stored partition bytes (digest, row count, replay/retrospective accounting).
2. `report.state is GenerationIntegrity.VERIFIED` — **exact enum identity**, not a
   substring and not `==` on a string. `"UNVERIFIED"`, `"NOT_VERIFIED"` and any
   bare string are not `VERIFIED`.
3. `generations.read(generation_id)` re-derives the record's own content digest
   from its bytes and raises `GenerationIntegrityError` when it no longer
   re-derives.
4. Every member's digest is taken over the exact stored line bytes, through the
   writer's own blob store; no second content format is invented.

A generation that does not measure up produces a pass in which every row is
`data_blocked` with `T1_GENERATION_UNVERIFIED`. It never produces eligible rows.

## Content-bound membership (`I16-03e`)

Each supplied row must hash to the stored bytes of its own record ID. A member
whose content differs — altered native quantity, altered economic field (the same
number naming a different economic field), altered quality dimension, altered
revision, altered lineage — is refused by IDENTITY-OF-CONTENT, not accepted by
identity-of-ID:

```
ValueError: row 't1r-member' carries the record id of a member of generation
'gen-synth-1' but its content is not that member's verified content: a record id
does not establish economic content integrity
```

A foreign member and a mixed-generation batch are refused before any row is
assessed. Reusing existing Bloc 5 serialization (`T1BaseEnvelope.canonical_json`,
`T1GenerationWriter.verify`, `content_digest_of`) is what makes this a
re-derivation rather than a new digest scheme.

## Authority is unchanged policy, and still empty

`real_observation_authority` is true only when the content digest **measured from
stored bytes** is in `ADMITTED_GENERATION_DIGESTS` (empty in this build).
`synthetic_generation` is derived (`not admitted`), not declared, so:

* no caller flag can relabel a synthetic generation as real;
* `authority=BatchAuthority.OPERATOR_ADMITTED` raises unless the digest is
  operator-admitted;
* `BatchQualityPass` now refuses a model that claims both real authority and a
  synthetic generation.

Synthetic test authority stays clearly identified: every pass in this build is
`synthetic_generation=True`, `real_observation_authority=False`, and the model
carries both fields so a consumer can tell.

## Residual, stated plainly

Replacing the `generations` argument replaces the evidence source: a caller who
substitutes the writer and its blob store can fabricate the bytes the pass
measures. That is not a caller-supplied verification flag — it is substituting the
evidence itself, which no in-library predicate can prevent — and it grants no
operator authority, because the admission set is operator-owned and empty. The
boundary this build relies on is exactly: the accepted Bloc 5 writer's measurement
plus an operator admission that does not exist.

## Bloc 5 untouched

No file under `src/crypto_sensor_fabric/normalization/generation/` was modified.
The pass reads the accepted writer; it does not extend, wrap or re-implement it.

## Evidence

`04_CONTROLS_AND_CANONICAL_EVIDENCE.md` §3 lists the original-member positive, the
five content mutations, the foreign and mixed refusals, the string-state controls
and the authority controls.
