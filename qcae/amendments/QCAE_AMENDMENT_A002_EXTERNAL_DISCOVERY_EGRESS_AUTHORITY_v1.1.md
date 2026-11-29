# QCAE Amendment A-002 — Explicit External Discovery Egress Authority

**Document ID:** QCAE-AMEND-A002  
**Version:** 1.1  
**Status:** PROPOSED — OPERATOR RATIFICATION REQUIRED  
**Design direction:** Option B — additive provider-neutral ExternalEgressAuthority  
**Predecessor:** A-002 v1.0, published at `7a9b492ca71bc7c647a684fc3b957eb3e4f42bae` (preserved unchanged)  
**Implementation baseline:** P3-T02-R1 at `e1005f51d3e6713233924acf99f2ab891bb8b04a` (provisional offline work)  
**Canonical baseline:** `34148131e99894c91847075b4a005c12ccb2a7cd`  
**Authorization:** Documentation and operator review only. This proposal grants no implementation or network-execution authority.

## 1. Purpose and amendment standing

QCAE shall distinguish permission to discover a capability from permission to communicate with an external provider. A general `MAY_DISCOVER` grant is necessary where the existing lifecycle requires it, but never sufficient for external egress. Every external operation requires separate, exact, bounded authorization and budget admission before transport.

This proposal adds requirements to the Block 2 discovery execution boundary, Book III §5.6 egress boundary, Book V §§13.2 and 15.3 authority/adapter boundary, and A-001 external-discovery obligations. It preserves Books I–VI, existing P2 policy actions, approval bindings, grants, migration history and authority semantics. The frozen text is not rewritten. Where an implementation detail needs additional canon authority, that detail remains a proposal requiring explicit approval.

The amendment is not an acquisition approval, verification judgment, repository-quality assessment, Research Mesh integration, or authorization to execute discovered code. P2 remains FROZEN / ACCEPTED. P3 remains OPEN, and P3-T03 remains paused.

## 2. Revision from v1.0

The v1.0 recommendation favored Option A, extending P2's existing action and policy matchers. That recommendation is superseded as a *proposal* by Option B. The published v1.0 file remains unchanged as historical evidence.

The current `LocalPolicyEngine` matches action, principal, resource and classification. `scope` and `budget_ref` are carried but not rule-matched. A new action alone would also be exposed to existing wildcard action matching. Extending these semantics safely would require more than naming a new action, and would change frozen P2 code. Option A is therefore rejected for this tranche, not claimed impossible in principle.

Option B adds a provider-neutral external-egress authority port, immutable execution envelope, explicit provisioning mechanism and run-scoped budget admission boundary. It does not change the meaning of existing P2 grants. Its implementation is not presumed secure simply because a new port exists.

## 3. Normative authority laws

The following laws are proposed for ratification:

1. No external transport call without a validated internal baseline and exact plan-authorized query.
2. No external transport call without explicit external-egress permission; missing, denied, stale, ambiguous or unavailable permission fails closed.
3. No permission expansion by wildcard, free-form scope, fallback, cursor change, provider change, retry or adapter reinstantiation.
4. No external transport call without enforceable admission for every applicable budget dimension.
5. Every attempted external call has attributable authorization, budget reservation and outcome custody.
6. Discovery outputs are leads, not proof of capability, approval to acquire, or proof of absence.

## 4. Provider-neutral contract

### 4.1 Proposed records and port

Introduce additive, immutable, versioned records under a provider-neutral core port (suggested path `qcae/core/ports/external_egress.py`). Names below are proposed, not claims that these types exist.

- `ExternalEgressEnvelope`: one bounded query execution on one external surface.
- `ExternalEgressDecision`: a decision over the exact envelope digest.
- `ExternalEgressAdmission`: one page/operation reservation and authorization check, consumed once at dispatch.
- `ExternalEgressAuthority`: authorizes envelopes and checks current grant standing at admission.
- Run budget owner: a separate service/port for atomic reservation, dispatch and settlement. It is shared by all adapters in one run, rather than owned by an adapter instance.

