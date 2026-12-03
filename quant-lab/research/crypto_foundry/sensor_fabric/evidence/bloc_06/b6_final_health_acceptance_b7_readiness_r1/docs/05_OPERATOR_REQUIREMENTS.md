# Counting units and the operator requirements

---

## 1. The duplicate-counting limitation, measured

The accepted I16 implementation records that duplicate input rows are counted
twice. `probes/probe_counting_unit.py` measures it at the repaired interface
rather than quoting the note (`results/04_counting_unit.json`): one real
generation is published and verified, then the batch pass is run over the same
member once, twice and four times.

| Input | `row_count` | `replay_eligible_count` | distinct `t1_record_id` |
| --- | --- | --- | --- |
| the member once | 1 | 1 | 1 |
| the member twice | 2 | 2 | **1** |
| the member four times | 4 | 4 | **1** |

So `row_count`, `len(assessments)` and `replay_eligible_count` are properties of
the **call**, not of the market. Four copies of one observation look like four
observations and like four eligible rows.

**Bloc 6 is not reopened.** That behaviour is documented, it is coherent for a
quality pass (every input row does get an assessment), and this record asks for no
change to it. The risk is entirely downstream: a historical consumer that derives
coverage, completeness or quorum from these numbers can be inflated by an
ingestion bug.

## 2. The counting unit a Bloc 7 consumer must use

| Unit | Definition | Never |
| --- | --- | --- |
| **acquired records** | distinct committed T0 evidence blobs / acquisition records, keyed by hard content identity | HTTP responses, pages, retries, request count |
| **unique observations** | distinct `t1_record_id` after lineage; the same record twice is one | `len(assessments)`, `row_count`, `replay_eligible_count` |
| **coverage windows** | distinct `(sensor_family, instrument, granularity, window_start, window_end)` cells holding ≥1 valid observation; a cell is covered or not | a sum of rows; the same window counted once per provider |
| **independent sources** | distinct provider roots **after dependency resolution** — an aggregator that re-publishes a venue *is* that venue | distinct `provider_id` labels, venues, or rows |

Frozen basis: `bloc_07/06` B7-T17 ("hard-ID duplicates are not doubled in T1"),
B7-T19 (independence-aware coverage), B7-T25 (ragged coverage); `bloc_04` §2/§3;
`bloc_05/05` §2; `bloc_06/02`.

### Consumer rules

1. Coverage and completeness are ratios of **covered window cells**, never of rows.
2. Independent quorum is a **maximum over resolved source roots**, never a sum over
   rows, providers or venues.
3. A strict replay count is derived from **distinct `t1_record_id`** values.
4. De-duplication happens at the identity boundary (hard ID / `t1_record_id`) and
   never by silently dropping rows inside a quality pass.

### Forbidden inferences

- `row_count` as an evidence count.
- `replay_eligible_count` as a coverage measure.
- `len(assessments)` as a unique-observation count.
- Two provider labels over one underlying source as two independent sources.

These four rules are what make `R6-O03`, `R6-O08`, `R6-O12` and `R6-O14` checkable
rather than aspirational: each of those oracles can be failed by violating one of
them.

---

## 3. What only the operator can authorise

Engineering cannot supply any of the following, and their absence is **not an
implementation defect**:

| Requirement | Current state | Who |
| --- | --- | --- |
| Real generation admission (`ADMITTED_GENERATION_DIGESTS`) | empty by construction | operator |
| Provider authorization and terms acceptance | none recorded | operator |
| Rate and storage budgets on the operator's machine | none signed | operator |
| Real PIT evidence | not acquired | operator |
| Approved unit methodology per sensor | not approved | operator |
| Replay admission of a real generation | none | operator |
| Custody authorization for retained raw evidence | none | operator |
| Universe decision on SOL / XRP as research priorities | proposed only | operator |
| Relaxation of the pilot's "BTC + ETH + one alt" breadth, given ETH's single instrument | not decided | operator |

## 4. What this record does not decide

- It does not admit a generation, authorise a provider, approve a methodology,
  activate a replay path or touch custody.
- It does not select SOL or XRP as universe members.
- It does not relax the pilot gate; it observes that current evidence cannot meet
  its ETH breadth and leaves the choice to the operator.
- It does not change Bloc 6's row-count semantics.
