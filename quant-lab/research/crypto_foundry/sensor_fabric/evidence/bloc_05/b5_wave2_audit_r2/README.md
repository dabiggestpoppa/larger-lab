# B5 Wave 2 rolling audit — I16–I19 and I21 chain properties

**SECOND-AGENT TECHNICAL AUDIT — NOT ORGANIZATIONALLY INDEPENDENT**

Target lane: `B5_WAVE1_INDEPENDENT_ACCEPTANCE_AND_WAVE2_AUDIT_PROGRESS`

This package is additive. It does not overwrite the Wave 1 implementation
package (`evidence/bloc_05/b5_wave1_r1/`), the prior audit package
(`evidence/bloc_05/b5_wave1_acceptance_r2/`) or either inventory; it links to
them by digest instead (`PRIOR_EVIDENCE_LINK.json`).

It answers one question: **when the Wave 2 checkpoints were published, did they
actually do what they claim?** The answer is 82 of 86 independent controls held,
and 4 did not. Every one of the 4 is itemised as a candidate defect with its
location, cause and effect — none is a harness error and none is a missing
authority.

---

## 0. Hard stops observed

| Stop | Status |
|---|---|
| No P3 reopening | not approached |
| No production implementation changes | satisfied — the target worktree is clean at `e72895ae8`; this audit owns no commit on it |
| No provider self-ratification | satisfied — no provider evidence is claimed or promoted |
| No manifest activation | not approached |
| No custody-source authorization | not approached |
| No unauthorized methodology approval | satisfied — no methodology was approved |
| No production merge | satisfied — nothing was merged into any implementation branch |
| No Bloc 6 advancement | satisfied — nothing was advanced |

---

## 1. What was audited

| Field | Value |
|---|---|
| Branch | `agent/crypto-sensor-fabric-b5-wave2-r1` |
| Commit (HEAD, clean) | `e72895ae8142e7d91242219dcdda563da2bae738` |
| Wave 1 base | `bc53ada805b8309e6aaf4d31684afb27a2b0e370` |
| Modules read | `lineage/{__init__,evidence}.py`, `duplicates/{__init__,enums,models,engine}.py`, `generation/{__init__,models,writer}.py`, `query/{__init__,models,boundary}.py` (4,398 lines) |
| Per-file digests | `results/01_audited_tree.json` |

The Wave 2 tree was **imported read-only**. No file in it was written, and its
`git status` is empty both before and after the run (`results/01_audited_tree.json`
records `worktree_dirty: false`).

### Independence

The oracle is this audit's own. Nothing is imported from `tests/`, and nothing
uses the producer's `conftest.py` helpers:

* every T1 record is built field by field from the frozen models;
* the I16 evidence source (`get_projection` / `get_acquisition` / `get_blob` /
  `iter_blob` / `get_source_revision`) is a plain audit class, so a resolution
  verdict is never produced by the producer's own double;
* every duplicate registration, generation descriptor, correction and query is
  authored here, and every expected answer is written down before the call.

### Standing rule for this package

A control that fails is **not** repaired by loosening it. Two of the four
failures below were reached only after the audit fixed its own fixture defects
(a mismatch between the record's cited blob and the payload digest, and an
identity minted under the wrong generation); those were audit bugs, they are
recorded as such in the probe's history, and the final package contains no
control that tolerates them.

---

## 2. Result

| Section | Controls | Passed | Failed |
|---|---|---|---|
| I16 — verified lineage resolution | 19 | 19 | 0 |
| I17 — duplicates, revisions, knowledge time | 20 | 20 | 0 |
| I18 — generation identity, atomic publication, immutability | 21 | 19 | **2** |
| I19 — canonical query boundary | 19 | 17 | **2** |
| I21 — chain properties and determinism | 7 | 7 | 0 |
| **Total** | **86** | **82** | **4** |

The verdict file reproduces **byte-identically** across runs
(`results/12_wave2_execution.json`, sha256
`c8e1d11ad06c00bc6c2fc5deb4bb827cfb224403c8971bdf945508470a341320`).

