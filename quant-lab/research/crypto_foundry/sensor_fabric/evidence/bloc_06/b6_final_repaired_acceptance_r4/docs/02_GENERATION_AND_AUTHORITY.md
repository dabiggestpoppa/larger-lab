# B6 R4 — the BatchGenerationBinding surface

SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT

The interface, as it stands at `63c6355c4`:

```python
class BatchGenerationBinding(NamedTuple):
    generation_id: str
    content_digest: str
    record_ids: tuple[str, ...]
    synthetic: bool
    verified_by_writer: bool

    @property
    def authorizes_real_observations(self) -> bool:
        return (self.verified_by_writer
                and not self.synthetic
                and self.content_digest in ADMITTED_GENERATION_DIGESTS)

def bind_verified_generation(verified_generation, *, synthetic=True) -> BatchGenerationBinding
def run_batch_quality_pass(rows, *, scope, versions, binding, authority=BatchAuthority.SYNTHETIC_TEST)
```

## The twelve required controls

| # | Required control | Result | Row |
| --- | --- | --- | --- |
| 1 | valid synthetic generation member | replay-eligible; synthetic; no real authority | `I16-01` `AGREE` |
| 2 | foreign generation | refused | `I16-03` `AGREE` |
| 3 | matching declared generation, foreign member | refused | `I16-03b` `AGREE` |
| 4 | mixed generations | refused as a batch | `I16-03c` `AGREE` |
| 5 | tampered generation content | not re-derived by the pass; the writer's digest re-derivation is the authority | `I16-03e` `BOUNDED_DEBT` |
| 6 | fabricated writer proof | accepted as verified; no real authority | `I16-04b` `BOUNDED_DEBT` |
| 7 | caller-constructed binding | a binding with no membership is refused; one with matching ids is accepted but grants no authority | `I16-04`, `I16-04b` |
| 8 | missing record-specific replay eligibility | `DATA_BLOCKED` with `REPLAY_NOT_ELIGIBLE` | `I16-05` `AGREE` |
| 9 | stale observation | `DATA_BLOCKED` | `I16-06` `AGREE` |
| 10 | quarantined observation | **still replay-eligible** | `I16-06b` `DISAGREE` |
| 11 | source mutation | `DATA_BLOCKED` | `I16-06` `AGREE` |
| 12 | empty / unverified generation | empty refused; `"UNVERIFIED"` accepted by substring | `I16-03d` `AGREE`, `I16-03f` `BOUNDED_DEBT` |
| 13 | synthetic binding presented as real authority | refused; `authorizes_real_observations=False` | `I16-04c` `AGREE` |

## What actually defends the boundary

Three distinct checks, in order:

1. **Identity** — `versions.t1_generation` must equal `binding.generation_id`. A
   caller-supplied id that only equals itself is no longer enough, because the
   binding is minted from a generation object.
2. **Membership** — every row's `t1_record_id` must be in `binding.record_ids`.
   This is what closes the "same id, different rows" attack the R2 lane opened.
3. **Authority** — `BatchAuthority.OPERATOR_ADMITTED` requires a non-synthetic,
   operator-admitted content digest. `ADMITTED_GENERATION_DIGESTS` is empty, so no
   pass in this build can authorize real observations, and the synthetic positive
   path is preserved.

The accepted Bloc 5 boundary is therefore intact: **generation integrity does not
grant operator authority.** A verified generation can make a synthetic mechanism
testable; it cannot make a real historical claim.

## Why the residual debt is bounded, not material

* **Tamper after binding** (`I16-03e`) is a mutation of in-memory rows after the
  writer verified the generation. The writer re-derives every record digest
  (`content_digest_of` vs `record.content_digest`) and raises
  `GenerationIntegrityError`; the pass was never the integrity boundary.
* **Forgeable binding** (`I16-04b`) matters only if something grants authority on
  the flag alone. Nothing does: authority is the conjunction with an empty
  admitted-digest set. What a forged binding *can* do is mislabel the pass as
  non-synthetic, which is a reporting defect.
* **Substring state test** (`I16-03f`) admits `"UNVERIFIED"` and
  `"NOT_VERIFIED"`. The writer's real states (`VERIFIED`, `FILE_MISSING`,
  `UNREADABLE`, `DIGEST_MISMATCH`, `PARTITION_*`) never contain the substring, so
  real writer output is unaffected. `state is GenerationIntegrity.VERIFIED` is the
  honest test and would close it.

## Why the quarantined case is not

`I16-06b` is different in kind: it needs no forgery and no tampering. Ordinary
production code, with a genuine verified generation and a genuinely quarantined
observation, produces a row that says two contradictory things at once —
`replay_eligible=True` and `quality_status=UNUSABLE` with a failed hard gate. A
strict replay that filters on `replay_eligible` (the field the pass offers for
exactly that purpose) would admit it. That is the same family as the R2 I16
finding — eligibility leaking past a control — so it is reported as open rather
than as debt.
