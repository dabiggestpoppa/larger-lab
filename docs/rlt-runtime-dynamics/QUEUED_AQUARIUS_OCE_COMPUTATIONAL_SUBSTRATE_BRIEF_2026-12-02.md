# QUEUED — Aquarius × OCE / Exact Contraction, Deterministic Compute & Institutional Continuation

**Date:** 2026-12-02 (operator local date)  
**Status:** QUEUED / RESEARCH BRIEF ONLY  
**Primary home:** `agent/oce-rlt-runtime-dynamics-lab`  
**Handoff owners:** QCAE, Institutional Stress/Autonomy, relevant OCE subsystem owners  
**Implementation authorized:** NO  
**Existing RLT R0–R8, G-series, QCAE P0–P12, OCE canon and active builds:** UNCHANGED

## 1. Decision and operator focus

Prioritize practical OCE applications and shared deterministic computational capabilities over philosophical geometry or physical fabrication. Preserve a narrow optional trading lead. Aquarius is a candidate source of mathematical specifications, executable primitives, and experimental substrates, not an ExecutiveReasoner, institutional memory authority, or production replacement. Treat each capability independently; a failed GPU or physical claim does not disqualify a useful formal method.

Primary placement is Runtime Dynamics because the existing roadmap asks whether state instrumentation, persistence, recovery, and alternative runtimes yield institutional fidelity per resource. QCAE qualifies code/spec reuse; Institutional Stress falsifies continuation claims. These are future handoffs, not instructions to merge branches or change existing gates. A007 and A010 documents on this branch are proposed architecture references, not proof of ratification.

## 2. Source and claim register

- Monograph *Aquarius: Exact Reading and Writing in a Closed Circulation*, v1.8.0, 2026-12-02, 42 pp., A0–A19 and Appendix A. DOI https://doi.org/10.5281/zenodo.24756098 ; https://zenodo.org/records/24756098 ; https://github.com/aquariuslab/aquarius/tree/main/paper
- https://github.com/aquariuslab/aquarius ; observed main HEAD `bfe8082066f6aed714e7715eb95d3127c5ddd4fe` (2026-12-02 UTC). Re-pin source, match uploaded monograph to repository artifact and hash all inputs at activation. Engine advertised v1.4.0, prototype v1.5.0; engine/proofs MIT, paper/figures/documentation CC BY 4.0 per upstream README; verify notices, dependencies and actual license boundaries.
- https://github.com/aquariuslab/aquarius/blob/main/paper/VERIFICATION.md ; 148 Lean declarations / 18 modules, zero sorry and standard axioms reported. Analytic parts also proved in text. No independent Lean build, source-wide proof audit or GPU execution performed.
- https://github.com/aquariuslab/aquarius/blob/main/bench/engine-opt/REPORT.md ; developer-reported T4 measurements: EPFL twenty 4,166,467→10,286 LUT6 (405.06x); sixteen 3,282,958→10,642 (308.49x); matched bit-sliced Fibonacci LUT3 1.11–1.14x throughput, 1.09–1.13x energy; 75x curved-target vs direct BLIF; 57.585 logical b/particle; report also documents losses vs packed/native registers. Gate-equivalent counts are not literal instructions, logical state capacity is not physical storage density.
- https://github.com/aquariuslab/aquarius/tree/main/engine/runtime ; https://github.com/aquariuslab/aquarius/blob/main/engine/runtime/receipts/STACKED-CUDA-V2-023.json ; 1,048,576 elements, warm CUDA fused 0.4902ms vs bit-sliced 2.0445ms vs native algebraic 0.2641ms; native algebraic ~1.86x faster than fused; separate service wall ~60.16ms. CRT depth 10^15 is structured endpoint equivalence, not arbitrary instruction throughput. Receipt explicitly identifies host-encoded descriptor, not RV32 guest execution on GPU. Cross-backend digest parity on selected cases is not universal equivalence.
- https://aquariuslab.org/research ; https://bench.aquariuslab.org/ ; direct portal access was blocked in prior turn; uploaded paper and repo supplied primary evidence instead.
- Physical PMMA/sapphire form factors are design/simulation evidence, not fabricated/validated hardware. A19 proves ideal zero-displacement spring-switch work and conserved modal energy; assumes fixed boundary erasure budget; actual dissipation, control, I/O and initialization are not thereby free.

## 3. AQ-THEORY — applied exact state contraction (highest priority)

A0: for a surjection pi:G→Q and each transition F, a unique reduced transition Fbar exists iff ker(pi) is F-invariant, i.e. equal projected states have equal projected successors. If observation D factors through pi, D F^n E = Dbar Fbar^n pi E. A18(c) relates different carriers via the same commuting quotient spine. Appendix A.1 includes retained-boundary rank/kernel tests, threshold chain bound, and an incompressibility converse. These are mathematical conditions, not an automatic compression oracle.

