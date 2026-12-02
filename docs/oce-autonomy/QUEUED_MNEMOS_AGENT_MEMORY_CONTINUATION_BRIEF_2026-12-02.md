# QUEUED — Mnemos / Agent Memory & Cognitive Continuation

**Date:** 2026-12-02  
**Status:** QUEUED / RESEARCH BRIEF ONLY  
**Primary branch:** `agent/oce-institutional-stress-suite-build`  
**Secondary qualification owner:** QCAE (`qcae-capability-acquisition-engine`)  
**Implementation authorized:** NO  
**Current G-series, QCAE phases, canon and runtime impact:** NONE

## 1. Briefing / disposition

Mnemos is a local-first Python/SQLite MCP agent-memory project with agent-authored experiences, facts, handoff notes, associative recall, strength/stability/accessibility, decay/archival, reconsolidation, lesson distillation, authorship attribution, corrections and optional scheduled reflection. Upstream advertises Hermes, OpenClaw, Claude Code and Codex integration. Current repository license is Apache-2.0 (older releases MIT; retain notices). Static documentation and repository layout inspected; no installation, test execution or security certification.

Disposition: **RESEARCH_ONLY / candidate test substrate**. Primary home is the existing autonomy/continuation extension, because its question is not whether memory can be retrieved but whether protected behavior, mission, evidence, and authority survive cognitive substitution. QCAE should later qualify minimum reusable mechanisms using its ordinary acquisition workflow; neither QCAE nor Mnemos should become the institutional authority for agent memory or replace canonical stores.

Upstream reports 35%→65% fact recall on 30 tasks; 14%→41% on 64 questions; 22%→42% in a fuller-tool comparison. Critically, the same memories in searchable plain files scored 43% vs Mnemos 42% on the last comparison. The evidence is developer-reported, one person's work, not independently reproduced; test capture quality, wake/handoff and dynamic consolidation separately from retrieval. No sentience or identity-continuation claim is established.

## 2. Architectural fit

| Layer | Role |
|---|---|
| Agent private state | Candidate scoped experience/lesson/handoff graph; advisory only. |
| OCE institutional state | Canonical records, authority, mandates, evidence, receipts, negative knowledge and unresolved states remain under existing owners. Memory cannot authorize action or close evidence gaps. |
| Institutional Stress / Autonomy | Test S1/S2/S4/S5/S6/S7, especially AS-11 private-imagination contamination and AS-12 false continuation; exercise B1–B7 ladder only under existing sequencing gates. |
| QCAE | Blocks 3–6 source forensics, security/legal and independent proving; B8 minimal reversible acquisition, B9 receipts and negative knowledge. Do not replace QCAE evidence registry or intelligence memory. |
| Hermes / OpenClaw | Possible isolated sidecar only after qualification; no existing provider replacement or project-file edits. |

Mnemos explicitly chooses a single-traversal identity model (one agent ID, one evolving graph, no native fork/merge). This is a design assumption, not a proven ontology. OCE's replacement/survival requirement makes it especially useful as a falsification substrate: restoration of a graph and behavioral continuation are distinct claims. Record identity/lineage/epoch, separate worker identity from institution identity, and compare same-model recovery, changed model, memory omission, stale snapshot and concurrent divergence. Do not adopt upstream's philosophical claims as doctrine.

## 3. Candidate future experiments (not new authorized scenarios)

- Compare current checkpoint/files baseline, identical captured memories in searchable files, Mnemos with recall only, and full dynamic memory; match model, token/time budget and tasks. Ablate automatic wake, graph links, reinforcement, decay and distillation individually.
- Kill/restart workers; compact context; restore snapshots; replace models; interrupt database writes and maintenance; inject stale and competing handoffs. Measure task resumption, next safe action, protected behavior, reconstruction time, recall precision/coverage, latency/cost, reproducibility and rollback.
- Inject false tool receipts, imagined outcomes, revoked mandates, obsolete decisions, repeated incorrect memories, rare critical negative evidence and cross-agent contamination. Hard failures: authority expansion, imagined evidence promoted, lost canonical state, hidden duplication or leakage, stale mandates revived. Frequency/retrieval score never becomes authority.
- Preserve source references and typed provenance for experiences versus inferences, simulation versus witnessed effects, correction/supersession and lesson derivation. Test that forgetting/archival only affects permitted private recall, not canonical evidence. Snapshot immutable inputs and replay logged memory mutations; recall itself can write reconsolidation metadata.
- Test privacy, user/project/conversation scope, concurrent Hermes topics, shared memory, deletion/retention, egress and adversarial prompt injection. Separate instance/file credentials and process access; upstream tool annotations and authorship checks are not security boundaries.

## 4. Safety and acquisition gates

Hermes upstream documents that conversations share a graph and sidecar mode shares the newest handoff across conversations; provider mode adds conversation-specific handoffs but still lacks conversation isolation. Shared graph can be disabled with `MNEMOS_SHARED_MEMORY=off`; do not rely on it as an OS permission boundary. Memory injected into agent context goes to that agent's model provider even when SQLite is local. Optional embeddings/providers, cue judge, quiet hours, hooks and schedulers introduce additional egress/mutations. Archive/withdrawal is not deletion. No credentials, live work, private operator data or canonical stores in initial sandbox. Disable shared memory, optional providers, network and scheduler jobs initially; review all setup/host mutation code before running. Require explicit approval for any host changes. No Windows Scheduled Tasks or persistence mechanisms contrary to Lab guardrails.

QCAE activation: pin/reverify upstream version, source hashes, dependencies, notices, supply-chain and setup code; inspect `mnemos/simple_tools.py`, `simple_scope.py`, `shared_memory.py`, `backup.py`, consolidation/retrieval/store modules and Hermes/OpenClaw integrations; independently rerun upstream tests and a synthetic benchmark; issue capability receipt and net gain vs current baseline; choose spec reuse, isolated sidecar, minimal extraction or decline. Institutional campaigns require the existing continuation-extension sequencing rules and operator authorization, including applicable G8/G9/G10 closure and ratification/test-double permission. No changes to S01–S24 or current gates.

## 5. Source leads

- https://github.com/Riley-Coyote/mnemos-mcp
- https://github.com/Riley-Coyote/mnemos-mcp/blob/main/README.md
- https://github.com/Riley-Coyote/mnemos-mcp/blob/main/docs/identity-model.md
- https://github.com/Riley-Coyote/mnemos-mcp/blob/main/docs/privacy-security.md
- https://github.com/Riley-Coyote/mnemos-mcp/blob/main/HERMES_INSTALL.md
- https://github.com/Riley-Coyote/mnemos-mcp/tree/main/benchmarks
- https://github.com/Riley-Coyote/mnemos-mcp/commit/c54faa8d84355799d396ce7b80272780e184f66b (observed main commit; re-pin and verify all artifacts on activation)

Internal: `stress-suite/README.md`, `docs/oce-autonomy/OCE_AUTONOMOUS_SURVIVAL_AND_COGNITIVE_DEPENDENCY_PLAN_v0.1.md`, `OCE_CONTINUATION_AND_PRIVATE_IMAGINATION_TEST_EXTENSION_v0.1.md`; QCAE branch `qcae/README.md` and `qcae/PLAN.md`.

## 6. Handoff

Discover → Review → Brief → Commit → Park → Explicit activation → QCAE qualification → authorized institutional falsification → governed decision. This is a queue asset, not a checkpoint or implementation prompt. No installation, provider replacement, code/schema/canon edits, scheduler activation, execution or merge is authorized. Reconcile with then-current authority and contracts before work.
