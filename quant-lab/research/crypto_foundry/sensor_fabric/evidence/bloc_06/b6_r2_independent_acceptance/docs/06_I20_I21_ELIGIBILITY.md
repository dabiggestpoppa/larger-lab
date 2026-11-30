# 06 — I20 / I21 eligibility and outstanding real-data dependencies

SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT

## I20 — full Bloc 6 acceptance run: **NOT ELIGIBLE at `6acccb765`**

The frozen criterion (`bloc_06/07 §11`) lists twelve blocking gates and states "any
failure is blocking". Measured against them:

| blocking gate | status | evidence |
| --- | --- | --- |
| provider/sensor health separation | **FAIL** | `I04-03`: a `PROVIDER_DOWN` provider still yields a `HEALTHY` feed |
| explicit missingness and valid-zero semantics | PASS | `I02-03`, `I02-05`, `I03-01..03`, `ZeroSemanticsError` control |
| independence-aware redundancy | PASS with a label debt | `I05`, `I06`, `I08-01`: `independent <= eligible <= raw` held everywhere; `I05-02` misnames a mirror pair |
| semantic comparability gating | **FAIL** | `I09-03`: `NOT_COMPARABLE` stays in `eligible_source_ids` |
| PIT preservation | **FAIL** | `I16-04`: admission is a Caller-supplied boolean, unbound to authority |
| provider identity preserved through failover | PASS | `I13-01..07`: no venue substitution, no economics relabelled |
| no blind majority vote | PASS | `I08-05` / `I08-02`: an outlier leaves the strict set only with a diagnostic |
| deterministic degraded modes | **FAIL** | `I13-08`: a healthy fallback forces `DEGRADED_REDUNDANT`; routing carries a second `mode` |
| hard quality gates non-compensatory | **FAIL** | `I11-02`: `QUARANTINED` replay/time/identity/semantic pass their gates |
| scope-aware quality/quorum | PASS | `I01`, `I07-02/03/05/06`, `I12` |
| cross-venue economic formulas outside Bloc 6 | PASS | no composite produced anywhere; `T2Eligibility` withholds numeric operations under `NOT_COMPARABLE` and refuses `DATA_BLOCKED` + operations |
| versioned/replayable quality decisions | **FAIL** | `I16-03`: foreign `generation_id` accepted and reported `T1_GENERATION_VERIFIED` |

So I20 is **not eligible on two independent grounds**:

1. **Implementation:** six repairs are open (`03`), five of them against blocking gates.
2. **Governance:** the canonical suite is RED at the pin because the Bloc 5 seals are not
   yet reconciled (`04`). The amendment exists beyond the pin and needs to be published
   and re-run.

Neither ground is a matter of interpretation. The suite's own artifacts record exit
status 1 and 14 failures (`05`).

## I21 — Bloc 7 handoff: **NOT ELIGIBLE**

I21 is the Bloc 7 historical-backfill handoff packet, i.e. it depends on I20. It is also
blocked substantively: the handoff would inherit the six open repairs plus the unresolved
real-data dependencies below. This package does not produce, approve or advance it.

## Outstanding real-data dependencies (accepted as NOT_MEASURED, not defects)

Carried forward from the Bloc 5 qualification lane. Nothing here is restated as verified.

- **Seventeen documented field proposals** and **seven instrument multiplier proposals**
  remain proposals; no provider field is admitted.
- **Historical PIT applicability is not established** for any provider.
- **Tier D USD-derived fields are blocked** (no verified USD conversion basis).
- **Tier E stablecoin conversion is blocked.**
- **Gate `basis_rate` is unresolved.**
- **Kraken analytics units are unresolved.**
- **OKX positioning population is partial.**
- **Only two record kinds are currently replay-bindable.**
- **No operator admission has been granted** — for any provider, field or gate. The empty
  trust root (`approval_manifest.json`, `artifacts: {}`) is unchanged at the audited
  commit and untouched by the amendment.

Consequence for acceptance: this is **bounded implementation acceptance on synthetic
evidence only**. It says nothing about whether any real provider satisfies these
mechanisms, and it does not create authority to find out.

## What would change these statuses

1. Six repairs in `03` land, with the corresponding controls re-run green against the
   repaired candidate.
2. The governance amendment is published and the hardened canonical suite runs green at
   that commit (this lane's targeted subset: 361 passed at `1324c8514`).
3. A separate operator act grants real-data authority — outside this package's scope, and
   explicitly not required for, nor implied by, synthetic acceptance.
