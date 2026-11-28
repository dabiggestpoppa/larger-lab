# SENSOR-B5-WAVE2-R1 — implementation evidence

**Mission:** `SENSOR-B5-WAVE2-LINEAGE-GENERATION-QUERY-R1`
**Directive:** `AUTHORIZE_B5_WAVE2_BOUNDED_IMPLEMENTATION`
**Branch:** `agent/crypto-sensor-fabric-b5-wave2-r1`
**Base:** Wave 1 published lineage `bc53ada805b8309e6aaf4d31684afb27a2b0e370`
**Ratified P3:** `e8abe280f3b64f497756dcad8f5824899112afd4` (not reopened, not re-decided)
**RUN_DATE literal:** `2026-11-28`

This package records what Wave 2 **implemented**, what it **refused to claim**, and
how each statement was **measured**. It is not a planning package and claims no
gate.

---

## 1. Checkpoint ladder

| Checkpoint | Surface | Modules (exact file) | Commit |
|---|---|---|---|
| base | Wave 1 published lineage | — | `bc53ada805b8309e6aaf4d31684afb27a2b0e370` |
| I16 | lineage resolution + deterministic identity | `lineage/__init__.py`, `lineage/evidence.py` | `ca29ba193` |
| I17 | duplicate / revision engine | `duplicates/{__init__,enums,models,engine}.py` | `efc3b9fc4` |
| I18 | generation writer + atomic publication | `generation/{__init__,models,writer}.py` | `e0cc833a0` |
| I19 | canonical T1 query boundary | `query/{__init__,models,boundary}.py` | `376e7528e` |
| I21 | end-to-end controls across I16–I19 | `test_b5_i21_wave1_controls.py` (extended) | `78279d7e6` |

Each checkpoint is a separate commit so it stays reviewable on its own, and the
governance amendments travel with the checkpoints they authorize.

## 2. What each checkpoint actually does

**I16 — verified resolution, not string presence.** `resolve_lineage` walks T1
record → raw projection → acquisition → exact evidence blob → digest → source
revision identity → provider/instrument consistency → code/config/registry/
methodology versions → normalization-generation identity, against a read-only
`LineageEvidenceSource`. Refusals are typed (22 codes); a non-empty string is
never treated as verified evidence. `EvidenceState.STRUCTURAL_ONLY | VERIFIED |
REFUSED` separates structural completeness (`assert_lineage_complete`, unchanged
Wave 1 law) from evidence resolution. `compute_record_identity` derives the T1 id
from the frozen identity key only — not from execution order, not from lineage
addresses, not from the clock — and `lineage_gate_disposition` computes
`LINEAGE_GATE` from measured facts while the published constants stay
`NOT_CLOSED` / `False`.

**I17 — duplicates and revisions without destructive collapse.** Eight-member
duplicate taxonomy, hard/soft/no-key strengths, knowledge-time ordering,
append-only history. A group's `collapse` never removes a member; soft and no-key
groups never collapse; cross-venue similarity never collapses; a changed payload
under one identity is refused at the identity law before registration
(`RecordIdentityConflict`), and a contradictory value inside one revision is
reported (`CONTRADICTORY_VALUE`), never resolved by picking one. The deferred
replay binding is untouched.

**I18 — immutable publication.** `stage_generation` builds canonical partition
bytes (LF-only, JSON, SENSOR-B5-I18 schema) and a `T1GenerationRecord` whose bytes
exclude build time (the timestamp lives in `PublicationReceipt`), so a generation
is byte-reproducible. Visibility is exactly one `publish_no_replace` link — the
Bloc 4 atomic primitive — so a corrected generation is additive and a same-id
republication either idempotently matches or is refused. `verify` re-derives every
partition checksum and the record's own `row_count`/digest laws; `export`/
`restore` recover a bundle into a fresh root.

