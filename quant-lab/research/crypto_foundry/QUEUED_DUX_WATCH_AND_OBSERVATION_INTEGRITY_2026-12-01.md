# QUEUED — DUX Watch / Observation Integrity & Collateral Mechanics

**Date:** 2026-12-01  
**Status:** QUEUED / RESEARCH BRIEF ONLY  
**Branch:** `agent/crypto-quant-foundry`  
**Implementation authorized:** NO  
**Active Crypto Sensor Fabric impact:** NONE

## Briefing

DUX is a lending protocol whose Watch mechanism is potentially more useful to Larger Lab than its lending product. The prior public-site review described historical on-chain price verification, eight observations from an approximately 11-hour window, minimum-based lending valuation, short-window median closing valuation, and isolated collateral vaults. These are vendor claims pending direct verification, not Lab findings.

The transferable principle is:

```
RECORDED PRICE != PURPOSE-SPECIFIC VALUATION != EXECUTABLE VALUE
```

State proofs authenticate recorded state, not economic fairness, executable depth or absence of manipulation. Randomized historical minima can resist isolated upward price distortions but undervalue genuine appreciation and remain sensitive to low outliers. A median can resist transient extremes but lag real repricing. Under independent uniform sampling with attacker-independent selection, the probability all n samples land in an inflated fraction q is q^n; this is an illustrative model, not a DUX security proof.

## Proposed fit (not architecture amendments)

| Surface | Research opportunity |
|---|---|
| Crypto Sensor Fabric | Raw price/state proof evidence, block identity, event and availability times, source normalization, deterministic valuation comparisons; never replace canonical price silently. |
| Mechanical Field / Agent 1 / Agent 2 | Displacement magnitude, age/dwell, persistence, depth, recovery, cross-venue participation and propagation. Extend existing dislocation and two-clock research only if evidence warrants. |
| Capital Field | Protocol-specific collateral valuation, exposure caps, liquidation thresholds and forced-selling pressure; cross-protocol credit transmission. |
| CSIA / Context Bridge | Point-in-time asset–vault–oracle–DEX–chain dependency graph and parameter histories. |
| Quant Foundry / QCAE | Preregister, replay, test nulls and incremental information value. |
| OCE | Proof-carrying observations with value, event/availability times, source identity, proof reference, method/version, verification status. Distinguish provenance from validity. |

Candidate concepts: PRICE_STATE_PROOF, ORACLE_STATE, PRICE_DISLOCATION, PRICE_PERSISTENCE, ORACLE_DIVERGENCE, COLLATERAL_STATE, LIQUIDATION_BUFFER. Names are provisional, not schema authorization; reuse existing contracts.

## Lightweight future plan

1. **Characterize:** retrieve Watch/whitelist, primary papers, deployment/network identity, contract registry, exact oracle and sample selection semantics, audit status, API/RPC coverage, licensing and cost. Preserve dated source artifacts and hashes. If inaccessible, record blockers; do not infer contracts or provider availability.
2. **Probe:** reproduce historical state proofs and compare spot, TWAP, median, randomized minima and quantile valuations. Test real repricing, low liquidity, manipulation, chain reorgs and correlated samples.
3. **Research:** compare transient versus persistent displacement and cross-venue propagation; test oracle divergence before liquidation stress; model collateral pressure under protocol-specific rules. Include failed assets, point-in-time availability, liquidity tiers, matched nulls, held-out periods, and independent replication. Compare against existing mechanical features before adding any.
4. **Decide:** publish evidence and recommend REJECT / WATCH / RESEARCH_ONLY / candidate promotion under existing governance. Only after explicit operator activation and normal gates may an implementation plan be drafted.

## Source leads

- DUX public site and Watch: https://dux.fund/ and https://dux.fund/app#watch
- Ethereum state proofs: https://eips.ethereum.org/EIPS/eip-1186
- Historical block hashes: https://eips.ethereum.org/EIPS/eip-2935
- Uniswap oracle manipulation research: https://blog.uniswap.org/uniswap-v3-oracles
- Independent oracle attack economics: https://pmc.ncbi.nlm.nih.gov/articles/PMC9857405/

These supporting references are not DUX-authored papers. The prior review could not recover a complete whitelist, dedicated whitepaper, contract registry, API specification or reproducible dataset from the client-rendered app. Verify all claims, chain compatibility and audit status at activation. Vendor loan simulations are not independently replicated; survivor-conditioned results risk survivorship bias.

## Handoff / standing research intake convention

Discover → Review → Brief → Commit to the relevant research branch → Park → Explicit operator activation → Characterize and test → Governed promotion or rejection.

This post is the handoff, not a checkpoint or instruction to start. Agents should retrieve this commit and current governing artifacts when activated, reconcile against then-current architecture and produce a scoped plan. No adapters, schemas, canonical datasets, execution, checkpoints, roadmap changes or active-build merges are authorized by this note. No implementation work is required now.
