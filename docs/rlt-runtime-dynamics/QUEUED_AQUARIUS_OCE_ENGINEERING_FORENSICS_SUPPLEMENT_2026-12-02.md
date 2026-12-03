# QUEUED — Aquarius × OCE Engineering Forensics Supplement

**Date:** 2026-12-02 (operator local date)
**Parent brief:** QUEUED_AQUARIUS_OCE_COMPUTATIONAL_SUBSTRATE_BRIEF_2026-12-02.md, commit 322a939cd14c8a8145039a5c10fa5bd056c1e146
**Status:** RESEARCH ONLY / NO BUILD AUTHORIZATION. Existing RLT gates, QCAE phases, Stress Suite, canonical architecture and production unchanged.

## 1. Discovery and disposition

Operator priority: actionable OCE/subsystem improvements, not metaphysical geometry. The implementation reveals a more general pattern than an alternative computer: typed operation specification → eligibility/commutation registry → staged lowering → explicit observation boundaries → reference parity and receipts → backend selection. Adopt the design principles before adopting any dependency. Do not treat an optimizer's assertion as authority or proof. Proposed working label: contract-aware workload optimization (not a new authorized subsystem).

Upstream Aquarius pinned bfe8082066f6aed714e7715eb95d3127c5ddd4fe; companion math repository observed HEAD 3db912005226c5fc3fee5efcec31c0189f05b2ed. Source inspection only unless explicitly labeled independent synthetic experiment. No full upstream build, GPU run, Lean rebuild, security assessment or live OCE profiling.

## 2. Source-level capability inventory

- engine/runtime/src/aquariusCompiler.ts: ApplicationOpSpec, LoweredStagePlan, compileApplicationPipeline, executeCompiledPipeline. Specialized typed Fibonacci mod256, CRT, odd Gray stride, A17, observation and host operations. Accumulates eligible stages and materializes observation cut. Useful manifest pattern, NOT a general compiler or guaranteed semantics-preserving fallback.
- engine/runtime/src/browser/commutationRegistry.ts: explicit transform-family eligibility; rejects arbitrary RV32 collapse, noncoprime CRT, even Gray stride, cross-stage dependency barriers. Useful precedent for QCAE capability properties: purity, determinism, inverse, idempotence, commutation, domain, read/write set, effects, observation contracts, explicit rejection reason.
- engine/runtime/src/composedSchedule.ts: constant folding, double-inverter elimination, common-subexpression elimination, pruning dead cones, preserving bus I/O and latch inputs, LUT3 mapping, packed lane execution. These are established compiler techniques, not new universal A0 acceleration. Useful for pure Boolean evaluator kernels, not policy authoring. Independent SAT/SMT or exhaustive equivalence, tri-state/unknown semantics, reject and obligation outputs, source lineage required.
- engine/runtime/src/stackedNativeService.ts and contract.ts: typed ABI, actual caller payload, backend admission/fallback flags, result/audit fields, separate timing/structural counts, lifecycle methods. Explicit GPU selection defaults to no fallback. Do not equate audit fields or hashes with independent certification. Native code, process spawning, filesystem and dependencies require isolation.
- bindings/python/aquarius/__init__.py: ctypes binding to native shared library, backend/fallback configuration, submit_stacked_v2 and accelerate_modular_batch. The inspected API is specialized batched integer transforms, NOT arbitrary Python/NumPy/GPU acceleration. Use subprocess boundary with explicit buffer/range checks if ever qualified. Never load arbitrary shared library into trusted OCE process.
- engine/runtime/src/memory.ts: reversible-log vs discard-labeled, previous word history, reversibleMark/undoLastWrite/uncomputeTo; ordinary in-memory undo accounting with costs, not physical zero-erasure or external rollback.
- engine/runtime/src/browser/runtimePerformanceCore.ts: RuntimeJobQueue, backpressure, warm pool, throughput optimum vs economic knee, resource envelope/telemetry. Evaluate scheduler strategy vs existing OCE methods; no vendor scheduler authority.

### Static red leads (not full runtime reproductions)

