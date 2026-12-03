# B6 I16 final closure — publication and candidate

SENSOR-B6-I16-FINAL-ELIGIBILITY-CLOSURE-R5 · directive
`AUTHORIZE_B6_LOCALIZED_I16_BOUNDARY_CLOSURE`

## Status

Localized repair of the I16 quality boundary. Target:
`B6_FINAL_I16_CLOSURE_CANONICAL_GREEN`. The final acceptance decision remains with
independent verification and operator ratification; nothing in this package grants
it, and no production merge is performed or implied.

## Reference lock (read, not reopened)

| Field | Value |
| --- | --- |
| Latest published production head | `bf81a1ab70e265cc8ace14eda55fa5092f8409e6` |
| Latest canonically tested candidate (R3) | `f96cf63709ee2735c77d849dc524971b84fdf183` |
| Independent R4 acceptance / residuals | `c8a269dc04c6b555ed899d633d495dee7cafdfb3` |
| Six R3 material findings closed at | `63c6355c4` |
| PARTIAL gate correction (acknowledged, kept) | `51cca518e` |

The R4 disposition is `B6_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE`,
with `I16-06b` transferred forward as an explicit condition and three adjacent
binding residuals recorded as bounded debt. This candidate closes those four
items and nothing else.

## What this candidate changes

| Surface | Change | Finding |
| --- | --- | --- |
| `src/crypto_sensor_fabric/quality/observation_health.py` | strict-replay eligibility consumes the shared hard-gate classifier; the batch pass measures the generation it assesses and binds each member to stored content; no caller-supplied verification object exists | `I16-06b`, `I16-03e`, `I16-03f`, `I16-04b` |
| `src/crypto_sensor_fabric/quality/scoring.py` | `hard_gate_outcome` is exported (renamed from `_gate_outcome`); the classification itself is unchanged | one exhaustive reading, now reachable by two boundaries |
| `src/crypto_sensor_fabric/quality/models.py` | `BatchQualityPass` refuses `real_observation_authority` beside `synthetic_generation`; the docstring states the provenance label is measured, not declared | authority labels cannot contradict |
| `tests/crypto_sensor_fabric/quality/conftest.py` | a synthetic generation is staged and published with the accepted Bloc 5 writer | controls must measure stored content |
| `tests/crypto_sensor_fabric/quality/test_end_to_end_quality.py` | batch controls replaced; the closure matrix added | controls for every named counterexample |
| `tests/crypto_sensor_fabric/quality/generate_evidence.py` | the evidence generator publishes its fixture instead of declaring a binding | the committed CSVs stay byte-identical |
| `src/crypto_sensor_fabric/quality/scope.py` | five additive evidence paths under the existing authorized root | exact-file grant |

Nothing else changed. No freshness band, disagreement methodology, routing
policy, recovery mechanism, comparability registry, provider admission, unit
methodology or Bloc 5 mechanism was touched, and no file under
`src/crypto_sensor_fabric/normalization/generation/` was modified.

## What is deliberately not claimed

* no real observation, replay, custody or methodology admission;
* no provider approval, no manifest activation, no production merge, no Bloc 7;
* no acceptance: canonical green was reached for the candidate only — the anchored
  run is recorded additively in `04_CONTROLS_AND_CANONICAL_EVIDENCE.md` §7
  (`COMPLETE` / `ANCHORED_COMPLETE` / `GREEN`), which is not independent
  acceptance and not operator ratification;
* no independent acceptance: this package is the repairing agent's evidence and
  Agent 2's targeted closure is what turns it into a candidate for acceptance.

## The chain of commits

The candidate commit and the evidence-publication commit are recorded in
`04_CONTROLS_AND_CANONICAL_EVIDENCE.md` §7 together with the remote reference
measured by `git ls-remote`. A documentation-only addendum is evidence-equivalent
and changes no quality mechanism, no test expectation and no configuration
semantics.
