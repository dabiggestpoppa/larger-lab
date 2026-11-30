# A-002 v1.1 — P3-T02-R2C / D01 durable persistence compatibility proposal

**Status:** Documentation and architecture qualification only. No migration is
implemented. No frozen P2 persistence, migration, or UnitOfWork code is
modified. Live egress remains not authorized.

**Custody:** Branch `agent/qcae-p3-t02-r2-external-egress`, HEAD
`1afce9d98` (R2B), canonical `34148131e99894c91847075b4a005c12ccb2a7cd`,
amendment `ca2d1098f2cb07c3a0e6714748ba70c6e46f8db6` (blob
`d39726437477cb7ff674f43987eb778d13664565`) unchanged.

This proposal is published for separate operator review. Approval of the
recommended option and its migration is required before durable (live)
external-egress qualification can be claimed.

---

## 1. Purpose and scope

R2C implements the F19–F22 execution invariants (one-use transport claim,
run-plan compatibility, final dispatch freshness, exact accounting) against
in-memory fixtures. Those fixtures are explicitly not durable accounting
(A-002 §7: process-local counters vanish on restart and must not be
described as durable). Before live provider egress, a durable grant store and
a durable budget settlement store are required (A-002 §5, §7, §11, §12), each
gated on a separately operator-reviewed migration compatibility decision.

This document compares two persistence approaches for the external-egress
boundary and recommends the smallest enforceable design that preserves P2
invariants.

Out of scope for this proposal: implementing the migration, live provider
operation, P3-T03, P3 freeze, canonical merge, or any change to frozen P2.

---

## 2. Existing surfaces inspected

- **P2 persistence boundaries:** `UnitOfWork` (`BEGIN IMMEDIATE`, shared
  SQLite connection), `SqliteBudgetLedger`, P2 grants, policy actions,
  approval bindings, authority behavior — all frozen and unchanged.
- **SQLite schema and migration mechanisms:** existing P2 schema/versioning;
  no new schema changes under this tranche.
- **Policy/approval/authority custody:** P2 `AuthorityProvider`,
  `LocalPolicyEngine`, `PolicyAction` are frozen; the additive
  `ExternalEgressAuthority` (P3) is a separate port and trust root.
- **Existing budget-ledger abstractions:** `InMemoryRunBudgetOwner`
  (P3, process-local, not durable) and the P2 budget ledger patterns.
- **P2 frozen-integrity guards:** architecture guards, acceptance tests,
  schema custody seals — preserved.

P2 remains FROZEN / ACCEPTED. P3-R4 remains PRESERVED.

---

## 3. Requirement summary (from R2C F19–F22)

The durable store must make the following atomic and crash-safe:

1. Exact ownership and trust boundaries (operator provisioned, fail closed).
2. Grant provisioning, revocation and policy-version custody.
3. Immutable run-budget configuration (plan id + full plan digest, budget id,
   ceiling vector, source shares, allocation policy, wall-clock deadline,
   monetary policy).
4. Logical query execution records.
5. Admission and reservation records (bounded quantities, one attempt).
6. One-use transport claims (admission claimed exactly once).
7. Dispatch and settlement state (RESERVED -> DISPATCHED -> SETTLED /
   CANCELLED / UNRESOLVED).
8. Global and per-source accounting (spent, outstanding, source ledger).
9. Restart and crash reconciliation (UNRESOLVED reservations block re-use).
10. Idempotency and replay protections (attempt id, one claim, no double
   settle).
11. Transaction and locking strategy (no transaction spans transport
   execution).
12. Failure behavior when persistence is unavailable (fail closed).
13. Event/provenance linkage to discovery execution records (shared witness).

---

## 4. Option A — additive, separately versioned external-egress persistence
   module within the existing database

External-egress tables are added to the same SQLite database as P2, under a
separate schema version/migration, sharing the existing `UnitOfWork`
connection.

