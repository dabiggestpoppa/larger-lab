# Bounded pilot acceptance oracles (controls only)

**Prepared, not implemented. No backfill system was written. No pilot data was
acquired.**

Machine-readable registry: `results/03_pilot_oracles.json` (14 oracles, 7/7
structural audit). Reproduce with `probes/r6_pilot_oracles.py`.

Frozen references: `bloc_07/06` §2 (B7-T01…T25), §3 (adversarial scenarios), §8
(Gates A–J); `bloc_07/07` §15 (pilot gate); `bloc_07/05` §2/§7; `bloc_07/01` §4/§8/
§11; `bloc_04` §3; `bloc_05/05` §2; `bloc_06/02`.

---

## 1. Why a discriminator is mandatory

An oracle that only checks *something happened* is a smoke test. Each control below
carries a **discriminator**: a specific plausible defect that MUST make it fail.
If an implementation can pass while containing that defect, the control is
worthless and the audit refuses it (`discriminators_state_what_must_fail`).

Each also carries a **false-pass guard**: the way a green run can be produced
without doing the work (memoization, self-hashing, silent serialization, an
always-empty matrix). These are the failure modes that have already burned this
project once — a fixture labelled VERIFIED, and a self-recorded anchor.

## 2. The fourteen controls

| Oracle | Requirement | Discriminator (must fail) |
| --- | --- | --- |
| `R6-O01` | deterministic shard identities | a set/dict-iteration dependency in the key |
| `R6-O02` | safe resume | checkpoint advanced before the manifest is durable |
| `R6-O03` | idempotent processing | counting rows instead of distinct identities |
| `R6-O04` | crash recovery | size/checksum gate skipped on one path |
| `R6-O05` | rate-limit enforcement | limiter per worker instead of per provider |
| `R6-O06` | storage and disk limits | pressure rule applied after writing |
| `R6-O07` | PIT instrument universe | clipping to the CURRENT universe |
| `R6-O08` | explicit ragged coverage | coercing unknown to MISSING |
| `R6-O09` | non-destructive revisions | overwriting the blob in place |
| `R6-O10` | T0 integrity | treating "no checksum declared" as verified |
| `R6-O11` | incremental normalization | deferring all quality checks to the end |
| `R6-O12` | independence-aware quality | counting distinct `provider_id` labels |
| `R6-O13` | event-window coverage | carrying the last observation across a gap |
| `R6-O14` | research readiness | returning one cached global readiness value |

## 3. Three controls that are already grounded in measured evidence

Most oracles are derived from frozen text. Three are sharper because this project
has already measured the defect they discriminate:

- **`R6-O03` (idempotence).** `R6-C01` measured on the accepted Bloc 6 pass that
  the same row presented twice yields `row_count = 2` with one distinct
  observation (`04_COUNTING_UNIT.md` measurements in `results/04_counting_unit.json`).
  An oracle written on row counts would therefore pass a system that double-counts.
  This oracle is stated on identity sets for that reason.
- **`R6-O10` (T0 integrity).** A checksum computed over the file you just
  downloaded always matches. The control requires the expected digest to originate
  outside the payload — the same distinction the R5 record had to make between a
  self-recorded anchor and an external one.
- **`R6-O12` (independence).** Coinalyze re-publishes Binance and Bybit; the role
  matrix classifies it `CORROBORATOR`. A quorum implementation that counts labels
  would report three sources where there is one.

## 4. What a grader should require

For each oracle, an implementation submission must supply:

1. the fixture it used, checked in and small;
2. the observed value of the `observable` field;
3. a run of the same test with the `discriminator` injected, showing failure;
4. a statement of what the `false_pass_guard` was and how it was satisfied.

Submission 3 is the one that separates acceptance from demonstration. Without it,
the grader has only seen that the code runs.

## 5. Deliberate omissions

- No oracle asserts anything requiring provider access; all fourteen are
  `authorization_scope = A_offline_synthetic`, because a pilot oracle that needs a
  live endpoint cannot be run in CI and would license acquisition by accident.
- Storage *forecast accuracy* (`R6-O06`) can only be scored after a real pilot, so
  the oracle tests the mechanism (does the estimate move with pilot actuals), and
  the accuracy judgement is left to tier E.
- No exit-code oracle is included: this project has already learned that
  `pytest` returning 0 says nothing about whether a control was exercised.
