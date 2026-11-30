# Bloc 5 — final independent implementation acceptance (R1)

**Mission:** `SENSOR-B5-WAVE4-FINAL-INDEPENDENT-ACCEPTANCE-R1`
**Label:** SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT
**Target requested:** `B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23`
**Target reported:** `B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23`
for the bounded implementation scope; **full I23 certification is `NOT_ELIGIBLE`**
until the provider evidence, operator authority and second-host conditions close.

> Audit package only. It changes no production code, activates no manifest,
> authorizes no source, admits no methodology, moves no gate, merges nothing and
> advances no Bloc 6 work.

## Pins

| Item | Value |
|---|---|
| Audit branch | `agent/crypto-sensor-fabric-b5-wave1-audit-r2` |
| Remote before this package | `9f6544822e481212a4e0cf46809874818cd97239` (= local) |
| Reported audit tip | `3f3cda8d5`, parent `b2e3e481c`; contained in the pushed lineage |
| Earlier remote tip | `f5828b92d`, an ancestor — no history rewritten |
| Wave 3 evidence publication | `8744ae6fd48a2a027ad8401191659c36c8794bd7` |
| Wave 3 canonically tested candidate | `ba714debd6bfb454fdb6461232fcb9e2c5980235` |
| Previous localized repair | `9aaeedbe58f3818edbf350e4492c3679e61871f6` |
| Final code candidate | `12298a610d8490f1f5272c8806015faec37c3af2` |
| Final evidence publication | `15dbd38a00020ccfa0423bfe515650b42d350860` |

The Wave 3 publication changes no `quant-lab/src` or `quant-lab/tests` byte over
the tested candidate (`git diff` empty; identical path→blob maps). The final
publication is evidence-only over `12298a610` and carries the complete r5
canonical bundle. Reference lock: **13/13** (`results/01_reference_lock.json`).

## 1. Canonical reconciliation

No regression was launched. Every figure below is recomputed from retained
bytes (`probes/probe_canonical.py`; `results/02_canonical_bundles.json`).

### Wave 3 (the mission's expected 5,315 / `32c18aea…`)

36/36 independent checks (`results/08_wave3_canonical_reconciliation.json`):

| Measure | Recomputed |
|---|---|
| Collection | **5,315** / `32c18aea3b9aa4aeb6717f2950f01074d55e989d063ccbc92bceb40d8c50cb21` |
| Outcomes | 5,304 passed / 0 failed / 0 errored / 11 skipped, exit 0 |
| JUnit | 5,315 cases, 0 failure/error, 11 skips, total bijection to the node set |
| Partition | 1 intended = 1 executed = 5,315 outcomes |
| Guards | 508 files re-hash to the retained baseline; 11 restored paths, all guarded |
| Verdict | `ANCHORED_COMPLETE / GREEN`, self-consistent |

The anchor was taken in the same worktree 21 s before the run: it proves
collection reproducibility, not host independence. The retired lineage
parametrization reconciliation was accepted and not repeated.

### Wave 1 (previously blocked on missing artifacts)

The producer has since published `b5_wave1_canonical_r1` (tested tree
`bc53ada80`), so the accounting is now recomputable: **5,096** /
`33c37400…`, 5,085 passed / 0 failed / 0 errored / 11 skipped, a 5,096-case
JUnit with a total bijection, and one partition restated over the same universe.

Two limits remain and are **not** claimed as verified:

- the JUnit and partition are `DERIVED_FROM_RETAINED_BUNDLE` restatements, not
  the run's original files;
- the guard baseline was **not retained and is not derivable**
  (`NOT_RETAINED_AND_NOT_DERIVABLE`), so Wave 1 restoration remains a producer
  statement.

### Final Wave 4 r5 (the accepted implementation)

All artifacts are retained in the final publication: **5,395** /
`e35d08c6…`, 5,384 passed / 0 failed / 0 errored / 11 skipped, exit 0; JUnit
bijection; partition intended = executed = 5,395; **572** guarded files with
**0 drift** at `12298a610`; 11 restored paths, all guarded; owner commit exactly
`12298a610`; verdict `ANCHORED_COMPLETE / GREEN`. The computed artifact hashes
are published because the bundle records no bundle-wide table (`F-E5`).

## 2. W2-F3 / W2-F4 and I14

The corrected 28-control suite passes **28/28** at the final candidate
(`results/03_targeted_controls.json`; summary in
`results/03_targeted_closure.json`):

- **F3 closed:** every excluded record keeps its own reason in one scope (two
  reasons, two ids); an observed scope is never repeated as absent; an absent
  requested scope is typed with no ids; no future economic value enters the
  result; multiple instruments under one provider/venue keep distinct scopes;
- **F4 retested:** a partial provider filter reports only the requested provider
  and never calls an observed scope absent. The `BINANCE × OKX` reading remains
  the documented caller-dimension rule accepted as F4-03; the stricter reading
  is an operator policy question, not a defect.