1. Compiler accepts zero Fibonacci ticks but flushAcc substitutes default ticks when accTicks==0; dispatch also uses logical OR default. Test identity/absence of operation and every independently enabled stage.
2. Unsupported op host branch computes generic sine-based transform when no callable host-scalar-map exists; hostAux does not feed main state. Reject unsupported operations instead of claiming semantic fallback; verify exact pipeline ordering and host↔device dataflow.
3. toBigSteps truncates JS numbers before BigInt conversion; contrast stricter parseCrtStepsStrict64 in service. Test fractional, unsafe, negative, uint64 boundary, stage accumulation overflow, moduli/delta bounds and coercions.
4. A17 op declares phaseTable8/controlMasks3 yet compilation only records family and dispatch uses options-level table/masks. Test per-op control variation, repeated phase op and observation cuts; do not assume fused composition.
5. selectThroughputOptimumFromSamples filters by verified!==false and memory ceiling but falls back to all samples if no valid remain; unknown verification also admitted. In OCE require positive eligibility and fail closed when no admissible backend.
6. Python binding masks inputs and ctypes narrows values; validate before conversion, exact mode enum, lengths, ABI/version, no silent truncation, audit error handling and all input bounds. Review downstream enforcement before attributing a defect to whole engine.

Treat these as qualification gates. Upstream code's claimed theorem labels are not proof of actual lowering. No upstream issues filed or upstream modifications.

## 3. New earlier-paper findings (primary source notes)

Repository https://github.com/lmtlssss/math/tree/3db912005226c5fc3fee5efcec31c0189f05b2ed/mathematics
- discrete-mathematics/exact-state-contraction/EXACT_STATE_CONTRACTION.md and README.md: TAA finite trace theorem for input-driven system, transition and observation commute for all states and inputs. Observation scope explicit. Output uniqueness not witness uniqueness. Affine interval summary carries state map and quadratic cost with cross terms. DOI 10.5281/zenodo.24618368 (v1.1 package).
- analysis/affine-cycles/README.md: D(x)=R((M-I)x+b), minimum retained linear dimension rank(R(M-I)) for defect vector, augment full-cost row for all rotated totals. Applies to chronological affine state and affine costs at transported cuts, not arbitrary workflow reordering. DOI 10.5281/zenodo.24618347. Consider exact segment summaries and balanced tree updates for deterministic simulation/resource models, preserving cost and chronology.
- discrete-mathematics/shared-input-carry-frontiers/README.md: m fixed offsets added to common radix-B input, at most min(m+1,B^i) carry classes at cut i; 32 parallel additions <=33 states. Specialized shared-input arithmetic/threshold frontiers, not arbitrary 32 policy rules. DOI 10.5281/zenodo.24618369.
- analysis/damped-recurrence-certificates/README.md: sharp peak horizons 2/3 in restricted stable second-order conjugate-root coefficient regions, with explicit rational boundary example and certificates. DOI 10.5281/zenodo.23900237. Candidate RLT synthetic stability fixture and deterministic control-model validation, not universal evidence that all recurrences peak within 3 observations.
- algebra/binary-operator-algebra/README.md: concrete sparse operators generating all 32x32 matrices over F2 with generating word length 10 (linear combinations of words). No nontrivial common invariant linear kernel; useful negative/control case to distinguish no safe contraction from optimizer failure. DOI 10.5281/zenodo.24618340.
- Other earlier papers remain discovery leads; not full manuscripts independently verified in this pass. Established prior art includes Moore/Nerode, bisimulation, rank-nullity, classical affine composition, circuit synthesis, Bennett reversibility. Prefer existing mature implementations when they dominate.

## 4. Highest-value new lead: proof-carrying computation interoperability

Author's individual Internet-Draft https://datatracker.ietf.org/doc/html/draft-lmtlssss-exact-state-contraction-01 (not an adopted IETF standard) defines a source-bound exact-computation claim in deterministic CBOR/COSE_Sign1 and optional SCITT registration. The three independent layers are issuer authentication, computational validity under independent checker, transparency inclusion. Signature/receipt alone proves neither math nor institutional authority. Exact artifact, evidence and checker digests; versioned predicate/domain/observation/assumptions; certified/broken/unknown. URL is a hint, not binding. Reference suite https://github.com/lmtlssss/speedrunpapi/tree/main/standards/scitt-exact-computation/interop reports 4 finite predicates, four cross-language signed vectors, 16 tamper rejections per reader, five validly signed false claims rejected; test keys public, no transparency receipts in vectors. These are upstream reports, not independently rerun. Draft retains deprecated COSE -8 for interop; review modern profile before production.

