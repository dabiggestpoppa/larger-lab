# Later checkpoint controls — acceptance criteria, not results

**Label:** `SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT`

These are the exact controls this lane will execute for checkpoints I09–I19 as
published implementations appear. They are written now, against the frozen books,
so they cannot be shaped around a candidate later. **Nothing here is measured,
passed or claimed.**

Each entry states: the law (book reference), the fixture shape to build, the
assertion that decides PASS/FAIL, and the failure that would be a real finding.

---

## I09 — reconciliation eligibility without T2 economics
*Book:* `05`, G11; blob 6 is a control plane, never a T2 composite.
**Fixture:** two independent venues reconciling one sensor, plus a third whose
semantic class is `CORROBORATION_ONLY`.
**Assert:** the reconciliation result exposes eligibility states only; no
composite economic value is emitted; the corroboration-only source is visible but
not counted; every frozen state is reachable.
**Real finding:** any field whose value is an average/consensus of the venues'
values.

## I10 — scoped quarantine
*Book:* `03` s11; `01` s9.
**Fixture:** one source with a unit defect among four comparable sources.
**Assert:** the quarantine is scoped to `(provider, sensor, instrument, window)`;
the source's other sensors stay eligible; the quarantined evidence is still
readable; the reason is typed.
**Real finding:** a provider-wide or fabric-wide quarantine, or deletion of the
quarantined rows.

## I11 — non-compensatory quality gates
*Book:* `04` F13; `01` s13.
**Fixture:** a row with excellent scores on 11 dimensions and a PIT/integrity
failure on one.
**Assert:** the decision is `DATA_BLOCKED` (or the mode the policy names); no
weighted average rescues it; the failing dimension is named.
**Real finding:** any arithmetic that lets 11 good dimensions outvote one hard
failure.

## I12 — operating-mode monotonicity
*Book:* `04` F14; `01` s6.
**Fixture:** a sequence of quality states from FULL to RESEARCH_ONLY.
**Assert:** mode never improves without permission; a downgrade is explicit and
carries its reason; `DEGRADED_PARTIAL` is never re-read as `FULL`.
**Real finding:** a silent improvement after one good response.

## I13 — failover identity preservation
*Book:* `03` s12–s13; F9/F10/F11.
**Fixture:** preferred venue stale, fallback healthy, both BTC liquidation.
**Assert:** the decision names the replacement, the failed source and the mode
transition; `venue_id` of the selected data is **unchanged**; no granularity or
universe downgrade without explicit permission.
**Real finding:** fallback data relabelled with the failed venue's identity, or a
5m request satisfied by a 1d route.

## I14 — recovery hysteresis
*Book:* `03` s17–s18; F23.
**Fixture:** a source that fails, then succeeds once, then fails again.
**Assert:** it does not return to HEALTHY before `minimum_consecutive_successes`;
the state passes through RECOVERING; routing does not flap between decisions.
**Real finding:** DOWN→HEALTHY on a single success.

## I15 — policy and generation version binding
*Book:* `04` F22; `bloc_06/06`.
**Fixture:** two runs differing only in policy version, plus one differing in
generation id.
**Assert:** every decision object carries policy, dependency-graph, registry and
generation versions; a different policy version produces a different decision
digest; no decision is constructible without them.
**Real finding:** an unversioned decision, or a digest that ignores the policy
version.

## I18 — deterministic reporting
*Book:* `06`; L6 lane oracle.
**Fixture:** the same inputs rendered twice, and once with permuted input order.
**Assert:** byte-identical CSV/JSON output across the three runs; row order
canonicalised; no timestamps from a wall clock inside the hash.
**Real finding:** any byte difference between the two identical runs.

## I19 — offline adversarial and determinism suite
*Book:* `06`; L7 lane.
**Fixture:** the adversarial set built here plus property-based permutations.
**Assert:** every refusal names its cause; permuted inputs produce identical
digests; no network call is attempted; no credential is read.
**Real finding:** a refusal with no typed reason, or a network attempt.

---

## Not in this list on purpose

* **I16 / I21** — blocked from *acceptance* by the published graph (they assert
  facts about data that is not certified). They are not verification gaps in this
  lane; they are dependency states.
* **I17** — the live provider-health boundary is a boundary test; it needs a
  published boundary to point at, and asserting a boundary without one would be
  a claim about our own fixtures.
* **I20** — the full acceptance run is Agent 1's, at I19; this lane reconciles the
  published bundle (section 8) and does not launch a duplicate.

## Rule for executing any of these

Build the fixture independently. Do not import a candidate's test helper, do not
read its assertions first, and do not amend an expectation after seeing a result.
A faithful red result is the deliverable; a green one obtained by editing the
check is not.
