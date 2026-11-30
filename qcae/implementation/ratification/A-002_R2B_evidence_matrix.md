# A-002 v1.1 — P3-T02-R2B qualification evidence matrix

Custody: branch `agent/qcae-p3-t02-r2-external-egress`, starting HEAD
`c2a7927cd6ad09626bcdf94ccf6ac96bbb3d0034`, canonical
`34148131e99894c91847075b4a005c12ccb2a7cd`, amendment commit
`ca2d1098f2cb07c3a0e6714748ba70c6e46f8db6` (bytes unchanged).

Commits: `7106b0bd1` (I0) → `4a1a09d17` (C01) → `f6316659b` (C02) →
`354af995a` (C03) → `0a546e599` (C04) → `ff84cf42b` (C05) → `68285f36d` (C06)
→ `859b11661` (T01) → this commit (T02).

Every row below was executed **offline**. The only provider is
`FakeGitHubTransport`; no live network call was made at any point.

Qualification class:

* **fixture-only** — proven against in-memory fixtures. This is real evidence
  of the code path, not evidence of durable behaviour.
* **durable** — requires a durable store. No row in this matrix is durable.

## 1. Findings and closure

Each finding was reproduced **before** any production repair. The I0 tests
failed for the stated reason against `c2a7927cd`; they are now permanent
regressions.

