# B6 R4 — hard gates and the other material repairs

SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT

## I11-02 — the exhaustive state × gate matrix

Six declared dimension states were driven through every axis a hard gate reads
(`results/03_targeted_controls_r4.json`, `I11-02`).

| Declared state | PIT (replay) | PIT (time) | IDENTITY_CONFIDENCE | SEMANTIC_CONFIDENCE | INTEGRITY | quality_status |
| --- | --- | --- | --- | --- | --- | --- |
| `VERIFIED` | PASS | PASS | PASS | PASS | PASS | HIGH |
| `ACCEPTABLE_WITH_FLAGS` | PASS | PASS | PASS | PASS | PASS | (policy-scored) |
| `PARTIAL` | PASS | PASS | PASS | PASS | **NOT_EVALUATED** | HIGH when everything else is perfect |
| `UNKNOWN` | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED | LOW |
| `BLOCKED` | FAIL | FAIL | FAIL | FAIL | FAIL | UNUSABLE |
| `QUARANTINED` | FAIL | FAIL | FAIL | FAIL | FAIL | UNUSABLE |

Required properties, all observed: `QUARANTINED` and `BLOCKED` never pass;
`UNKNOWN` stays explicitly unmeasured; `VERIFIED` and `ACCEPTABLE_WITH_FLAGS`
still pass; a failed gate is non-compensatory (`I11-03`: a high average plus one
`BLOCKED` integrity axis is `UNUSABLE`, blocking `INTEGRITY`).

## PARTIAL — what Agent 1's report leaves out

The repairing agent reports that `PARTIAL` passes the new classifier. That is
**true for the PIT, identity and semantic gates and false for the integrity gate**,
which admits only `VERIFIED` and `ACCEPTABLE_WITH_FLAGS` and returns
`NOT_EVALUATED` for `PARTIAL`. The blanket statement is imprecise.

The frozen text does not settle the question either way. `bloc_05/05 §10` lists
`PARTIAL` as a dimension state; `bloc_06/04 §5` says status follows the hard gates
and that `FULL` requires all hard gates to pass, without mapping `PARTIAL` to a gate
outcome. Passing it is therefore a **policy judgement**, disclosed as such by the
repair, not a discovered law — and no stricter law is invented here.

What `PARTIAL` still restricts, verified in the same rows:

* its coordinate is `0.5` in the vector, not `1.0`;
* the integrity axis cannot pass at all (`NOT_EVALUATED`, status capped at `LOW`
  for that row);
* a strict historical replay pass excludes it: `replay_quality=PARTIAL` is not in
  the replay-ready set, so the row is `data_blocked` with `REPLAY_NOT_ELIGIBLE`
  (`I16-05`).

Two consequences are recorded for the operator, not judged: with every other
dimension perfect a `PARTIAL` axis can still sit inside status `HIGH`; and a
`PARTIAL` PIT axis is exactly the case `bloc_06/04 §21.5` says must be
`DATA_BLOCKED` in strict replay and may be `RESEARCH_ONLY` in exploratory mode.
The distinction between "passes the gate classifier" and "is eligible for strict
canonical research" is the one that has to be kept.

## I09-03 — the eligible set is the observations' own statement

| Row | Attack | Observed | Verdict |
| --- | --- | --- | --- |
| `I09-03` | one `NOT_COMPARABLE` observation, caller declares no exclusion | eligible set is `["OBS-A"]`; `OBS-Z` excluded with `SEMANTIC_INSUFFICIENT`; state `SEMANTIC_MISMATCH`; no numeric operation; the exact-equivalent pair still gets `NOTIONAL_SUM` | `AGREE` |
| `I09-03b` | a caller flag removes a source | removed, and cannot re-add an incompatible one | `AGREE` |
| `I09-03c` | candidates labelled `INDEPENDENT_VENUES`, collapse reports ambiguity | `DEPENDENCY_AMBIGUOUS`, no allowed operations; the label does not override the collapse | `AGREE` |

## I04-03 — a feed is never healthier than its provider

| Row | Attack | Observed | Verdict |
| --- | --- | --- | --- |
| `I04-03` | provider recorded `PROVIDER_DOWN` at the assessment instant | feed `PROVIDER_DOWN` with `PROVIDER_UNAVAILABLE`; healthy provider → `HEALTHY`; no provider statement → `UNVERIFIED` (fail closed) | `AGREE` |
| `I04-03b` | another provider's outage attributed to this feed | `ValueError`, refused | `AGREE` |
| `I04-03c` | snapshot recorded after `as_of` | no provider axis applied; the feed stays `HEALTHY`; a later outage does not invalidate acquired evidence | `AGREE` |

## I13-08 — availability is not activation

| Row | Attack | Observed | Verdict |
| --- | --- | --- | --- |
| `I13-08` | healthy configured fallback beside the preferred source | `FULL` with `STANDBY_REDUNDANCY_AVAILABLE`; when the preferred source is absent the fallback is activated and the mode is `DEGRADED_REDUNDANT` with `PARTIAL_COVERAGE` | `AGREE` |
| `I13-08b` | authoritative I12 decision is `RESEARCH_ONLY`; same on the granularity-refusal path | routing mode `RESEARCH_ONLY`; the refusal path cannot state more than the authoritative ceiling | `AGREE` |

## Adjacent corrections and preserved ambiguity

| Row | Claim | Verdict |
| --- | --- | --- |
| `I07-01` | RX ambiguity is a quorum refusal (`quorum_met=False`, unmet `INDEPENDENCE_RESOLVABLE`) | `AGREE` |
| `I07-04` | a single independent source sets `single_source_research_only`, adds `R1_SINGLE_SOURCE_RESEARCH_ONLY`, and caps the mode at `RESEARCH_ONLY` with an explicit blocker | `AGREE` |
| `I19-01` | a whitespace-only identity is refused on `source_id`, `provider_id`, `venue_id` and `independence_group_id` | `AGREE` |
| `I19-02` | freshness bands | `OBSERVATION` |

`I19-02` records the freshness readings rather than resolving them:
`STALE` scores `0.25`, `LATE_WITHIN_TOLERANCE` `0.75`, `UNKNOWN_CADENCE` and
`NOT_EXPECTED` are unmeasured (`None`). The documented freshness-band ambiguity is
preserved; no repair claims to settle it and this acceptance does not invent the
missing reading.