The interface shall return typed outcomes or controlled failures, never an unbound boolean. An unconfigured implementation denies external egress. Fake authorities are test fixtures only, not production composition defaults.

### 4.2 Envelope fields

| Group | Required bindings |
|---|---|
| Identity | schema version, envelope ID, unique execution ID, run ID, budget ID |
| Principal | authenticated acting principal, authority domain |
| Plan | contract ID and version, plan ID and canonical plan digest, validated baseline ID/digest, plan policy version |
| Query | exact query ID, family ID, atom ID, semantic concept, canonical query digest including concrete term and source class |
| Destination | provider ID, exact approved endpoint/resource identity, search surface |
| Tier | requested tier and effective tier, with the operation's minimum required tier |
| Pagination | initial cursor, allowed continuation rule, maximum page size, maximum page count |
| Budget | query, call and inspected-result ceilings; absolute UTC deadline; monetary ceiling or explicitly uncapped monetary policy; source allocation and quota policy |
| Freshness | creation time, envelope validity deadline, applicable authority policy version |

The plan digest and query digest must bind their actual semantic fields; a string ID alone is insufficient. No untrusted provider content may change the authorized destination, query, surface or envelope.

### 4.3 Canonical identity

Use the existing QCAE canonical serialization/hashing mechanism where compatible with the record's schema. Specify field names, ordering, enum encoding, timestamp normalization and exact UTF-8 byte encoding in implementation tests. The digest shall be the full SHA-256 of the canonical envelope, including schema version and record domain. Do not use a truncated digest as an authorization identity. Exclude the digest itself from its input. Distinguish query, plan, envelope and admission digest domains. Reject non-finite numeric values and ambiguous or unsupported encodings.

The approved envelope is immutable. Any change of bound semantics requires a new authorization. A decision cannot be transferred by supplying a matching query ID with altered content.

### 4.4 Decision fields

The decision binds `decision_id`, `envelope_id`, exact `envelope_digest`, outcome (GRANT / DENY / REQUEST_MORE_EVIDENCE), authenticated issuer identity and authority domain, authority policy ID/version, issued-at time, expiry, reason/rule reference and durable decision-record reference. A grant must have a finite validity interval; expiry cannot exceed the envelope deadline. The grant covers only the envelope and any explicitly narrower limits. A narrower grant cannot be used as a wider one; the effective execution envelope must be checked against both the request and grant.

Validate exact type and structural integrity, matching identity and digest, issuer trust, policy version, issuance/expiry, revocation and budget identity. A structural record or matching digest does not authenticate the issuer; the decision must originate from the trusted authority or be independently verified against its authoritative record. Missing or contradictory data is a refusal.

## 5. Trusted provisioning and lifecycle

Standalone provisioning shall be operator-controlled and explicit. The proposed trust root is an authenticated operator/admin configuration, outside adapter-controlled inputs, with an allowlisted authority implementation and versioned, durable grants. The existing QCAE identity service may be reused where its guarantees are sufficient; a caller-provided `requested_by` string is not authentication. The implementation must demonstrate the actual trusted identity and provisioning mechanism before live operation is authorized.

An operator or specifically delegated authority may provision a grant covering an exact envelope. Adapter, planner, worker, provider and discovered repository cannot self-issue or widen grants. Generic `MAY_DISCOVER`, wildcard policy, environment credentials and transport availability are not substitutes. A provider credential authenticates to the provider; it does not grant QCAE permission to egress.

Persist grant identity, issuer, principal, request digest, policy version, scope, issuance/expiry, and revocation standing using an authorized existing persistence boundary or a separately approved additive store. Do not modify frozen P2 persistence or migration code under this proposal without an explicitly reviewed compatibility decision. Lack of a suitable durable store blocks live operation.