| ID | Finding (R2A state) | Red-first evidence | Repair | Qualification test | Positive control | Mutation / adversarial condition | Observed outcome | Transport calls | Accounting evidence | Verdict | Class |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F13 | Code search re-used the repository admission closure; the page admission was built, validated and discarded; both surfaces shared one envelope identity | `test_p3_t02_r2b_i0_reproducers.py::TestF13SurfaceAdmissionBinding::test_code_page_admission_binds_the_code_envelope` | C01 `4a1a09d17` | `test_p3_t02_r2b_c01_admission.py::TestCodeDispatchAttribution::test_code_transport_receives_the_code_surface_not_the_repository_one` | Repository + code grants dispatch one page each with their own envelope/decision | Code page admitted under the repository authorization | Code page carries `CODE_SEARCH`, code envelope id/digest, code decision, `/search/code` | repo 1, code 1 (control); 1, 0 (refusal) | one consumed admission per transport invocation | PASS | fixture-only |
| F13 | Repository admission could authorize code transport (and reverse) | `…::TestF13SurfaceAdmissionBinding::test_admission_binds_the_authorized_surface_not_only_source_class` | C01 | `test_p3_t02_r2b_c01_admission.py::TestSurfaceIncapacity::test_repository_admission_cannot_authorize_code_transport`; `…::test_code_admission_cannot_authorize_repository_transport` | Each admission authorizes its own surface | Swap the surface/endpoint on the guarded boundary | `EgressAdmissionError` before transport | 0 | none (nothing reserved) | PASS | fixture-only |
| F13 | A page admission was never consumed (validate-and-discard) | `…::test_every_page_admission_is_consumed_exactly_once` | C01 | `test_p3_t02_r2b_c01_admission.py::TestSingleConsumption::test_unconsumed_admission_is_refused_at_dispatch`; `…::test_a_second_consumption_is_refused` | Consumed admission authorizes dispatch | Unconsumed / re-consumed admission | refused at the boundary | 0 | admission state | PASS | fixture-only |
| F14 | Each envelope recomputed `deadline = now + wall_clock`; code envelope silently extended the run | `test_p3_t02_r2b_i0_reproducers.py::TestF14ImmutableRunDeadline::test_building_a_later_envelope_does_not_extend_the_deadline` | C02 `f6316659b` | `test_p3_t02_r2b_c02_deadline.py::TestPositiveControl::test_deadline_fixed_at_run_admission_is_inherited_by_both_surfaces` | One deadline fixed at run admission | Build a second surface envelope later | identical `run_deadline_utc` for both surfaces | n/a | owner-declared deadline | PASS | fixture-only |
| F14 | Pages reserved a fixed 1 s and settled 0 s | `…::TestF14ImmutableRunDeadline::test_guarded_call_receives_a_bounded_timeout` | C02 | `…::test_bounded_timeout_equals_remaining_run_time`; `…::test_settlement_charges_measured_elapsed_not_zero` | Timeout equals remaining run time | Advance the injected monotonic clock during the attempt | timeout shrinks; settlement records measured elapsed | 1 | settled wall-clock = measured, capped by reservation | PASS | fixture-only |
| F14 | Transport had no bounded-wait contract | `…::test_transport_without_bounded_wait_is_refused` | C02 | `test_p3_t02_r2b_c02_deadline.py::TestUnboundedTransportRefused::test_zero_calls_when_transport_cannot_bound_its_wait` | Bounded transport dispatches | Transport without `supports_bounded_wait` | refused before dispatch | 0 | none | PASS | fixture-only |
| F14 | Deadline exhaustion (before search, between pages, before code, after timeout, after deadline, reinstantiated adapter) | `…::TestF14ImmutableRunDeadline::test_run_budget_owner_exposes_the_shared_deadline` | C02 | `…::TestDeadlineExhaustedBeforeSearch`, `…::TestDeadlineExhaustedBetweenPages`, `…::TestDeadlineExhaustedBeforeCodeSearch`, `…::TestClockAdvancesDuringRequest`, `…::TestReinstantiationDoesNotExtendDeadline`, `…::TestAdmittedRequestTimesOut`, `…::TestSubsequentTransportDeniedAfterDeadline` (8 cases) | Deadline with room admits | Advance past the deadline at each stage | zero further calls; an attempted call stays spent | 1 (control), 0 (after expiry) | settled call remains spent | PASS | fixture-only |
| F15 | Source quotas came from adapter-local counters; a second adapter replenished capacity | `test_p3_t02_r2b_i0_reproducers.py::TestF15SharedSourceBudget::test_second_adapter_instance_cannot_replenish_source_quota` | C03 `354af995a` | `test_p3_t02_r2b_c03_budget.py::TestGlobalAndSourceCapacity::test_new_adapter_instance_cannot_replenish_source_capacity` | global 4 calls → 2 calls for the source | Re-instantiate the adapter over the same run | second adapter dispatches 0 pages | 1 then 0 | source ledger `CALLS` 0 remaining, global 1 | PASS | fixture-only |
| F15 | No plan/budget identity binding; caller-selected IDs silently retargeted the run | `…::test_wrong_plan_or_budget_identity_is_refused` | C03 | `test_p3_t02_r2b_c03_budget.py::TestRunIdentityBinding::test_wrong_budget_identity_is_refused`; `…::test_wrong_plan_identity_is_refused`; `…::test_adapter_cannot_admit_under_a_different_plan` | Correct identity reserves | Wrong budget id / plan id | `ReserveError`; adapter `RATE_LIMITED` | 0 | none | PASS | fixture-only |
| F15 | Duplicate attempt could create a second dispatch reservation | `…::test_duplicate_attempt_identity_is_refused` | C03 | `test_p3_t02_r2b_c03_budget.py::TestRunIdentityBinding::test_duplicate_attempt_identity_is_refused` | first attempt reserves | repeat the same attempt id | `ReserveError` | n/a | attempt set | PASS | fixture-only |
| F15 | NaN/inf accepted as quantities | `…::test_non_finite_quantities_are_refused` | C03 | `test_p3_t02_r2b_c03_budget.py::TestRunIdentityBinding::test_non_finite_quantities_are_refused` | finite quantity reserves | NaN, +inf, −inf | `ReserveError` | n/a | none | PASS | fixture-only |
| F15 | Global ceiling could be exceeded by concurrent reservations | (not present in R2A; added as ratchet) | C03 | `test_p3_t02_r2b_c03_budget.py::TestConcurrentReservation::test_concurrent_reservations_respect_source_ceiling`; `…::test_concurrent_reservations_respect_global_ceiling` | 32 real threads through one barrier | contention on a 5-call source quota / 3-call global share | exactly 5 / exactly 3 admitted | n/a | ledgers at 0 and 5 (resp. 3) remaining | PASS | fixture-only |
| F17 | Adapter checked only `outcome is GRANT`; digest, issuer, domain, policy, window and exact-decision standing were unenforced | `test_p3_t02_r2b_i0_reproducers.py::TestF17DecisionValidation::test_changed_envelope_digest_is_refused` | C04 `0a546e599` | `test_p3_t02_r2b_c04_decision.py` (18 cases: structure, envelope id/digest, issuer, domain, policy id/version, window, standing) | untouched fixture dispatches 1 page | one decision property mutated per case | `NOT_CONFIGURED`, zero calls | 0 | none | PASS | fixture-only |
| F17 | A decision with changed expiry still dispatched | `…::test_changed_expiry_beyond_envelope_deadline_is_refused` | C04 | `test_p3_t02_r2b_c04_decision.py::TestValidityWindow::test_expiry_beyond_envelope_deadline_is_refused`; `…::test_zero_length_window_is_refused` | `issued_at < expiry <= envelope.deadline_utc` | expiry → 2099 / expiry = issued_at | `NOT_CONFIGURED` | 0 | none | PASS | fixture-only |
| F17 | Standing was not bound to the exact issued decision | `…::test_changed_authority_domain_is_refused` | C04 | `test_p3_t02_r2b_c04_decision.py::TestDecisionReconstruction::test_changed_decision_is_not_standing_even_with_valid_id` | unchanged decision is standing | change expiry only, keep decision id | `check_standing` false | 0 | none | PASS | fixture-only |
| F17 | Revocation ordering versus admission | (new under R2B) | C04 | `test_p3_t02_r2b_c04_decision.py::TestStanding::test_revocation_before_admission_denies`; `…::test_revocation_after_completion_is_not_retroactive` | active grant dispatches 1 page | revoke before the search / after completion | before: zero calls; after: completed outcome unchanged, next attempt denied | 1 (control), 0 (revoked) | none for the denied attempt | PASS | fixture-only |
| F18 | `RunBudgetOwner.reserve` did not declare the identity the adapter passes | `test_p3_t02_r2b_i0_reproducers.py::TestF18PortConsistency::test_reserve_port_declares_the_normative_identity_contract` | C06 `68285f36d` | `test_p3_t02_r2b_c06_port.py::TestPortContract::test_reserve_port_declares_the_normative_identity_contract`; `…::test_default_owner_matches_the_port_signature` | signature contains every identity field | compare port and implementation signatures | no drift | n/a | n/a | PASS | fixture-only |
| F18 | No independent conformance evidence | `…::test_check_standing_port_accepts_the_exact_decision` | C04/C06 | `test_p3_t02_r2b_c06_port.py::TestAdapterAgainstIndependentOwner::test_adapter_dispatches_through_a_foreign_conforming_owner`; `…::test_foreign_owner_enforces_the_same_denials`; `…::test_independent_owner_satisfies_the_port` | `StrictBudgetOwner` (independent ledger) dispatches a real page | global 1 call → 0 source capacity | `RATE_LIMITED`, zero calls | 1 (control), 0 (denied) | independent ledger | PASS | fixture-only |
| C05.1 | Malformed entries silently dropped from inspection accounting | `test_p3_t02_r2b_i0_reproducers.py::TestC05ProviderTruth::test_malformed_entries_are_counted_against_inspection_budget` | C05 `ff84cf42b` | `test_p3_t02_r2b_c05_provider_truth.py::TestInspectionAccounting::test_malformed_entries_are_counted_against_inspection_budget` | 3 valid entries → 3 inspected | 2 of 3 entries malformed | 3 inspected, 1 lead, 1 call | 1 | RESULTS settled = 3 | PASS | fixture-only |
| C05.2 | A page of unusable entries reported exhaustive `NO_RESULTS` | `…::test_page_with_unusable_entries_is_not_exhaustive_no_results` | C05 | `test_p3_t02_r2b_c05_provider_truth.py::TestInspectionAccounting::test_malformed_only_page_is_not_an_exhaustive_empty_search` | usable entry → `OK` | all entries unusable | `PARTIAL_RESULTS`, 0 leads, note explains | 1 | RESULTS settled = 3 | PASS | fixture-only |
| C05.3 | Entries beyond the admitted page allowance were processed | `…::test_entries_beyond_the_admitted_page_allowance_are_not_processed` | C05 | `test_p3_t02_r2b_c05_provider_truth.py::TestInspectionAccounting::test_entries_beyond_the_admitted_page_allowance_are_not_processed` | provider returns ≤ allowance | provider returns 20 for an admitted 10 | 10 inspected, `PARTIAL_RESULTS`, "result limit reached" | 1 | RESULTS settled ≤ 10 | PASS | fixture-only |
| C05.4/5 | A later-page 401/403 erased prior findings and their spend | (found during inspection; new) | C05 | `test_p3_t02_r2b_c05_provider_truth.py::TestLaterPageFailure::test_401_on_later_page_preserves_findings_and_spend`; `…::test_403_rate_limit_on_later_page_preserves_findings`; `…::test_first_page_failure_has_no_findings_and_no_fabrication` | page 1 usable → `OK` | page 2 returns 401 / 403(exhausted) / 500 | `PARTIAL_RESULTS`, leads retained, note records failure; first-page failure stays terminal with 0 leads | 2 (later-page), 1 (first-page) | page 1 spend retained | PASS | fixture-only |
| C05.6 | Skipped code coverage was not distinguished from completed coverage | (found during inspection; new) | C05 | `test_p3_t02_r2b_c05_provider_truth.py::TestCodeCoverageHonesty::test_code_surface_searched_when_authorized`; `…::test_code_surface_skipped_is_stated_as_incomplete`; `…::test_unauthorized_code_surface_is_not_silently_complete` | code grant + tier 3 → 1 code page | no code grant / tier 1 | code calls 0, note states not attempted or not authorized, `PARTIAL_RESULTS` | repo 1, code 0 | RESULTS settled = 1 | PASS | fixture-only |
| C05.7 | Retry-After / secondary rate limit handling unqualified | (found during inspection; new) | C05 | `test_p3_t02_r2b_c05_provider_truth.py::TestProviderExhaustion::test_rate_limit_exhaustion_stops_further_calls`; `…::test_retry_after_is_a_duration_not_an_epoch` | no exhaustion signal → 2 pages | `X-RateLimit-Remaining: 0` after page 1 | 1 call only, `PARTIAL_RESULTS`; 429 yields `RATE_LIMITED` with a duration | 1 | page 1 spend retained | PASS | fixture-only |
| C05.8 | Provenance firewall (no fabricated artifact, revision or verification) | (preserved from R2A) | C05 | `test_p3_t02_r2b_c05_provider_truth.py::TestProvenanceFirewall::test_leads_carry_no_fabricated_revision_or_verification` | lead produced | inspect lead fields | revision empty, popularity raw, note states the ref is non-durable | 1 | n/a | PASS | fixture-only |
| T01 | No cross-component chronology evidence | (qualification gap) | T01 `859b11661` | `test_p3_t02_r2b_t01_witness.py::TestRepositoryPageSequence` (3 cases); `test_p3_t02_r2b_t01_witness.py::TestCodePageSequence` (3 cases) | one run, one witness | assert the nine-step order with identities | 9 steps in recorded order for a repository page and for a code page | repo 1, code 1 | settlement status recorded per page | PASS | fixture-only |

