# Verification schedule and operator authorization requirements

**Planning only.** Every figure in §1 was measured on the frozen tree at
`fd4f3ed865d4ebb73d52120a18003b2412ee54d7` or quoted from a retained artifact named
beside it.

---

## 1. Measured prerequisites (measured, not assumed)

| Prerequisite | State | Measured how |
| --- | --- | --- |
| Quality plane of record | present, healthy boundary closed | `I16-06b/health` 9/9 by the independent R6 controls at the tip; quality subtree 465 passed; eight governance surfaces 399 passed |
| Canonical universe | 5,954 nodes, digest `570a2bd3…` | anchored run `b7-health-closure-r1`, `ANCHORED_COMPLETE`/`GREEN`, 5,943 passed, 0 failed |
| Publication manifest | 81 admitted paths | `quality/scope.py`, admission test green |
| Admitted generations | **empty** | `ADMITTED_GENERATION_DIGESTS` |
| Provider authorization | **none recorded** | R6 operator requirements, row O2 |
| Rate / storage budget | **none signed** | row O3 |
| Real PIT evidence | **none acquired** | row O4 |
| Unit methodology per sensor | **not approved**; unit clarity `NOT_RECORDED` 35/35 | R6 feasibility inventory §4 |
| Provider adapters | 17 readiness rows, BTC-dominant | `bloc_03/FINAL_ADAPTER_READINESS_MATRIX.csv` |
| ETH coverage | 1 instrument, 1 sensor, from 2024-06 | R6 feasibility inventory §3 |
| SOL / XRP coverage | `NO_EVIDENCE` on every provider and sensor | R6 feasibility inventory §1 |

The order in `09_…` §4 follows from this table, not from the checkpoint numbers:
five of the twelve rows are absent by construction, and no engineering action can
supply them.

---

## 2. Dependency graph

```
I01 ──► I02 ──► I03 ──► I06 ──────────────┬──► I15 ──► I17 ──► I18 ──► I19 ──► I20 ──► I21
              │                          │                    ▲        ▲        ▲
              ├──► I04 ──────────────────┤                    │        │        │
              ├──► I05 ──────────────────┤        (I18 quorum over I17 cells; I19 chain; I20 readiness)
              └──► I22 ──────────────────┤
                                          ├──► I16 ─────────────┘
              I07 … I14 (eight, independent) ──────► I23
                                          I01–I22 ──────────────► I24 ──► I25
```

Edges that are *data* dependencies, not file dependencies, and therefore cannot be
parallelised: `I17 → I18`, `I18 → I19`, `I19 → I20`, `I20 → I21`.

---

## 3. Parallel lanes

| Lane | Checkpoints | Concurrency | Tier |
| --- | --- | --- | --- |
| **A — planning and PIT universe** | `I01`, `I02`, `I03` | serial, must precede everything | A build / B for a real universe |
| **B — resource and durability** | `I04`, `I05`, `I06`, `I22` | `I06` after `I03`; `I04`/`I05`/`I22` independent of each other | A build / B for live behaviour |
| **C — provider policies** | `I07`–`I14` | eight independent files, fully parallel, no cross-imports | A build / B to execute |
| **D — historical integrity and coverage** | `I15`–`I18` | parallel once `I06` exists | A build |
| **E — validation and readiness** | `I19`, `I20`, `I21` | strictly serial, after `I17`/`I18` | A build / D to trust |
| **F — safeguards and acceptance** | `I23`, `I24`, `I25` | `I23` runs throughout; `I24`/`I25` last | A build / E to accept |

Lanes A–D can be worked by four agents in parallel with no shared file once the
`I01` schemas are merged. Lane E is the real-data wall and cannot start before
`I17` lands. `I18` belongs to lane D as a mechanism and to lane E as a trust claim:
its quorum over resolved source roots is only meaningful once `I17` cells exist, so
it is written in parallel and trusted serially.

---

## 4. Verification schedule per checkpoint

The rule this project has already learned: a green exit code says nothing about
whether a control was exercised. Each checkpoint therefore verifies with its oracle
**and** with the oracle's discriminator injected.

