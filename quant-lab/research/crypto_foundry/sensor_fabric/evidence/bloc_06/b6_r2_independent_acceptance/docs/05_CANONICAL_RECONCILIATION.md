# 05 — Canonical RED-run reconciliation

SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT

Source: the raw canonical artifacts in the I20 directory, read only. No regression was
launched by this lane. The original RED result is preserved as found.

## The reported discrepancy

The I20 publication reports **5,625 collected** items and **5,628 aggregate outcomes**
(5,600 passed, 14 failed, 14 skipped). The three-outcome gap is real and is reconciled
below from the JUnit XML itself.

## What the artifacts contain

| fact | value | where it comes from |
| --- | --- | --- |
| `run-meta.txt` | `a64dfcb8d…` (executed tip) → `TIP=6acccb765` | run metadata |
| `status.txt` | `1` | process exit status |
| JUnit `<testcase>` nodes | **5,628** | `junit.xml` |
| — nodes with a class name | **5,625** | `junit.xml` |
| — nodes with an empty class name | **3** | `junit.xml` |
| outcomes over the 5,625 | 5,600 passed, 14 failed, 11 skipped | `junit.xml` |
| outcomes over the 3 | 3 skipped | `junit.xml` |
| `pytest.log` summary | `14 failed, 5600 passed, 14 skipped, 5 warnings in 1080.00s` | `pytest.log` |

## The reconciliation

The three extra nodes are **module-level nodes**: pytest's `junitxml` plugin emits one
`<testcase>` for a module that skips during collection, in addition to counting the
module's own skip in the summary. The three are:

| module-level node | outcome |
| --- | --- |
| `quant-lab.tests.crypto_sensor_fabric.storage.test_i11r1_defect_reproduction` | skipped |
| `quant-lab.tests.crypto_sensor_fabric.storage.test_i11r1_evidence` | skipped |
| `quant-lab.tests.crypto_sensor_fabric.storage.test_i11r1_postgres_integration` | skipped |

Therefore:

```
5,625 ordinary test nodes
+    3 module-level skip nodes
= 5,628 reported outcomes
```

and both arithmetic readings hold:

```
5,600 passed + 14 failed + 11 skipped = 5,625   (the collected universe)
5,600 passed + 14 failed + 14 skipped = 5,628   (the reported aggregate)
```

No test node appears twice, no outcome is double counted, and no collection error is
hidden: the 14 skips are 11 ordinary skips plus 3 module-level skips, and the two
`storage/test_i11r1_*` modules that also appear as collection-level skips do not add
failures.

## The fourteen failing nodes

All fourteen are Bloc 5 governance seals that assert `src/` and `config/` are
byte-identical to a Bloc 5 base commit — exactly what a later authorized checkpoint
changes. They are:

| file | node |
| --- | --- |
| `test_b5_i05_scope_audit.py` | `test_only_the_authorized_paths_were_added_since_the_i05_base` |
| `test_b5_i05_scope_audit.py` | `test_the_governance_audit_republish_is_mechanical_only` |
| `test_b5_i05_i06_replay_safety/test_b5_i06_replay_safety.py` | `test_the_scope_adds_no_production_module_and_no_config_change` |
| `test_b5_i05_i06_replay_safety/test_b5_i06_replay_safety.py` | `test_no_latency_policy_was_added_to_the_accepted_ladder` |
| `test_b5_i05_i06_replay_safety/test_b5_i06_replay_safety.py` | `test_scope_audit_artifact_is_present_and_clean` |
| `test_b5_i05_i06_replay_safety/test_b5_i06_replay_safety.py` | `test_regeneration_is_byte_identical_and_exits_zero` |
| `test_b5_i05_i06_replay_safety/test_b5_i06_replay_safety.py` | `test_regeneration_twice_is_still_byte_identical` |
| `test_b5_i09_scope_audit.py` | `test_sem_a04_sealed_trees_are_untouched_relative_to_the_i09_base` |
| `test_b5_i09_scope_audit.py` | `test_sem_a08_semantic_validation_evidence_is_deterministic` |
| `test_b5_i09_semantics.py` | `test_sem32_bloc1_registry_surfaces_are_untouched` |
| `test_b5_i10_scope_audit.py` | `test_sealed_trees_are_untouched_relative_to_the_i10_base` |
| `test_b5_i10_scope_audit.py` | `test_only_the_i10_authorized_prefixes_carry_tracked_changes` |
| `test_b5_i11_scope_audit.py` | `test_sealed_trees_are_untouched_relative_to_the_i11_base` |
| `storage/test_i11r2_binding_audit.py` | `test_governance_binding_audit_is_measured_and_committed` |

The failure messages are consistent with that reading: `sealed tree changed`,
`audit artifact drifted`, and a `.py`-count mismatch in the binding audit.

## Reproduction of the failing nodes (read-only, no regression)

To confirm the failures are a property of the commit and not of the canonical worktree,
the seven affected modules were re-executed in a throwaway detached worktree at
`6acccb765`, then the worktree was removed:

- Result: **13 failed, 186 passed**, exit status 1 — the same 13 of the 14 nodes, in the
  same order.
- The fourteenth, `test_scope_audit_artifact_is_present_and_clean`, **passed** in
  isolation. Diagnosis, not assumption: that test reads the committed
  `BLOC_05_I06_SCOPE_AUDIT.json` and is defined *before* the two regeneration tests in the
  file, so in module order it reads the committed (clean) snapshot. In the canonical full
  run an earlier test had already regenerated that artifact, so it read the failing
  regenerated copy. The node's outcome is order-dependent because a committed evidence
  artifact is shared state between tests.
- The underlying fact is the same either way: at `6acccb765` the committed I06 artifact
  claims `all_results_pass: true` (8/8 rows), while re-running its own generator yields
  `all_results_pass: false` with two failing rows — `no_production_source_diff_vs_base`
  and `configurations_unchanged`. The seal is measuring a real violation; the committed
  artifact is the restored snapshot, not a reproducible one.

This is recorded as an observation about the seal suite's isolation (a shared committed
artifact), not as an implementation defect.

## Artifact integrity

The SHA-256 of every raw artifact is recorded in `results/canonical_reconciliation.json`
under `artefact_hashes`, together with the 62-entry inventory count and the failure list.
The artifacts were not modified, and the exit status was not re-derived: it is read from
`status.txt`.

## Disposition

- Original RED result **preserved** (14 failed, exit 1). No disposition is upgraded by
  this package.
- The 5,625 / 5,628 difference is **explained**, not waived: 3 module-level skip nodes.
- Agent 1 retains ownership of the final hardened canonical execution. This lane ran no
  full regression.
