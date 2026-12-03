# Publication reconciliation — `63c6355c4` → `56ebee773` → `51cca518e`

Mission: `SENSOR-B6-REPAIR-R3-FINAL-HANDOFF`, section 5.

## 1. The exact changes in the acceptance publication

`git diff --name-status 63c6355c4 56ebee773` returns exactly five entries:

| Status | Path |
| --- | --- |
| A | `…/evidence/bloc_06/b6_repair_r3_acceptance/docs/01_REPAIR_MANIFEST.md` |
| A | `…/evidence/bloc_06/b6_repair_r3_acceptance/docs/02_CANONICAL_REGRESSION.md` |
| A | `…/evidence/bloc_06/b6_repair_r3_acceptance/docs/03_SHA256_INVENTORY.txt` |
| A | `…/evidence/bloc_06/b6_repair_r3_acceptance/docs/04_LIMITATIONS_AND_RESIDUALS.md` |
| M | `quant-lab/src/crypto_sensor_fabric/quality/scope.py` |

The `scope.py` change is four added string literals inside the
`B6_AUTHORIZED_PATHS` frozenset, inserted in sorted position and nothing else:

```diff
     "…/bloc_06/T2_eligibility_summary.csv",
+    "…/bloc_06/b6_repair_r3_acceptance/docs/01_REPAIR_MANIFEST.md",
+    "…/bloc_06/b6_repair_r3_acceptance/docs/02_CANONICAL_REGRESSION.md",
+    "…/bloc_06/b6_repair_r3_acceptance/docs/03_SHA256_INVENTORY.txt",
+    "…/bloc_06/b6_repair_r3_acceptance/docs/04_LIMITATIONS_AND_RESIDUALS.md",
     "…/bloc_06/blocked_windows.csv",
```

No function, predicate, constant name, docstring or ordering rule changed. The
module's own docstring records what it is: "This module carries no vocabulary
and computes no quality decision: it is governance data."

## 2. Why the publication cannot change behaviour

- The only non-evidence file touched is `scope.py`, which is pure governance
  data (`admits`, `admits_repo`, `within_authorized_roots` over a frozenset).
- No file under `src/crypto_sensor_fabric/quality/` other than `scope.py`
  changed; no test file changed; no file under `config/crypto_sensor_fabric/`
  changed.
- Therefore the publication changes no quality mechanism, no test expectation
  and no configuration semantics. What it changes is the set of evidence paths
  the Bloc 6 grant admits — which is exactly what a publication needs to do,
  because an exact-file grant must name the files it adds.

The sole observable effect is on the two admission surfaces that iterate the
manifest: each authorized path adds one parametrized test case. That is why the
canonical universe grew (section 4).

## 3. Governance checks actually run

| Check | Command | Result |
| --- | --- | --- |
| Bloc 6 admission controls | `pytest tests/crypto_sensor_fabric/quality/test_b6_scope_admission_controls.py` | **passed** (see the run recorded in `05_EVIDENCE_HANDOFF_AND_FREEZE.md` for the count at this head) |
| Quality plane | `pytest tests/crypto_sensor_fabric/quality/` | **passed** (count in the same record) |

The admission controls derive the added-path set from Git independently of the
manifest and require exact equality, so they fail if the four publication
entries are wrong, missing or over-broad.

## 4. Additive note — the authorized-path count

Historical acceptance evidence is **not** overwritten. This note is additive,
and it corrects the count through measurement rather than restating it.

| Point | `B6_AUTHORIZED_PATHS` entries | Change |
| --- | --- | --- |
| Governance candidate measured by Agent 2 | **62** | — |
| Final repaired candidate `63c6355c4` | **62** | 0 (measured) |
| Acceptance publication `56ebee773` | **66** | +4 (the four acceptance docs) |
| Gate-policy correction `51cca518e` | **66** | 0 (code + test only, no path) |
| Final handoff publication (this package) | **71** | +5 (the five handoff docs) |

Method: count the quoted entries of the `B6_AUTHORIZED_PATHS` frozenset at each
revision. The three historical figures (62 / 62 / 66) and the two new ones
(66 / 71) are all direct measurements, not inferences.

The universe grows with the manifest, which is itself evidence that the anchor
must be re-derived whenever an authorized path is added:

| Candidate head | Collected nodes | Difference |
| --- | --- | --- |
| `63c6355c4` | 5,800 | — |
| `56ebee773` (four paths × two admission surfaces) | 5,808 | +8 |
| `51cca518e` (one new control) | 5,809 | +1 |
| this package (five paths × two admission surfaces) | 5,819 | +10 |

## 5. Agent 2's audit scripts are not merged

No audit script, harness or note authored by Agent 2 was added to the governed
candidate. The publication commit contains only this mission's authored
evidence, and the diff in section 1 is the complete set of files it touched.