The R1 17-control probe scores 13/17 at the final tree because it reads
`scope_absences`, which the repaired surface replaced with
`record_exclusions` — an **interface adaptation**, diagnosed and not counted as
an implementation defect. At the Wave 3 pin the same suite scored 26/28
(global-Boolean grant and economic substitution); both are closed at the final
candidate and the final suite cannot import at the pin because the range API did
not exist there.

**I14:** the range classifier is published (`ProviderSequenceConvention`
HEAD/TAIL/UNKNOWN, `sequence_end`/`previous_sequence_end`). T-16..T-21 pass:
contiguous range, tail-only fail-closed, genuine gap, reset, reversed range,
unknown convention. The legacy probe still measures two caller-contract limits:
a caller that omits the range extent receives `GAP_DETECTED` (a false gap), and a
reset from `0` to `1` is `CONTIGUOUS`. Production adapters supply the extent and
convention; nothing interpolates. Frozen scope limitation, not a code defect.

## 3. Candidate replay binding

**10/11 controls pass, one guarantee boundary**
(`results/04_replay_binding_final.json`):

| Challenge | Result |
|---|---|
| Fully matching binding | no failure; `bound=False`; admission set empty |
| Foreign artifact whose digest the inventory holds | `ARTIFACT_ID_MISMATCH` |
| Same artifact id, another digest | `ARTIFACT_DIGEST_MISMATCH` |
| Another record identity | `RECORD_ID_MISMATCH` |
| Same identity, wrong source revision | `SOURCE_REVISION_MISMATCH` |
| Wrong knowledge cutoff | `CUTOFF_MISMATCH` |
| Evidence available after the cutoff | `FUTURE_AVAILABILITY` |
| Producer disagrees with verified evidence | `PRODUCER_PROVENANCE_MISMATCH` |
| Global Boolean at the query entry point | 0 rows, `REPLAY_BINDING_UNRESOLVED` |
| Later cutoff + later availability presented earlier | `CUTOFF_MISMATCH` |

**Guarantee boundary (`BF-G1`):** a caller that declares the same producer on
both the binding and the verified-evidence object is accepted, because there is
no operator-ratified producer roster. The mechanism proves the record's internal
consistency; it does not establish external producer identity. Only `TRADE` and
`LIQUIDATION` carry a binding kind, so OI, funding, positioning, basis and book
families cannot be bound (fail-closed, `BF-G2`).

## 4. Custody authority

The shipped manifest still approves **0** artifacts and the admission set is
empty. A complete-looking, fabricated-but-consistent source record yields
`INTEGRATION_REQUIRED`, never `AUTHORIZED`; manifest root, validity window,
revocation, kind, provider, identity digest and unlisted source each name their
own cause. Revocation is order-independent (T-11/T-12), two grants are
ambiguous rather than first-wins, and store/entity mismatches are enforced
(T-14/T-15). **0 of 10** operator authority records are granted. Successful
synthetic mechanism tests are not source authorization.

## 5. I20 operator review matrix

Twenty captures, **20/20 hash-identical**, all eight mechanical families plus one
metadata row; **no capture was added and no provider was contacted**
(`results/05_i20_operator_matrix.json`). The exact per-fixture matrix carries
provider, instrument, contract type, family, bytes and SHA-256, first-party
documentation URL and quoted field law, native fields, knowledge-time
qualification, unit reading, transformation, production execution result,
remaining uncertainty and recommendation.

| Classification | Count | Fixtures |
|---|---|---|
| `READY_FOR_OPERATOR_REVIEW` | **17** | 6 OKX, 5 Deribit, 3 Kraken, 3 Gate (see matrix) |
| `SEMANTIC_CONFLICT` | **1** | Kraken PF_XBTUSD book (bid ordering against the document) |
| `CAPTURE_INCOMPLETE` | **1** | OKX positioning (request scope not recorded) |
| `UNSUPPORTED` | **1** | Deribit board summary (metadata, no sensor family) |
| `APPROVED` | **0** | — |

`MECHANICAL_BOOK_METRIC` is covered by the Kraken provider-computed analytics
series — a provider-native metric, retained as a derived book metric with valid
snapshot lineage, not a relabelled market summary. Its liquidity/slippage units
are **unresolved** and were not inferred.

Five of six documentation-to-payload identities recompute exactly from the raw
bytes (OKX `oi × ctVal == oiCcy/oiUsd` for linear and inverse; Deribit
`amount == contracts × 10`; Gate `basis_value == mark_price − index_price`). The
Kraken ticker cross-check input was not retained; its ordering is verified, the
best-price comparison is not recomputable here.

**No self-ratification:** nothing is approved, the methodology is unsigned, and
no canonical value carries a methodology version.

## 6. I22 independent reproduction

**18 passed / 0 failed / 1 not measured** (`results/06_i22.json`):

- T0 lineage resolution → production normalization → deterministic identity →
  duplicate and revision handling → immutable generation → canonical query;
