# 00 — Acceptance summary

**Mission:** `SENSOR-B6-INDEPENDENT-CANDIDATE-ACCEPTANCE-R2`
**Label:** SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT
**Audited candidate:** `6acccb765b179314a3cd1e9bd6110de8c39d0e4e` (branch `agent/crypto-sensor-fabric-b6-master-r1`)
**Candidate tree:** `35e2704adb3b8109774b6d13a2dcee12f0e455c8`
**Reference oracle:** `c9a91470232f3a44c9497da06bd982a1225bce15` (frozen R1 lane, imported in place)
**Frozen planning authority:** `4bb677f9e0266f4dc48405181696019f359ae49f`
**Bloc 5 base:** `15dbd38a00020ccfa0423bfe515650b42d350860`

## Disposition

**BOUNDED IMPLEMENTATION ACCEPTANCE — REPAIR REQUIRED (bounded, six named items).**

The Bloc 6 quality plane is a real, deterministic, synthetic-only implementation of the
frozen contract. 100 independent controls executed against it; 87 reproduced the
independent expectation, 13 did not, and every one of the 13 is diagnosed below as an
interface the candidate does not expose (4), a frozen-text limitation (1), or a concrete
behavioural finding (8). Six of those findings touch a blocking acceptance gate in
`bloc_06/07 §11` and must be repaired before I20. The rest are bounded debt: they are
visible, substantively safe, and do not manufacture authority.

Nothing in this package grants real-data authority, activates a manifest, admits a
provider, produces an economic composite or moves Bloc 7.

## How the numbers were produced

| group | controls | agreement | disagreement | unsupported | limitation |
| --- | --- | --- | --- | --- | --- |
| Reference oracle (frozen, run in place) | 45 | 45 PASS | 0 | 0 | 0 |
| Production vs oracle, I01–I08 | 45 | 32 | 8 | 4 | 1 |
| Independent I09–I19 + full chain | 55 | 49 | 6 | 0 | 0 |

Production I01–I08 agreement of 32 covers 27 `AGREE`, 4 `AGREE_DIFFERENT_ERROR_TYPE`
and 1 `AGREE_DIAGNOSED_INTERFACE`. The oracle passing 45/45 is a property of the oracle,
not of the candidate: production acceptance rests on the second row only.

Executed with `probe/run_r2.py` against a clean `git archive` export of the audited
commit, with the frozen oracle imported from its own lane. Raw output is in
`results/`; tables in `01` and `02`; findings in `03`.

## The six repair-required items

| # | id | blocking gate (`bloc_06/07 §11`) | one line |
| --- | --- | --- | --- |
| R1 | `I16-03` | versioned/replayable quality decisions | a foreign `generation_id` is accepted and reported `T1_GENERATION_VERIFIED` |
| R2 | `I16-04` | PIT preservation | admission is a caller boolean (`admitted: bool = True`) with no authority binding |
| R3 | `I11-02` | hard quality gates are non-compensatory | `QUARANTINED` replay/time/identity/semantic states PASS their hard gates |
| R4 | `I09-03` | semantic comparability gating | a `NOT_COMPARABLE` observation stays inside `eligible_source_ids` |
| R5 | `I04-03` | provider/sensor health separation | a provider recorded `PROVIDER_DOWN` still yields a `HEALTHY` feed |
| R6 | `I13-08` | deterministic degraded modes, provider identity | a healthy fallback forces `DEGRADED_REDUNDANT`, and `RoutingDecision` carries a second `mode` |

## What is verified working

- Scope, version carriers, foreign instrument/family/granularity/generation refusal,
  measured zero versus provider-confirmed empty, explicit missingness, five-layer gap
  classification (I01, I03, most of I02).
- Independence collapse: `independent_count <= eligible_count <= raw_count` held in every
  constructed case, no caller label manufactured independence, no blind majority (I05,
  I06, I08-01/04).
- Quarantine reversibility, `DATA_BLOCKED` refusing to carry operations, the
  `ZeroSemanticsError` on a forged measured zero, the closed healing vocabulary (I09-05,
  I10).
- Mode monotonicity and inherited ceilings, twelve-dimension vector with six gates,
  anti-flap recovery on the frozen stability window, identity-preserving failover where
  the contract permits it (I11 except the quarantine row, I12, I14, I13-01..07).
- Version-carrier invalidation for policy, registry, dependency graph and quorum policy
  individually (I15-01..03); `I16-03/04` are the two exceptions.
- No provider network access in the quality plane (I17-01/02), and byte-identical
  evidence regeneration across repeated runs (I18, CHAIN-03).

## Canonical run

The reported RED run reconciles exactly: 5,625 collected test nodes, plus 3 JUnit
module-level nodes emitted for the three `storage/test_i11r1_*` modules that skip during
collection, equals the 5,628 reported outcomes (5,600 passed, 14 failed, 14 skipped,
exit status 1). No node is duplicated and no outcome is double counted (`05`). The
original RED result is preserved; this lane launched no further regression.

## Contents

- `01_ORACLE_PRODUCTION_MATRIX.md` — 45 rows, oracle versus production, per row.
- `02_I09_I19_INDEPENDENT_RESULTS.md` — 55 rows, I09–I19 and the full chain.
- `03_MATERIAL_FINDINGS.md` — every disagreement, with diagnosis and disposition.
- `04_GOVERNANCE_AMENDMENT.md` — §9, prospective governance audit.
- `05_CANONICAL_RECONCILIATION.md` — §10, the 5,625 / 5,628 reconciliation.
- `06_I20_I21_ELIGIBILITY.md` — full I20/I21 status and outstanding real-data dependencies.
- `07_LIMITATIONS.md` — what this package does not establish, and the I22 disposition.
- `probe/` — the executing code; `results/` — the raw JSON it wrote.
