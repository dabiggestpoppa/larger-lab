# 04 — Context lock: scoped authority and real-data dependencies

SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT

Bloc 5 is frozen. Nothing in this package reopens it, re-collects provider data,
admits a methodology, admits an authority record, activates a manifest, modifies
production or advances Bloc 7. This document records the authoritative state the
Bloc 6 lane inherits so it is not restated from an older, superseded matrix.

## 1. The scoped qualification authority is `c9a914702`

`c9a91470232f3a44c9497da06bd982a1225bce15` — *B5-I20/B6: final scoped
qualification and rolling independent verification* — is the latest scoped
provider-qualification authority. Its package is
`evidence/bloc_05/b5_final_qualification_b6_r1/`, and it, not the older I20
qualification matrix, governs:

| Artifact | Content |
| --- | --- |
| `docs/OKX_POSITIONING_REPLACEMENT.md` | the corrected OKX positioning scope |
| `docs/METHODOLOGY_FIELD_SCHEDULE.md` | the field-level `b5-i08-units-2` proposal |
| `docs/OPERATOR_AUTHORITY_PACKAGE.md` | what an operator can and cannot sign |
| `results/01_provider_evidence.json` | provider evidence rows |
| `results/02_coverage_matrix_v2.json` | coverage matrix, v2 |
| `results/03_methodology_field_schedule.json` | machine-readable schedule |
| `results/04_authority_package.json` | machine-readable authority gaps |
| `results/05_second_host_reproduction.json` | second-host reproduction status |

## 2. The corrected OKX positioning scope

The retained capture `CAP-OKX-POSITIONING-BTC-LINEAR-001` records no request URL
or parameters, and both the currency-scoped and instrument-scoped Rubik endpoints
return a `[ts, ratio]` array — so the bytes alone never identified the population.

It was identified by value: the currency-scoped request
`/rubik/stat/contracts/long-short-account-ratio?ccy=BTC&period=5m` reproduces
**351 of 351** shared timestamps exactly, while the instrument-scoped endpoints
return only the most recent 100 periods and cannot overlap the retained window at
all. The replacement capture
`CAP-OKX-POSITIONING-BTC-CCY-REPLACEMENT-001` records the full request and is
labelled **BTC currency population**, not an instrument.

State carried forward, unchanged:

- retained original: preserved unmodified, `CAPTURE_INCOMPLETE` on provenance;
- replacement: `READY_FOR_OPERATOR_REVIEW`, field readiness **PARTIAL**;
- unresolved field: `ratio.denominator_population_unit` (accounts vs positions,
  and how accounts holding both sides are counted);
- admitted: nothing;
- the instrument-scoped series is a **distinct, unadmitted population** and is
  never merged with the currency series.

## 3. The field-level methodology proposal

`b5-i08-units-2` is `PROPOSED_NOT_ADMITTED`, unsigned. It proposes the narrowest
surface: 17 tier-A native readings, seven tier-B multipliers used only through two
dimension-preserving conversions inside one instrument, and three tier-C rules —
with tier D (USD-derived values) and tier E (stablecoin conversion) blocked **by
field id**.

Every multiplier column carries `Historical PIT = NOT ESTABLISHED`: a 2026-11
reading does not prove the multiplier in force at an arbitrary earlier
observation. Five controls are required before any admission, including that an
operator signature on the version cannot be substituted by a flag, environment
variable or test seam.

## 4. Operator authority: 0 signed, 0 granted

The empty trust root is unchanged at the audited publication:
`config/crypto_sensor_fabric/provider_semantics/approval_manifest.json` has
`artifacts: {}` and `revoked_approval_ids: []`. Both code admission sets are
empty (`OPERATOR_ADMITTED_BINDING_VERSIONS = ∅`,
`ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS = ∅`), so a correctly formed operator
record still reports `INTEGRATION_REQUIRED` until an operator-approved code
change adds its digest.

Four exact mismatches remain between a plausible signature and the code:

| Id | If the operator signs… | The code supports |
| --- | --- | --- |
| MISMATCH-01 | all eight families replay-bindable | `TRADE`, `LIQUIDATION` only |
| MISMATCH-02 | one custody source for the corpus | one `store_id` + one `operating_entity` per grant |
| MISMATCH-03 | the raw T0 captures as bound records | T1 rows with identity and producer provenance |
| MISMATCH-04 | a signature alone activates admission | signature admits nothing; the constant is empty |

## 5. What this means for Bloc 6 acceptance

Bloc 6 is a **synthetic, offline quality plane**. Its acceptance:

- does not depend on any provider field being admitted;
- does not admit any provider field, capture, record or methodology;
- does not create real-data authority;
- cannot be read as evidence that any real provider satisfies these mechanisms.

The real-data dependencies remain exactly as `c9a914702` left them: no admitted
field, no historical PIT applicability, no USD or stablecoin conversion, no
resolved Gate `basis_rate`, no Kraken analytics units, no resolved positioning
denominator, only two replay-bindable record kinds, and no operator admission for
any provider, field or gate.