OCE opportunity: adapt evidence semantics to EXISTING QCAE receipt/evidence, Research Mesh provenance, institutional stress receipts and Forge proof/qualification workflows. No new universal receipt store or public upload needed. Claim must bind exact source, input/domain, protected observation/action contract, assumptions, independent checker and evidence/counterexample bytes. Distinguish output equivalence, witness multiplicity, provenance/independence and verified external effects. Preserve local policy and authorization; missing artifact/checker, unknown scope or false claim remains unverified even if signed. Consider transport only after existing schema crosswalk and security review; no live signing, credentials or transparency service registration. This is likely a more immediately useful research lead than physical Aquarius hardware.

## 5. OCE branch archaeology and first practical targets

Inspected RLT branch snapshot paths; not a claim that they are latest production or that every older module is still active.
- stress-suite/engine/replay.py: DeterministicReplay applies ordered ReplayEvent via GovernedTransitionExecutor, returns terminal phase/lifecycle, trace, fingerprint. Version mismatch and malformed ordering fail closed. First real candidate: compile a finite shadow model from selected authority/phase/knowledge fixtures, compare complete protected event outputs and successor signatures, never skip live governed executor or compress forensic ledger. Pin actual branch code/test commit and preserve event seq, contract version, actor/target, effect and denial details.
- stress-suite/engine/authority.py: CapabilityGrant, AuthorityRegistry, AuthorityState, explicit risk vocabulary, issue/revoke, ratification, active grant resolution. Include future revocation, grant issuance sequence and unknown risk in test alphabet. Same currently visible output can mask a future authority divergence.
- oce/backend/adaptive_compression.py: legacy snapshot uses zlib on non-anchor JSON, preserves hardcoded anchor keys; byte compression distinct from observation-relative contraction. Hex storage/framing and metadata should be included in actual storage accounting. Proposed context projection remains separate, with governed reference retrieval and no canonical deletion. Verify current ownership before proposing changes.
- oce/backend/dspy_execution_optimizer.py: existing heuristic/DSPy worker-count, priority, retry recommendations. Candidate capacity/commutation work complements, not replaces, resource scheduling. Never auto-retry unknown external effects or bypass idempotency.
- QCAE branch has qcae/core/capabilities, contracts, receipts, policies; qcae/evidence/{artifacts,hashing,provenance,receipts}; qcae/proving/{adversarial,benchmarks,reproducibility,sandbox}; qcae/registry. Reuse these owners; full schema crosswalk required at activation. No parallel CapabilityGraph/receipt schema authorized.
- A007 runtime-neutral role/TaskContract, ContextBundle, OutcomePacket, ResumeCapsule and A010 transformation controls remain design anchors. The branch's amendment docs are proposed, not proof of ratification.

## 6. Independent synthetic experiments performed in this turn

These are independently written Python probes, not tests of upstream Aquarius or actual OCE implementation; no performance claim.

### S1: finite trace contraction with authority counterexample

State tuple (grant g, verified evidence e, phase p, irrelevant cache slot c), g,e,p ∈ {0,1}, c ∈ 0..31. 256 states. Inputs issue,revoke,verify,invalidate,act,review,cache_tick. Current observation (e,p). issue/revoke set g; verify/invalidate set e; act yields allowed iff g and e, no state change; review sets p=int(g and e); cache_tick increments c modulo 32. Event outputs fixed labels except act, which yields allowed/denied. Partition by current observation, refine by previous block and all (event output, successor block) signatures until fixed point. Result: initial 4 blocks, final 8, 3 rounds including fixed point, 1,792 state/input checks, zero mismatches, 32x state-count contraction in this deliberately synthetic model. Counterexample (0,1,0,0) vs (1,1,0,0) has same initial obs (1,0) but act denied/allowed. Induction on input words establishes trace equivalence for finite table, not general OCE behavior.

