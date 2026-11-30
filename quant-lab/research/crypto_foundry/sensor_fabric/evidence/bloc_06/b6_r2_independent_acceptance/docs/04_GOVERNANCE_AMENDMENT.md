# 04 — Prospective governance audit (§9)

SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT

Two states are reported separately, because they are not the same commit:

1. **The published candidate** `6acccb765` — the artifact this package audits.
2. **A governance amendment beyond the pin** `1324c8514` — present on the local branch
   `agent/crypto-sensor-fabric-b6-master-r1` when this audit ran, still equal to
   `origin/…` at `6acccb765`, i.e. **not published**. It is inspected read-only and
   reported as observed, never adopted into the audited candidate.

Everything here comes from `git` against pinned commits and from committed bytes. No seal
was edited by this lane, and no full historical Bloc 5 audit was repeated.

## 9.1 State at the published candidate (`6acccb765`)

| requirement | measurement | verdict |
| --- | --- | --- |
| Original historical base SHAs retained | five constants present and resolving: `745b3797`, `88373c01`, `1f7a0fa6`, `8fc2ba00`, `82e44cf0`; all ten seal files byte-identical to the Bloc 5 base | **PASS** |
| Original scope laws preserved | seal files unchanged since `15dbd38a` (empty diff) — every prefix, exact-path set and predicate verbatim | **PASS** |
| Exact Bloc 6 authorization added | **no** `quality`/`bloc_06` prefix and no manifest reference in any `ALLOWED_PREFIXES`; `bloc6_authorization_present = false` | **ABSENT** |
| Protected Bloc 1–5 source unchanged | 22 changed files under `quant-lab/src`, **all** under `crypto_sensor_fabric/quality/`; zero outside it | **PASS** |
| Protected configuration | 7 added files (`quality_policy`, `recovery_policy`, `comparability_policy`, `quorum_policy`, `redundancy_policy`, `failover_routes`, `source_dependencies`); 0 modified, 0 deleted | **PASS** |
| Twelve protected evidence files restored | whole `evidence/bloc_04` + `evidence/bloc_05` trees identical to the Bloc 5 base — no evidence file differs | **PASS (restored, see 9.4)** |
| Unauthorized new files still refused | probes `src/…/normalization/rogue.py`, `src/…/quality/extra.py`, `config/…/admission.yaml`, `tests/…/test_rogue.py` all refused by every seal's predicate | **PASS** |
| Approval manifests / methodology registry untouched | both are ancestors of the Bloc 5 base (`89c693945`, `3f4b97da0`); approval manifest still `artifacts: {}`, no operator admission string in either | **PASS** |
| No broad skips / suppressions / unconditional success | 0 `pytest.mark.skip`, 0 `skipif`, 0 `xfail`, 0 bare `pass` bodies across the 19 quality test modules; `addopts = --import-mode=importlib` only; no `pytest.ini`/`tox.ini`/`setup.cfg` | **PASS** |

**Consequence:** at the pin, the Bloc 5 seals are red *by design* — they forbid exactly
the change Bloc 6 is. The canonical RED run is explained, not repaired, by this finding.

## 9.2 Reexecution of the affected failure nodes

Read-only, in throwaway detached worktrees that were removed afterwards; no regression.

| tree | command | result |
| --- | --- | --- |
| `6acccb765` | the 7 affected modules | **13 failed, 186 passed**, exit 1 |
| `1324c8514` | same 7 modules + `test_b6_scope_admission_controls.py` | **361 passed**, exit 0 |

At the pin, 13 of the 14 canonical failures reproduce exactly; the fourteenth
(`test_scope_audit_artifact_is_present_and_clean`) is order-dependent on a shared committed
artifact and passes when it reads the committed snapshot — diagnosed in `05`. The
underlying fact is unchanged: re-running the I06 producer at the pin emits a *failing*
audit (`2` rows: `no_production_source_diff_vs_base`, `configurations_unchanged`) while the
committed artifact claims `8/8 pass`.

## 9.3 The amendment beyond the pin (`1324c8514`, `SENSOR-B6-GOVERNANCE-R1`)

14 files changed; **the only `src/` change is `quality/scope.py`**, a 152-line governance
data module with no vocabulary and no decision logic.

