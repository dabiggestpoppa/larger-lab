# A-002 v1.1 — Bounded Ratification and Implementation Record

**Record ID:** QCAE-R2-I0-A002-EXTERNAL-EGRESS  
**Amendment:** `qcae/amendments/QCAE_AMENDMENT_A002_EXTERNAL_DISCOVERY_EGRESS_AUTHORITY_v1.1.md`  
**Amendment SHA-256:** `5292b90644b43219b1e3927c36b80c119df71837a4e45ca3bf8b81d24549d914`  
**Amendment Git blob:** `d39726437477cb7ff674f43987eb778d13664565`  
**Amendment commit:** `ca2d1098f2cb07c3a0e6714748ba70c6e46f8db6`  
**Implementation branch:** `agent/qcae-p3-t02-r2-external-egress`  
**Starting HEAD:** `ca2d1098f2cb07c3a0e6714748ba70c6e46f8db6`  
**P3-T02-R1 baseline:** `e1005f51d3e6713233924acf99f2ab891bb8b04a`  
**Canonical HEAD:** `34148131e99894c91847075b4a005c12ccb2a7cd`  
**Status:** BOUNDED OFFLINE IMPLEMENTATION — OPERATOR APPROVED  
**Architecture:** Option B — additive provider-neutral ExternalEgressAuthority  
**Live egress:** NOT AUTHORIZED (offline qualification only)

## 1. Operator authorization (bounded)

A-002 v1.1 is approved for **bounded offline implementation**, subject to the constitutional, persistence and compatibility gates below. This approval:

- Authorizes Option B (additive external-egress authority port, immutable envelope, explicit provisioning, run-scoped budget admission).
- Authorizes P3-space additive implementation only (`qcae/core/ports/external_egress.py` and additive P3 modules).
- Does **not** authorize live network execution.
- Does **not** authorize frozen P2 modifications.
- Does **not** authorize unreviewed schema migrations.
- Does **not** authorize canonical integration.
- Does **not** authorize P3-T03.

P2 remains FROZEN / ACCEPTED. P3-R4 remains PRESERVED. P3-T02 remains OPEN until qualification.

## 2. Starting state custody

| Item | Value |
|---|---|
| Repository | `dabiggestpoppa/larger-lab` |
| Branch | `agent/qcae-p3-t02-r2-external-egress` |
| Starting commit | `ca2d1098f` (A-002 v1.1 published, pushed, remote verified) |
| Predecessor branch preserved | `agent/qcae-a002-ratification-review` at `ca2d1098f` |
| v1.0 amendment preserved | `qcae/amendments/..._v1.0.md` unchanged at `7a9b492ca` |
| v1.1 amendment not modified | Read-only; staged once at `ca2d1098f` |
| Unrelated dirty files preserved | `.gitignore`, `AGENTS.md` modified (not committed on this branch) |
| Unrelated untracked preserved | `.b6chk/`, `.gitattributes`, `.integ-r1/`, `CLEANUP_REPORT_2026-11-11.md`, `cerebus-trader/`, `memory/`, `quant-lab/`, `scripts/`, `sparkle/`, `stress-suite/` |

## 3. Canon compatibility matrix

| Canon provision | A-002 v1.1 mapping | Implementation owner | Compatibility |
|---|---|---|---|
| Book II Block 2 (2.1–2.7) | Execution admission uses existing plan limits and exact identity | C01/C04 | Compatible — additive, no scope widening |
| Book III §5.6 | Trusted external egress authority + fail-closed run admission | C02 | Compatible — new port, no frozen edit |
| Book V §13.2 | Authority/adapter boundary; existing `AuthorityProvider` untouched | C02 | Compatible — additive Protocol, no new P2 PolicyAction |
| Book V §15.3 | Provider-neutral discovery port; explicit external-egress precondition | C04 | Compatible — adapter binds new port |
| A-001 §5/§13 | External-discovery obligations; no silent default egress | C01–C04 | Compatible — fail-closed by construction |
| P2 `AuthorityProvider`, `PolicyAction`, `LocalPolicyEngine` | None | — | Frozen — no modifications |
| P2 persistence/migrations | None | — | Frozen — no schema changes under this tranche |
| P3-R4 contracts | Preserved; outcomes bind to executed-query records | C04 | Compatible — attribution preserved |
| P3-T02-R1 adapter | Binds to new port and budget owner; R2 repairs | C04/C05 | Compatible — P3 file, additive gates |

## 4. Normative law → implementation owner → acceptance test

