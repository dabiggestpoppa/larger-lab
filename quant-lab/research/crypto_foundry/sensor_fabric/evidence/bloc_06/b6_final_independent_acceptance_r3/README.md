# Bloc 6 — material findings closure (R3)

**Mission:** `SENSOR-B6-MATERIAL-FINDINGS-CLOSURE-R3`
**Label:** SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT
**Requested disposition:** `B6_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE`
**Reported disposition:** **WITHHELD — `BLOCKED_ON_UNPUBLISHED_REPAIR_CANDIDATE`**

> Additive audit evidence. No production change, manifest activation, source
> authorization, methodology admission, merge or Bloc 7 advancement.

## Result at a glance

| Task | State |
| --- | --- |
| Governance acceptance (Task 1) | **ACCEPTED** — 5,787 collected = executed, 5,776 passed, 0 failed, 11 skipped, digest recomputed, restoration verified; amendment is 62 exact paths equal to git's added set; 361/361 governance tests in a clean checkout |
| Six material repairs (Task 2) | **NOT_MEASURED** — no repair candidate published; all six findings still reproduce at `f937a7e4e` |
| Final canonical reconciliation (Task 3) | **NOT_MEASURED** — no final bundle exists; the governance green cannot be transferred to a repaired tree |
| Bounded implementation acceptance (Task 4) | **NOT GRANTED** |

Two governance limitations are carried: the original JUnit was not retained, and
the published validation report is not the byte sequence measured during the run
(it also miscounts the grant: 61 stated, 62 measured).

## Pins

| Role | Commit |
| --- | --- |
| Authoritative starting audit | `9f6544822e481212a4e0cf46809874818cd97239` |
| Governance-tested candidate | `1324c8514b69d8db09c7d3c32da70e099ea3ac4e` |
| Production publication | `f937a7e4ea2eaf87fe2f20874024ea06bdd24ad6` |
| Scoped authority / reference oracle | `c9a91470232f3a44c9497da06bd982a1225bce15` |

## Contents

```
docs/00_ACCEPTANCE_SUMMARY.md        disposition, verified facts, findings by category
docs/01_GOVERNANCE_CLOSURE.md        Task 1: amendment, manifest, anchored run, limits
docs/02_MATERIAL_REPAIRS.md          Task 2: preserved counterexamples, current state
docs/03_CANONICAL_RECONCILIATION.md  Task 3: method, acceptance condition
docs/04_REAL_DATA_DEPENDENCIES.md    inherited c9a914702 authority, unchanged
docs/05_LIMITATIONS.md               what this package does not establish
probes/probe_governance.py           amendment + manifest + retained-bundle reconciler
probes/probe_repairs.py              targeted reattack harness (100 controls)
probes/probe_canonical_final.py      final-bundle reconciler, ready for Task 3
probes/r2_counterexamples/           unmodified R2 counterexample modules
results/01_governance_acceptance.json
results/02_repair_reattack.json
results/03_targeted_controls.json
results/04_canonical_final.json
```

The vendored counterexamples are byte-identical to
`evidence/bloc_06/b6_r2_independent_acceptance/probe/` at `9f6544822`:
`controls_a.py f0dff297…`, `controls_b.py 9682763b…`, `support.py d04be10d…`.

## Reproduce

```bash
# Task 1 - governance (bundle retained outside the repository)
python probes/probe_governance.py \
  --repo  <repo> \
  --bundle C:/tmp/b6-canonical/gov-r1 \
  --tree  <clean checkout of 1324c8514/f937a7e4e> \
  --out   results

# Task 1 - executable governance controls (clean checkout, package NOT present)
cd <clean checkout>/quant-lab
PYTHONPATH=src python -m pytest \
  tests/crypto_sensor_fabric/quality/test_b6_scope_admission_controls.py \
  tests/crypto_sensor_fabric/normalization/test_b5_i05_scope_audit.py \
  tests/crypto_sensor_fabric/normalization/test_b5_i05_i06_replay_safety/test_b5_i06_replay_safety.py \
  tests/crypto_sensor_fabric/normalization/test_b5_i09_scope_audit.py \
  tests/crypto_sensor_fabric/normalization/test_b5_i09_semantics.py \
  tests/crypto_sensor_fabric/normalization/test_b5_i10_scope_audit.py \
  tests/crypto_sensor_fabric/normalization/test_b5_i11_scope_audit.py \
  tests/crypto_sensor_fabric/storage/test_i11r2_binding_audit.py -q -p no:cacheprovider
# 361 passed

# Task 2 - reattack (against a repaired candidate once published)
python probes/probe_repairs.py \
  --candidate <clean checkout of the repair candidate> \
  --r2        probes/r2_counterexamples \
  --label     <repair candidate commit> \
  --out       results

# Task 3 - final canonical bundle, once retained
python probes/probe_canonical_final.py \
  --bundle <final-bundle>/retained \
  --tree   <clean checkout of the repaired candidate> \
  --label  <repaired candidate commit> \
  --out    results
```

## Non-claims

- The six material findings are **open** at the latest publication; this package
  does not fix, waive or downgrade them.
- Governance acceptance is not implementation acceptance and does not satisfy
  Task 4's condition.
- The unmeasured post-repair universe, digest and outcome counts are unknown and
  are not estimated.
- No real-data authority is created, implied or requested.