### 4.1 Ownership and trust boundaries
- The external-egress module owns its tables; P2 tables are read-only to it.
- Trust root: operator-provisioned grants (P3 `TrustedExternalEgressAuthority`
  over a durable grant store implemented on these tables).
- Fail closed: if the persistence module is unavailable, no grant can be
  validated and no reservation can be admitted — external egress is denied.

### 4.2 Proposed tables/schema

**egr_grants** (durable grant store)
- grant_id PK, envelope_id, envelope_digest, authenticated_issuer,
  authority_domain, authenticated_acting_principal, provider_id, endpoint,
  search_surface, source_class, authority_policy_id,
  authority_policy_version, scope, budget_id, issued_at, valid_from,
  expires_at, state (ISSUED/ACTIVE/REVOKED/EXPIRED), revoked_at,
  revocation_reason, durable_record_ref, notes.
- UNIQUE (envelope_id, envelope_digest, grant_id) for dedup.

**egr_run_budgets** (immutable run-budget config)
- run_id PK, plan_id, plan_digest, budget_id, allocation_policy,
  wall_clock_seconds, deadline_utc, created_at.
- One row per run; immutable after insert.

**egr_budget_ceilings** (global ceiling vector)
- run_id + dimension PK, ceiling, unit.
- One row per (run, dimension).

**egr_source_shares** (per-source allocation)
- run_id + source_class PK, share.
- Zero allocation = zero capacity; no minimum of one.

**egr_reservations** (reservation + dispatch + settlement state)
- reservation_id PK, run_id, budget_id, plan_id, attempt_id, source_class,
  execution_id, state (RESERVED/DISPATCHED/SETTLED/CANCELLED/UNRESOLVED),
  reserved_at, dispatched_at, settled_at, outcome, unresolved_reason.
- UNIQUE (run_id, attempt_id) — one reservation per attempt (replay
  protection).

**egr_reservation_quantities** (reserved + actual quantities)
- reservation_id + dimension PK, reserved_qty, actual_qty.

**egr_transport_claims** (one-use transport claims)
- admission_id PK, reservation_id, attempt_id, claimed_at, surface, endpoint,
  page_cursor, page_size.
- UNIQUE (reservation_id) — one claim per reservation (one-use).

**egr_settlements** (settlement records)
- settlement_id PK, dispatch_id, outcome, settled_at.

**egr_execution_events** (provenance linkage to shared witness)
- event_id PK, sequence, component, operation, run_id, reservation_id,
  admission_id, fields (JSON), recorded_at.

### 4.3 Keys and constraints
- PKs as above; FKs: reservations.run_id -> runs, reservation_quantities
  reservation_id -> egr_reservations, transport_claims.reservation_id ->
  egr_reservations, settlements.dispatch_id -> derived from reservations.
- UNIQUE(run_id, attempt_id) prevents duplicate dispatch reservations.
- UNIQUE(reservation_id) on transport_claims enforces one-use at the schema
  level.

### 4.4 Grant provisioning / revocation / policy-version custody
- Grants inserted by the operator (or delegated authority) in a single
  transaction; state = ISSUED.
- Validation at admission sets ACTIVE; revocation replaces the row with
  REVOKED + revoked_at (frozen row, replacement-only mutation).
- Policy version is a column; a changed authority policy version makes
  existing grants non-standing (fail closed).

### 4.5 Immutable run-budget config
- Inserted once at run admission; no UPDATE to ceilings/plan_digest after
  creation. Any re-admission under different values is a new run_id.

### 4.6 Logical query execution records
- One egr_reservations row (state RESERVED) per query execution, with
  quantities for QUERIES dimension; source_class identifies the source.

### 4.7 Admission and reservation records
- Admission built from grant + envelope; reservation row created atomically
  under the connection lock (BEGIN IMMEDIATE) via compare-and-reserve:
  spent + outstanding + new <= ceilings, per-source quota enforced.

### 4.8 One-use transport claims
- egr_transport_claims row inserted atomically with the claim; INSERT
  fails (UNIQUE violation) on re-claim — exactly one claim per reservation.