## 2. A-002 §10 matrix rows (as carried in the ratification record §4)

The prior record mapped laws 1–6 to acceptance locations. Those rows are
restated here against the R2B evidence, including the rows that remain
blocked.

| # | Law | Evidence | Verdict | Class |
|---|---|---|---|---|
| 1 | No external transport without validated baseline + plan-authorized query | `test_p3_github_adapter.py` baseline gates (unchanged, still passing); `test_p3_t02_r2b_c01_admission.py` | PASS | fixture-only |
| 2 | No transport without explicit egress permission; fail closed | `test_a002_adversarial.py` (unconfigured denies); `test_p3_t02_r2b_c04_decision.py` | PASS | fixture-only |
| 3 | No permission expansion by wildcard/scope/fallback/retry | `test_p3_t02_r2b_c01_admission.py::TestSurfaceIncapacity`; `test_p3_r1_adversarial_boundary.py` | PASS | fixture-only |
| 4 | Enforceable admission for every budget dimension | `test_p3_t02_r2b_c03_budget.py` (global + per-source, all dimensions, exact money) | PASS | fixture-only |
| 5 | Every attempted call has attributable authorization, reservation and outcome custody | `test_p3_t02_r2b_t01_witness.py`; `test_p3_t02_r2b_c02_deadline.py` | PASS | fixture-only |
| 6 | Outputs are leads, not proof | `test_p3_t02_r2b_c05_provider_truth.py::TestProvenanceFirewall` | PASS | fixture-only |
| 7 | Durable grant store | — | **BLOCKED** — separate operator-reviewed migration decision required; in-memory fixtures are not a trust root | blocked |
| 8 | Durable budget settlement store | — | **BLOCKED** — process-local ledgers are not durable accounting; a durable store needs a separate migration decision | blocked |
| 9 | Live provider egress | — | **BLOCKED** — not authorized under this tranche; every row above is offline | blocked |