| Checkpoint | Verification | Discriminator must fail |
| --- | --- | --- |
| `I01` | schema round-trip on two plan versions; version field immutable | mutating a published plan in place passes |
| `I02` | universe clipping to a PIT date; delisted instrument absent | clipping to the *current* universe passes |
| `I03` | key set identical across two processes and two `PYTHONHASHSEED`s | dict/set iteration reaches the key |
| `I04` | limiter shared across workers for one provider | per-worker limiter passes |
| `I05` | forecast moves when pilot actuals change | constant forecast passes |
| `I06` | kill between manifest and checkpoint; resume does not skip | checkpoint advanced before manifest durable |
| `I07`–`I14` | policy object refuses an unlisted sensor/instrument; no network symbol in code | a default-allow policy passes |
| `I15` | gap produces a typed ticket, never a filled row | unknown coerced to `MISSING` passes |
| `I16` | superseded blob retained; revision registry append-only | in-place overwrite passes |
| `I17` | cell matrix with `NOT_ACQUIRED`/`PARTIAL`/`COMPLETE` distinct | always-empty matrix passes |
| `I18` | quorum over resolved source roots; aggregator collapses to its venue | counting `provider_id` labels passes |
| `I19` | a failing cell blocks the chain row; quality deferred to the end fails the run | deferring quality checks to the end passes |
| `I20` | readiness differs per window; gap not carried forward | one cached global boolean passes |
| `I21` | report quotes per-axis quality states, not only the summary | reporting only `HEALTHY` passes |
| `I22` | pressure rule applied before writing | applied after writing passes |
| `I23` | crash at each state transition; two deterministic runs byte-equal | one path skipping the checksum/size gate passes |
| `I24` | pilot packet reports all four counting units side by side | a packet quoting `row_count` as coverage passes |
| `I25` | Gates A–J decided individually with evidence links | one aggregate "green" passes |

**Canonical policy.** Source or test changes require one anchored canonical run
(3,600-second partition budget, independent anchor, persistent process, artifacts
retained outside the worktree, SHA-256 inventory). Documentation-only changes do
not. Targeted suites (`quality`, the eight governance surfaces) run at every commit.

---

## 5. Exact operator authorization requirements

Engineering cannot grant any row. Each is a decision with a named scope.

| # | Decision | Scope it unlocks | Tier |
| --- | --- | --- | --- |
| `O1` | offline Bloc 7 implementation | the 25 checkpoints, synthetic fixtures only | A |
| `O2` | provider authorization and terms acceptance | a named endpoint set; nothing else | B |
| `O3` | rate and storage budget on the operator's machine | sustained acquisition within stated limits | B |
| `O4` | real PIT lifecycle evidence | a real universe snapshot | B |
| `O5` | real generation admission | real T1 admission | C |
| `O6` | approved unit methodology per sensor | normalized-unit semantics | C |
| `O7` | replay admission of a real generation | strict historical claims | D |
| `O8` | custody authorization for raw evidence | retained raw and superseded bytes | D |
| `O9` | pilot acceptance, then full sweep | `I24`, then the §15 sweep | E, F |
| `O10` | universe decision on SOL / XRP and on the pilot's ETH breadth | named assets, without inventing coverage | operator |

Two are most often assumed and least often granted: `O5` (an empty admission set is
the correct posture, not a switch) and `O10` (asset priority is not admission).

---

## 6. What must be true before the first live request

1. `O1` recorded, and `I01`–`I17`, `I22`, `I23` merged with their discriminators
   demonstrated.
2. `O2` and `O3` recorded in writing, naming endpoints, rates and disk limits.
3. The counting-unit contract implemented at `I15`–`I17` — otherwise the first
   acquisition already produces numbers that cannot be used.
4. A capability probe (`10_…` §4) authorized for whichever asset is asked for
   beyond BTC.
5. No admission, no readiness claim, no manifest activation in the same step.

Until then the machine may be built and must not be switched on.