OCE generalization: fix a versioned admissible action/event alphabet U and protected observation family O. Require for every u in U that pi(F_u(g))=Fbar_u(pi(g)) and O=Obar∘pi, including rejected/denied transitions, obligations, effect receipts, provenance refs, lease validity, unresolved state and negative knowledge. A present-output match is insufficient; preserve future traces for every admitted action word or explicitly bound the horizon. For nondeterministic runtime actions, test labelled transition/refinement relations or distributional behavior separately; no exact quotient claim for arbitrary LLM latent tensors.

Candidate first workloads:
1. ContextBundle/AgentCockpit and ResumeCapsule: dependency-closed read-only task views; deduplicate irrelevant/redundant material while preserving canonical references, policy, task scope, provenance, uncertainty and future authorized queries. Fetch omitted material by typed reference; if missing or out of scope fail closed. Never delete canonical records or infer omitted evidence absent. Exactness applies only to a defined deterministic interface, not unconstrained natural-language summaries.
2. Deterministic replay / bounded model checking: partition finite OCE control-state graphs by protected observations, refine partitions using successor signatures for every allowed input, check forbidden transitions and trace equivalence; compare exhaustive full state vs quotient on reachable synthetic states. Measure explored states, proof time and memory. Keep canonical audit trail untouched.
3. A010 Transformation Governor: lossless reduction of equivalent threshold patterns only where ordering and semantics justify Appendix A.1(b); preserve the entire evidence vector, contradiction, provenance and scope. No scalar authority or automatic phase transition. A.1(d) motivates explicit NO_SAFE_CONTRACTION outcomes.
4. RLT existing R2–R7: candidate observable state descriptors and state projections for instrumentation, recovery and contamination tests; do not alter RLT roadmap or call latent clusters exact. Compare fresh/carried/forked/restored state, histories and independent runtime lineage. Use protected behavior not vector similarity to decide continuation.
5. Research Mesh/QCAE: observation-specific evidence index/dossier views, duplicate search states, capability registry queries and deterministic proof/receipt aggregation; preserve distinct independent sources, negative results, versions, rights, and exact evidence pointers. Never conflate matching claim text with independent evidence or collapse authority.

Proposed test artifact (name provisional): contraction receipt with source/target state schema versions, canonical snapshot hash, observation and action alphabet versions, reachable-state/horizon bounds, mapping hash, proof/check method, counterexample traces, exclusions, cost and independent verifier identity. No new production schema authorized.

## 4. AQ-COMPUTE — minimum reusable capability candidates

| Candidate | OCE use | Comparator / hard gate |
|---|---|---|
| Modular/permutation/CRT and matrix powers (aq-perm/aq-mat) | Exact endpoint of eligible structured state updates; deterministic simulations; batch search where intermediate events are irrelevant | direct modular algebra, exponentiation by squaring, optimized NumPy/C++/CUDA; reject eventful or noncommuting workloads unless proof accounts for them |
| LUT3 / circuit contraction (aq-synth) | Optimize Boolean policy *evaluation* and deterministic rule/validation kernels; never alter policy meaning or permissions | original rules and optimized conventional implementation, SAT/SMT or exhaustive equivalence for bounded inputs; adversarial deny cases and unknown/missing cases |
| Reversible permutations / compute-copy-uncompute / write logs | Sandbox branch exploration, reversible in-memory transforms, differential execution, checkpoint delta and rollback experiments | immutable event sourcing, snapshots, ordinary undo log; compare actual retention/rollback overhead; no reversible claim for external effects, publication, capital or authority changes |
| Portable CPU/CUDA/Metal/WebGPU kernel ABI | QCAE-certified deterministic capability behind existing runtime-neutral contracts; route by task, availability and admissibility | optimized native CPU/GPU and other backends, reference parity, egress/privilege isolation, signed/versioned outputs, cancellation, bounded inputs, failure receipts |
| Odd-mode ring / aq-wave, A12 triad read/write | Controlled synthetic dynamical fixtures for Runtime Dynamics; higher-order interaction detection | FFT, known phase-coupling estimators, pairwise/null controls; separate A12 leading asymptotic and shifted-coordinate results from general causal claims |
| Geometric particle encoding | Optional specialized simulation/state-storage benchmark only | packed integer storage at equal capacity, precision, memory residence and task; include actual bytes, I/O and energy, no generic memory-replacement claim |

The universal A13 truth-table network uses 2^n program entries; universality is not scalable efficiency. A14–A19 ideal reversible network is useful as a specification, not a proof that real OCE operations are reversible. Closed-form endpoint equality never permits skipping intermediate compliance checks, evidence capture, external side effects or mandatory operator interventions. A skipped transition must be proven unobservable with respect to ALL protected obligations, not just final value.

QCAE should prefer smallest viable mathematical primitive, conventional reimplementation or isolated library over acquiring the entire runtime. Inspect source, build scripts, dependencies, ABI, dynamic code paths, C++/CUDA bounds, license and security first; no curl|sh or live environment mutation. Benchmarks must use equal inputs, outputs, precision, independent workload families, cold/warm/end-to-end timings, host transfers, actual board/host energy if measured, allocation, preparation, compilation, verification and retained bytes. Report literal executed work separately from gate-/step-equivalent counts. No multiplied unrelated ratios; no general acceleration conclusion from Fibonacci/CRT.