---

## 3. Candidate defects

Four controls measured a capability the candidate does not actually have. Each
is a defect in the published code, not a missing external authority.

### W2-F1 — the duplicate-provider guard can never fire (I18, control I18-18)

`T1PartitionManifest._partition_laws` contains

```python
if set(self.source_provider_set) != set(self.source_provider_set):
    raise ValueError("source_provider_set contains duplicates")
```

which compares the set with itself. A manifest declaring
`source_provider_set=('OKX', 'OKX')` is accepted. The stated law is dead code,
and any consumer that reads the partition's provider set as a set of distinct
providers is reading a claim the model never checked.

### W2-F2 — replay-eligible and retrospective-only may overlap (I18, control I18-19)

The model bounds only the **sum**
(`replay_eligible_count + retrospective_only_count > row_count`), while its own
docstring says "a row cannot be both". With `row_count=5`, counts of `2` and `2`
are accepted even if the same two rows are counted twice. Those two figures are
the replay-versus-backfill accounting, so an overlap silently inflates both.

### W2-F3 — point-in-time withholding is recorded but not typed (I19, control I19-05b)

For an `AS_KNOWN_THEN` query whose cutoff precedes a row's market availability:

* the row is correctly **withheld** (2 rows returned, not 3),
* the withheld row is correctly **named** in `deferred_record_ids`,
* and no absence carries `REVISION_NOT_YET_KNOWN`; the absence list holds
  `SCOPE_NOT_OBSERVED` entries instead.

The row-level reason is computed and counted into `exclusions`, but
`_scope_absences` skips any scope that also produced a selected row — so the one
reason a point-in-time reader needs never reaches the typed absence set, even
though `ABSENCE_REASONS` declares it.

### W2-F4 — absences are invented for scopes that were never published (I19, control I19-17)

With partitions at `(OKX, OKX)` and `(BINANCE, BINANCE)`, the absent scopes
reported are `(BINANCE, OKX)` and `(OKX, BINANCE)`. `_scope_absences` collects
providers and venues separately and crosses them into the full product, so
combinations no partition ever had are reported as scopes that produced nothing.

Combined with W2-F3 this is the material finding of the run: a consumer building
a completeness matrix gets **two fabricated missing combinations and no record of
the scope that was genuinely withheld**. It is the same failure class as the
Wave 1 range-versus-gap misclassification — a measured absence that names the
wrong thing — and it is reporting, not data: no row is returned that should not
be.

---

## 4. Observations (measured, not defects)

| ID | Section | Finding |
|---|---|---|
| W2-O1 | I17 | `CONTRADICTORY_VALUES_SAME_REVISION` is reachable through `registration_for` only **across generations**: inside one generation the identity key omits the value, so two payloads for one event would share one `t1_record_id` and the engine refuses the pair earlier as `RecordIdentityConflict`. Nothing is silently resolved; the taxonomy overstates what one generation can express. |
| W2-O2 | I17 | Equal knowledge times are ordered by revision id, not by time. The order is deterministic, but a tie broken lexicographically is reported as an ordered correction. |
| W2-O3 | I19 | `DUPLICATE_CANDIDATE` is not in `BLOCKING_QUALITY_FLAGS`, so a soft-fingerprint candidate is returned by the strict default query. I17 refuses to collapse it; I19 does not separate it. |
| W2-O4 | I19 | `QueryRefusal.CUTOFF_REQUIRED` is declared vocabulary that cannot be emitted — the model raises instead. |
| W2-O5 | I19 | `include_native_only` defaults to `True`, so a `NATIVE_ONLY` row (no canonical claim) is returned by a default query. Fail-open where the lineage default is fail-closed. |
| W2-O6 | I16 | `LINEAGE_GATE` can never close: `REPLAY_BINDING_DEFERRED` is appended unconditionally. Honest, but it makes `approved_provider_evidence` and `duplicate_engine_present` decorative — no input changes the outcome, so the gate cannot detect a future regression in either. |

