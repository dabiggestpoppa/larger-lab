# Bloc 6 rolling independent mechanism verification — progress

**Mission:** `SENSOR-B5-QUALIFICATION-FINAL-B6-VERIFICATION-R1`
**Label:** `SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT`
**Target:** `B6_ROLLING_INDEPENDENT_MECHANISM_VERIFICATION_PROGRESS`
**Bloc 6 plan:** `d614c8960d7aa9ec5f5f4299dab1c20ff689f54a`
**Frozen books read:** `bloc_06/01`–`bloc_06/07` (3,507 lines) and
`B6_CHECKPOINT_DEPENDENCY_GRAPH.json`

---

## 0. Measured result

| Measure | Value |
|---|---|
| Bloc 6 implementation branch `agent/crypto-sensor-fabric-b6-master-r1` | **does not exist** locally or on origin |
| Candidate compared against | **none** — no claim of agreement is made |
| Independent controls executed | **45 / 45 PASS**, exit 0 |
| Checkpoints covered by controls | I01, I02, I03, I04, I05, I06, I07, I08 |
| Checkpoints with prepared-only criteria | I09–I19 (see `docs/LATER_CONTROLS.md`) |
| Canonical bundle reconciliation | **11 / 11 PASS**, read-only, no re-run |
| Production code touched | none |
| Provider admitted / required | none (synthetic fixtures only) |
| Network used | none |

## 1. What this oracle is

An **independent reference implementation** of the frozen Bloc 6 mechanisms,
written from the books alone. It imports no production module, uses no Agent 1
test helper, requires no admitted provider and makes no network call. Its purpose
is to state executably what the contract says, so that when a candidate appears
it can be compared against something built without seeing it.

| File | Role |
|---|---|
| `oracle/model.py` | frozen vocabulary, scope key, versions, canonical serialisation |
| `oracle/mechanisms.py` | I02 freshness, I03 layers, I05 collapse, I06 comparability, I07 quorum, I08 disagreement |
| `oracle/health.py` | I04 provider / feed / observation / canonical-sensor separation |
| `oracle/fixtures.py` | independently constructed synthetic fixtures (fictional venues) |
| `oracle/checks.py` | the 45 controls |
| `oracle/run_oracle.py` | executes the controls, writes `results/oracle_results.json` |
| `oracle/verify_candidate.py` | adapter for a published implementation (currently reports absence, exit 3) |
| `oracle/reconcile_bundle.py` | read-only reconciliation of the published canonical bundle |

## 2. What the controls actually establish

Each is a mechanism claim on synthetic inputs, not a statement about real data:

* **I01 (6)** — the vocabularies are complete (13 missingness states, 5 layers,
  4 comparability classes, 5 modes); a blank scope field or a missing version is
  unrepresentable; equal content serialises to identical bytes; `VALID_ZERO` is
  reachable only on declared measured-zero semantics.
* **I02 (5)** — freshness is cadence-relative (trade vs funding vs monthly
  archive); pre-listing is `NOT_EXPECTED`, never `MISSING`; no cadence means
  `UNKNOWN_CADENCE`.
* **I03 (6)** — a declared measured zero is not a gap; confirmed-empty is not a
  gap; silent absence is G1; no heartbeat is G0; pre-archive as-of is
  `HISTORY_UNAVAILABLE`; zero-fill, forward-fill, interpolation and venue
  relabelling are **refused**, archive backfill is allowed.
* **I04 (5)** — provider down with independent coverage left leaves the sensor
  healthy; one remaining source is `DEGRADED`; a feed never reports healthier
  than its provider; a failing observation does not quarantine the provider's
  other sensors; U0 and U1 scopes stay distinct.
* **I05 (7)** — 3 raw / 2 independent; aggregator does not inflate and does not
  merge; mirror adds nothing; two feeds from one venue are one unit; unknown
  lineage is reported and yields `RX_DEPENDENCY_AMBIGUOUS` under a strict policy.
* **I06 (4)** — the four comparability classes gate the three claims exactly as
  the book states; funding at different intervals is comparable only with frozen
  interval semantics; top-N depth ≠ fixed-bps depth; comparability is a filter,
  not a score.
* **I07 (7)** — U0 met by two independent first-party venues; an aggregator
  cannot stand in for the second; reduced quorum is `DEGRADED_PARTIAL`; U2
  single-source is `RESEARCH_ONLY` and labelled; a stale source is excluded while
  its evidence is retained; a policy without stated floors is refused; modes are
  inherited in **both** directions.
* **I08 (5)** — plausible venue dispersion is `HIGH_ECONOMIC_HETEROGENEITY` with
  the outlier **kept**; a 100× break is `SUSPECT_DATA_DIVERGENCE` with a typed
  quarantine; a `NOT_COMPARABLE` source yields `SEMANTIC_MISMATCH`; one source is
  `INSUFFICIENT_COMPARABLE_SOURCES`; three votes from one upstream do not outvote
  one independent venue.

## 3. Section 8 — canonical reconciliation without a duplicate run

`oracle/reconcile_bundle.py` reads the published bundle's **own bytes** and
verifies: `PACKAGE.sha256` (7 files), the canonical `artifact_hashes` table, the
tested commit (`12298a61…`) with clean before/after and no untracked additions,
5,384 passed / 0 failed / 0 errored / 11 skipped with 0 missing and 0 extra,
collection count 5,395 with digest `e35d08c6…`, JUnit totals and a **bijection**
between JUnit node identities and the collected universe, partition membership
covering exactly that universe, 11 restoration paths verified, and an admission
state that still admits nothing (`UNIT_GATE` `OPEN`, replay binding `false`).

It executes no test, so it can neither green a red bundle nor redden a green one.

## 4. What is deliberately NOT claimed

* No candidate agreement. The branch is unpublished; `verify_candidate.py` exits
  **3** with `NO_IMPLEMENTATION_BRANCH_PUBLISHED`.
* No provider qualification, no methodology admission, no replay admission, no
  custody authorization, no manifest activation, no gate promotion.
* No gate is claimed "earned" on real data. Only mechanism-side gates
  (G2/G3/G7/G8/G9-mode/G10/G12) are exercisable here; G1/G4/G5/G6/G11 need
  checkpoints or dependencies this pass does not have.
* I09–I19 are **prepared as criteria**, not measured. A list of criteria is not a
  result.

## 5. Running it

```bash
cd evidence/bloc_06/b6_rolling_verification_r1
python oracle/run_oracle.py            # 45/45, writes results/oracle_results.json
python oracle/verify_candidate.py      # exit 3: no branch published
python oracle/reconcile_bundle.py \
  --bundle <repo>/quant-lab/.../evidence/bloc_05/b5_final_canonical_r1
```

When Agent 1 publishes `agent/crypto-sensor-fabric-b6-master-r1`, run:

```bash
python oracle/verify_candidate.py --repo <worktree> --tip <sha>
```

The fixtures and expectations are fixed now. **They must not be edited to fit the
implementation** — that would destroy the only property that makes this an
independent check.
