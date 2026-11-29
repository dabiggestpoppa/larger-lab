# B5 Wave 4 — final targeted reconciliation and closure (R3)

**Mission:** `SENSOR-B5-WAVE4-R3-FINAL-INDEPENDENT-CLOSURE`
**Label:** SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT
**Previous audit:** `17f1ebaab74e5c6e856d4090362435b2212774ef`
**Final code candidate:** `12298a610d8490f1f5272c8806015faec37c3af2`
**Final publication (evidence-only head):** `15dbd38a00020ccfa0423bfe515650b42d350860`
**Target reported:** `B5_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE`

Wave 3 was not re-audited. The Wave 1 artifact/partition limitation and the
unavailable second host are retained as historical or environmental limits, not
reopened. The R3 measurements at `14eaa8f5b` (28/28 preserved positives, 75/75
Wave 4 suites) remain valid for that candidate; this record measures the
candidate that superseded it.

## 1. Pin and chain

| Item | Value |
|---|---|
| Wave 4 publication | `b9bb1dd7330789b1ef057f3122cc2d928e8a8c96` |
| Canonical package | `231dc0909e1a593c9c756b0c0eb615a637265235` |
| Residual repair | `14eaa8f5b4a7b46b1ceb0188cada5d1cec408ea9` (RED: 5,390 / 5,371 / **8**) |
| Corrective commit | `35985fe43ecb60e2870c910df3a1ce492a43c1fb` (restores 11, amends 4) |
| Evidence publication | `1ca3468135b1d63e2133913d0769f04fc581289b` (r4 bundle; superseded) |
| Final code | `12298a610d8490f1f5272c8806015faec37c3af2` (I22-06 + positive path) |
| Final publication | `15dbd38a00020ccfa0423bfe515650b42d350860` (r5 bundle + decision package) |
| Final run | `b5-wave4-r5`, measured at `12298a610`: **GREEN**, 5,395 collected / 5,384 passed / **0 failed** / 11 skipped, exit 0, 1,101 s |
| Collection digest | `e35d08c6b5d1209d43a3f2cccb39eb5bd6464dcd75aa07b411f095c1aef54b3a` |
| evidence.json | `01447f9de30f8e6154195cf82c7d6fb2c56487461f81b4b0eec739fa8fbf4a35` |

The final code commit is the only source delta after the corrective commit; the
publication head is evidence-only and contains the exact r5 bytes reconciled
here. The 5,390-node RED r3 result is history, not inherited.

## 2. Targeted regression closure

The eleven protected Bloc 4 evidence files are byte-identical to their blobs at
both `231dc0909` and `b9bb1dd7` — 11/11 matched at the package, the publication,
the corrective commit and the final tree. The repair's rewrite is undone, not
replaced by another dump.

All eight R3 regressions pass at `12298a610` in a clean detached worktree
(8 passed / 0 failed / 0 skipped), and the four amended modules pass in full
(130 passed). No complete Wave 4 audit was repeated; the final canonical run
re-executes the universe, and only the affected controls are re-run here.

## 3. Test integrity

At `35985fe` the two mutation controls still asserted `REFUSE` after mutation,
so the downstream missing-binding refusal supplied the same verdict whether the
intermediate control worked or not. At `12298a610`:

- the consumer request carries a per-record candidate binding and record-derived
  artifact evidence, so the accepting branch is reachable by evidence;
- the positive control admits the schema version **only** through a visibly
  patched, test-local admission; the shipped set stays empty and the flag stays
  `False`;
- with the binding present, removing `_rebind` reaches `ACCEPT_FIELD_BINDING`
  (guarded: `REFUSE / EVIDENCE_BYTES_MISMATCH`);
- with the binding present, forcing the replay gate reaches
  `ACCEPT_FIELD_BINDING` (guarded: interval-incomplete refusal);
- with no binding, the same mutations are masked — which is exactly the R3
  vacuity, reproduced so the fix is measurable.

Integrity: **12/12**. No actual operator authority is demanded or granted.

## 4. I22 determinism closure

The permutation counterexample is closed:

- the complete replay digest is identical for the ordered and reversed input
  (`71d01c0a…`), `assembled_record_ids` and `query_row_ids` are order-insensitive,
  and `input_order_invariant` is `True`;
- each native projection is carried with its record id: forward and reversed T0
  evidence and record order produce one projection digest, with native values
  preserved;
- an altered `oi_native_value` and an altered native quantity under the same
  identity are still refused by `GoldenReplayError`;
- a query for another generation is refused deterministically;
- a duplicate identity is refused before publication (`GoldenReplayError`
  naming the duplicate; class recorded).

I22: **18 passed / 0 failed / 1 not measured** (second physical host). The
cross-host limitation is environmental, not a new project.

## 5. Final canonical reconciliation — 24/24

Recomputed from the retained bytes, not assumed:

- universe and digest: 5,395 nodes, `e35d08c6…`, collection exit 0, no duplicate,
  malformed or error node;