Reproduce with stdlib:
```python
from itertools import product
S=list(product(range(2),range(2),range(2),range(32)))
U=['issue','revoke','verify','invalidate','act','review','cache_tick']
def step(s,a):
    g,e,p,c=s
    if a=='issue': return (1,e,p,c),'issued'
    if a=='revoke': return (0,e,p,c),'revoked'
    if a=='verify': return (g,1,p,c),'verified'
    if a=='invalidate': return (g,0,p,c),'invalidated'
    if a=='act': return s,'allowed' if g and e else 'denied'
    if a=='review': return (g,e,int(bool(g and e)),c),'review'
    return (g,e,p,(c+1)%32),'cache_tick'
def obs(s): return s[1:3]
def group(keys):
    ids={}
    return {s:ids.setdefault(k,len(ids)) for s,k in zip(S,keys)}
P=group([obs(s) for s in S])
while True:
    N=group([(P[s],tuple((step(s,a)[1],P[step(s,a)[0]]) for a in U)) for s in S])
    if N==P: break
    P=N
reps={v:s for s,v in P.items()}
assert len(reps)==8
for s in S:
    for a in U:
        t,o=step(s,a); tr,orr=step(reps[P[s]],a)
        assert P[t]==P[tr] and o==orr and obs(s)==obs(reps[P[s]])
assert obs((0,1,0,0))==obs((1,1,0,0))
assert step((0,1,0,0),'act')[1]!=step((1,1,0,0),'act')[1]
```

### S2: exact affine interval composition

Independently reproduced scalar quadratic cost composition using Fraction, seed 20261202. 1,000 random words of lengths 1..8, each interval five rational coefficients with numerator -8..8 and denominator 1..5, five inputs (-3,-1,0,1,3), 5,000 endpoint+cost evaluations, zero mismatches. Source example A=(2,1,1,0,1), B=(3,-2,2,3,4) yields (6,1,9,14,10); x=2 gives final 13, cost 74. Core:
```python
def compose(a,b):
    f,g,u,v,w=a; h,k,p,q,r=b
    return h*f,h*g+k,u+p*f*f,v+2*p*f*g+q*f,w+p*g*g+q*g+r
def direct(word,x):
    total=0
    for f,g,u,v,w in word:
        total+=u*x*x+v*x+w
        x=f*x+g
    return x,total
```
This validates the tested exact rational arithmetic cases only, not efficiency, physical models, or general workflow optimization.

## 7. Prioritized implementation research (explicit activation required)

A. Highest priority: shadow finite-state equivalence checker and counterexample generator for deterministic replay. Use mature partition refinement/model checking first; bind protected event traces, coverage, proof and independent checker. Measure exploration states, time, memory, verification cost and correctness vs raw harness.
B. Highest priority: receipt semantics crosswalk and adversarial signed-false-claim test fixtures, then optional portable attestation adapter if existing contracts warrant. Preserve the exact domain and independence; no new trust root by default.
C. High: deterministic capability-property registry and constrained DAG plan optimizer. Require explicit read/write/authority/effect contracts; absent proof ⇒ do not fuse/reorder; fallback executes exact original operation or returns unsupported. Cache key includes all inputs, code/schema/config and authority version where relevant; validate fresh grants at use; no cache across authorization decisions unless revalidated. Keep original executable plan and trace lineage, evaluate end-to-end net gain.
D. High: exact affine/associative segment composition for deterministic resource models and synthetic simulation; compare prefix/tree algorithms and actual costs. Preserve chronology and observations; no skipped external effects.
E. Medium: scheduler/resource budget and reversible in-memory sandbox patterns, conventional implementations as baseline. Keep audit and compensation separate from undo. Qualify GPU/ABI only after profiling a genuine hotspot with same-workload native comparator.
F. Exploratory: A12 higher-order dependency and restricted damped recurrence tests for cognitive ecology; ensure lineage and evidence independence not reduced to correlation. Trading note only: third-order dependencies in aligned DXY/Gold/SPX or crypto, OOS vs pairwise/factor null; no strategy claim.

Sequencing: bind current code/contracts → choose bounded fixtures and preregister comparator/metric → QCAE source/security/legal/forensics → independent checking & counterexample tests → benchmark full overhead → report per capability reject/spec reuse/isolated candidate → separate operator authorization. No new architecture layer if existing owner suffices. Preserve negative results. Critical authority, evidence, obligations, or external effect mismatch is veto, not speed tradeoff.

## 8. Source links

Aquarius pinned root https://github.com/aquariuslab/aquarius/tree/bfe8082066f6aed714e7715eb95d3127c5ddd4fe ; paths in §2.
Monograph DOI https://doi.org/10.5281/zenodo.24756098 ; parent brief has benchmark citations.
Companion math pinned root https://github.com/lmtlssss/math/tree/3db912005226c5fc3fee5efcec31c0189f05b2ed ; paths and DOIs §3.
IETF individual draft and interop §4.
No direct access to full live research/bench portals established; repository and uploaded monograph support this source review. No tests of real production performance or complete audits. This supplement changes documentation only.