No persistence-dependent row is marked PASS on in-memory fixtures.

## 3. Regression results (offline)

| Suite | Command | Result |
|---|---|---|
| F13–F18 red-first reproducers | `pytest qcae/tests/unit/test_p3_t02_r2b_i0_reproducers.py` | 20 passed |
| R2B C01–C06, T01 qualification | `pytest qcae/tests/unit/test_p3_t02_r2b_c0*.py test_p3_t02_r2b_t01_witness.py` | 92 passed |
| A-002 adversarial | `pytest qcae/tests/unit/test_a002_adversarial.py` | 55 passed |
| R1 adversarial boundary | `pytest qcae/tests/unit/test_p3_r1_adversarial_boundary.py` | 48 passed |
| T01 original adversarial | `pytest qcae/tests/unit/test_p3_t01_adversarial.py` | passed (full run) |
| P3-R4 durability/scheduling/adversarial | `pytest qcae/tests/unit/test_p2r4_*.py` | 40 passed |
| Architecture guards | `pytest qcae/tests/architecture` | 23 passed |
| Acceptance | `pytest qcae/tests/acceptance` | 14 passed |
| Full QCAE suite | `pytest qcae/tests` | **1734 passed, 0 failed** |
| Ruff (all R2B-touched files) | `ruff check <paths>` | clean |