- one session-end sentinel, exit 0, counts 5,384 / 0 / 0 / 11;
- every collected node executed, no extra, no duplicate call;
- 5,395 JUnit cases, 0 failure/error elements, 11 skips, bijective node identity
  mapping, suite totals agree;
- partition intended and executed sets both equal the universe; JUnit hash,
  bytes and case count match;
- guarded baseline: **572** files, **0 drift** at the final tree;
- restoration attempted, verified, **11** paths, all covered by the baseline;
- commit `12298a610`, clean tree after, not interrupted;
- all four Wave 4 suites present; all eight R3 regressions present and passed;
- complete artifact inventory: 6 bundle artifacts + 11 protected files + 7
  changed candidate files (`05_artifact_inventory.json`).

The bundle still records no bundle-wide artifact hash table (**R5-W4C-F1**,
minor); this record publishes the complete inventory instead.

## 6. I20 evidence disposition

The measured inventory is preserved, not re-acquired:

- **20** captures, all 20 retained byte sets present and hash-identical to the
  review matrix;
- **12** execute through a production normalizer and **12** preserve the native
  value;
- **18** `DOCUMENTATION_INCOMPLETE`, **1** `CAPTURE_INCOMPLETE`, **1**
  `UNSUPPORTED`, **0** operator-ready.

The eight unexecuted captures and the exact missing input/documentation are in
`results/07_i20.json` (`operator_action_matrix`). In summary: Kraken funding
(`relativeFundingRate` + 1h sampling), Kraken book (`CONTRACTS` + `contractSize`),
OKX trade (`sz` multiplier), OKX liquidation (bucket notional and per-fill size),
OKX positioning (ratio population and account scope), Gate basis (payload has no
basis field; re-capture), Deribit trade (inverse multiplier), Deribit summary
(no family; metadata only).

Native-value preservation under a **provisional** reading (CONTRACTS, USD,
RATE_FRACTION) is kept distinct from **authenticated native-unit semantics**, of
which there are zero. The Kraken book-metric units remain unresolved and are not
inferred: the liquidity series states no size unit, the slippage series states no
currency, and 1,857 of 2,000 slippage points are null. No provider was contacted
and no capture was added.

## 7. Disposition

**A. Bounded implementation acceptance — GRANTED.** The protected baseline is
restored, the eight regressions pass, the mutation controls are non-vacuous, the
permutation and economic-substitution counterexamples are closed, and the final
canonical run is GREEN and fully reconciled. This is bounded to the measured
implementation and its controls.

**B. Provider evidence qualification — NOT QUALIFIED.** 0/20 ready; 18 need an
operator-ratified native-unit decision, one payload needs re-capture, one is
unsupported metadata.

**C. Operator authority — NOT GRANTED.** I08, custody, replay admission and the
units decision are unsigned. This is an authority gap, not an implementation
defect.

**D. Full I23 certification — NOT ELIGIBLE.** B and C remain open and cross-host
reproduction is unavailable. Full Bloc 5 certification retains its separate
requirements.

## Findings

| ID | Severity | Statement |
|---|---|---|
| `R5-W4C-F1` | minor | The final bundle records no bundle-wide artifact hash table; the audit publishes the complete inventory. |
| `R5-I20-F1` | evidence requirement | 12/20 execute, 0/20 operator-ready; exact missing fields are named per capture. |
| `R5-AUTH-F1` | authority requirement | No operator signature, custody source or native-unit admission. |
| `R5-I22-L1` | environmental limitation | No second physical host; cross-host reproduction not measured. |
| `R5-TEST-F1` | informational | The four P3 modules were re-dumped whole-file while adding the positive path; review cost, not behaviour. |
| `R5-I22-F2` | informational | Duplicate identity is now refused by the replay (`GoldenReplayError`) rather than the generation; still a typed refusal. |

## Reproduce

```
git worktree add --detach .worktrees/b5-wave4-r5-pin 12298a610
B5_REPO=<repo> B5_BUNDLES=<producer>/.../canonical_runs B5_FINAL_WT=<pin> \
  python probes/probe_pin_r5.py
B5_W4_RAW=<producer>/.../b5-wave4-r5 B5_W4_TREE=<pin> \
  python probes/probe_canonical_r5.py
B5_PIN_WT=<pin> python probes/probe_regression_r5.py
B5_PIN_WT=<pin> python probes/probe_integrity_r5.py
B5_WAVE2_LAB=<pin>/quant-lab B5_PRIOR=<probe_wave2.py.txt> \
  python probes/probe_i22_r5.py
B5_I20_R3=../../b5_final_acceptance_r3/results/04_i20_execution.json \
  python probes/probe_i20_r5.py
python probes/probe_final_r5.py
```

## Non-claims

No production change, provider approval, manifest activation, authority
admission, gate promotion, merge or Bloc 6 advancement. No capture is ratified;
every capture remains `NOT_REVIEWED` for operator purposes. Bounded
implementation acceptance is not full I23 certification.
