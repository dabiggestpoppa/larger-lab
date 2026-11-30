# 01 — Oracle-versus-production matrix (I01–I08)

SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT

The reference oracle is the frozen R1 lane imported in place; its expected outputs
were not rewritten. Each row is one oracle control re-executed against the pinned
candidate export `6acccb765`, with the oracle's expectation and the production
observation recorded separately.

- Controls: **45** (oracle controls: 45, one-to-one: True)
- Agreement: **32**
- Disagreement: **8** — I02-01, I02-02, I04-03, I05-02, I07-01, I07-04, I08-02, I08-03
- Unsupported interface: **4** — I03-04, I06-03, I07-07, I08-05
- Genuine frozen-contract limitation: **1** — I02-04

| check | checkpoint | verdict | oracle expectation | production observation |
| --- | --- | --- | --- | --- |
| `I01-01` | I01 | AGREE | {'MissingnessState': 13, 'FreshnessState': 5, 'GapLayer': 5, 'SemanticEquivalence': 4, 'IndependenceClass': 8, 'RedundancyClass': 5, 'DisagreementCla… | {'MissingnessState': 13, 'FreshnessState': 5, 'GapLayer': 5, 'SemanticEquivalence': 4, 'IndependenceClass': 8, 'RedundancyClass': 5, 'DisagreementCla… |
| `I01-02` | I01 | AGREE_DIFFERENT_ERROR_TYPE | refusal naming the blank scope field | ValidationError: 1 validation error for DecisionScope   Value error, instrument_scope contains a blank entry [type=value_error, input_value={'sensor_… |
| `I01-03` | I01 | AGREE_DIFFERENT_ERROR_TYPE | refusal naming the missing carrier | ValidationError: 1 validation error for DecisionVersions quality_policy_version   Field required [type=missing, input_value={'dependency_graph_versio… |
| `I01-04` | I01 | AGREE | identical canonical bytes | {'equal_bytes': True, 'length': 183} |
| `I01-05` | I01 | AGREE | {'CONFIRMED_MEASURED_ZERO': 'VALID_ZERO', 'CONFIRMED_EMPTY': 'PROVIDER_EMPTY_CONFIRMED', 'UNKNOWN': 'GAP_DETECTED', 'forged_zero': 'ZeroSemanticsErro… | {'CONFIRMED_MEASURED_ZERO': 'VALID_ZERO', 'CONFIRMED_EMPTY': 'PROVIDER_EMPTY_CONFIRMED', 'UNKNOWN': 'GAP_DETECTED', 'forged_zero': 'ZeroSemanticsErro… |
| `I01-06` | I01 | AGREE | six-axis scope key plus five carriers | {'scope_key': ['MECHANICAL_FUNDING', 'SYNTH-BTC-PERP', 'U0', '5m', 'LIVE', 'CANONICAL_RESEARCH_PANEL'], 'versions': {'quality_policy_version': 'qp-sy… |
| `I02-01` | I02 | DISAGREE | {'at_+5s': 'FRESH', 'at_+10s': 'LATE_WITHIN_TOLERANCE', 'at_+40s': 'STALE'} | {'at_+5s': 'FRESH', 'at_+10s': 'FRESH', 'at_+40s': 'STALE'} |
| `I02-02` | I02 | DISAGREE | {'at_+7h': 'FRESH', 'at_+8.5h': 'STALE'} | {'at_+7h': 'FRESH', 'at_+8.5h': 'LATE_WITHIN_TOLERANCE'} |
| `I02-03` | I02 | AGREE | NOT_EXPECTED | NOT_EXPECTED |
| `I02-04` | I02 | FROZEN_CONTRACT_LIMITATION | FreshnessState.UNKNOWN_CADENCE is expressible | ValidationError: 1 validation error for ObservationExpectation expected_cadence_seconds   Input should be a valid integer [type=int_type, input_value… |
| `I02-05` | I02 | AGREE | FRESH at 20 days | FRESH |
| `I03-01` | I03 | AGREE | {'state': 'VALID_ZERO', 'gap_layer': None} | {'state': 'VALID_ZERO', 'gap_layer': None} |
| `I03-02` | I03 | AGREE | PROVIDER_EMPTY_CONFIRMED | PROVIDER_EMPTY_CONFIRMED |
| `I03-03` | I03 | AGREE | {'state': 'GAP_DETECTED', 'gap_layer': 'G1_SOURCE_INTERVAL'} | {'state': 'GAP_DETECTED', 'gap_layer': 'G1_SOURCE_INTERVAL'} |
| `I03-04` | I03 | UNSUPPORTED_INTERFACE | {'state': 'GAP_DETECTED', 'gap_layer': 'G0_TRANSPORT'} | {'state': 'no transport input exists', 'gap_layer': 'G0_TRANSPORT'} |
| `I03-05` | I03 | AGREE | HISTORY_UNAVAILABLE | HISTORY_UNAVAILABLE |
| `I03-06` | I03 | AGREE | {'forward_fill': 'refused', 'interpolate': 'refused', 'relabel_venue': 'refused', 'zero_fill': 'refused', 'backfill_archive': 'allowed'} | {'backfill_archive': 'allowed', 'forward_fill': 'refused', 'interpolate': 'refused', 'relabel_venue': 'refused', 'zero_fill': 'refused'} |
| `I04-01` | I04 | AGREE | {'provider': 'PROVIDER_DOWN', 'canonical': 'HEALTHY'} | {'provider': 'PROVIDER_DOWN', 'canonical': 'HEALTHY'} |
| `I04-02` | I04 | AGREE | {'one_source': 'DEGRADED', 'none': 'DATA_BLOCKED'} | {'one_source': 'DEGRADED', 'none': 'DATA_BLOCKED'} |
| `I04-03` | I04 | DISAGREE | {'feed_of_down_provider': 'not HEALTHY', 'stale_feed': 'STALE'} | {'feed_of_down_provider': 'HEALTHY', 'stale_feed': 'STALE', 'healthy_provider_feed': 'HEALTHY'} |
| `I04-04` | I04 | AGREE | {'failing': 'INTEGRITY_FAILURE', 'sibling': 'HEALTHY'} | {'failing': 'INTEGRITY_FAILURE', 'sibling': 'HEALTHY'} |
| `I04-05` | I04 | AGREE | {'distinct_scope_keys': True, 'health_is_not_shared': True} | {'u0_key': 'U0', 'u1_key': 'U1', 'distinct_scope_keys': True} |
| `I05-01` | I05 | AGREE | {'raw': 3, 'independent': 2, 'groups': [['SYNTH-ALPHA'], ['SYNTH-BETA']]} | {'raw': 3, 'independent': 2, 'groups': [['SYNTH-ALPHA'], ['SYNTH-BETA']]} |
| `I05-02` | I05 | DISAGREE | {'mirror': 'MIRROR_DEPENDENT', 'aggregator': 'AGGREGATOR_DEPENDENT', 'venues': 'INDEPENDENT_VENUES', 'same_venue': 'SAME_VENUE_DIFFERENT_FEED'} | {'mirror': 'SAME_VENUE_DIFFERENT_FEED', 'aggregator': 'AGGREGATOR_DEPENDENT', 'venues': 'INDEPENDENT_VENUES', 'same_venue': 'SAME_VENUE_DIFFERENT_FEE… |
| `I05-03` | I05 | AGREE | {'independent': 1, 'ambiguous': True, 'class': 'RX_DEPENDENCY_AMBIGUOUS'} | {'independent': 1, 'ambiguous': True, 'class': 'RX_DEPENDENCY_AMBIGUOUS'} |
| `I05-04` | I05 | AGREE | {'raw': 2, 'independent': 1} | {'raw': 2, 'independent': 1} |
| `I05-05` | I05 | AGREE | {'raw': 2, 'independent': 1} | {'raw': 2, 'independent': 1} |
| `I05-06` | I05 | AGREE | {'ambiguous': 'RX_DEPENDENCY_AMBIGUOUS', 'honest_low': 'R1_SINGLE_INDEPENDENT'} | {'ambiguous': 'RX_DEPENDENCY_AMBIGUOUS', 'honest_low': 'R1_SINGLE_INDEPENDENT'} |
| `I05-07` | I05 | AGREE | {'0': 'R0_NONE', '1': 'R1_SINGLE_INDEPENDENT', '2': 'R2_TWO_INDEPENDENT', '3': 'R3_THREE_PLUS_INDEPENDENT'} | {'0': 'R0_NONE', '1': 'R1_SINGLE_INDEPENDENT', '2': 'R2_TWO_INDEPENDENT', '3': 'R3_THREE_PLUS_INDEPENDENT'} |
| `I06-01` | I06 | AGREE | {'EXACT_EQUIVALENT': {'STRICT_NUMERIC': True, 'CROSS_VENUE_COMPOSITE': True, 'DIRECTIONAL_CORROBORATION': True}, 'NORMALIZABLE_COMPARABLE': {'STRICT_… | {'EXACT_EQUIVALENT': {'STRICT_NUMERIC': True, 'CROSS_VENUE_COMPOSITE': True, 'DIRECTIONAL_CORROBORATION': True}, 'NORMALIZABLE_COMPARABLE': {'STRICT_… |
| `I06-02` | I06 | AGREE_DIAGNOSED_INTERFACE | {'unfrozen': 'refused', 'frozen': 'allowed'} | {'unfrozen': 'refused', 'reason': ['SEMANTIC_REVIEW_REQUIRED']} |
| `I06-03` | I06 | UNSUPPORTED_INTERFACE | NOT_COMPARABLE | no depth-shape axis in the candidate |
| `I06-04` | I06 | AGREE_DIFFERENT_ERROR_TYPE | refusal for an unknown claim | ValueError: 'SCORE_IT' is not a valid ComparabilityUse |
| `I07-01` | I07 | DISAGREE_DIAGNOSED_INTERFACE | {'quorum_met': True, 'mode': 'FULL', 'independent': 2, 'redundancy': 'R2_TWO_INDEPENDENT'} | {'quorum_met': True, 'independent': 2, 'eligible': 3, 'raw': 3, 'redundancy': 'RX_DEPENDENCY_AMBIGUOUS', 'mode_source': 'OPERATING_MODE_DECISION (I12… |
| `I07-02` | I07 | AGREE | {'quorum_met': False, 'mode': 'DATA_BLOCKED'} | {'quorum_met': False, 'independent': 1, 'eligible': 2, 'unmet': ['INDEPENDENT_SOURCES'], 'reachable_mode': 'DATA_BLOCKED'} |
| `I07-03` | I07 | AGREE | {'quorum_met': False, 'mode': 'DEGRADED_PARTIAL'} | {'quorum_met': False, 'mode': 'DEGRADED_PARTIAL'} |
| `I07-04` | I07 | DISAGREE | {'mode': 'RESEARCH_ONLY', 'label': 'R1_SINGLE_SOURCE_RESEARCH_ONLY'} | {'quorum_met': True, 'independent': 1, 'research_only_label': 'ABSENT', 'partial_mode': 'RESEARCH_ONLY'} |
| `I07-05` | I07 | AGREE | {'quorum_met': False, 'excluded': ['SYNTH-BETA'], 'reason': 'FRESHNESS_FAILED'} | {'quorum_met': False, 'excluded': ['SYNTH-BETA'], 'reasons': ['FRESHNESS_FAILED'], 'raw': 3} |
| `I07-06` | I07 | AGREE_DIFFERENT_ERROR_TYPE | refusal naming the missing floors | ValidationError: 3 validation errors for QuorumPolicy minimum_eligible_sources   Field required [type=missing, input_value={'policy_id': 'INCOMPLETE.… |
| `I07-07` | I07 | UNSUPPORTED_INTERFACE | {'upgrade_unpermitted': ['RESEARCH_ONLY', True], 'downgrade_unpermitted': ['FULL', True], 'downgrade_permitted': ['RESEARCH_ONLY', False]} | {'candidate_interface': 'decide_operating_mode(inherited_from=...) is the only route; there is no transition_mode and no downgrade permission flag'} |
| `I08-01` | I08 | AGREE | {'class': 'HIGH_ECONOMIC_HETEROGENEITY', 'outlier_verdict': 'ECONOMIC_OUTLIER_KEEP'} | {'class': 'HIGH_ECONOMIC_HETEROGENEITY', 'dispersion': 2.450980392156863, 'outliers': []} |
| `I08-02` | I08 | DISAGREE_DIAGNOSED_INTERFACE | {'class': 'SUSPECT_DATA_DIVERGENCE', 'verdict': 'DATA_OUTLIER_QUARANTINE', 'source': 'SYNTH-EPSILON'} | {'no_diagnostic_class': 'HIGH_ECONOMIC_HETEROGENEITY', 'no_diagnostic_outliers': [{'source': 'SYNTH-EPSILON', 'disposition': 'ECONOMIC_OUTLIER_KEEP'}… |
| `I08-03` | I08 | DISAGREE_DIAGNOSED_INTERFACE | {'class': 'SEMANTIC_MISMATCH', 'all_sources_retained': 4} | {'class': 'MODERATE_EXPECTED', 'eligible': ['SYNTH-ALPHA', 'SYNTH-BETA', 'SYNTH-GAMMA'], 'excluded': [{'source': 'SYNTH-ZETA', 'reason': 'SEMANTIC_IN… |
| `I08-04` | I08 | AGREE | {'class': 'INSUFFICIENT_COMPARABLE_SOURCES', 'spread': None} | {'class': 'INSUFFICIENT_COMPARABLE_SOURCES', 'spread': None} |
| `I08-05` | I08 | UNSUPPORTED_INTERFACE | {'majority_by_raw': True, 'majority_by_group': False, 'usable': False} | {'candidate_interface': 'no vote function; independence collapse + diagnostics make a raw majority unable to quarantine (see I08-02)'} |

## Verdict vocabulary

| verdict | meaning |
| --- | --- |
| `AGREE` | production reproduces the oracle's expected outcome |
| `AGREE_DIFFERENT_ERROR_TYPE` | same refusal, different exception class |
| `AGREE_DIAGNOSED_INTERFACE` | same substantive outcome through a different interface |
| `DISAGREE` | production outcome differs from the oracle expectation |
| `DISAGREE_DIAGNOSED_INTERFACE` | differs, and the cause is diagnosed in `03_MATERIAL_FINDINGS.md` |
| `UNSUPPORTED_INTERFACE` | the candidate has no interface on which the law can be exercised |
| `FROZEN_CONTRACT_LIMITATION` | the frozen text itself cannot express the oracle's state |
| `ERROR` | the control did not execute (never counted as a pass) |

Counts: `AGREE` 27, `AGREE_DIAGNOSED_INTERFACE` 1, `AGREE_DIFFERENT_ERROR_TYPE` 4, `DISAGREE` 5, `DISAGREE_DIAGNOSED_INTERFACE` 3, `FROZEN_CONTRACT_LIMITATION` 1, `UNSUPPORTED_INTERFACE` 4