Pre-R2B baseline was `1622 passed`. R2B adds 112 tests (20 reproducers + 92
qualification) and no pre-existing test was removed or weakened; three
expectations were corrected where the ratified R2B rule supersedes R2A (see
the appended review entry in the ratification record).

## 4. What this matrix does not claim

1. **No live provider access.** No GitHub request was issued. Provider
   behaviour is modelled by `FakeGitHubTransport`.
2. **No durable qualification.** Both persistence rows are BLOCKED. Every PASS
   above is fixture-only.
3. **No remote cancellation.** Deadline enforcement bounds *our* waiting and
   dispatch. It does not guarantee a remote provider stops processing an
   abandoned request.
4. **No retroactive revocation.** Revocation linearizes before admission; it
   does not undo external activity that already occurred.
5. **No P3-T03, no P3 freeze, no canonical merge.** Not attempted.

## 5. R2C review entry (appended, 2026-11-29)

This entry is appended. Nothing above it was edited, and the historical
R2B evidence stands as recorded.

**Starting state.** Branch `agent/qcae-p3-t02-r2-external-egress`, HEAD
`1afce9d98897100760ada19e5cb311d9e62b03cd` (R2B), canonical
`34148131e99894c91847075b4a005c12ccb2a7cd`, amendment
`ca2d1098f2cb07c3a0e6714748ba70c6e46f8db6` (blob
`d39726437477cb7ff674f43987eb778d13664565`) unchanged. Baseline
`1734 passed`.