### 4.9 Dispatch and settlement state
- Dispatch: UPDATE reservation RESERVED -> DISPATCHED (guarded: only
  RESERVED may transition). Settlement: UPDATE DISPATCHED -> SETTLED,
  record actual quantities, release unused reserved capacity. Unknown
  outcome -> UNRESOLVED (blocks re-use).

### 4.10 Global/source accounting
- egr_reservation_quantities holds reserved + actual per dimension; spent =
  sum of actual_qty for SETTLED rows; outstanding = sum of reserved_qty for
  non-settled rows. Per-source ledger partitioned by (run_id, source_class).

### 4.11 Restart and crash reconciliation
- On restart, any DISPATCHED reservation with no SETTLED/CANCELLED row is
  UNRESOLVED: conservatively treated as spent, blocks re-use, never refunded.
- The UNRESOLVED state captures the unavoidable uncertainty between
  committing a local dispatch record and issuing a remote request.

### 4.12 Idempotency and replay protections
- attempt_id uniqueness prevents duplicate reservations.
- transport_claims UNIQUE prevents re-claim.
- Settlements are idempotent per dispatch_id (second settle rejected).

### 4.13 Transaction and locking strategy
- SQLite BEGIN IMMEDIATE (shared connection, P2 pattern) for reserve /
  dispatch / settle mutations. No transaction spans transport execution
  (the remote call happens outside the transaction).
- Claim and dispatch are separate transactions; the claim is the gate to
  transport entry.

### 4.14 Failure behavior when persistence is unavailable
- Fail closed: grant validation, reservation, dispatch and settlement all
  require the persistence module. Unavailable -> deny external egress.
- Never refund or retry silently on an unknown remote outcome.

### 4.15 P2 preservation and compatibility proofs
- Additive tables only; no P2 table, migration, or UnitOfWork change.
- P2 guards, schema custody and acceptance tests continue to pass.
- External-egress trust root is separate from P2 `AuthorityProvider`.

### 4.16 Event/provenance linkage
- egr_execution_events mirrors the shared `ExecutionWitness` sequence
  (authorize/validate/standing/reserve/consume/claim/freshness/dispatch/
  transport/settle) keyed by run_id and reservation_id for cross-component
  chronology.

### 4.17 Uncertainty boundary
- Committing a local DISPATCHED record and issuing a remote request are not
  atomic. If the remote outcome is unknown, the reservation is UNRESOLVED
  (spent, blocks re-use). Exactly-once remote effects are NOT claimed where
  the provider does not offer that guarantee.

### 4.18 Assessment
Option A reuses the existing database, connection, locking and migration
infrastructure, minimizing new surface area and preserving P2 invariants by
construction. Its weakness is coupling external-egress operational load to
the P2 database and a shared schema version.

---

## 5. Option B — independently owned external-egress database/store

A separate SQLite database (or store) owned by the external-egress module,
with its own connection, lifecycle and transaction boundaries, accessed by
the adapter through the same additive `ExternalEgressAuthority` and
`RunBudgetOwner` ports.

### 5.1 Ownership and trust boundaries
- The external-egress service owns the store; P2 has no access to it.
- Trust root and fail-closed semantics identical to Option A.

### 5.2–5.18 Schema, keys, custody, accounting, reconciliation, transactions,
   failure behavior, P2 preservation, provenance, uncertainty
- Identical in substance to Option A (§4.2–§4.18), but implemented against a
  separate store/connection rather than the P2 database.

### 5.18 Assessment
Option B provides cleaner operational isolation (separate database, separate
lifecycle, no coupling to P2 load or schema version) at the cost of a second
store, a second connection, and cross-database operational complexity. P2
preservation is equally satisfied (no P2 tables touched).

---

## 6. Comparison