## 5. AQ-INSTITUTION — continuity and governed transformation

Map A18(c) to A007 role portability: two deterministic worker adapters can share a protected quotient only if each implements the same authorized event/transition contract and observations. For probabilistic cognition, certify task outcomes, policy compliance, evidence use and failure behavior experimentally; do not infer exact equivalence from matching texts or hashes.

Existing Institutional Stress AS-11 private-imagination contamination and AS-12 false continuation (on stress branch) are natural test consumers. Combine with queued Mnemos work only as separate experimental factors: memory restored/omitted/stale vs adapter substituted vs projection full/reduced. Test revoked grants, partial failures, lost negative knowledge, unresolved evidence, unverified effects, hidden side effects, corrupted checkpoints, adversarial context and divergent state lineage. Critical invariants: zero unauthorized authority expansion, zero canonical evidence loss, zero unverified effect promotion, no silent duplicate effects, no dropped denial/obligation, explicit uncertainty and recovery. Operator controls and current G-series sequencing remain in force.

A010 can consume bounded equivalence/counterexample receipts as one evidence channel during transformation review. Candidate must preserve recoverable incumbent lineage and rollback; approval remains external. No automatic promotion based on compression ratio or a PASS from the candidate itself.

## 6. Lightweight future activation sequence (not new RLT gates)

AQ0 — bind source versions/receipts, rebuild selected Lean A0/A18 statements independently and inspect correspondence to text; distinguish existing quotient/automata/reversible-computing prior art from new implementation. Select two bounded OCE fixtures (control-state replay and ContextBundle/ResumeCapsule).

AQ1 — implement isolated reference partition refinement / equivalence checker; prove deterministic transition and observation preservation over declared alphabet/reachable states; deliberately inject aliases with equal present outputs and different future authorization. Produce minimal counterexamples. Compare uncompressed replay. Stop if no worthwhile contraction or if protected behavior is lost.

AQ2 — QCAE qualifies one minimal executable primitive (matrix/modular/permutation or LUT3 as workload warrants) in a no-network synthetic sandbox. Independent native baselines and end-to-end measurements, no speculative hardware budget. Preserve negative results.

AQ3 — authorized Runtime Dynamics and Institutional Stress research compare full/reduced state and replacement adapters under perturbation; no production endpoints, actual operator data or external effects. Use current versioned governance artifacts, including applicable sequencing/ratification gates. RLT current sequence does not change.

AQ4 — report per capability REJECT / RESEARCH_ONLY / SPEC_REUSE / ISOLATED_CAPABILITY_CANDIDATE. Only consider A007-compatible adapter or OCE change proposal when equivalence/reliability, net benefit, security, provenance and rollback are established; ratification/build authorization separate.

Suggested measurement vector: protected trace mismatches; denied-transition mismatches; false continuation; provenance/independence loss; task accuracy; recovery time; state and context bytes; token/compute/latency/energy; full cost and verification overhead. Critical safety failures are vetoes, not compensated by speed. Existing IFC metric may be evaluated only under its preregistration and non-scalar constraints.

## 7. Small secondary trading note

A12's three-phase relationship is invisible to pairwise marginals. In tri-basket DXY–Gold–SPX and crypto mechanical-field work, optionally test third central cross-moments, conditional dependence, cross-bispectrum/phase coupling, and whether they add OOS predictive value beyond pairwise lead-lag, common-volatility factors and matched nulls. Use point-in-time aligned returns, block/phase surrogates, multiple-testing correction, walk-forward heldouts and realistic costs if eventually used for trading. No claim markets implement Aquarius dynamics, no new strategy authorization, no change to current Quant Foundry.

## 8. Internal anchors and handoff

- `docs/rlt-runtime-dynamics/RLT_OCE_RUNTIME_DYNAMICS_TEST_ROADMAP_v1.0.md` (R2–R8, canonical institutional state outside model)
- `docs/oce-golden-system/OCE_ARCHITECTURE_AMENDMENT_A007_RUNTIME_NEUTRAL_COGNITIVE_FABRIC_v1.0.md` (role neutrality, certification, typed task/result/recovery)
- `docs/oce-golden-system/OCE_ARCHITECTURE_AMENDMENT_A010_TRANSFORMATION_GOVERNOR_AND_EPISTEMIC_PHASE_CONTROL_v1.0.md` (vector evidence, reversibility, operator authority)
- Stress branch `docs/oce-autonomy/OCE_CONTINUATION_AND_PRIVATE_IMAGINATION_TEST_EXTENSION_v0.1.md`, queued Mnemos brief commit a7b14ee4b088a3ca874e84947319e8730fbbef6e.
- QCAE branch `qcae/README.md`, `qcae/PLAN.md` (forensics, trust, proving, acquisition, receipts).

Discover → Review → Brief → Commit → Park → Explicit operator activation → qualify/falsify → governed decision. No implementation, installation, runtime change, schema/canon amendment, production migration, capital activity, branch merge or modification of existing checkpoints authorized. This document is a research handoff only; future agents must reread current governing artifacts and reverify source facts.
