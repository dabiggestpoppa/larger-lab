# Bloc 6 final repaired-candidate acceptance (R4)

SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT

Mission: `SENSOR-B6-MATERIAL-FINDINGS-CLOSURE-R4`.

| Reference | Commit |
| --- | --- |
| Governance acceptance (second agent) | `b0a77b04e2d39e9dd13b5c9cbf3b6d7b59f07e6e` |
| Original independent findings | `9f6544822e481212a4e0cf46809874818cd97239` |
| Governance baseline | `f937a7e4ea2eaf87fe2f20874024ea06bdd24ad6` |
| Tested candidate (production) | `63c6355c4462813a720221ea1bf0e9fbb3490bf6` |
| Acceptance publication (production) | `56ebee773bd5a3ac391422444a38536c94dbad03` |
| Branch | `agent/crypto-sensor-fabric-b6-repair-r3` |

Disposition: **`B6_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE`**, granted
for the pinned candidate and its anchored bundle, with one transferred condition
(`I16-06b`) and the dependency classes recorded in
`docs/05_LIMITATIONS_AND_RESIDUALS.md`. The branch tip later advanced past the pin
to `51cca518e`; that commit is reported, not accepted (see `docs/00_CLOSURE_RECORD.md` G).

## What is here

```
docs/00_CLOSURE_RECORD.md          A-F: findings, debt, governance, canonical, acceptance, dependencies
docs/01_MATERIAL_EVIDENCE.md       the six findings, control by control, with adaptations disclosed
docs/02_GENERATION_AND_AUTHORITY.md  the BatchGenerationBinding surface attacked eleven ways
docs/03_HARD_GATES_AND_OTHER.md    exhaustive state x gate matrix, PARTIAL, and the other four repairs
docs/04_CANONICAL_AND_GOVERNANCE.md  the anchored run recomputed, the final manifest measured
docs/05_LIMITATIONS_AND_RESIDUALS.md what is not claimed, and the exact open control
probes/probe_repairs_r4.py         driver: R2 controls unmodified + adapted controls
probes/r4_controls.py              the adapted controls (30 rows)
probes/probe_mutations.py          mutation detection for four repaired mechanisms
probes/probe_canonical_final.py    aggregate reconciliation (unchanged from R3)
probes/probe_canonical_provenance.py  anchor externality, sentinel, JUnit bijection, inventory
probes/probe_governance_addendum.py   the final manifest and the publication delta
probes/build_disposition.py        the disposition record, built from the results
probes/r2_counterexamples/         byte-identical copies of the R2 controls (unmodified)
results/02_repair_reattack_r4.json six findings, adapted and unmodified rows
results/03_targeted_controls_r4.json  all 30 executed rows with their observations
results/04_canonical_final.json    17 aggregate checks
results/05_mutations.json          four mutations, each detected and restored
results/06_governance_addendum.json  8 manifest/publication checks
results/07_canonical_provenance.json 10 provenance checks
results/08_disposition.json        A-F in machine-readable form
results/09_post_pin_movement.json  the branch tip advanced past the pin after publication
EVIDENCE_DIR.sha256                this directory, hashed
```

## Reproduce

```
python probes/probe_repairs_r4.py   --candidate <checkout of 63c6355c4> \
    --r2 probes/r2_counterexamples --label 63c6355c4462813a720221ea1bf0e9fbb3490bf6
python probes/probe_mutations.py    --candidate <same checkout> \
    --r2 probes/r2_counterexamples --label 63c6355c4
python probes/probe_canonical_final.py --bundle <b6-repair-r3-final3> --tree <same checkout> \
    --label 63c6355c4462813a720221ea1bf0e9fbb3490bf6
python probes/probe_canonical_provenance.py --bundle <b6-repair-r3-final3> \
    --inventory docs/03_SHA256_INVENTORY.txt   # from the R3 acceptance publication
python probes/probe_governance_addendum.py --candidate <same checkout> \
    --publication <checkout of 56ebee7> --label 63c6355c4 --publication-label 56ebee773
python probes/build_disposition.py --results results
```

`probe_repairs_r4.py` writes into `results/` of the current directory. The retained
canonical bundle is at
`quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_05/canonical_runs/b6-repair-r3-final3/`
inside the `.worktrees/b6-repair` checkout (it is regenerated output and is not
committed).

## Boundaries held

No full regression was launched. The R3 governance audit was not reopened. No
provider collection, no real-data admission, no methodology approval, no manifest
activation, no production merge, no Bloc 7 work, no Bloc 5 reopening. This package
lives on its own carrier branch and is not part of the governed candidate.