At each admission, verify current policy version, expiry and revocation against the authoritative source. No stale cached grant is sufficient. Revocation and dispatch admission must have a defined linearization order: revocation before admission prevents the call; already admitted/in-flight calls cannot be promised retroactively unsent and must be recorded and cancelled where supported. An unavailable revocation source fails closed. Restart or adapter reconstruction may not create a new grant or reset its consumption.

A future OCE implementation can satisfy the same port without changing discovery semantics. OCE integration itself is not authorized here.

## 6. Surface-specific execution

Select **per surface and query execution** authorization. Repository search and code search are distinct external surfaces; authorization for one does not authorize the other. Each page is a separately admitted operation under its surface envelope. A page admission binds the parent envelope/decision digest, exact endpoint, query digest, page/cursor, requested page size, reservation ID and unique attempt ID. No redirects, endpoint substitutions, new query or cursor expansion are silently accepted.

Effective tier is `min(query.max_tier, plan.cost_tier_ceiling, allocation.max_tier, applicable grant ceiling)`. The operation must also meet its minimum tier. TIER_0 never authorizes GitHub network access. Repository metadata search requires at least TIER_1. The agent has reported TIER_2 for code search; this mapping must be verified against the actual frozen canon, and must not be used to justify source-tree retrieval or deeper intelligence beyond the approved operation. A missing or ambiguous mapping blocks that operation.

Before dispatch: validate plan/query/baseline and external atom scope; require valid family/hypothesis lineage and exact concrete-query identity; check explicit surface authority; reserve all applicable budget dimensions atomically; consume the one-use admission at the transport boundary. No network call may bypass this boundary, including pagination and retry. The eventual live transport must itself be reachable only through the guarded execution path in normal composition.

## 7. Run-scoped budget contract

### 7.1 Ownership and units

The proposed run budget is a durable, shared record keyed by run and plan identity, not process-local adapter counters. It contains immutable initial ceilings, reserved capacity, spent capacity and terminal state. All configured discovery sources participate. No adapter instance, fallback, retry or restart can replenish it.

| Dimension | Admission and measurement rule | Fail-closed behavior |
|---|---|---|
| Queries | Reserve once per distinct admitted logical query execution; repeated executions receive unique identities; pagination belongs to the existing execution | No new query if the ceiling or durable execution identity is unavailable |
| Source calls | Reserve one for every attempted external dispatch, including failed requests and retries | No call if capacity cannot be atomically reserved |
| Results inspected | Reserve a bounded maximum number of result entries for the call; cap request and response processing; count actual entries examined including duplicates and invalid entries | Refuse unsupported/unbounded page processing; do not silently discard entries from accounting |
| Wall-clock | Persist an absolute deadline at run admission; use a monotonic elapsed-time clock during execution; transport timeout/cancellation bounded by remaining time | Refuse if deadline is exhausted or transport cannot enforce a local bounded wait |
| Monetary cost | Reserve a trustworthy upper bound in exact monetary units when a finite ceiling applies; settle against measured actual cost or conservatively charge the reservation | Unknown/unbounded cost with a finite ceiling prevents dispatch |
| Source allocation | Convert declared source share into enforceable per-source quotas in addition to global quotas | No source may exceed its quota or borrow another source's allocation without a new authorized plan |

**Proposed allocation rule for operator review:** use conservative `floor(share × global ceiling)` for discrete query, call and result quotas, and corresponding rounded-down exact monetary quotas when finite. Global wall-clock deadline is shared, not multiplied by source count. This rule deliberately leaves unallocated rounding residue unused and may yield zero capacity for a source. Do not silently grant a minimum of one or reassign unused capacity. If frozen canon requires another allocation unit or rounding policy, identify the conflict before implementing this rule. A missing or incompatible allocation policy blocks admission.

An explicitly uncapped monetary policy (`max_cost_usd=None` under the current plan schema) is not a claim that calls are free; record that the dollar dimension is uncapped. A zero-cost claim requires a defensible bound, not an assumption. Deadline enforcement must distinguish stopping local waiting/dispatch from guaranteeing a remote server stops work; an unbounded or non-cancellable transport is not qualified for live operation where the deadline cannot be met.