**I19 — the only supported read path.** `query_t1` requires generation identity,
sensor family and revision mode; `AS_KNOWN_THEN` requires a knowledge cutoff and is
enforced on `market_available_at`, so a later correction cannot enter an earlier
cutoff. Withheld rows are reported by id (`deferred_record_ids`), a scope with no
row yields a **typed absence** (never zero, never another provider's or
generation's row), a requested field must exist on the family's canonical record,
and `require_replay_eligibility` terminates in `INTEGRATION_REQUIRED` while
`REPLAY_RECORD_BINDING_ESTABLISHED` is `False`.

## 3. Focused test accounting (measured, not asserted)

`B5_WAVE2_R1_TEST_ACCOUNTING.json` is produced by running each suite; the numbers
below are read from that artifact.

| Suite | Tests |
|---|---|
| `test_b5_i16_lineage_resolution.py` | 53 |
| `test_b5_i17_duplicates_revisions.py` | 38 |
| `test_b5_i18_generation_publication.py` | 31 |
| `test_b5_i19_canonical_query.py` | 28 |
| `test_b5_i21_wave1_controls.py` | 26 |
| `test_b5_wave2_scope_audit.py` | 15 |
| **Total (Wave 2 suites)** | **191 passed, 0 failed** |

Whole-package regression at this tree: `1850 passed` for
`tests/crypto_sensor_fabric/normalization/` (Wave 1 tests unchanged and green).

## 4. Scope admission and governance

`B5_WAVE2_R1_SCOPE_ADMISSION.json` pins, by SHA-256, the 19 Wave 2 paths (7 test
paths + 12 production modules) and the 12 governance paths this wave touched. The
admission is **prospective and exact-file**: `test_b5_wave2_scope_audit.py` asserts
each package's module set exactly, refuses a fourth module, and refuses the I20/
I22/I23 surfaces.

Governance amended with the checkpoints (each with its reason recorded in-file):

- `test_b5_i01_scope_audit.py` — named allowlist gains `duplicates`, `generation`, `query`;
- `test_b5_i05_scope_audit.py`, `test_b5_i10_scope_audit.py` — prospective Wave 2 prefixes + `WAVE2_EXACT_PATHS`;
- `test_b5_i08_scope_audit.py`, `test_b5_i09_scope_audit.py` — deferred lists and sealed-tree delta;
- `test_b5_wave1_scope_audit.py` — lineage pinned at its two admitted modules;
- `b5_i06_replay_safety.py` + its suite — disclosed src prefixes and `WAVE2_DISCLOSED_SHA256` / `_EVIDENCE_SHA256` pins.

Mechanically republished (inventory/digest bindings only, through each artifact's
own producer): `bloc_05_time_validation.json`, `bloc_05_semantic_validation.json`,
`bloc_05_replay_safety_validation.json`, `BLOC_05_I06_SCOPE_AUDIT.json`. No
historical byte was rewritten by hand; each republish is a producer run whose
diff is exactly the disclosed inventory line(s).

`BLOC_04_I11R2_GOVERNANCE_BINDING_AUDIT.json` is republished the same way its own
established mechanism prescribes: `python_files_scanned` moves 1125 → 1142 for the
seventeen tracked Python files this wave adds, and the file differs from the I05
base in exactly that one line pair (the I05 scope audit measures it).

## 5. Gate dispositions (nothing is claimed)

| Gate | Disposition | Why |
|---|---|---|
| `IDENTITY_GATE` | still open | identity laws implemented; no approved provider corpus |
| `TIME_GATE` | still open | Wave 1 mechanism; canonical rows still synthetic |
| `SEMANTIC_GATE` | still open | no methodology admission this wave |
| `UNIT_GATE` | still open | `B5_I08_UNITS_V1` remains unadmitted |
| `LINEAGE_GATE` | `NOT_CLOSED` | no approved provider evidence; replay binding deferred |
| `DUPLICATE_REVISION_GATE` | not earned | engine implemented; no provider-backed corpus |
| `REPLAY_SAFETY_GATE` | not earned | `REPLAY_RECORD_BINDING_ESTABLISHED` is `False` |
| `GOLDEN_T0_T1_GATE` | not earned | I20 corpus is another stream's work |

`LINEAGE_GATE` is computed by `lineage_gate_disposition` over measured facts and is
explicitly **not** closed over a partial or synthetic-only sensor set;
`REPLAY_RECORD_BINDING_ESTABLISHED` is not flipped as an integration shortcut, and
`query_t1` refuses strict replay while it is `False`.

## 6. Deferred authority contracts (untouched)

- `REPLAY_EVIDENCE_RECORD_BINDING_V1` — deferred. The interfaces it will eventually
  affect are `consumer.policy.REPLAY_RECORD_BINDING_ESTABLISHED` (the guard), the
  T1 envelope's `source_revision_state`/`quality.replay_quality` coordinates, and
  `query_t1`'s `require_replay_eligibility` path. No schema was invented here.
- `OPERATOR_CUSTODY_SOURCE_AUTHORITY_RECORD_V1` — deferred. It will affect
  `generation/` input-manifest provenance and the authority loader's approval set;
  I18 reuses the existing storage security controls and activates no custody
  authority.
- `B5_I08_UNITS_V1` admission — deferred. No USD-derived field is manufactured from
  a native-unit observation anywhere in I16–I19, and no unauthorized semantic field
  can be projected through the query boundary.

## 7. Verification status (honest)

- Executed in this session: the focused Wave 2 suites (191) and the whole
  normalization package (1850) on this working tree, plus the four artifact
  producers and the Wave 2 evidence producer (all exit 0).
- **Executed after this package was written:** the Wave 1 canonical verification run
  (serial, one worker, numerical thread caps of one, 5,400 s partition timeout,
  external artifact directory, guarded-evidence restoration, external collection
  anchor) on the frozen tree `bc53ada805b8309e6aaf4d31684afb27a2b0e370`. It measured
  the universe instead of inheriting it: **5,096 nodes**, digest `33c37400…`,
  `COMPLETE` / `ANCHORED_COMPLETE` / `GREEN`, 5,085 passed, 11 explained skips, 0
  missing or extra, restoration verified, and an independent `verify --require-anchor`
  from a second worktree. The record is `evidence/bloc_05/b5_wave1_canonical_r1/`.
  It closes no gate and is not an independent verification.
- Independent verification of Wave 1 and the I20 fixture corpus belong to Agent 2;
  its fixture package (`02d172223`) was not overwritten, and no independent
  verification is claimed.

## 8. Remaining requirements

- **I20** — independent golden T0→T1 corpus (Agent 2).
- **I22**, **I23** — not implemented, not begun, not authorized here.
- Bloc 6, live trading and capital authority remain out of scope.
