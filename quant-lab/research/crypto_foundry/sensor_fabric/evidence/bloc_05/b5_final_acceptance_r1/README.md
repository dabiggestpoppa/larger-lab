# B5 Wave 4 — final independent implementation acceptance

**Mission:** `SENSOR-B5-WAVE4-FINAL-INDEPENDENT-ACCEPTANCE-R1`
**Label:** SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT
**Target requested:** `B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23`
**Target reported:** `B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_NOT_READY_FOR_I23`

> This is an audit package. It changes no production code, activates no manifest,
> authorizes no source, admits no methodology, moves no gate, and merges nothing.

## What was pinned

| Item | Value |
|---|---|
| Wave 3 evidence publication | `8744ae6fd48a2a027ad8401191659c36c8794bd7` |
| Canonically tested candidate | `ba714debd6bfb454fdb6461232fcb9e2c5980235` |
| Prior localized repair | `9aaeedbe58f3818edbf350e4492c3679e61871f6` |
| Production/test equivalence | identical: `git diff` empty and clean exports byte-equal |
| Publication delta | evidence paths only (7 files, 43,452 deletions when diffed backwards) |
| Audit lineage | pushed `f5828b92d` → `3f3cda8d5`, no rewrite, remote equality verified |

The Wave 3 implementation scope over the prior repair is five product files:
`consumer/custody_source_authority.py`, `consumer/replay_binding.py`,
`query/boundary.py`, `query/golden_replay.py`, `query/models.py`.

## Results by section

| Section | Result |
|---|---|
| 0 audit history | pushed fast-forward, `git ls-remote` equals local `3f3cda8d5` |
| 1 reference lock | 15/15 checks; candidate/publication product-equivalent |
| 2 Wave 3 canonical | 36/36 checks; 5,315 / `32c18aea…`; ANCHORED_COMPLETE / GREEN reproduced |
| 3 F3/F4 | original counterexample 27/28 (F3-03 now passes); new controls 15/17 |
| 4 I14 | 5/9 at the pinned candidate; 12/14 on the uncommitted preview |
| 5 replay binding | NOT ACCEPTED: 3 defects (global-Boolean grant, no temporal axis, foreign artifact) |
| 6 custody authority | 9/11; revocation is order-dependent; store/entity inert |
| 7–8 I20 | 19 captures preserved by hash + 1 new native book-metric capture; 0 READY |
| 9 I22 | 12/13; reproduction reproduced in two roots, two findings |
| 10 I08 | `NOT_ADMITTED`; documentation and options present, no decision |
| 11 I21 | 5/5 properties; final record `results/09_final_acceptance.json` |

### Wave 3 canonical reconciliation (the strengthened reconciled)

Recomputed from `C:/tmp/b5-wave3-canonical/raw` and the committed bundle:

- collection 5,315 nodes, digest `32c18aea3b9aa4aeb6717f2950f01074d55e989d063ccbc92bceb40d8c50cb21`;
- 15,943 pytest reports + one `session_end` sentinel (5,315 nodes, exit 0);
- 5,304 passed / 0 failed / 0 errored / 11 skipped, recomputed from the stream;
- JUnit: 5,315 cases, 0 failure/error elements, 11 skips, and a **total bijection**
  with the collected node set (2,423 of the cases carry a test class, so the split
  point has to be recovered — the producer's own skip register does not print the
  node id the collection prints);
- one partition, 5,315 intended = 5,315 executed = 5,315 outcomes, exit 0;
- **restoration now independently verified**: all 508 guarded evidence files
  re-hash to their retained `guard_baseline.json` value at the tested commit, and
  the 11 restored paths are all in that baseline;
- six recorded artifact hashes (JUnit, partition, guard baseline, both collection
  anchors, evidence bundle, record stream) all re-derive.

Wave 1 remains at 22/25: the external directory still lacks its JUnit, partition
manifest and guard baseline, so those three checks stay unverified. The retired
`[lineage]` parametrization difference is accepted and was not repeated.

### W2-F3 / W2-F4 at this candidate

The original residual counterexample re-executed unchanged: 27/28. `W2-F1`,
`W2-F2` and `W2-F4` stay closed; `W2-F3-03` now passes — the withheld revision is
named with `REVISION_NOT_YET_KNOWN` and its record id — and `W2-F3-04` fails only
because that row-level exclusion is carried inside a `QueryAbsence` entry for a
scope that also produced rows.

