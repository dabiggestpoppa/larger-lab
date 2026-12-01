# 01 — Governance closure (§ Task 1)

SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT

Two commits are in scope and they are not interchangeable:

| Role | Commit |
| --- | --- |
| Governance-tested candidate | `1324c8514b69d8db09c7d3c32da70e099ea3ac4e` |
| Production publication | `f937a7e4ea2eaf87fe2f20874024ea06bdd24ad6` |
| Authoritative starting audit | `9f6544822e481212a4e0cf46809874818cd97239` |
| Bloc 5 canonical base | `15dbd38a00020ccfa0423bfe515650b42d350860` |

`f937a7e4e` is the amendment's child and adds one file (`BLOC_06_VALIDATION.md`);
it changes no source, test, configuration or canonical artifact. The starting
audit is on a **sibling lane**, not an ancestor: `9f6544822` and `f937a7e4e`
share merge-base `bc53ada80` (the Bloc 5 Wave 1 lane), and the production branch
is based on `15dbd38a`. Nothing in the starting audit was rewritten.

## 1. The anchored canonical run, recomputed

Source: `C:/tmp/b6-canonical/gov-r1/retained/` — six files, all six hashes verify
against `SHA256SUMS.txt`. No regression was launched.

| Measure | Recomputed | Declared |
| --- | --- | --- |
| Collected nodes | **5,787** | 5,787 |
| Collection digest (sha256 of sorted node ids) | `02046d97…4653` | identical |
| Executed nodes | **5,787** | 5,787 |
| Passed | **5,776** | 5,776 |
| Failed / errored | **0 / 0** | 0 / 0 |
| Skipped | **11** | 11 |
| Missing / extra | **0 / 0** | 0 / 0 |
| Duplicate collection / execution | **0 / 0** | 0 / 0 |
| Partition intent = executed set | **yes** (5,787) | — |
| Per-node outcomes = declared outcomes map | **yes** | — |

The recomputation is from the 17,359 phase records in `results_0.jsonl`
(5,787 setup, 5,787 teardown, 5,785 call — the two absent call phases are
module-level skips), grouped per node, with a `failed`/`error` phase dominating
and `skipped` next. The stream ends with a `session_end` sentinel recording
17,359 reports, 5,787 nodes and exit status 0.

The run's own verdict is `COMPLETE` / `ANCHORED_COMPLETE` / `GREEN`; the anchor
is the recorded universe digest, and it matches the collected list. That makes the
bundle **self-consistent and anchored**, not externally true: the anchor was
recorded by the same run.

## 2. Original JUnit availability — NOT RETAINED

The bundle declares `junit_sha256 =
a6c07909d09b1c012e7371ad6b38d1c71be0f74145734fb904ccfef68b3f98b7`,
`junit_bytes = 1,005,986` and `junit_case_count = 5,787` for partition 0. **No
JUnit file is present in the retained set**, and there is no `junit_0.xml`
anywhere under `gov-r1/`.

Consequences, stated as limits rather than waived:

- the declared JUnit digest, size and case count **cannot** be recomputed;
- the JUnit-versus-stream case-count cross-check in `canonical_runner`'s
  `V04` step **cannot** be performed from what was retained;
- what *is* verified is the result stream itself, its bijection with the
  collected universe, and the four declared aggregates.

This does not contradict the reported result — the stream is complete and
internally exact — but the run is **not** reproducible to the JUnit level from
the retained artifacts.

## 3. Guard baseline and restoration

`guard_baseline.json` carries **599** path→sha256 entries under the evidence
prefix. **598** match the publication tree exactly. One does not:

| Path | Baseline | Publication |
| --- | --- | --- |
| `…/evidence/bloc_06/BLOC_06_VALIDATION.md` | `ec3555c0…f6b` | `0110c499…05b` |

The file **does not exist at the run commit** `1324c8514`: it was an untracked
draft in the run worktree when the baseline was taken, and the published version
was written later. The runner's tree-cleanliness check ignores the evidence
prefix, so an untracked evidence file is invisible to it. This is a real
evidence-hygiene finding, bounded to the human-written validation report:

- no code, configuration, test or generated evidence byte drifts;
- the published report is not the byte sequence measured during the run;
- the report's own accounting undercounts the grant (§4).

