# B6_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE

**Mission:** `SENSOR-B6-INDEPENDENT-CANDIDATE-ACCEPTANCE-R2`
**Label:** **SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT**

A second agent's independent execution of the frozen R1 reference oracle — and of 55
additional controls — against the published Bloc 6 quality plane, with the oracle's
expected outputs never rewritten.

## Audited artifact

| item | value |
| --- | --- |
| Candidate | `6acccb765b179314a3cd1e9bd6110de8c39d0e4e` |
| Branch | `agent/crypto-sensor-fabric-b6-master-r1` |
| Tree | `35e2704adb3b8109774b6d13a2dcee12f0e455c8` |
| Reference oracle | `c9a91470232f3a44c9497da06bd982a1225bce15` (frozen lane, imported in place) |
| Frozen planning authority | `4bb677f9e0266f4dc48405181696019f359ae49f` |
| Bloc 5 base | `15dbd38a00020ccfa0423bfe515650b42d350860` |
| Import source | clean `git archive` export, pinned three ways |

## Disposition

**BOUNDED IMPLEMENTATION ACCEPTANCE — REPAIR REQUIRED (six named items).**

| group | controls | agreement | disagreement | unsupported | limitation |
| --- | --- | --- | --- | --- | --- |
| Frozen oracle, run in place | 45 | 45 PASS | 0 | 0 | 0 |
| Production vs oracle, I01–I08 | 45 | 32 | 8 | 4 | 1 |
| Independent I09–I19 + chain | 55 | 49 | 6 | 0 | 0 |

Six findings touch a blocking gate in `bloc_06/07 §11` and must be repaired before I20:
`I16-03` (foreign generation reported verified), `I16-04` (admission is a caller boolean),
`I11-02` (`QUARANTINED` passes four hard gates), `I09-03` (`NOT_COMPARABLE` stays eligible),
`I04-03` (feed of a `PROVIDER_DOWN` provider is `HEALTHY`), `I13-08` (a healthy fallback is
scored as degradation; a second mode producer exists). Detail and diagnosis in
`docs/03_MATERIAL_FINDINGS.md`.

## Read in this order

| file | what it answers |
| --- | --- |
| `docs/00_ACCEPTANCE_SUMMARY.md` | disposition, totals, the six repairs, what is verified working |
| `docs/01_ORACLE_PRODUCTION_MATRIX.md` | 45 rows: oracle expectation vs production observation |
| `docs/02_I09_I19_INDEPENDENT_RESULTS.md` | 55 rows: I09–I19 and the full chain |
| `docs/03_MATERIAL_FINDINGS.md` | every disagreement, diagnosed, with disposition |
| `docs/04_GOVERNANCE_AMENDMENT.md` | §9: governance at the pin and the amendment beyond it |
| `docs/05_CANONICAL_RECONCILIATION.md` | §10: 5,625 vs 5,628, explained from raw artifacts |
| `docs/06_I20_I21_ELIGIBILITY.md` | I20/I21 status against the twelve blocking gates |
| `docs/07_LIMITATIONS.md` | what this does not establish; the I22 NOT_MEASURED disposition |

## Reproduce

```bash
# clean export of the pinned commit (never a shared worktree)
git archive 6acccb765 | tar -x -C C:/tmp/b6-r2/candidate

cd quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_r2_independent_acceptance
python probe/run_r2.py \
    --repo     C:/Users/wifik/Desktop/larger-lab \
    --candidate C:/tmp/b6-r2/candidate \
    --lane     "<repo>/quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_06/b6_rolling_verification_r1" \
    --artifacts <canonical i20 directory> \
    --out results
python probe/render_tables.py   # regenerates docs/01 and docs/02 from results/
```

`probe/run_r2.py` exits 0 when every group executed and 2 if any control errored; a `2` is
never a pass. `probe/` holds the executing code, `results/` the raw JSON it wrote — the docs
are generated from, or cite, those files.

## What was executed, and what was not

- Executed: 100 controls against the pinned export; 45 oracle controls in the frozen lane;
  the 7 affected seal modules at the pin (13 failed, 186 passed) and the same modules plus
  the Bloc 6 admission controls at the amendment beyond the pin (361 passed), each in a
  throwaway detached worktree that was removed afterwards.
- Read only: the canonical JUnit/log/status/inventory artifacts. **No full regression was
  launched.**
- Not measured: a second host (I22), real provider data, any operator authority.

## Hard stops honoured

No production source modification. No generalized Bloc 5 re-audit. No provider
self-ratification. No actual authority admission. No manifest activation. No unsupported
gate promotion. No economic composite generation. No production merge. No Bloc 7
advancement.

## Integrity

`PACKAGE.sha256` lists the SHA-256 of every file in this directory (paths relative to it,
the manifest itself excluded). `results/summary.json` additionally records the candidate's
resolved SHAs and the execution environment.