### 7.2 Reservation, dispatch, settlement

State machine: RESERVED → DISPATCHED → SETTLED; RESERVED → CANCELLED only with proof dispatch did not occur. Store a unique reservation and attempt ID, parent grant/envelope, source, bound quantities, time, and outcome. Use transactional compare-and-reserve: spent plus outstanding reservations plus new reservation must be within both run and source limits. Concurrent callers cannot double spend.

Consume one-use dispatch admission atomically immediately before invoking transport. An exception, timeout or HTTP failure after dispatch still spends a call. On successful settlement, return only provably unused reserved results/cost; preserve actual spend. A crash after dispatch with unknown outcome must conservatively retain the reservation as spent or in an explicit unresolved state that blocks re-use. A restart reconciles durable records; it may not infer that an unknown call was never made. A retry has a new attempt ID, new admission and new call reservation, while staying inside the original logical query and surface scope.

Use existing QCAE persistence/unit-of-work abstractions where lawful; the final implementation must specify the exact transaction owner and prove atomicity, restart behavior and concurrency. If new schema authority is needed, obtain a separate approved migration plan. No live egress before this is qualified.

## 8. Outcome and provenance laws

Preserve the existing `AdapterOutcome` and `CandidateLead` vocabulary. A denial or unavailable authorization is typed and is never `NO_RESULTS`. `NO_RESULTS` requires an actually completed empty search with valid provider data. If valid usable findings exist but planned coverage is incomplete, report `PARTIAL_RESULTS` with an explicit completeness note, subject to the existing port rules; a failed operation with no usable findings must not be described as completed. Preserve typed failure evidence and all actual spend. Never attribute unattempted surfaces as executed.

The report assembly boundary must receive the exact `ExecutedDiscoveryQuery` and attributable decision/admission evidence. Record decision IDs, envelope digest, policy version, reservation/attempt IDs and actual transport outcome through an authorized provenance path; do not imply these are already persisted by R1. If an existing frozen record cannot represent them, propose an additive, versioned companion evidence record rather than silently changing its semantics.

Provider ranking, popularity and README assertions do not elevate verification. A missing immutable repository revision remains missing; a code blob hash is not a repository commit anchor. Transient fingerprints are not durable artifacts; do not represent them as retrievable evidence. No credentials or sensitive raw payloads appear in audit records without approved data handling. Egress approval is not permission to disclose classified content.

## 9. Existing R2 repair queue (not implemented)

| Finding | Required repair and test |
|---|---|
| R2-A: successful rate-limited page drops valid items | Consume/account valid page before stopping; distinguish exhausted-but-complete from incomplete search; test a valid 200 page with remaining=0 and assert retained items, correct status/counters and no unauthorized subsequent calls. |
| R2-B: invalid `total_count` yields false completeness | Require valid nonnegative integer count and response shape; never default malformed required fields to zero; test missing, string, negative and boolean counts, malformed items and incomplete flags. |
| R2-C: effective TIER_0 reaches repository transport | Enforce surface minimum before admission; test TIER_0 with a higher plan/allocation/grant and assert exactly zero transport calls. |

Also qualify previously reported C01–C07 fixes against the new authority boundary. Retain original regressions; change test expectations only where the ratified contract or documented canon requires it. Provider-specific rate-limit and failure handling must retain actual page spend and not silently restart or escalate after failure.

## 10. Acceptance matrix

All tests below are proposed, not executed by this document.

