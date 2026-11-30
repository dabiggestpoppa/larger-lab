# 03 — Material findings

SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT

Every finding below was observed by executing the published candidate at
`6acccb765`. Each states the oracle expectation (where the frozen oracle has one), the
production observation, the diagnosis, and the disposition. No finding is inferred from
reading code alone; each is reproduced by the named control in `probe/`.

Disposition vocabulary:

- **REPAIR REQUIRED** — touches a blocking acceptance gate in `bloc_06/07 §11`.
- **BOUNDED DEBT** — real, visible, substantively safe; recorded for the Bloc 7 handoff.
- **INTERFACE-ADAPTATION** — the candidate has no interface on which the law can be
  exercised; not an implementation defect.
- **FROZEN-TEXT** — the frozen contract cannot express the oracle's state.

---

## R1 — `I16-03` foreign generation accepted and reported verified — REPAIR REQUIRED

**Oracle:** a T1 row bound to another generation is refused (`accepted: False`).

**Production:** a row carrying `generation_id="gen-foreign-9"` while
`versions.t1_generation="gen-synth-1"` is accepted, and the batch pass returns
`reason_codes: ["T1_GENERATION_VERIFIED"]`.

**Diagnosis:** `run_batch_quality_pass` writes the caller's `generation_id` into the
result and never compares it with `versions.t1_generation`. The verification reason code
is therefore emitted for a mismatch it did not check. The defect is a missing equality
assertion inside the batch pass, not a modelling gap: the version carrier is present and
readable on the same object.

**Impact:** a quality decision can be attributed to a generation the rows do not belong
to, which is the exact replay-attribution failure the strict-historical contract exists
to prevent. Blocking gate: *versioned/replayable quality decisions*.

---

## R2 — `I16-04` admission is a caller-supplied boolean — REPAIR REQUIRED

**Oracle:** admission is an authority (token or verified generation record).

**Production:** the batch pass takes `admitted: bool = True`. Nothing binds the flag to an
operator record; `admitted=True` on an unadmitted row is indistinguishable from a granted
admission.

**Diagnosis:** the parameter is a default-True boolean, so the safe path is opt-out rather
than opt-in. The pass does label its output `synthetic_generation`, which keeps the
reporting layer honest, but the gate itself asserts nothing. A caller can drive the strict
path with no authority behind it.

**Impact:** strict research eligibility can be claimed without authority. Blocking gate:
*PIT preservation* (the strict-historical path). Note the label requirement: this is a
missing binding, **not** evidence that an operator admitted anything — no admission has
been granted, and none is claimed.

---

## R3 — `I11-02` QUARANTINED states fall through four hard gates — REPAIR REQUIRED

**Oracle:** a `QUARANTINED` replay, time, identity or semantic dimension scores
`UNUSABLE` and fails its relevant gate.

**Production:** with each of those four dimensions set to `QUARANTINED`, all four gates
return `PASS`; only `integrity` fails (its gate does test `QUARANTINED`). The dimension
contributes `0.0` to the vector, and its gate records `PASS`.

**Diagnosis:** the PIT, identity and semantic gate functions test `BLOCKED` and the
unmeasured set, but not `QUARANTINED`. The quarantine state is a distinct member of
`QualityDimensionState` and is not in the tested set, so it takes the default branch and
passes. This is a predicate omission in the gate functions, not a definitional dispute:
the candidate's own integrity gate proves the intended treatment.

**Impact:** the non-compensatory guarantee is uneven across the six gates — a quarantined
axis can be averaged away by the other eleven dimensions. Blocking gate: *hard quality
gates are non-compensatory*.

---

## R4 — `I09-03` a NOT_COMPARABLE observation stays in the eligible set — REPAIR REQUIRED

**Oracle:** an incompatible observation leaves the eligible set; the state is
`SEMANTIC_MISMATCH` and numeric operations are withheld.

**Production:** `reconcile` filters only on the observation's declared
`exclusion_reason`. A `NOT_COMPARABLE` observation with no exclusion reason remains in
`eligible_source_ids` and the reconciliation state is `ALIGNED`. Numeric operations are
still withheld (`semantic_numeric_ops: []`) and `semantic_compatibility` correctly
reports `NOT_COMPARABLE`.

