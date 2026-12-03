# Bloc 6 ratification package (for operator approval)

**Target:** `B6_FINAL_HEALTH_CLOSURE_B7_EXECUTION_PACKAGE_READY`
**Label:** producer package — it prepares the decision, it does not make it.

## 1. What the operator is being asked to ratify

| # | Item | Evidence |
| --- | --- | --- |
| R1 | The six original Bloc 6 material findings remain closed | independent R5 record §1; source delta since `63c6355c4` is `quality/scoring.py`, `quality/scope.py`, `tests/…/test_scoring.py` only |
| R2 | The PARTIAL gate-policy correction at `51cca518e` stands | scoring gate-state sets; `PARTIAL` is `NOT_EVALUATED`, capped `LOW` / `DEGRADED_PARTIAL` |
| R3 | The four final I16 residuals are closed by removal, not by loosening | `7d75db256`: no `BatchGenerationBinding`, no `bind_verified_generation`, no verification-state string; the pass measures the writer's stored bytes |
| R4 | Strict replay eligibility agrees with the hard-gate classifier in all 30 axis/state cells | independent `R5B-02` AGREE; producer matrix `test_a_hard_gate_axis_decides_strict_replay_eligibility` |
| R5 | The descriptive health surface now carries the same policy in all 30 cells | this package `01_HEALTH_CORRECTION.md`; independent `R5B-03` re-run flips to AGREE |
| R6 | The final candidate is canonically anchored and independently reconciled | `b6-i16-closure-r5-final`: 5,876/5,865/0/0/11, 17/17 reconciler, 10/10 provenance, 8/8 governance, 76 exact paths |
| R7 | The health candidate has its own anchored execution | `02_CANONICAL_RECOLLECTION.md` |

Independent acceptance already exists and is not pending: R5 at
`1c2cbf10b5df5410f725b99d22ad3a3f2ad0841e`, verdict
`GRANTED_BOUNDED_WITH_CARRIED_CONDITIONS`, with `I16-06b/health` as the single
carried condition. This package is what closes that condition; the acceptance
decision remains with independent verification and the operator.

## 2. What ratification would and would not grant

**Would grant:** Bloc 6's quality plane as a bounded, frozen implementation
acceptance — the gate classifier, the exact-file governance manifest, the anchored
execution, strict replay eligibility, and the descriptive health surface as a
faithful carrier of the gate policy.

**Would not grant:** any real-data, provider, replay, custody, methodology or
manifest-activation authority. `ADMITTED_GENERATION_DIGESTS` is empty, every pass
reports `real_observation_authority=False`, and `OPERATOR_ADMITTED` raises. That is
a deployment precondition, not a defect.

## 3. Decision record

```
Decision:            [ ] RATIFY   [ ] RATIFY WITH CONDITIONS   [ ] REFUSE
Scope ratified:      R1..R7 above, at the SHAs in section 4
Conditions added:    ____________________________________________
Real-data authority: NONE (unchanged; admission set empty)
Bloc 7 start:        preparatory/synthetic only, per the B7 execution package
Operator:            ______________________   Date: ____________
Independent verifier: ______________________  Date: ____________
```

## 4. Ledger (fill from the publication commit)

| Item | Value |
| --- | --- |
| Tested health candidate | `abddc569234bc7971b94f67c47fe455abd63a380` |
| Evidence publication | the commit containing this file; the branch tip, verified with `git ls-remote` at handoff |
| Accepted Bloc 6 candidate | `7d75db2560e5b2745cd68e0c0dd9cce94b110472` |
| Bloc 6 evidence publication | `83bf4e0f656e8371e57967dd55eeb297a94896a9` |
| Independent R5 acceptance | `1c2cbf10b5df5410f725b99d22ad3a3f2ad0841e` |
| Independent targeted closure of the health candidate | 9 controls, 0 `DISAGREE`, decision `ACCEPT` (audit workspace `C:\tmp\b7-health-audit`, evidence `C:\tmp\b7-health-audit-evidence`) |
| Collection digest (health candidate) | `570a2bd3c592081d966f2730d3e036db75a5f5e145fdd00b5a703937cfc0bc89` |
| Anchored execution (health candidate) | `b7-health-closure-r1`: 5,954 / 5,943 passed / 0 failed / 0 errored / 11 skipped, `GREEN` + anchored |
| Retained artifact location | `C:\tmp\b7-health-closure-retained\b7-health-closure-r1\` (six artifacts, `SHA256SUMS.txt` verified) |

## 5. Conditions the operator should attach if ratifying

1. **Real-data authority is not implied.** Any use of these mechanisms on real
   rows requires a separate authorization with real PIT evidence, approved unit
   methodology, replay admission and custody authorization.
2. **Bloc 7 starts synthetic.** Only the preparatory checkpoints in the Bloc 7
   execution package are eligible, and no provider request is authorized.
3. **The five bounded limitations stand** (`03_BOUNDED_LIMITATIONS.md`): they are
   recorded, not waived, and a consumer must not read `row_count` as independence
   or a synthetic pass as historical authority.
4. **Reopening needs a counterexample.** A demonstrated control or debug
   reproduction, not a documentation preference.

## 6. What this package deliberately does not contain

No claim of organisational independence (the R5 record labels itself a
second-agent technical verification). No production merge. No manifest activation.
No provider approval. No economic composite. No Bloc 7 production implementation.
