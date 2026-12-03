# Bloc 6 — final independent closure (R5)

**Label:** `SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT`
**Mission:** `SENSOR-B6-FINAL-I16-INDEPENDENT-CLOSURE-R5`
**Target:** `B6_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE`
**Verdict:** **GRANTED — BOUNDED, WITH CARRIED CONDITIONS**

## What was accepted, and what was not

| Reference | Commit |
| --- | --- |
| Previous independent acceptance | `c8a269dc04c6b555ed899d633d495dee7cafdfb3` |
| Production publication | `bf81a1ab70e265cc8ace14eda55fa5092f8409e6` |
| Latest tested candidate | `f96cf63709ee2735c77d849dc524971b84fdf183` |
| Gate-policy correction | `51cca518ec92c3afde1fdecbcc5de9057219c07c` |
| Last candidate with the six findings closed | `63c6355c4462813a720221ea1bf0e9fbb3490bf6` |
| Retained bundle | `b6-repair-r3-final5` |

Granted: the six original repairs (closed at `63c6355c4`, undisturbed since), the
PARTIAL gate-policy correction in `quality/scoring.py`, the exact-file governance
manifest at 71 measured entries, and the anchored final5 execution reconciled from
retained bytes.

Not granted: strict replay eligibility for rows whose time, identity, semantic or
integrity axis is `QUARANTINED` or `BLOCKED`; the batch/observation-health surface
as a faithful carrier of the corrected gate policy; closure of `I16-03e`,
`I16-03f` or `I16-04b`; and any real-data, provider, admission or activation
authority.

The mission directed that acceptance not be granted unqualified while a material
strict-replay eligibility contradiction remains. One does remain, so the record
is bounded and names it.

## The seven sections

| Section | Result | File |
| --- | --- | --- |
| A. Original six findings | closed at `63c6355c4`, undisturbed | `docs/00_ACCEPTANCE_RECORD.md` §1 |
| B. Final I16 residuals | 0 closed, 1 material open, 3 bounded open | `docs/02_I16_RESIDUALS.md` |
| C. PARTIAL correction | accepted at the gate, not propagated to the batch surface | `docs/01_PARTIAL_CORRECTION.md` |
| D. Governance integrity | 71 paths, grant equals Git-added, 96 admission controls | `docs/04_GOVERNANCE_AND_RECONCILIATION.md` |
| E. Anchored execution | 5,819 / 5,808 / 0 / 0 / 11, 17+10+5 checks | `docs/04_GOVERNANCE_AND_RECONCILIATION.md` |
| F. Bounded acceptance | granted, with the list above | `docs/00_ACCEPTANCE_RECORD.md` §4 |
| G. Real-data requirements | absent by construction, not a defect | `docs/06_CARRIED_CONDITIONS.md` |
| H. Bloc 7 entry conditions | matrix, planning only | `docs/05_BLOC_07_TRANSITION_DEPENDENCY_MATRIX.md` |

## Reproduction

```
python probes/build_bundle_identity.py --bundle <final5> --mirror <runner copy> \
    --anchor <anchor.json> --expected-count 5819 --expected-digest 7f2916ee... --out results
python probes/probe_canonical_final.py --bundle <final5> --tree <clean candidate> \
    --label f96cf6370... --out <tmp>
python probes/probe_canonical_provenance.py --bundle <final5> \
    --inventory results/00_retained_inventory.txt --out <tmp>
python probes/probe_gate_correction.py --candidate <tree> --label <commit> --out results
python probes/probe_i16_r5.py --candidate <tree> --label <commit> --out results
python probes/probe_mutations_r5.py --candidate <tree> --label <commit> --out results
python probes/probe_governance_r5.py --candidate <tree> --publication <tree> \
    --label <commit> --publication-label <commit> --out results
python probes/build_disposition.py --results results --out results
```

`probe_canonical_final.py` and `probe_canonical_provenance.py` are the R4
reconciler and provenance probes reused **unaltered**; their output is stored here
as `results/02_canonical_final.json` and `results/03_canonical_provenance.json`.

## What this record is not

No production modification. No Bloc 5 reopening. No provider collection. No
admission, activation or manifest merge. No Bloc 7 implementation. This package is
evidence on a separate audit carrier; it is deliberately **not** merged into the
governed candidate, and merging it would itself require an exact-file admission
amendment and a new anchor.