| Criterion | Option A (same DB) | Option B (separate DB) |
|---|---|---|
| P2 invariants preserved | Yes (additive only) | Yes (no P2 touch) |
| Atomic auth/admission/accounting | Yes (shared connection lock) | Yes (own connection lock) |
| One-use transport claim | Yes (UNIQUE claim row) | Yes (UNIQUE claim row) |
| Crash reconciliation (UNRESOLVED) | Yes | Yes |
| No transaction across transport | Yes | Yes |
| Fail closed when unavailable | Yes | Yes |
| Operational isolation | Lower (shares P2 DB) | Higher (own DB) |
| Migration complexity | Lower (one schema) | Higher (second store) |
| Coupling to P2 load/version | Coupled | Decoupled |

Both options satisfy the normative requirements. Option A is smaller and
reuses existing infrastructure; Option B isolates operational concerns.

---

## 7. Recommended option

**Option A** is recommended as the smallest enforceable persistence design:

- It is additive to the existing database and reuses the P2 `UnitOfWork`
  (`BEGIN IMMEDIATE`, shared connection), locking, and migration
  infrastructure already proven by P2.
- It introduces the fewest new moving parts (one schema version, one
  connection), which minimizes the crash-reconciliation surface and the
  operational burden of the unreviewed migration.
- P2 preservation is by construction (no P2 table, migration, or
  UnitOfWork change).

Option B remains a valid alternative if the operator requires operational
isolation of the external-egress store; its schema is identical in substance
to Option A and can be adopted later without changing the normative
semantics.

---

## 8. Migration and rollback strategy

- Migration: additive `CREATE TABLE` statements under a new schema version,
  applied through the existing migration mechanism in a single transaction.
- Rollback: since the tables are additive and referenced only by the new
  external-egress code, dropping them reverts to in-memory (offline-only)
  behavior; no P2 data is affected.
- The migration is NOT implemented by this proposal and requires separate
  operator review and approval before any live egress.

---

## 9. Failure behavior when persistence is unavailable

The grant store, budget ledger and claim store are required for every
admission, dispatch and settlement. If persistence is unavailable:

- Grant validation fails closed (DENY).
- Reservation is refused.
- Dispatch and settlement are refused.
- External egress is denied; the adapter returns NOT_CONFIGURED with zero
  transport calls.

No silent refund, no silent retry, no permissive fallback.

---

## 10. Unavoidable uncertainty boundary

Committing a local DISPATCHED reservation record and issuing the remote
provider request are two non-atomic operations. If the remote outcome is
unknown (crash, timeout, network failure), the reservation is conservatively
retained as UNRESOLVED: treated as spent, blocks re-use, and is never
silently refunded. Exactly-once remote effects are not claimed where the
provider does not offer that guarantee.

---

## 11. Migration authorization required

Before durable (live) external-egress qualification can be claimed, the
operator must separately approve and authorize:

1. The durable grant store migration (Option A schema above).
2. The durable budget settlement store migration (same schema).
3. The cutover from in-memory fixtures to the durable store for grant
   validation, reservation, dispatch and settlement.
4. Re-enabling live provider egress (P3-T03+), which is NOT authorized under
   this tranche.

No fixture substitutes for a blocked production mechanism. Until these
migrations are reviewed and approved, durable qualification remains BLOCKED
and the R2C disposition is OFFLINE QUALIFICATION READY ONLY.

---

## 12. P2 preservation proof

- No frozen P2 table, migration, UnitOfWork, PolicyAction, or authority
  behavior is modified.
- All new tables are additive under a separate schema version.
- The external-egress trust root (`TrustedExternalEgressAuthority`) is a P3
  additive port, separate from the frozen P2 `AuthorityProvider`.
- Existing P2 architecture guards, acceptance tests, and schema custody
  seals continue to pass unchanged.

---

## 13. Disposition

R2C OFFLINE QUALIFICATION READY — DURABLE PERSISTENCE AWAITING OPERATOR
APPROVAL. Durable grant and budget stores are NOT implemented; this proposal
is the documentation basis for the separate operator-reviewed migration
decision required before live egress.

STOP: No durable migration implementation. No live provider operation. No
P3-T03. No P3 freeze. No canonical merge.