**Diagnosis:** the semantic class is carried to the consumer as metadata but is not an
input to the eligibility filter. Safety holds at the operation level (no composite is
produced), yet the *set* the T2 consumer reads contains a source the candidate itself
declares non-comparable.

**Impact:** a downstream consumer that trusts `eligible_source_ids` rather than the
operation enum would include an incompatible venue. Blocking gate: *semantic
comparability gating*. The narrow repair — filter on `semantic_class` as well as
`exclusion_reason` — does not change any positive control in this matrix.

---

## R5 — `I04-03` feed health ignores provider state — REPAIR REQUIRED

**Oracle:** a feed never reports healthier than its provider.

**Production:** `evaluate_feed_health` takes no provider-state argument. A provider
recorded `PROVIDER_DOWN` still yields a `HEALTHY` feed whenever access, schema, coverage
and freshness pass.

**Diagnosis:** the F1 layering relation is enforced upward (provider health consumes feed
evidence) but not downward (feed health cannot exceed provider health). The function's
signature has no provider input at all, so the law is not merely miscomputed — it is
outside the interface.

**Impact:** the lower layer can report better than the layer above it, which is the
direction that hides failures. Blocking gate: *provider/sensor health separation*. The
counterpart control `I04-02` (feed failure without provider-wide quarantine) passes: the
candidate does keep a failing feed from quarantining the whole provider.

---

## R6 — `I13-08` a healthy fallback is scored as degradation, and two mode producers exist — REPAIR REQUIRED

**Oracle:** a healthy configured fallback is redundancy; it is not earned by degradation.

**Production:** with the preferred source healthy and a configured fallback also healthy,
the route reports `DEGRADED_REDUNDANT` with reason `PARTIAL_COVERAGE`; the same set
without the fallback reaches `FULL`.

**Diagnosis:** the route treats the presence of any non-`PREFERRED` role as partial
coverage, so adding redundancy strictly lowers the reported mode. Separately,
`RoutingDecision` carries its own `mode` field beside the authoritative
`OperatingModeDecision` from I12 — two mode producers, with the routing one able to
differ from the authoritative decision.

**Impact:** deterministic degraded modes are inverted for the redundancy case, and the
"single authoritative mode" law from I12 is contradicted at the routing boundary.
Blocking gate: *deterministic degraded modes* (plus provider identity preservation, which
the routing layer otherwise satisfies: `I13-01..07` all pass).

---

## Bounded debt

### `I07-01` ambiguity coexists with a met quorum — BOUNDED DEBT

Counts agree with the oracle (raw 3 / eligible 3 / independent 2) and the mode is produced
once by I12, but the candidate labels the set `RX_DEPENDENCY_AMBIGUOUS` **while reporting
`quorum_met=True`**. In the oracle, `RX` is a quorum refusal. Here ambiguity is a reason
carried beside a met quorum. The full-mode assertion is re-tested at `I12-01` and passes
there, so the outcome is right and the label is weaker than the law.

### `I07-04` no single-source research-only rule — BOUNDED DEBT

A one-independent-source U2 set **meets** the quorum, and the candidate has no
single-source research-only rule and no `R1_SINGLE_SOURCE_RESEARCH_ONLY` label. The mode
still lands `RESEARCH_ONLY`, but through a failed gate, not through a source-count law. The
frozen distinction is not representable: a consumer cannot tell "research-only because the
claim is single-source descriptive" from "research-only because a gate failed".

### `I05-02` mirror relation labelled as a distinct feed — BOUNDED DEBT

A mirror pair is classified `SAME_VENUE_DIFFERENT_FEED` instead of `MIRROR_DEPENDENT`.
Both labels collapse the pair to one independent source, so independence counting is
unaffected (`independent_count <= eligible_count <= raw_count` held in every case), but
the pair relation itself is misnamed: the candidate infers the relation from provider
identity rather than from a declared relation.

### `I08-02` / `I08-03` diagnostic precedence — BOUNDED DEBT

- A 100× scale break with no unit contract and no supplied diagnostic is classed
  `HIGH_ECONOMIC_HETEROGENEITY` with `ECONOMIC_OUTLIER_KEEP`; the oracle expects
  `SUSPECT_DATA_DIVERGENCE` / `DATA_OUTLIER_QUARANTINE`. The outlier is never pooled —
  it stays visible and outside the strict set — but the "unit bug signature" is not
  recognizable from the numbers alone; it requires a supplied diagnostic or a unit flag,
  in which case the same case is correctly excluded as `UNIT_MISMATCH`.