| ID | Adversarial case | Required result |
|---|---|---|
| A01 | Generic MAY_DISCOVER grant, wildcard or missing external authority | Zero transport calls |
| A02 | Wrong issuer, forged decision, wrong envelope digest, mismatched request | Zero transport calls |
| A03 | Mutate provider, endpoint, contract/version, plan digest, baseline, atom, family, query digest or pagination bounds | Zero calls for mutated envelope |
| A04 | Repository grant used for code search, or effective tier below required surface | Zero calls to unauthorized surface |
| A05 | Expired/revoked grant, stale policy version, unavailable revocation source | Zero new calls after invalidation/admission refusal |
| A06 | Duplicate admission or replay after restart | No second dispatch |
| B01 | Exhaust each query/call/result/source quota independently | No over-budget dispatch |
| B02 | Finite cost ceiling with unknown cost or cost bound above capacity | Zero transport calls |
| B03 | Unavailable deadline meter, expired deadline, unbounded transport | Zero transport calls |
| B04 | Deadline reached during admitted call | Bounded local termination, typed outcome, no subsequent dispatch, spent call retained |
| B05 | Concurrent reservations, repeated adapter instances and cross-source requests | Shared accounting, no double spend or budget reset |
| B06 | Crash before dispatch, crash after dispatch, settlement replay | Durable reconciliation; unknown dispatch never refunds blindly |
| B07 | Failed page/retry/duplicate/malformed result | Actual spend retained; retry separately admitted |
| P01 | R2-A successful final page with remaining=0 | Valid results retained; completeness and no-next-call truth |
| P02 | R2-B malformed count/response | Typed failure or explicitly incomplete coverage; never false NO_RESULTS/exhaustive OK |
| P03 | R2-C TIER_0 | Zero transport calls |
| P04 | Repository succeeded; code denied/failed/unattempted | No unauthorized code call; report coverage and failure truth |
| P05 | Missing immutable revision, transient raw fingerprint, forged popularity | No fabricated durable evidence or verification elevation |
| R01 | Existing P2, P3-R4, T02 and R1 regression suites | No regressions; P2 grants and frozen semantics preserved |

Use deterministic fake transports and injected clocks for offline qualification. Explicitly record attempted calls rather than inferring zero calls from returned statuses. Full QCAE regression, architecture guards and touched-file lint are required. Real-provider qualification is a separate, explicitly authorized future gate; offline success does not prove live-provider behavior.

## 11. Compatibility and staged implementation (proposed)

| Existing authority | Additive change | Proof obligation |
|---|---|---|
| P0/P2 `AuthorityProvider`, `PolicyAction`, `LocalPolicyEngine` | None | Frozen contracts and existing grants unchanged |
| Book II Block 2 / DiscoveryPlan | Execution admission uses existing plan limits and exact identity | No scope widening, cost-tier escape or per-source capture |
| Book V §15.3 discovery port | Explicit external-egress precondition; additive companion records where necessary | Provider-neutral contracts, valid attribution, typed failure truth |
| Book III §5.6 and A-001 | Trusted external egress authority and fail-closed run admission | No unauthorized transport or disclosure |
| P3-T02-R1 adapter | Bind to new port and budget owner; repair R2 queue | Red-first counterexamples, full regression |
| P12/OCE | Future implementation of same port only | No OCE integration in P3-T02-R2 |

Proposed build order after explicit ratification: (1) immutable records and port; (2) trusted standalone provisioning/decision validation with durable custody plan; (3) shared budget reservation and settlement; (4) guarded surface/page dispatch and R2 repairs; (5) adversarial/integration qualification and evidence; (6) operator review of offline implementation. Each concern gets its own reviewed commit and actual observed evidence. Stop for any required frozen-interface or schema amendment. Live transport is not part of this approval. No P3 freeze or canonical merge without separate operator review.

## 12. Operator decision and unresolved questions

Design direction recommended: **Option B**. This document proposes, but does not ratify, the exact external-egress boundary. The source-share quota formula, trusted standalone grant/persistence implementation, code-search tier mapping and any necessary additive schema changes require confirmation against canon before production implementation. None is represented as proven executable behavior. Until all applicable controls are enforceable and qualified, live external egress remains denied.

**FINAL STATUS: PROPOSED — AWAITING OPERATOR RATIFICATION.**

Do not implement this proposal, modify frozen P2, enable live transport, merge canonical, or begin P3-T03 on the basis of this document alone.