| # | A-002 normative law | Owner | Acceptance test location |
|---|---|---|---|
| 1 | No external transport without validated baseline + plan-authorized query | C04 | `test_p3_github_adapter.py` (baseline gate) |
| 2 | No external transport without explicit egress permission; fail closed | C02/C04 | `test_external_egress_authority.py` (deny when unconfigured) |
| 3 | No permission expansion by wildcard/scope/fallback/retry | C02/C04 | Adversarial matrix A02–A06 |
| 4 | No external transport without enforceable admission for every budget dimension | C03 | `test_budget_admission.py` (per-dimension exhaustion) |
| 5 | Every attempted call has attributable authorization, budget reservation, outcome custody | C03/C04 | `test_budget_settlement.py` (reservation→dispatch→settlement) |
| 6 | Discovery outputs are leads, not proof | C04 | Adapter lead vocabulary unchanged |

## 5. Explicitly resolved items

1. **GitHub repository and code-search tier classification** — Repository search = TIER_1 metadata surface; code search = TIER_2+ (per existing adapter `effective_tier = min(query.max_tier, plan.cost_tier_ceiling, allocation.max_tier)`). TIER_0 produces zero GitHub transport calls. The TIER_2 code-search mapping is preserved from the frozen adapter; no source-tree retrieval or deeper intelligence is added.
2. **Source-share quota semantics** — `floor(share × global_ceiling)` for discrete query/call/result budgets; exact monetary accounting for finite cost budgets; unallocated residue unused; zero allocation = zero capacity. No minimum-of-one, no reassignment.
3. **Trusted standalone authority provisioning** — Additive P3 authority boundary implementing `ExternalEgressAuthority`; unconfigured denies; in-memory fake = test fixture only; no durable grant store added under this tranche (durable grant persistence reported as a gate, see §8).
4. **Durable grant and budget persistence requirements** — No frozen P2 persistence/migration modifications. Durable budget settlement specified as an additive port; actual durable store requires separate operator-reviewed migration proposal.
5. **Existing transaction and unit-of-work boundaries** — Existing `UnitOfWork` (`BEGIN IMMEDIATE`, SQLite shared connection) reused where lawful; no new transaction spans transport execution.

## 6. Allocation formula (approved for offline qualification)

`source_quota = floor(source_share × global_ceiling)`

Applied to discrete query, call and result budgets; exact monetary accounting for finite cost ceilings. Unallocated rounding residue remains unused. Zero allocation means zero capacity. If canon conflicts, the conflict is recorded rather than silently reinterpreted.

## 7. Implementation tranches (expected commit sequence)

| Tranche | Concern | Gate status |
|---|---|---|
| R2-I0 | Bounded ratification record, canon and ownership map | Complete (this record) |
| R2-C01 | Immutable external-egress contracts | Qualified offline |
| R2-C02 | Trusted authority boundary | Qualified offline; durable store gated |
| R2-C03 | Shared budget admission | Qualified offline |
| R2-C04 | Guarded adapter integration | Qualified offline; no live transport |
| R2-C05 | Provider-truth repairs (R2-A/B/C) | Qualified offline |
| R2-T01 | Adversarial qualification (A-002 §10 matrix) | To be executed |
| R2-T02 | Full regression evidence and ledger update | To be executed |

## 8. Unresolved obligations (gates)

| Obligation | Status | Required before |
|---|---|---|
| Durable grant store (additive schema or separately approved migration) | NOT STARTED — blocked on separate compatibility review | Live egress authorization |
| Durable budget settlement store (additive or approved migration) | NOT STARTED — blocked on separate compatibility review | Live egress authorization |
| Code-search tier mapping verified against frozen canon | PRESERVED from adapter; no change under this tranche | — |
| Canonical integration, P3-T03, P3 freeze | NOT AUTHORIZED | Separate operator review |

No fixture substitutes for a blocked production mechanism. Independent additive contract work is qualified; an unresolved persistence gate blocks any claim of durable qualification.

## 9. Disposition target

- R2 OFFLINE QUALIFICATION READY FOR REVIEW — all C01–C05 implemented and qualified offline, T01/T02 evidence produced, P2 preserved.
- R2 PARTIALLY QUALIFIED — EXPLICIT BLOCKER — if a constitutional/persistence gate blocks durable qualification.
- R2 HOLD — REGRESSION OR AUTHORITY FAILURE — if regression or authority failure occurs.

STOP after R2. No live GitHub network operation. No P3-T03. No P3 freeze. No canonical merge without separate operator review.