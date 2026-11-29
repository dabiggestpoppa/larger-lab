# B5 Wave 4 — pinned acceptance (R2)

**Mission:** `SENSOR-B5-WAVE4-FINAL-PINNED-ACCEPTANCE-R2`
**Label:** SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT
**Publication pinned:** `b9bb1dd7330789b1ef057f3122cc2d928e8a8c96`
**Target reported:** `B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_NOT_READY_FOR_I23`

Wave 3 was not re-audited and the Wave 1 artifact limitation was not
re-investigated; both are cited from the R1 package.

## 1. Pin

| Item | Value |
|---|---|
| Wave 3 publication | `8744ae6fd48a2a027ad8401191659c36c8794bd7` |
| Wave 4 publication | `b9bb1dd7330789b1ef057f3122cc2d928e8a8c96` |
| Commits after Wave 3 | 6, lineage not rewritten (`ba714de` is an ancestor) |
| Commit the published bundle measured | `98127bebd15d0f6149f06426c59f2d2d5e9414e1` (the publication's parent) |
| Product/test delta between them | **empty** |
| Non-bundle delta | one line: `python_files_scanned` 1148 → 1152 in the I11R2 governance audit |
| Bundle outcome | **RED**: 5,373 collected, 5,360 passed, **2 failed**, 0 errors, 11 skipped, exit 1 |
| Green bundle at the publication | **none exists** |

I re-executed only the two tests the bundle recorded as failing, in a detached
worktree at the publication: `2 passed`. That is the two tests, not the suite.

## 2. Canonical reconciliation (published bundle)

20/21 checks. 5,373 nodes / digest `d287fe28…`, one partition intended and
executed 5,373, 16,117 reports + one `session_end` sentinel with exit 1, JUnit
5,373 cases with a total bijection to the collection and 2 failure elements,
531 guarded evidence files. The two failures are named: the I05 scope audit
(tracked-Python count 1148 ≠ 1152) and the I11R2 binding audit (artifact
drifted by one line).

The one failing check is real: at the published tree, one guarded file no
longer matches the bundle's own baseline, because the publication republished
that file. The bundle's `clean_after` / `verified` claim describes the run's
tree, not the shipped tree.

## 3. Targeted reattack — 26/28

Preserved from Wave 3 and re-measured here:

- every excluded record keeps its own reason in one scope (two reasons, two ids);
- an observed scope is not repeated as an absence; an explicitly requested absent
  scope is typed with no ids;
- a partial provider filter reports only the requested provider and never calls
  an observed scope absent. (`BINANCE × OKX` is still listed as not observed —
  the documented "caller dimension × published evidence" rule accepted as F4-03
  in Wave 3. The stricter reading is recorded as an operator policy question, not
  scored as a defect.)
- a foreign artifact is refused (`ARTIFACT_ID_MISMATCH`); a binding minted for
  another cutoff is refused (`CUTOFF_MISMATCH`); a matching binding still admits
  nothing;
- custody is order-independent: grant+revocation refuses identically in both
  orders (`AMBIGUOUS_SOURCE_RECORD`), two grants are ambiguous, and store /
  operating entity mismatches are enforced;
- the book sequence law is correct at the range level: contiguous range,
  genuine gap, tail-only fail-closed, reset to the head of the sequence space,
  reversed range, undocumented convention;
- duplicate identity refused, revision selection as-known-then correct, wrong
  generation refused, generation immutable, tampered chain refused.

Two residual challenges **succeed**, and both are implementation defects:

1. **A single Boolean still grants replay eligibility.** With
   `require_replay_eligibility` and no bindings, flipping
   `REPLAY_RECORD_BINDING_ESTABLISHED` returns both rows with zero per-record
   verdicts. The directed repair is not in the publication.
2. **Economic substitution survives the factory guard.** A factory returning the
   same `t1_record_id` with `oi_native_value = 999` publishes a valid golden
   result. The guard compares identity only; deterministic identity does not
   commit to economic values.

Also measured: the binding vocabulary covers only `TRADE` and `LIQUIDATION`, so
OI, funding, positioning, basis and book records cannot carry a binding at all.

## 4. I20 — production-execution qualification (12 executed / 20)

All twenty retained captures are byte-identical to the reviewed ones (20/20).

| Result | Count |
|---|---|
| Executed through the production normalizer | 12 |
| Native value preserved | 12 / 12 |
| `DOCUMENTATION_INCOMPLETE` | 18 |
| `CAPTURE_INCOMPLETE` | 1 |
| `UNSUPPORTED` | 1 |
| `READY_FOR_OPERATOR_REVIEW` | **0** |

Executed: 5 OI, 3 funding, 3 book snapshots, 1 book-metric capture (two records).
Every executed one preserves its native value and leaves the canonical block
blocked on an unadmitted unit reading — a valid native observation with a blocked
canonical interpretation, which is a legitimate measured result.

Not executable, with the measured reason recorded per capture: OKX and Deribit
trades (no documented contract multiplier), OKX liquidation (bucket notional
absent), OKX positioning (no denominator population), Gate basis (the payload has
no basis field), Deribit summary (not a family), Kraken funding (the payload
carries `result="success"` and a tickers page, no funding series), Kraken book
(the levels are not a price-ordered book: bids ascend from price 1 with 140
units, asks ascend to 999999).

**Kraken book-metric units:** the payload states neither the size unit of the
liquidity series nor the currency of the slippage series. The liquidity series
was executed as `CONTRACTS` only as a labelled reading; the classification stays
`DOCUMENTATION_INCOMPLETE`. `slippage1m` is null at 1,857 of 2,000 points, and its
semantic equivalence is `CORROBORATION_ONLY` because no provider methodology
reference exists in the bundle. Nothing was inferred.

## 5. I22 — 11 passed / 1 failed / 1 not measured

Two independent roots reproduce one digest (`9b63e3d0…`, generation
`2f37ab99…`); repeated runs are deterministic; assembled ids equal queried ids;
duplicate identity refused; tampered chain refused; wrong generation refused and
recorded; two revisions of one event publish as one latest observation; an
already-published generation cannot be rewritten.

Failed: the digest is still input-order sensitive. Not measured: a second host;
none was available.

## 6. Disposition

**A. Bounded implementation acceptance — NOT GRANTED.** Two material
implementation defects remain open at the published commit, and no canonical
bundle measures that commit. The positives in §3 are real and were measured, but
they do not cover replay eligibility or economic integrity.

**B. Remaining provider evidence — 18 fixtures.** Each needs an
operator-ratified native-unit reading (I08) plus, for six captures, a documented
contract multiplier or a payload that actually carries the learned field. The
Kraken book-metric units stay unresolved rather than guessed.

**C. Remaining operator authority — I08, custody, replay admission.** The units
decision is unsigned; no custody source record and no binding version is
admitted. Engineering cannot close these.

**D. I23 certification — NOT ELIGIBLE.** Implementation (R2-F1, R2-F2), evidence
(R2-P-F1, R2-P-F2, R2-I20-F1) and authority (I08) reasons, plus one environmental
limitation (no second host).

## Reproduce

```
B5_REPO=<repo> B5_VERIFY_WT=<detached worktree at the publication> \
B5_BUNDLES=<checkout>/.../canonical_runs python probes/probe_pin_r2.py
B5_W4_RAW=<checkout>/.../canonical_runs/b5-wave4-r1 B5_W4_TREE=<checkout> \
python probes/probe_w4_canonical.py
B5_WAVE2_LAB=<checkout>/quant-lab B5_PRIOR=<probe_wave2.py.txt> \
python probes/probe_targeted_r2.py        # 26/28
B5_I20_MATRIX=../../b5_final_acceptance_r1/results/08_i20_matrix.json \
python probes/probe_i20_execution_r2.py   # 5/5
python probes/probe_i22_r2.py             # 11/1/1
python probes/probe_final_r2.py           # writes 06
```

## Non-claims

No production change, provider approval, manifest activation, authority
admission, gate promotion, merge or Bloc 6 advancement. No fixture is ratified;
every capture remains `NOT_REVIEWED` for operator purposes.