| requirement | measurement | verdict |
| --- | --- | --- |
| Grant is exact-file, not a prefix or glob | 74 exact quant-lab-relative paths; `0` entries end with `/`; `0` contain `*`; `test_grant_refuses_everything_it_did_not_name` parametrised over unapproved files (incl. `quality/unapproved.py`, a `.bak` sibling, a new YAML) | **PASS** |
| Territory cannot admit | `B6_AUTHORIZED_ROOTS` exists only as `within_authorized_roots()`, documented as weaker than `admits()`, with a control asserting it is never used to admit | **PASS** |
| Original laws preserved | seals gain `or path in B6_AUTHORIZED_PATHS`; every historical prefix, exact-path set and base SHA remains; five base SHAs still referenced at the tip | **PASS** |
| Sealed-tree rows keep measuring | three `assert diff == ""` become `unauthorized = [p for p in changed if p not in B6_AUTHORIZED_REPO_PATHS]; assert unauthorized == []` — exact membership on the changed-path list, every other path still refused | **PASS** |
| Manifest equals reality | a control derives the added paths from `git diff`/`git ls-files` and fails if the manifest differs **by one entry** in either direction | **PASS** |
| No new suppression | 0 added `skip`/`skipif`/`xfail`/`filterwarnings`/`--deselect`/`--ignore`; no bare `pass` | **PASS** |
| Manifests untouched | neither the approval manifest nor the methodology registry is in the amendment | **PASS** |

### Disclosed widenings and re-pins (recorded, not waived)

1. `test_sem32_bloc1_registry_surfaces_are_untouched`: `all(manifest in line …)` became
   `all(any(path in line for path in (manifest, *B6_CONFIG_REPO_PATHS)) …)`. The admitted
   set grows from one file to eight; matching stays substring-based, as it already was.
2. One inventory row's predicate changed from `len(changed) <= 1 and all(allowed in line …)`
   to `all(any(path in line for path in allowed) …)`: the "at most one changed file" bound
   is replaced by per-line membership. A future commit may therefore change several of the
   seven Bloc 6 YAMLs without tripping that row — they are Bloc 6-owned files, but the bound
   itself is gone.
3. Two producer digests are re-pinned (`b5_i06_replay_safety.py`,
   `test_b5_i05_i06_replay_safety.py`) and `WAVE2_TIME_VALIDATION_SHA256` now aliases
   `B6_TIME_VALIDATION_SHA256`, because the two producers and the three inventory-carrying
   artifacts were republished by their own producers.
4. Two Bloc 5 producer scripts changed (`+55 / -2`), and four protected evidence artifacts
   are republished: `bloc_05_replay_safety_validation.json`,
   `bloc_05_semantic_validation.json`, `bloc_05_time_validation.json`,
   `bloc_04/BLOC_04_I11R2_GOVERNANCE_BINDING_AUDIT.json` (`.py` count 1152 → 1197).

**Acceptance condition on 3 and 4:** a re-pin is only mechanical if the artifact is what
its producer emits. Available evidence at the tip: `test_regeneration_is_byte_identical_and_exits_zero`
passes, i.e. the republished replay artifact *is* the producer's output, and the semantic
row's determinism node passes for SEM-32. This lane did not re-derive the Bloc 4 binding
audit's `.py` count independently; the amendment's own control
(`test_the_republished_binding_audit_measures_the_tracked_tree`) asserts it against the
tracked tree. Residual risk: low, and conditional on the final canonical run staying green
on exactly those nodes.

## 9.4 Why "restored" and "reproducible" are different claims

At the pin, the protected evidence files are byte-identical to the Bloc 5 base — restored.
The `I06` generator, run at the pin, produces a **failing** audit. So the restoration is a
revert of generated output, not a proof that the seal is satisfied: the seal is genuinely
violated by the Bloc 6 additions, and only an amendment can make it green. This package
therefore treats the 14 failures as *explained governance state*, and treats the amendment
as *the right shape of repair*, not as something the restoration already achieved.

## 9.5 Verdict

- Governance amendment at the **published candidate**: **ABSENT** — expected, disclosed by
  Agent 1, and the direct cause of the 14 canonical failures.
- Governance amendment at `1324c8514`: **ACCEPTED IN FORM** — narrow, exact-file,
  disclosed, with historical laws and base SHAs intact and no suppression. **Not accepted
  as the audited artifact**, because it is beyond the published pin and `origin/…` still
  points at `6acccb765`.
- Recommendation: publish the amendment, then run the hardened canonical suite once. The
  14 nodes plus the new admission controls are the acceptance-relevant subset (361 pass in
  this lane's targeted re-run); that is necessary but not sufficient for I20, which also
  needs the six implementation repairs in `03`.