The restoration record names **11** modified paths, all guarded, `attempted:
true`, `verified: true`, `failed: []`. Because the baseline is retained, the
restoration claim is checkable in principle — but only against that baseline, not
by observing the run.

## 4. The amendment itself

Commit `1324c8514` changes **14** files: two producers, three Bloc 5 evidence
artifacts plus one Bloc 4 artifact, six Bloc 5 governance surfaces, one new
admission-control module, and exactly **one** file under `src/` —
`quality/scope.py`. No Bloc 1–5 production module changed.

| Requirement | Measurement | Verdict |
| --- | --- | --- |
| Exact-file grant, not a prefix/glob | **62** entries; 0 end with `/`; 0 contain `*` or `?`; every entry a file under one of four roots | PASS |
| Manifest equals git reality | the 62 entries equal, as a set, every path `git diff --diff-filter=A 15dbd38a 1324c8514` reports under the four roots (62) | PASS |
| Manifest carries no decision logic | the module has no quality vocabulary and no function other than the four membership helpers | PASS |
| Historical laws preserved | base SHAs `745b3797`, `32a897436`, `1f7a0fa6`, `8fc2ba00`, `82e44cf0` still referenced; each amended surface imports the manifest instead of restating a module list | PASS (controls) |
| Unauthorized paths still refused | negative controls: a new module, `.bak`/`.orig` siblings, a new YAML, a new test, a new CSV, a modified historical source, a modified historical audit and a bare directory prefix are all refused | PASS |
| Approval manifest untouched and empty | `config/…/provider_semantics/approval_manifest.json` still `artifacts: {}`, `revoked_approval_ids: []` | PASS |
| No suppression added | 0 `skip`/`skipif`/`xfail`/`deselect`/`ignore` in the amendment diff; no `pytest.ini`/`tox.ini` | PASS (diff inspection) |

### 4.1 The grant is 62 paths, not 61 or 74

The published validation report says "61 exact paths (22 modules … 7 config …
21 tests … 10 evidence)" and the earlier R2 package says "74". Measured from the
manifest and from git independently, the grant is **62**: 23 modules, 22 test
files, 7 configuration files, 10 evidence files. Both published counts are
wrong; the manifest itself is exactly equal to the added-path set.

### 4.2 Republication is permitted but bound to the producer

Four artifacts were republished by their own producers, and the two producers
themselves changed to read the manifest:

| Artifact | Change |
| --- | --- |
| `bloc_05_time_validation.json` | one inventory line |
| `bloc_05_semantic_validation.json` | SEM-32 row now passes |
| `bloc_05_replay_safety_validation.json` | input inventory re-measured |
| `BLOC_04_I11R2_GOVERNANCE_BINDING_AUDIT.json` | `python_files_scanned` 1152 → 1197 |

The executable proof is the producers' own regeneration controls: run in a clean
checkout at the publication, the seven amended modules plus the admission
controls give **361 passed** in 17.7 s (the same count R2 measured at the
amendment), including the byte-identical regeneration and binding-audit rows.
The amendment's disclosures (the eight-file configuration match, the removed
"at most one changed file" bound, the two re-pinned producer digests) remain
recorded, not waived.

## 5. Packaging caveat discovered while measuring

Running the same 361-test subset **inside this audit worktree** fails six nodes.
The cause is the audit package itself: the manifest equality control derives the
added set with `git ls-files --others`, so the untracked package under
`evidence/bloc_06/` is counted; the I11R2 binding audit reads every tracked
`.py`, so new probes change its count. Measured in a clean checkout of the
publication, without the package, all 361 pass.

This is not a candidate defect, but it is a **governance consequence that must be
carried to Bloc 7**: the exact-file grant is closed at the checkpoint, so any
later evidence or tooling added under the governed roots requires a re-pin
before a canonical run can be green. The audit package is published on a
sibling audit lane and is not merged into the governed branch.

## 6. Verdict

**Governance closure: ACCEPTED** — the amendment is published, immutable,
exact-file, mechanically re-pinned and anchored, and the canonical execution
reconciles exactly at 5,787 / 5,776 / 0 / 0 / 11 with a verified restoration.

Two limitations are carried forward: the JUnit artifact was not retained, and the
published validation report is not byte-identical to the report measured during
the run (and miscounts the grant).