- the replay digest commits to the required outputs and is **input-order
  invariant** (`input_order_invariant=True`, one digest for ordered and
  reversed inputs; record ids and query row ids canonicalised);
- native projections travel with their record; altered `oi_native_value` or
  native quantity under the same identity is refused (`GoldenReplayError`);
- a duplicate identity, a tampered chain, a generation rewrite and a query for
  another generation are refused deterministically;
- `I22-16` **NOT_MEASURED**: no second physical host exists in this lane.

A reproducible blanket refusal is not counted as golden acceptance; the positive
path is exercised.

## 7. I08 review

`B5_I08_UNITS_V1` / `b5-i08-units-2` remains **`PROPOSED_NOT_ADMITTED`**
(`results/09_i08_review.json`). Fourteen native field readings have first-party
definitions (Tier A); seven instrument multipliers are documented and checked
against the payload's own contemporaneous identity, with the stated limitation
that a 2026-11-29 read is not a historical contract term (Tier B);
dimension-preserving conversions are Tier C. USD-derived fields (Tier D) and
stablecoin-to-USD (Tier E) remain blocked. Unresolved: OKX positioning scope,
Gate `basis_rate`, Kraken analytics units, funding annualization and every USD
value. Five controls are required before admission; Engineering's **Option C**
recommendation is acknowledged, not adopted. No signature, no registry entry.

## 8. I21 properties and final disposition

The fifteen Wave 1 laws still hold (`PROPERTIES_HOLD`), and four properties were
re-measured at the final tree: no sensor module imports hashing, identity or
network libraries; `B5_I08_UNITS_V1` is absent from the shipped registry; no
executed I20 capture mints a canonical value or methodology version; the
recorded property verdict is unchanged. Reference/I21 checks: **17/17**.

| Disposition | State |
|---|---|
| A. Bounded implementation acceptance | **GRANTED** — green and fully recomputed canonical run, protected baseline restored, 28/28 targeted controls, I22 18/19, authority state off |
| B. Provider evidence qualification | **NOT_QUALIFIED** — 0/20 approved, 17 review-ready, 1 conflict, 1 incomplete, 1 unsupported |
| C. Operator authority | **NOT_GRANTED** — I08 unsigned, 0/10 records, empty admission sets |
| D. Full I23 certification | **NOT_ELIGIBLE** — B, C and second-host reproduction remain open |

The implementation is **ready to enter I23**; I23 cannot certify it yet. The
seven exact I23 actions are in `results/07_final_acceptance.json`.

### Findings by category

| Category | Findings |
|---|---|
| Actual implementation defect | **none open**; five R1 defects plus the I14 contract are closed with named controls (see `07_final_acceptance.json` → `findings`) |
| Missing evidence | 0/20 approved fixtures; Wave 1 original JUnit/partition/guard baseline not retained; provider metadata bytes not retained; no producer roster; no bundle-wide hash table |
| Missing operator authority | I08 unsigned; 0/10 authority records; custody and replay admission sets empty |
| Frozen scope limitation | only TRADE/LIQUIDATION bindable; tail-only and 0→1 reset sequence limits; package manifests do not cover prose |
| Environmental assurance limitation | second host NOT_MEASURED; every canonical figure is a recomputation of one retained run |

## Reproduce

```bash
# clean exports
git archive --format=tar 12298a610 pyproject.toml requirements.txt .python-version \
  quant-lab/src quant-lab/tests quant-lab/config quant-lab/research | tar -x -C <final-tree>
git archive --format=tar 15dbd38a \
  quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_05/canonical_runs/b5-wave4-r5 \
  | tar -x -C <bundle-root>

B5_FINAL_TREE=<final-tree> B5_W1_BUNDLE=<wave1-canonical-package> \
B5_R5_BUNDLE=<bundle-root>/b5-wave4-r5 python probes/probe_canonical.py

B5_WAVE2_LAB=<final-tree>/quant-lab B5_PRIOR=<probe_wave2.py.txt> \
  python probes/probe_binding_final.py

B5_I20_PKG=<b5_i20_qualification_r1> B5_B5R2=<b5r2/raw> B5_W3I20=<b5-wave3-i20/raw> \
  python probes/probe_i20_final.py

B5_FINAL_TREE=<final-tree> B5_REPO=<repo> python probes/probe_final_acceptance.py
```

The Wave 3 reconciliation command and its environment are documented in
`b5_final_acceptance_r1/README.md`; its fresh output is
`results/08_wave3_canonical_reconciliation.json`. Raw provider bytes stay in the
approved external stores and are addressed by SHA-256; no payload is committed.

## Non-claims

- No production modification, P3 reopening, provider self-ratification, manifest
  activation, source authorization, methodology admission, gate promotion,
  merge or Bloc 6 advancement.
- Bounded implementation acceptance is not provider qualification and is not I23
  certification.
- A `READY_FOR_OPERATOR_REVIEW` fixture is a review state, not an approval.
- This is a second-agent technical audit, not organizationally independent.
