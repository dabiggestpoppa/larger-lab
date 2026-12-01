# 00 — Acceptance summary

**Mission:** `SENSOR-B6-MATERIAL-FINDINGS-CLOSURE-R3`
**Label:** SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT
**Disposition requested:** `B6_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE`
**Disposition reported:** **WITHHELD — `BLOCKED_ON_UNPUBLISHED_REPAIR_CANDIDATE`**

| Lane item | State |
| --- | --- |
| Task 1 — governance acceptance | **ACCEPTED** (31 checks, 1 limitation) |
| Task 2 — six material repairs | **NOT_MEASURED** — no repair candidate is published; all six still fail at the latest publication |
| Task 3 — final canonical reconciliation | **NOT_MEASURED** — no final bundle exists |
| Task 4 — bounded implementation acceptance | **NOT GRANTED** |

Nothing here grants real-data authority, activates a manifest, admits a
methodology or authority record, modifies production, merges, or advances Bloc 7.
Bloc 5 is frozen; `c9a914702` remains the scoped qualification authority.

## 1. Pins

| Role | Commit |
| --- | --- |
| Authoritative starting audit | `9f6544822e481212a4e0cf46809874818cd97239` |
| Governance-tested candidate | `1324c8514b69d8db09c7d3c32da70e099ea3ac4e` |
| Latest production publication | `f937a7e4ea2eaf87fe2f20874024ea06bdd24ad6` |
| Reference oracle / scoped authority | `c9a91470232f3a44c9497da06bd982a1225bce15` |
| Bloc 5 canonical base | `15dbd38a00020ccfa0423bfe515650b42d350860` |

The starting audit is a **sibling lane**, not an ancestor: it and the production
branch share merge-base `bc53ada80`. The publication is the amendment's child and
adds only `BLOC_06_VALIDATION.md`.

## 2. What was verified

### Governance — ACCEPTED

- The anchored run at `1324c8514` reconciles exactly from retained bytes:
  **5,787 collected = 5,787 executed**, **5,776 passed**, **0 failed**, **0
  errored**, **11 skipped**, **0 missing/extra/duplicates**, digest `02046d97…`
  recomputed, partition intent equal to the executed set, restoration verified
  over 11 guarded paths. 598 of 599 guard entries match the publication tree.
- The amendment changes 14 files, exactly one under `src/` (`quality/scope.py`),
  and its grant is **62 exact paths** equal, as a set, to the paths git measures
  as added since the Bloc 5 base. No prefix, no glob, no decision logic, no
  suppression; the approval manifest remains empty.
- The seven amended governance surfaces plus the new admission controls pass
  **361/361** in a clean checkout of the publication.

Two governance limitations are carried, not waived:

1. the **original JUnit was not retained**, so its declared digest, size and case
   count cannot be recomputed and the JUnit-versus-stream cross-check cannot be
   performed;
2. the published `BLOC_06_VALIDATION.md` is **not the byte sequence measured
   during the run** (it did not exist at the run commit and was an untracked
   draft when the guard baseline was taken), and it undercounts the grant (61
   stated, 62 measured).

### Repairs — NOT MEASURED

No repair commit exists on any remote head, PR ref, local branch or unreachable
object; `f937a7e4e` changes no source, test or configuration byte relative to the
governance-tested candidate. Re-running the preserved R2 counterexamples against
a clean checkout of `f937a7e4e` (100 controls, no group errored) leaves **all six
material findings open**:

| Control | Observation at the latest publication |
| --- | --- |
| `I16-03` | foreign `generation_id` accepted and reported `T1_GENERATION_VERIFIED` |
| `I16-04` | admission still `admitted: bool = True`, bound to nothing |
| `I11-02` | quarantined replay/time/identity/semantic still PASS their gates |
| `I09-03` | `NOT_COMPARABLE` observation still inside `eligible_source_ids` |
| `I04-03` | a `PROVIDER_DOWN` provider still yields a `HEALTHY` feed |
| `I13-08` | a healthy fallback still forces `DEGRADED_REDUNDANT` |

The adjacent positives (I16-01/02, I09-01/02/04, I11-01/03/04/05, I04-01/02/04,
I13-01…07) all pass, so the harness is not broken: it reproduces the R2 profile
exactly. The three adjacent bounded-debt items (`I07-01`, `I07-04`, `I19-01`) are
also still open.

### Final canonical — NOT MEASURED

The only anchored bundle is the governance run at the unrepaired candidate. A
repair changes the universe, so that green cannot be transferred. The reconciler
is committed ready to run (`probes/probe_canonical_final.py`).

## 3. Why acceptance is withheld

The mission's own condition is explicit: grant only when the **actual repaired
candidate** satisfies the targeted controls and the anchored canonical
verification. Neither input exists. Granting on `f937a7e4e` would certify a tree
in which all six blocking findings are demonstrably still present, which is
precisely the failure this mission exists to prevent.

## 4. What grants it

1. Publish the six repairs on a named branch, with the per-repair commit ids.
2. Re-run `probes/probe_repairs.py`: the six material rows must read `AGREE` and
   the adjacent positives must stay `AGREE`, with the `I16-04` interface adapted
   to the new authority object rather than a boolean.
3. Publish the final full-regression bundle and reconcile it with
   `probes/probe_canonical_final.py`: zero failures, zero missing/extra,
   verified restoration, and JUnit retained.

When those three hold, the disposition can be granted without reinterpreting a
single expectation.

## 5. Findings by category

| Category | Findings |
| --- | --- |
| Open implementation defect | **six**, all blocking-gate items, all unrepaired at the latest publication |
| Bounded debt | `I07-01` ambiguity label beside a met quorum; `I07-04` no single-source research-only rule; `I05-02` mirror labelled as distinct feed; `I08-02/03` diagnostic precedence; `I19-01` whitespace identity; `I02-01/02` freshness band placement; `I02-04` frozen-text `UNKNOWN_CADENCE` |
| Governance / evidence | JUnit not retained; validation report byte drift after the run; grant miscounted in the report (61 vs 62; earlier 74 also wrong) |
| Packaging consequence | the exact-file grant is closed at the checkpoint, so any audit evidence or tooling added later under the governed roots requires a re-pin before a canonical run can be green |
| Real-data dependency | unchanged from `c9a914702`: 0 admitted fields, 0 signed authorities, two replay-bindable record kinds, unresolved positioning denominator, blocked USD/stablecoin conversion |

## 6. Contents

- `01_GOVERNANCE_CLOSURE.md` — Task 1, with the exact reconciliation and limits.
- `02_MATERIAL_REPAIRS.md` — Task 2, preserved counterexamples and their state.
- `03_CANONICAL_RECONCILIATION.md` — Task 3, method and acceptance condition.
- `04_REAL_DATA_DEPENDENCIES.md` — the inherited scoped authority, unchanged.
- `05_LIMITATIONS.md` — what this package does not establish.
- `probes/` — governance, repair-reattack and canonical reconcilers, plus the
  unmodified R2 counterexample modules (hashes identical to the originals).
- `results/` — the raw JSON each probe wrote.