---

## 5. What the checkpoints do establish

### I16 — reference presence is no longer accepted as lineage (19/19)

The Wave 1 defect this audit reported is closed, and closed at the right layer:

* the same fabricated chain (`arbitrary://nothing-1`) that Wave 1 accepted now
  refuses with `RAW_PROJECTION_UNRESOLVED` (I16-02);
* `EvidenceState` keeps `STRUCTURAL_ONLY`, `VERIFIED` and `REFUSED` as three
  states, and the model refuses a `VERIFIED` verdict that has not recomputed
  every cited digest (I16-14);
* tampered bytes refuse with `EVIDENCE_CONTENT_MISMATCH` (I16-03), a missing
  metadata row with `BLOB_UNRESOLVED` (I16-04), one revision claimed by two
  payloads with `CONTRADICTORY_EVIDENCE` (I16-12);
* provider, venue, instrument, source-revision, code-version and generation
  disagreement each refuse with their own cause (I16-05 … I16-10);
* `assemble_lineage` returns **no record** for a refused chain, so a record
  cannot enter a generation by naming references that do not resolve
  (I16-15, I16-16);
* a record without a durable native identity has no reproducible identity and is
  refused rather than patched (I16-17).

### I17 — similarity is not identity (20/20)

Cross-provider and cross-venue observations never meet, even with identical
values and identical native event ids (I17-01, I17-02). Hard identity with two
acquisition channels collapses the **economic event** while keeping the member
(I17-03); a soft fingerprint and a no-key row collapse nothing (I17-04, I17-05).
Contradictory values under one revision are reported and never resolved
(I17-06). Revisions append, order by knowledge time, keep their predecessor
(I17-07, I17-08), and published history refuses removal (I17-09), accepts
addition (I17-10), and rejects an uncollapsed representative (I17-18).
`AS_KNOWN_THEN` selects the revision known at the cutoff and defers the later
one (I17-11, I17-12), refuses a naive cutoff (I17-13), refuses to order revisions
without knowledge time (I17-14), and is invariant under input permutation
(I17-19).

### I18 — publication is one link (19/21)

Staging is byte-deterministic under row permutation and across 24 orderings
(I18-02, I21-03); the record carries no build time and refuses a descriptor that
does (I18-03, I18-03b). Empty generations, unassembled rows, foreign-generation
rows and duplicate ids are refused (I18-04 … I18-07). Publication verifies and
returns a receipt (I18-08), is idempotent for identical content (I18-09), refuses
the same id with different content (I18-10), and leaves **nothing visible** when
the publication link fails (I18-11). A substituted record fails its own digest
(I18-12), corrections must name a published generation and stay additive
(I18-13, I18-14), an unresolvable input manifest is refused (I18-15), and
export/restore round-trips into a fresh root (I18-17).

### I19 — the boundary refuses rather than substitutes (17/19)

An unverified generation is refused before any row is read (I19-11). Unpublished
generations, absent families and foreign fields are typed refusals (I19-02 …
I19-04). Stale and out-of-coverage rows are excluded with their own reasons
(I19-07, I19-15), a blocking flag excludes a row unless `ANY_RECORDED` is chosen
(I19-14), replay eligibility terminates in `INTEGRATION_REQUIRED` (I19-08), an
unobserved scope is a typed absence and never a zero row (I19-09), a query never
borrows another generation's rows (I19-10), and a supersession pair is not
double counted (I19-12).

### I21 — the chain properties hold (7/7)

Identity and generation digests are invariant across
`PYTHONHASHSEED=0/1/12345/999` and `TZ=UTC/Asia-Tokyo/Europe-Berlin/America-Sao_Paulo`
(I21-02), and across all 24 row orders (I21-03). Provider/venue, revision and
generation each move the identity (I21-04 … I21-06), and the sensor tree carries
no hashing, wall clock, randomness or network — an AST scan of imports and clock
calls, not substring matching (I21-07).