New requirements the R3 controls did not cover:

- multiple instruments under one provider/venue keep distinct scopes: pass;
- an entirely absent requested scope is typed `SCOPE_NOT_OBSERVED` with no ids: pass;
- no future economic value reaches the output (`250` appears nowhere): pass;
- **several exclusion reasons in one scope do not**: `_scope_absences` keeps
  `max(typed.items())`, so one reason and one record survive and the other
  excluded record disappears. F3 is narrowed, not closed.
- future record ids, examined-row counts and partition counts *are* exposed to the
  research-facing result; the frozen I03 law says a blocking answer carries "no
  identifiers", while the Wave 3 package asserts compliance without citing a
  clause that permits a future record id. That is an operator policy question,
  recorded as a finding, not scored as a code defect.

### I14

At the pinned candidate `classify_sequence(sequence, previous_sequence)` is a
one-number comparison: a contiguous range update whose token is its tail is a
false `GAP_DETECTED`, no range parameter and no provider convention exist, and a
reset to `1` after `0` is certified `CONTIGUOUS`. Non-advancing and unparseable
tokens still fail closed, and nothing interpolates.

The producer's working tree holds an uncommitted range classifier
(`sequence_end`, `previous_sequence_end`, `ProviderSequenceConvention`,
TAIL/UNKNOWN fail-closed, reversed range refused). A frozen snapshot of it scores
12/14 and is reported **only** as `PREVIEW_NOT_PINNED`; it is not the candidate.

### Replay binding

Not accepted at this candidate:

1. `query/boundary.py` gates `require_replay_eligibility` on one module Boolean.
   Flipping `REPLAY_RECORD_BINDING_ESTABLISHED` returns the row with no per-record
   evidence, so the global gate *is* sufficient — the exact prohibition.
2. The binding record has identity and artifact axes but **no temporal axis**:
   revision is bound only through `record_id`, and a wrong cutoff cannot be
   refused.
3. A binding naming any artifact whose digest the caller's inventory holds passes
   with no failure: the mechanism confirms the caller's map, never that the
   artifact is the record's own.

Revision binding itself is real: minting the same native event under `r1` and
`r2` produces different `t1_record_id` values, measured.

The preview adds revision, cutoff, availability and producer provenance, and
consults an explicit binding list — but the global-Boolean fallback survives when
no list is supplied, so the preview still returns a row under the flip.

### Custody authority

The shipped manifest still approves no artifact and the admission set is empty, so
a well-formed, complete-looking, even fabricated-but-consistent source record
yields `INTEGRATION_REQUIRED` and never `AUTHORIZED`. Eight negative branches
(manifest root, revocation, validity window, kind, provider, identity digest,
unlisted source) each name their own cause.

Two findings: a revocation listed *after* a valid grant is never read, because
only `records.for_source(source_id)[0]` is evaluated; and `store_id` /
`operating_entity` are bound in the record but compared against nothing, since the
consumption identity carries neither.

### I20

Nineteen captures preserved with recorded digests intact (13 prior + 6 Wave 3).

The Wave 3 claim that no documented free native depth-derived metric exists is
**wrong**. `https://futures.kraken.com/api/charts/v1/analytics/pi_xbtusd/orderbook?interval=3600`
returns HTTP 200, free and unauthenticated, with provider-computed per-side
`bestPrice`, liquidity at 0.05/0.1/0.25/0.5/1/100 percent, and slippage for
1k/10k/100k/1m notionals. It is retained byte for byte as
`fixtures/CAP-KRAKEN-BOOK-METRIC-BTC-INVERSE-001.json`
(sha256 `d7432c5c…`, 362,335 bytes, 2,000 hourly buckets, arrays aligned). Its
size and slippage currency units are not stated in the payload, so it is
`DOCUMENTATION_INCOMPLETE`, not ready.

All eight mechanical families now have at least one capture. The exact matrix —
provider, instrument, contract, family, sha256/bytes, documentation, native field
semantics, knowledge-time, units, transformation, production execution, remaining
uncertainty, recommendation — is `results/08_i20_matrix.json`, 20 rows.