**Findings reproduced (R2C-I0).** The I0 suite
`qcae/tests/unit/test_p3_t02_r2c_i0_reproducers.py` (31 tests) was written
before any R2C repair and failed against the R2B baseline for the stated
reasons:

- **F19** — no atomic one-use transport claim; the consumed page admission
  was never claimed for transport, the envelope's own `max_page_size` was
  not enforced, and the authoritative reservation state was never verified
  at the boundary. (PROVEN — counterexamples A–F; the executable query
  digest comparison, surface substitution rejection and unknown-kind
  rejection were already enforced and are REFUTED, kept as evidence.)
- **F20** — the run budget owner was not bound to the authorized plan's
  actual constraints; plan digest, ceilings, source shares, monetary policy
  and deadline could be widened or mismatched without refusal. (PROVEN —
  counterexamples 1–8.)
- **F21** — standing and the run deadline were not re-verified at the final
  dispatch transition, and the local wait was not recomputed at the
  boundary. (PROVEN — counterexamples; revocation-after-completion
  non-retroactivity and revocation-before-admission denial were already
  enforced and are REFUTED.)
- **F22** — exact micro-USD and integral discrete dimensions were already
  enforced (REFUTED); settlement did not reject non-finite quantities or
  fractional discrete actuals (PROVEN — counterexamples 1–2).

**Closure (commits).**

- R2C-C01 (`admission.py`, `ports/external_egress.py`):
  `claim_admission_for_transport` (atomic one-use claim), `claimed`/`claimed_at`
  admission state, `assert_admission_authorizes` now requires a claimed
  admission, verifies the reservation is DISPATCHED in the shared owner, and
  enforces the envelope's `max_page_size`.
- R2C-C02 (`budget.py`, adapter): the owner exposes its bound plan
  id/digest, budget id, effective ceilings, source shares, allocation policy
  and wall-clock ceiling; the adapter refuses an owner that is not bound to
  the authorized plan or is more generous on any applicable dimension.
- R2C-C03 (`adapter.py`): grant standing and run-deadline standing are
  re-verified at the dispatch transition; the local wait is recomputed at the
  final boundary; the claim and freshness check are recorded into the shared
  witness.
- R2C-C04 (`budget.py`): settlement rejects non-finite and fractional
  discrete actuals; an invalid settlement cannot corrupt or replenish the
  ledger.
- R2C-T01 (`test_p3_t02_r2b_t01_witness.py`): the shared witness now records
  `admission_claimed` and `freshness_verified`; the extended ten-step
  sequence is asserted for a repository page.
- R2C-D01: durable persistence compatibility proposal (documentation only;
  durable qualification remains BLOCKED).

**Regression results (offline, final).**

| Suite | Command | Result |
|---|---|---|
| Full QCAE suite | `pytest qcae/tests -q` | **1765 passed, 0 failed** |
| R2C I0 reproducers | `pytest qcae/tests/unit/test_p3_t02_r2c_i0_reproducers.py -q` | 31 passed |
| R2B C01–C06, T01 qualification | `pytest qcae/tests/unit/test_p3_t02_r2b_c0*.py test_p3_t02_r2b_t01_witness.py` | 92 passed |
| A-002 adversarial | `pytest qcae/tests/unit/test_a002_adversarial.py` | 55 passed |
| R1 adversarial boundary | `pytest qcae/tests/unit/test_p3_r1_adversarial_boundary.py` | 48 passed |
| Full suite (incl. R2C) | `pytest qcae/tests -q` | 1765 passed, 0 failed |
| Ruff (all R2C-touched files) | `ruff check <paths>` | clean |

**Gates unchanged.** Durable grant store, durable budget settlement store
and live provider egress remain BLOCKED pending a separate operator-reviewed
migration decision (see `A-002_R2C_D01_durable_persistence_proposal.md`).
No P3-T03, no P3 freeze, no canonical merge was attempted.

**Disposition.** R2C OFFLINE QUALIFICATION READY — DURABLE PERSISTENCE
AWAITING OPERATOR APPROVAL.
