# QUEUED — Legal Data Hunter / Legal Evidence Acquisition

**Date:** 2026-12-01  
**Branch:** `agent/oce-research-mesh-v2`  
**Status:** QUEUED / RESEARCH BRIEF ONLY  
**Implementation authorized:** NO  
**Active OCE / Research Mesh build impact:** NONE  
**Activation:** explicit operator authorization.

## 1. Briefing

Legal Data Hunter (LDH) is a candidate domain-specific discovery and retrieval source for Research Mesh V2. Its website advertises more than 90 million legal records, 230+ jurisdictions and 2,521 official sources, covering legislation, judicial decisions and regulatory/official guidance. Its connection page reports a different corpus count; treat counts as dated vendor claims, not measured coverage. It exposes a REST API, remote MCP and open-source collection scripts. No authenticated requests or live quality benchmark were performed for this brief.

This is valuable because the current standalone Mesh already supports scholarly search (OpenAlex, arXiv, Semantic Scholar), while institutional research also needs non-scholarly authoritative evidence: statutes, regulations, judgments, amendments and regulatory guidance. LDH could improve discovery without making a search intermediary a legal authority.

```
LDH discovery -> official issuing authority -> rights-qualified raw evidence
-> canonical identity/version -> citation and claim analysis -> qualified dossier
```

LDH is a candidate retrieval intermediary, not the official publisher, legal counsel, evidence authority or policy engine.

## 2. Interface and architectural fit

Documented MCP endpoint: https://legaldatahunter.com/mcp
Documented REST search: POST https://legaldatahunter.com/v1/search

| Documented tool | Candidate function |
|---|---|
| discover_countries / discover_sources / get_filters | Preflight jurisdiction, source and temporal coverage; distinguish gaps from zero results. |
| search | Hybrid lexical/semantic search with namespace, jurisdiction, language, date and court filters. |
| get_document | Retrieve source-identified document and metadata. |
| resolve_reference | Resolve legal identifiers (e.g. ECLI, CELEX, articles and case numbers); ambiguity must remain explicit. |
| report_source_issue | External write action; exclude from read-only acquisition and require separate authorization. |

| Research Mesh book | Candidate fit |
|---|---|
| B1 Constitutional Contracts | Authority, rights, jurisdiction, missingness and temporal validity; no authority inferred from rankings. |
| B2 Acquisition Fabric | Registry entry, provider-neutral adapter, request/response lineage, source-native artifacts and explicit failure/coverage states. |
| B3 Canonicalization & Catalog | Issuing authority + jurisdiction + document ID + version; distinguish document identity from content hash and retrieval event. |
| B4 Retrieval | Scoped legal discovery, exact citation resolution and multilingual query parity. |
| B5 Claim & Citation Intelligence | Distinguish holdings, dicta, cited authority, guidance, binding versus persuasive sources and citation dependency; require exact supporting passages. |
| B6 Contradiction & Uncertainty | Distinguish amendment/repeal, overruling, jurisdiction conflict, uncertain status and translation error from substantive contradiction. |
| B7–B8 Dossiers / Orchestration | Hermes-operated legal/regulatory evidence dossiers through Mesh; no shadow database or direct promotion to OCE canon. |

Downstream research candidates: cross-jurisdiction market regulation and crypto/financial licensing, institutional policy and governance research, AI/data regulation, and legal change monitoring. Any eventual downstream use remains research context, not automated compliance clearance or execution authority.

## 3. Major gating issue: rights and confidentiality

Public-source links and AGPL-3.0 collector code do **not** make the hosted corpus or service unrestricted. The website terms dated 2026-08-11 limit free service eligibility to legal professionals and law students, restrict substantial persistent storage, database augmentation, bulk extraction, redistribution and model training absent separate permission, and permit reuse of free-tier query content for provider model/system development. Do not assume the Lab qualifies or that its institutional immutable-store design is compatible with the hosted free tier.

Before any authenticated use: verify eligibility, API/MCP terms, paid agreement/DPA, source-specific rights, allowed retention, query confidentiality, personal-data handling and deletion/correction obligations. Do not send proprietary research, privileged material, sensitive data or credentials. Do not persist disallowed content; if rights cannot support required evidence preservation, restrict the source to permitted discovery or reject it. Independently acquired official-source artifacts require their own rights assessment. AGPL obligations must be reviewed separately before incorporating or modifying collector code. No installation or account creation is authorized.

## 4. Lightweight activation plan

1. **Characterize:** pin API/MCP contract and dated source coverage; examine licensing, rights, credentials, costs and limits; compare official sources against vendor claims; select representative jurisdictions and document classes.
2. **Probe:** use an authorized read-only sandbox and public benchmark queries; measure exact citation resolution, official-link validity, full-text completeness, duplication, amendment/version handling, temporal coverage, multilingual retrieval, error/rate-limit behavior and known missing-source cases. Compare REST, MCP and direct authoritative retrieval. No empty-result-to-absence inference.
3. **Validate:** verify retrieved documents against issuing authorities, preserve permitted raw artifacts and receipts, test point-in-time queries and reproducible replay. Record publication, effective, amendment/repeal and retrieval times separately; unresolved authority or version remains unresolved. Measure value against existing Mesh acquisition rather than assume broader coverage means better evidence.
4. **Decide:** REJECT / WATCH / DISCOVERY_ONLY / candidate qualified acquisition source. If approved, draft a scoped B2-compatible provider plan, rights-state rules and downstream contract tests. No changes to the eight-book baseline or runtime without normal governance.

## 5. Source register (public documentation reviewed 2026-12-01)

- https://legaldatahunter.com/ — scope, corpus claims and source links.
- https://legaldatahunter.com/docs — API documentation.
- https://legaldatahunter.com/connect — MCP tools, parameters and discovery workflow.
- https://legaldatahunter.com/terms — free service restrictions and links to API/MCP terms and DPA.
- https://legaldatahunter.com/pricing/developers — developer plan lead; verify at activation.
- https://github.com/worldwidelaw/legal-sources — collector repository; inspect license and individual source terms before reuse.
- https://github.com/legaldatahunter/skills — agent skill lead; review, do not install automatically.

Internal references: `oce/research_mesh_v2/README.md`, `BOOK_02_ACQUISITION_FABRIC_PLAN_v0.1.md`, `BOOK_05_CLAIM_AND_CITATION_INTELLIGENCE_PLAN_v0.1.md`, and the Research Mesh V2 master plan in this directory.

## 6. Handoff

Discover -> review -> brief -> commit to research branch -> park -> explicit operator activation -> characterize/test -> governed promotion or rejection.

This post is a research queue asset, not a build directive or checkpoint. Future agents should retrieve this commit, reread current governing artifacts and reverify external claims. No provider integration, skills installation, schema modification, canonical evidence ingestion, paid subscription, external write, roadmap change or merge to active OCE is authorized.