---

## 6. What is not established

* **No ratification.** These checkpoints have no operator review. A green
  control here means the code refuses what the brief says it must refuse; it is
  not an acceptance.
* **No provider evidence.** This run captured nothing. The I20 inventory in
  `b5_wave1_acceptance_r2/CAPTURED_EVIDENCE_MANIFEST.json` is unchanged and still
  unratified; a capture proves what a provider returned at one instant, not what
  a field means.
* **Synthetic only.** I17/I18/I19 were exercised on audit-authored records. A
  synthetic correction history is not evidence of provider revision behaviour,
  and no statement here describes what OKX, Binance, Kraken or Deribit do.
* **Replay stays deferred.** `REPLAY_RECORD_BINDING_ESTABLISHED` is `False`
  everywhere; every replay-eligibility path ends in `INTEGRATION_REQUIRED`.
* **No canonical reconciliation.** No full regression was launched, and no Wave 1
  raw execution bundle exists to reconcile against. The required inputs remain
  the list in the Wave 1 R2 package's `results/09`.
* **Manifest activation and custody authorization** were not approached.

### One audit-side lesson, recorded because it changed a control

`model_copy(update=...)` does **not** re-validate. An audit fixture built that
way carried `identity_quality=VERIFIED` with no `contract_instance_id`; staging
accepted it and the query boundary reported `CORRUPT_ROW` when it re-parsed the
row. The boundary behaved correctly — it refused a row that does not validate
rather than trusting the bytes it had just read — and the audit rebuilt the
fixture through the model instead. Note for future runs: a generation can be
written from a row that only fails validation on the way back in.

---

## 7. Reproduction

```bash
B5_WAVE2_LAB=<wave2 worktree>/quant-lab \
B5_OUT=<this directory>/results \
python probes/probe_wave2.py.txt
```

Requirements: `python` 3.11, `pydantic` 2.x. No network, no wall clock in any
assertion, no writes outside `B5_OUT` and the system temp directory.

Exit code is `1` when any control fails, which is the expected outcome here: four
controls measure a capability the candidate does not have. The full per-control
record (expected, observed, status, note) is `results/12_wave2_execution.json`.

Determinism of this package:

```bash
B5_OUT=/tmp/w2b python probes/probe_wave2.py.txt      # second run
diff results/12_wave2_execution.json /tmp/w2b/12_wave2_execution.json   # identical
```

---

## 8. Package contents

| File | What it is |
|---|---|
| `README.md` | this report |
| `60_FINDINGS.json` | 4 defects, 6 observations, 3 closed Wave 1 gaps, verified capabilities, non-claims |
| `PRIOR_EVIDENCE_LINK.json` | links and digests of the Wave 1 corpus and the Wave 1 R2 audit package |
| `results/01_audited_tree.json` | target branch, commit, per-module digests, clean-worktree measurement |
| `results/11_i21_determinism.json` | one fingerprint across four hash-seed/timezone environments |
| `results/12_wave2_execution.json` | all 86 controls with expected and observed answers |
| `probes/probe_wave2.py.txt` | the reproducible probe (audit-authored fixtures and oracle) |
| `EVIDENCE_DIR.sha256` | digest manifest over this package |

---

## 9. Disposition

**Wave 2, as published at `e72895ae8`, is technically sound in its refusals and
incomplete in its reporting.**

The safety-relevant behaviour held on every control: nothing is collapsed on a
soft key, no revision is overwritten, no generation becomes visible before its
commit link, no unverified generation is queried, no row is borrowed across
generations, and no absence is rendered as a zero. The four failures are all in
what the code *says* about itself — a dead invariant (F1), an under-specified
count (F2), and an absence vocabulary that misreports both the withheld row and
two scopes that never existed (F3, F4).

Nothing here authorises ratifying Wave 2. The defects are small and local; F3 and
F4 should be fixed before any consumer builds a completeness matrix from this
boundary, because a fabricated absence is indistinguishable from a real one at
the point of use.