- A `NOT_COMPARABLE` source is excluded and reported, but with two or more comparable
  sources surviving, the class is computed over the survivors (`MODERATE_EXPECTED`,
  `SEMANTIC_INSUFFICIENT`); `SEMANTIC_MISMATCH` is reserved for the case where no numeric
  set survives. Substantively safe; different class precedence.

The associated frozen law — three votes from one upstream cannot outvote one independent
venue — is enforced structurally: no vote function exists, and an outlier leaves the
strict set only with a diagnostic, never by peer count (`I08-05`).

### `I19-01` whitespace-only source identifier accepted — BOUNDED DEBT

`SourceCandidate.source_id` is `Field(min_length=1)`, which `"   "` satisfies.
`DecisionScope` rejects blank entries explicitly; source identifiers do not. A whitespace
identity is therefore a valid source key. Low impact (it cannot impersonate an existing
id), but it is an identity-hygiene gap in the same class the scope model already closes.

### `I02-01` / `I02-02` freshness band placement — BOUNDED DEBT, text ambiguous

- `I02-01`: the candidate folds declared lateness into the FRESH boundary, so an
  observation the oracle places in `LATE_WITHIN_TOLERANCE` (age 9 s, 5 s cadence + 10 s
  lateness) reports `FRESH`. `LATE_WITHIN_TOLERANCE` is reachable only once
  `stale_multiple × cadence` exceeds the FRESH boundary.
- `I02-02`: an 8-hour funding cadence at 8.5 h reports `LATE_WITHIN_TOLERANCE` where the
  oracle expects `STALE`, because the default stale multiple is 2× cadence.

Both readings are defensible against the frozen text, which does not fix band boundaries
for non-trade cadences. Recorded for the handoff rather than charged as a defect.

### `I02-04` `UNKNOWN_CADENCE` unreachable — FROZEN-TEXT

`ObservationExpectation.expected_cadence_seconds` is mandatory (an int), so a stream with
no expectation model cannot be represented: construction fails and `UNKNOWN_CADENCE`
cannot be produced by `assess_freshness`. The behaviour fails closed (no expectation → no
verdict), which is the right direction, but the frozen state is expressible in the oracle
and not in the candidate.

---

## Interface-adaptation gaps (not defects)

| id | law | why it cannot be exercised |
| --- | --- | --- |
| `I03-04` | a missing fetch heartbeat is a `G0_TRANSPORT` gap | `WindowEvidence` has no transport/heartbeat axis; G0 is reachable only through `ACCESS_BLOCKED`, so a silent fetch failure is indistinguishable from a projected one |
| `I06-03` | top-N and fixed-bps depth are not the same statistic | comparability is registry-declared per provider × family; no depth-shape axis exists, so the class must be declared, not derived |
| `I07-07` | modes are inherited: no silent upgrade or downgrade | there is no `transition_mode` and no downgrade-permission flag; inheritance is implemented as a ceiling enforced by `decide_operating_mode(inherited_from=…)` and re-tested at `I12-01` |
| `I08-05` | three votes from one upstream cannot outvote one venue | no vote function exists; the law is enforced structurally (see `I08-02`) |

None of these is counted as an implementation defect. Each is a narrower interface than
the oracle's model, and in each case the substitute mechanism was tested where it exists.

---

## Six positive controls worth stating explicitly

These are refusals that could easily have been missing, and are present:

1. `I09-05` — `T2Eligibility` raises `"DATA_BLOCKED cannot carry allowed operations: a
   blocked evidence set must not be silently usable downstream"`.
2. `I10` — `ZeroSemanticsError` on a forged measured zero; a provider-confirmed empty is
   not a measured zero.
3. `I10` — the healing vocabulary is closed; an unknown healing state is refused.
4. `I15` — a non-synthetic policy bundle raises `PolicyConfigError`.
5. `I19` — `ValidationError` on `UNKNOWN` used as a separator; unknown fields and unknown
   layers refused.
6. `CHAIN-02` — with one origin removed the mode is `DATA_BLOCKED` and `reconcile` refuses
   to materialise an eligible T2 window at all, rather than returning an empty one.