Classification: **19 DOCUMENTATION_INCOMPLETE, 1 UNSUPPORTED, 0 READY**. No
fixture has been executed through a production normalizer, so none may be
presented to the operator as production-proven; `CAP-GATE-BASIS-BTC-LINEAR-001`
carries no basis field at all, and the Deribit summary is metadata, not a book
metric.

### I22

Executed, not inspected: T0 lineage resolution, family merge, content-addressed
identity, single-generation publication, canonical query — twice, in two
independent roots, identical `replay_digest`. Additive correction, dual
verification, no generation borrowing, duplicate identity refused, generation
immutability enforced, tampered chain refused, foreign-generation query recorded
as `GENERATION_NOT_PUBLISHED`.

Two findings: the digest is input-order sensitive (`assembled_record_ids` keep
the caller's order), and `record_factory` may replace economic content *after*
lineage verification — the run publishes a valid golden result for a record the
chain never verified, detectable only as a different digest.

Second host: none available. Cross-host reproducibility is **not** demonstrated.

### I08

`B5_I08_UNITS_V1` remains `NOT_ADMITTED`; the decision package documents three
options, names the operator as owner, and its signature block is empty. Scalar
native units are documented at the dimension level in the I04B matrices; every
USD-derived interpretation stays blocked by design. Engineering's Option C
recommendation is acknowledged, not adopted.

## Findings by category

| Category | Findings |
|---|---|
| Actual implementation defect | `W4-RB-F1`, `W4-RB-F3`, `W4-F3-F1`, `W4-CU-F1`, `W4-I22-F2` |
| Missing evidence | `W4-RB-F2`, `W4-CU-F2`, `W4-I20-F1`, `W4-I20-F2` |
| Missing operator authority | `W4-I08-F1` (it also carries the open PIT diagnostic-policy question) |
| Frozen scope limitation | `W4-I14-F1`, `W4-I22-F1`, `W3C-F2` |
| Environmental assurance limitation | `W4-W1-F1` (Wave 1 artifacts never supplied; no second host) |

## I23 recommendation

`NOT_READY`. Five actual implementation defects, four evidence gaps, one open
operator decision, three frozen-scope limits and one environmental limit. The exact
closure condition for each is in `results/09_final_acceptance.json` →
`blockers[].closure`.

The canonical run is green and reproducible **and** the binding, custody,
exclusion-reporting and replay-manufacture defects sit on the very surfaces I23
would have to rely on. A green suite is a regression result; it is not acceptance.

## Reproduce

```
# Wave 3 canonical reconciliation (retained bundle)
B5_W3_CANON=<pkg at 8744ae6> B5_W3_RAW=C:/tmp/b5-wave3-canonical/raw \
B5_W3_ANCHOR=C:/tmp/b5-wave3-canonical/collection.json \
B5_W3_TREE=<git archive ba714de evidence dir> python probes/probe_w3_canonical.py

# Reference lock
B5_EXPORT_PUB=<8744ae6 src> B5_EXPORT_CAND=<ba714de src> \
B5_EXPORT_PRIOR=<9aaeedbe5 src> python probes/probe_reference_lock.py

# F3/F4, I14, binding, custody, I20, I22/I08, final
B5_WAVE2_LAB=<ba714de src> B5_PRIOR=<probe_wave2.py.txt> \
python probes/probe_f3_f4.py            # 15/17
python probes/probe_i14_range.py        # 5/9 pinned; 12/14 preview
python probes/probe_replay_binding.py   # 3 pinned failures
python probes/probe_custody_authority.py  # 9/11
python probes/probe_i22_i08.py          # 1 failure (order invariance)
python probes/probe_i20_matrix.py       # 7/7
python probes/probe_final_package.py    # 5/5, writes 09
```

Every result file is regenerated from retained bytes; no probe writes outside
`results/` and `fixtures/`.

## Non-claims

- No production modification, no manifest activation, no source authorization.
- No provider semantics or fixture is ratified; every `approval_status` is
  `NOT_REVIEWED`.
- No methodology admission and no `UNIT_GATE` movement.
- No gate is closed, no merge, no Bloc 6 advancement, no P3 reopening.
- A PREVIEW measurement of the producer's uncommitted tree is not acceptance
  evidence and must be re-audited after publication.
