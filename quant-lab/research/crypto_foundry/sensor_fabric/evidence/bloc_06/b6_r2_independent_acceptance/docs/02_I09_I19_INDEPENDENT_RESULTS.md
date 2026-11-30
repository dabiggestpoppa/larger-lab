# 02 — Independent I09–I19 and full-chain results

SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT

These controls were written in this lane against the published interfaces; the R1
oracle covers I01–I08 only, so there is no oracle expectation to reproduce here.
Every row states its own expectation, the production observation and the verdict.

- Controls: **55**
- By checkpoint: CHAIN 3, I09 7, I10 5, I11 6, I12 7, I13 8, I14 4, I15 3, I16 4, I17 2, I18 3, I19 3
- Verdicts: `AGREE` 49, `DISAGREE` 6
- Disagreement: **6** — I09-03, I11-02, I13-08, I16-03, I16-04, I19-01
- Unsupported interface: **0**
- Errored: **0**

| check | checkpoint | verdict | claim | production observation |
| --- | --- | --- | --- | --- |
| `I09-01` | I09 | AGREE | two aligned exact-equivalent sources from distinct groups support cross-venue operations | {'state': 'ALIGNED', 'ops': ['VENUE_LOCAL_FEATURES', 'CROSS_VENUE_BREADTH', 'CROSS_VENUE_CONSENSUS', 'CROSS_VENUE_DISPERSION', 'NOTIONAL_SUM', 'WEIGHTED_AGGREGATION']} |
| `I09-02` | I09 | AGREE | a unit or time failure blocks reconciliation and removes usable arithmetic | {'unit': ['UNIT_MISMATCH', []], 'time': ['TIME_ALIGNMENT_FAILED', []]} |
| `I09-03` | I09 | DISAGREE | a semantic mismatch or a corroboration-only set cannot produce a numeric composite | {'semantic': 'ALIGNED', 'semantic_eligible': ['OBS-A', 'OBS-Z'], 'semantic_numeric_ops': [], 'semantic_compatibility': 'NOT_COMPARABLE', 'corroboration_state': 'CORROBOR… |
| `I09-04` | I09 | AGREE | an ambiguous dependency collapse blocks reconciliation | {'state': 'DEPENDENCY_AMBIGUOUS', 'ops': []} |
| `I09-05` | I09 | AGREE | a DATA_BLOCKED operating mode must not produce usable arithmetic | {'construction': 'ValidationError'} |
| `I09-06` | I09 | AGREE | T2Eligibility carries no numeric cross-venue field | {'numeric_fields': [], 'fields': 15} |
| `I09-07` | I09 | AGREE | no quarantined or revision-conflicted observation enters the eligible set | {'eligible': ['OBS-A'], 'excluded': ['OBS-Q', 'OBS-R'], 'state': 'INSUFFICIENT_EVIDENCE'} |
| `I10-01` | I10 | AGREE | quarantine is scoped to provider x family (or narrower), never provider-wide | {'open_interest': True, 'funding': False, 'other_provider': False} |
| `I10-02` | I10 | AGREE | release requires evidence and takes effect immediately while remaining in history | {'silent_release': 'ValueError', 'after_release': False, 'records': 1} |
| `I10-03` | I10 | AGREE | one quarantined family does not remove the provider's other sensors | {'family_scoped_marks': ['ALPHA-F'], 'feed_scoped_hits_family': False, 'cross_family_marks': []} |
| `I10-04` | I10 | AGREE | impossible values are flagged with diagnostics and never repaired | {'negative': ['IMPOSSIBLE_VALUE'], 'blank_unit': ['UNIT_MISMATCH'], 'jump': ['IMPOSSIBLE_VALUE'], 'clean': []} |
| `I10-05` | I10 | AGREE | a second active quarantine for one scope is refused | ValueError |
| `I11-01` | I11 | AGREE | twelve dimensions and six hard gates are evaluated for a clean row | {'status': 'HIGH', 'gates': 6, 'dimensions': 12, 'failed': [], 'composite': 0.944444} |
| `I11-02` | I11 | DISAGREE | a QUARANTINED replay, time, identity or semantic dimension cannot fall through a gate to PASS | {'gates': {'replay': 'PASS', 'time': 'PASS', 'identity': 'PASS', 'semantic': 'PASS', 'integrity': 'FAIL'}, 'replay': {'status': 'GOOD', 'gate': {'ACCESS': 'PASS', 'INTEG… |
| `I11-03` | I11 | AGREE | a high average cannot compensate for a failed hard gate | {'status': 'UNUSABLE', 'blocking': ['INTEGRITY'], 'composite': 0.861111} |
| `I11-04` | I11 | AGREE | unknown measurements cannot become verified measurements | {'status': 'LOW', 'gates': {'ACCESS': 'PASS', 'INTEGRITY': 'PASS', 'PIT_VALIDITY': 'PASS', 'IDENTITY_CONFIDENCE': 'PASS', 'SEMANTIC_CONFIDENCE': 'NOT_EVALUATED', 'REVISI… |
| `I11-05` | I11 | AGREE | an unverified access class is not a pass and caps the status | {'gates': {'ACCESS': 'NOT_EVALUATED', 'INTEGRITY': 'PASS', 'PIT_VALIDITY': 'PASS', 'IDENTITY_CONFIDENCE': 'PASS', 'SEMANTIC_CONFIDENCE': 'PASS', 'REVISION_STATE': 'PASS'… |
| `I11-06` | I11 | AGREE | a quarantined input fails the integrity gate regardless of its states | {'status': 'UNUSABLE', 'blocking': ['INTEGRITY']} |
| `I12-01` | I12 | AGREE | a met quorum with complete coverage, HIGH quality and no exclusions reaches FULL | {'mode': 'FULL', 'blockers': []} |
| `I12-02` | I12 | AGREE | an inherited mode is a ceiling: a child scope may hold or lower it, never lift it | {'inherited_data_blocked': 'DATA_BLOCKED', 'inherited_research': 'RESEARCH_ONLY', 'inherited_degraded': 'DEGRADED_REDUNDANT'} |
| `I12-03` | I12 | AGREE | degradation requires an explicit permission; without one a failed quorum is a data wall | {'no_permission': 'DATA_BLOCKED', 'partial': 'DEGRADED_PARTIAL', 'reduced': 'DEGRADED_REDUNDANT'} |
| `I12-04` | I12 | AGREE | a failed hard gate collapses the mode: degraded is not a licence to use unusable evidence | {'no_permission': 'DATA_BLOCKED', 'research_only': 'RESEARCH_ONLY'} |
| `I12-05` | I12 | AGREE | a gate that could not be evaluated caps the mode and needs permission to degrade | {'status': 'LOW', 'mode': 'DATA_BLOCKED'} |
| `I12-06` | I12 | AGREE | a met quorum that needed exclusions is DEGRADED_REDUNDANT, not FULL | {'mode': 'DEGRADED_REDUNDANT', 'blockers': ['COVERAGE_INCOMPLETE']} |
| `I12-07` | I12 | AGREE | incomplete coverage is a data wall unless partial coverage was explicitly permitted | {'no_permission': 'DATA_BLOCKED', 'permitted': 'DEGRADED_PARTIAL'} |
| `I13-01` | I13 | AGREE | a live route selects the preferred source with its own venue identity | {'route': 'R-LIVE-FUNDING', 'selected': ['ALPHA', 'BETA'], 'venues': ['ALPHA', 'BETA'], 'roles': ['PREFERRED', 'FALLBACK'], 'mode': 'DEGRADED_REDUNDANT'} |
| `I13-08` | I13 | DISAGREE | a healthy configured fallback is redundancy, not degradation | {'with_fallback': 'DEGRADED_REDUNDANT', 'preferred_only': 'FULL', 'reasons_with_fallback': ['PARTIAL_COVERAGE']} |
| `I13-02` | I13 | AGREE | a granularity downgrade is refused unless explicitly permitted, and reported when used | {'refused': 'DATA_BLOCKED', 'refused_reasons': ['GRANULARITY_REQUIREMENT_UNMET', 'FAILOVER_BLOCKED'], 'requested': '1m', 'available': '5m', 'permitted': 'DEGRADED_PARTIA… |
| `I13-03` | I13 | AGREE | failover changes the observation source without relabelling the venue | {'selected': ['BETA'], 'venues': ['BETA'], 'mode': 'DEGRADED_REDUNDANT', 'failed_in_replacements': False, 'continuation': True} |
| `I13-04` | I13 | AGREE | no eligible alternate is DATA_BLOCKED, never a silently narrower sensor | {'mode': 'DATA_BLOCKED', 'continuation': False, 'review': False} |
| `I13-05` | I13 | AGREE | a fallback sharing the failed source's origin is not redundancy | {'mode': 'DEGRADED_PARTIAL', 'groups': ['ALPHA'], 'review': False} |
| `I13-06` | I13 | AGREE | a specialist rescue is corroboration-only and requires human review | {'mode': 'DEGRADED_PARTIAL', 'review': True} |
| `I13-07` | I13 | AGREE | a historical request cannot be served by the live route table | {'route': 'R-HIST'} |
| `I14-01` | I14 | AGREE | one success never restores a source; the count and the good interval are both required | {'start': 'FAILED', 'after_one': 'RECOVERING', 'three_fast': 'RECOVERING', 'earned': 'HEALTHY'} |
| `I14-02` | I14 | AGREE | alternating successes and failures never reach HEALTHY and reset the run | {'status': 'FAILED', 'successes': 0} |
| `I14-03` | I14 | AGREE | a single failure on a healthy source is suppressed into RECOVERING, a second declares FAILED | {'one_failure': 'RECOVERING', 'two_failures': 'FAILED'} |
| `I14-04` | I14 | AGREE | recovery transitions are recorded only when the status changes | {'transitions': [['FAILED', 'RECOVERING'], ['RECOVERING', 'HEALTHY']]} |
| `I16-01` | I16 | AGREE | an admitted synthetic generation is replay-eligible; an unadmitted one is blocked | {'admitted': [True, 1, False], 'unadmitted': [False, 0, True], 'observation_health': 'HEALTHY'} |
| `I16-02` | I16 | AGREE | a stale row, a mutated source and a blocked replay state are not replay-eligible | {'stale': False, 'mutated': False, 'replay_blocked': False, 'replay_blocked_data_blocked': False} |
| `I16-03` | I16 | DISAGREE | a row bound to another generation is refused, not passed through | {'accepted': True, 'generation_id': 'gen-foreign-9', 'versions_generation': 'gen-synth-1', 'reason_codes': ['T1_GENERATION_VERIFIED']} |
| `I16-04` | I16 | DISAGREE | the admission is an authority, not a caller-supplied boolean | {'admission_parameter': 'admitted: bool = True', 'verified_against': 'nothing', 'synthetic_generation': True} |
| `I17-01` | I17 | AGREE | no quality module imports a network client | {'imports': {}, 'modules_scanned': 22} |
| `I17-02` | I17 | AGREE | the recorded-state boundary completes with sockets disabled | {'outcome': 'HEALTHY', 'error': None} |
| `I19-01` | I19 | DISAGREE | a future observation, a blank identifier, an unknown field and an unknown layer are all refused | {'future': 'ValueError', 'blank': 'ACCEPTED', 'extra': 'ValidationError', 'layer': 'ValueError'} |
| `I19-02` | I19 | AGREE | unknown lineage cannot be configured as an independent separator | {'unknown_as_separate': 'ValidationError', 'default_separate': ['INDEPENDENT_VENUES']} |
| `I19-03` | I19 | AGREE | equal decisions serialise identically (determinism under permutation) | {'equal': True, 'quorum_key': ['MECHANICAL_FUNDING', 'SYNTH-BTC-PERP', 'U0', '5m', 'LIVE', 'CANONICAL_RESEARCH_PANEL']} |
| `I15-01` | I15 | AGREE | every one of the five carriers invalidates a cached decision on its own | {'quality_policy_version': {'valid': False, 'invalidated': ['quality_policy_version']}, 'dependency_graph_version': {'valid': False, 'invalidated': ['dependency_graph_ve… |
| `I15-02` | I15 | AGREE | a policy bundle that does not declare itself synthetic is refused | PolicyConfigError |
| `I15-03` | I15 | AGREE | the bundle declares the version and synthetic flag every decision cites | {'synthetic': True, 'quality_policy_version': 'qp-1', 'dependency_graph_version': 'dg-1', 'comparability_registry_version': 'cp-1', 'quorum_policies': ['q-liq-u0-strict'… |
| `I18-01` | I18 | AGREE | a quality decision serialises to identical bytes across two evaluations | {'equal': True, 'bytes': 1370} |
| `I18-02` | I18 | AGREE | the shipped evidence bundle matches the frozen inventory | {'csv_files': 9, 'hashes': {'blocked_windows.csv': 'bf8590f59453a70d', 'degraded_windows.csv': '318b81e2a3ad6635', 'dependency_graph_summary.csv': '5295fdcc73e39fec', 'd… |
| `I18-03` | I18 | AGREE | every shipped summary carries exactly the columns its frozen schema declares | {'headers_match_schema': {'provider_health_summary.csv': True, 'sensor_health_summary.csv': True, 'dependency_graph_summary.csv': True, 'quorum_matrix.csv': True, 'disag… |
| `CHAIN-01` | CHAIN | AGREE | the full synthetic chain reaches a positive T2 eligibility at a met quorum | {'freshness': 'FRESH', 'observation_health': 'HEALTHY', 'independent': 2, 'quorum_met': True, 'disagreement': 'LOW_EXPECTED', 'quality': 'HIGH', 'mode': 'FULL', 'reconci… |
| `CHAIN-02` | CHAIN | AGREE | the same chain with one origin removed refuses the composite | {'mode': 'DATA_BLOCKED', 'quorum_met': False, 'reconcile_outcome': 'ValidationError', 'ops': []} |
| `CHAIN-03` | CHAIN | AGREE | the chain is deterministic across repeated execution | {'equal': True, 'bytes': 1112} |
