# Counting-unit contract for Bloc 7 consumers

**Adopted. This document does not reopen Bloc 6 row-count semantics.**

Measured basis: independent R6 probe `r6_counting_unit` (`R6-C01`, `R6-C02`), run at
the repaired interface; results `04_counting_unit.json` in the R6 package.

---

## 1. The measurement

One real generation is published and verified, then the batch pass is run over the
same member once, twice and four times.

| Input | `row_count` | `replay_eligible_count` | `len(assessments)` | distinct `t1_record_id` |
| --- | --- | --- | --- | --- |
| the member once | 1 | 1 | 1 | 1 |
| the member twice | 2 | 2 | 2 | **1** |
| the member four times | 4 | 4 | 4 | **1** |

`R6-C01` CONFIRMED: duplicated input rows inflate `row_count` and
`replay_eligible_count`. `R6-C02` CONFIRMED: the same duplication leaves the
**distinct-observation count unchanged**, so an honest consumer can count without
any change to the pass.

Bloc 6 is not reopened. The batch pass counts the rows it is handed, which is
coherent for a quality pass — every input row does get an assessment, and that is
documented. The risk is entirely downstream: a historical consumer deriving
coverage, completeness or quorum from these numbers can be inflated by an ingestion
bug.

---

## 2. The four units a Bloc 7 consumer must use

| Unit | Definition | Never |
| --- | --- | --- |
| **acquired records** | distinct committed T0 evidence blobs and their acquisition records, keyed by hard content identity | HTTP responses, pages fetched, retries or request count |
| **unique observations** | distinct `t1_record_id` after lineage; the same record twice is one | `len(assessments)`, `row_count`, `replay_eligible_count` |
| **coverage windows** | distinct `(sensor_family, instrument, granularity, window_start, window_end)` cells holding ≥1 valid observation; a cell is covered or not | a sum of rows; the same window counted once per provider |
| **independent source roots** | distinct provider roots **after dependency resolution**; an aggregator that re-publishes a venue *is* that venue | distinct `provider_id` labels, venues or rows |

Frozen basis: `bloc_07/06` B7-T17 (hard-ID duplicates are not doubled in T1), B7-T19
(independence-aware coverage), B7-T25 (ragged coverage); `bloc_04` §2/§3;
`bloc_05/05` §2; `bloc_06/02`.

---

## 3. Consumer rules

1. Coverage and completeness are ratios of **covered window cells**, never of rows.
2. Independent quorum is a **maximum over resolved source roots**, never a sum over
   rows, providers or venues.
3. A strict replay count is derived from **distinct `t1_record_id`** values.
4. De-duplication happens at the identity boundary (hard ID / `t1_record_id`) and
   never by silently dropping rows inside a quality pass.

## 4. Forbidden inferences

- `row_count` as an evidence count.
- `replay_eligible_count` as a coverage measure.
- `len(assessments)` as a unique-observation count.
- Two provider labels over one underlying source as two independent sources.

---

## 5. Where the contract is enforced, checkpoint by checkpoint

| Checkpoint | Unit that must be used | Violation is caught by |
| --- | --- | --- |
| `B7-I03` shard planner | acquired records (content identity) | `R6-O01` deterministic keys, `R6-O03` idempotence |
| `B7-I07`–`I14` provider policies | acquired records, not request count | `R6-O03` |
| `B7-I15` gaps | coverage windows | `R6-O08` explicit ragged states |
| `B7-I16` revisions | acquired records (content identity) | `R6-O09` non-destructive revisions |
| `B7-I17` coverage matrix | distinct window cells | `R6-O08` |
| `B7-I18` redundancy / quorum | independent source roots | `R6-O12` independence-aware quality |
| `B7-I19` incremental chain | unique observations | `R6-O03`, `R6-O11` |
| `B7-I20` readiness | coverage windows + source roots | `R6-O13`, `R6-O14` |
| `B7-I21` phase checkpoints | all four units, stated per report | `R6-O14` (no single cached readiness value) |
| `B7-I24` pilot packet | all four units, reported side by side | the pilot grader |

Every one of `R6-O03`, `R6-O08`, `R6-O12` and `R6-O14` can be *failed on purpose* by
violating one rule above; that is what makes them discriminators rather than
aspirations.

---

## 6. Two consequences a plan must not paper over

- **Quorum cannot be bought with labels.** Coinalyze re-publishes Binance and Bybit
  and is classified `CORROBORATOR`; a quorum implementation that counts labels
  reports three sources where there is one.
- **Completeness cannot be bought with batches.** Re-running a batch over the same
  member four times produces four eligible rows and one observation. A coverage
  matrix fed by that number will claim four windows' worth of nothing.

No figure in this package quotes a row count as evidence, and the pilot packet
(`B7-I24`) must report the four units side by side rather than choose one.
