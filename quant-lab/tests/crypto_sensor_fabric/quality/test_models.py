"""SENSOR-B6-I01 — vocabulary exhaustiveness and decision-model laws.

These tests are the I01 oracle: every frozen member list of ``bloc_06/01``–``07``
is asserted explicitly (not derived from the implementation), and each structural
law that makes a false claim unrepresentable is exercised.
"""

from __future__ import annotations

import pytest
from crypto_sensor_fabric.contracts.enums import MissingReason, SemanticEquivalence
from crypto_sensor_fabric.normalization.enums import QualityDimensionState
from crypto_sensor_fabric.normalization.models import T1Quality
from crypto_sensor_fabric.quality import enums
from crypto_sensor_fabric.quality.enums import (
    F7_MISSINGNESS_DISTINCTIONS,
    MISSINGNESS_ABSENCE_STATES,
    MISSINGNESS_UPSTREAM_CAUSES,
    OPERATING_MODE_RANK,
    PRESENCE_STATES,
    QUALITY_DIMENSIONS,
    ComparabilityUse,
    DecisionReason,
    DisagreementClass,
    FreeOnlyState,
    GapLayer,
    HardGate,
    HardGateState,
    HealthStatus,
    MissingnessState,
    OperatingMode,
    OutlierDisposition,
    ProviderType,
    QualityDimension,
    QualityStatus,
    ReconciliationState,
    RedundancyClass,
    T2Operation,
    UseCase,
)
from crypto_sensor_fabric.quality.models import (
    CanonicalSensorHealthSnapshot,
    CoverageSummary,
    DecisionScope,
    DecisionVersions,
    GapRecord,
    InfrastructureVersions,
    ObservationHealthSnapshot,
    OperatingModeDecision,
    ProviderHealthSnapshot,
    QuorumResult,
    SourceNode,
    T2Eligibility,
    canonical_decision_bytes,
)
from crypto_sensor_fabric.storage.enums import CoverageState, RevisionState
from pydantic import ValidationError

FROZEN_HEALTH = {
    "HEALTHY",
    "PARTIAL",
    "DEGRADED",
    "STALE",
    "GAPPED",
    "SCHEMA_DRIFT",
    "SEMANTIC_REVIEW_REQUIRED",
    "ACCESS_BLOCKED",
    "RATE_LIMITED",
    "PROVIDER_DOWN",
    "HISTORY_INCOMPLETE",
    "INTEGRITY_FAILURE",
    "REVISION_CONFLICT",
    "UNVERIFIED",
    "DATA_BLOCKED",
}

FROZEN_MISSINGNESS = {
    "OBSERVED",
    "VALID_ZERO",
    "PROVIDER_EMPTY_CONFIRMED",
    "LATE",
    "GAP_DETECTED",
    "HISTORY_UNAVAILABLE",
    "NOT_EXPECTED",
    "UNSUPPORTED",
    "ACCESS_BLOCKED",
    "INTEGRITY_BLOCKED",
    "SEMANTIC_BLOCKED",
    "REVISION_BLOCKED",
    "UNKNOWN",
}

FROZEN_RECONCILIATION = {
    "ALIGNED",
    "ALIGNED_WITH_ECONOMIC_DISPERSION",
    "PARTIALLY_ALIGNED",
    "CORROBORATION_ONLY",
    "DEPENDENCY_AMBIGUOUS",
    "SEMANTIC_MISMATCH",
    "UNIT_MISMATCH",
    "TIME_ALIGNMENT_FAILED",
    "INSUFFICIENT_EVIDENCE",
    "DATA_QUALITY_CONFLICT",
}

FROZEN_DISAGREEMENT = {
    "LOW_EXPECTED",
    "MODERATE_EXPECTED",
    "HIGH_ECONOMIC_HETEROGENEITY",
    "SUSPECT_DATA_DIVERGENCE",
    "SEMANTIC_MISMATCH",
    "INSUFFICIENT_COMPARABLE_SOURCES",
}

FROZEN_T2_OPERATIONS = {
    "VENUE_LOCAL_FEATURES",
    "CROSS_VENUE_BREADTH",
    "CROSS_VENUE_CONSENSUS",
    "CROSS_VENUE_DISPERSION",
    "NOTIONAL_SUM",
    "WEIGHTED_AGGREGATION",
    "CORROBORATION_ONLY",
}

FROZEN_QUALITY_DIMENSIONS = (
    "ACCESS",
    "INTEGRITY",
    "FRESHNESS",
    "COMPLETENESS",
    "PIT_VALIDITY",
    "IDENTITY_CONFIDENCE",
    "SEMANTIC_CONFIDENCE",
    "INDEPENDENCE",
    "REDUNDANCY",
    "AGREEMENT",
    "COVERAGE",
    "REPRODUCIBILITY",
)


def test_health_vocabulary_is_the_frozen_fifteen() -> None:
    assert {member.value for member in HealthStatus} == FROZEN_HEALTH
    assert len(HealthStatus) == 15


def test_missingness_vocabulary_is_the_frozen_thirteen() -> None:
    assert {member.value for member in MissingnessState} == FROZEN_MISSINGNESS
    assert len(MissingnessState) == 13


def test_valid_zero_is_an_observation_and_not_an_absence() -> None:
    assert MissingnessState.VALID_ZERO in PRESENCE_STATES
    assert MissingnessState.VALID_ZERO not in MISSINGNESS_ABSENCE_STATES
    assert PRESENCE_STATES | MISSINGNESS_ABSENCE_STATES == set(MissingnessState)
    assert PRESENCE_STATES & MISSINGNESS_ABSENCE_STATES == set()


def test_f7_six_distinctions_exist_and_are_pairwise_distinct() -> None:
    assert F7_MISSINGNESS_DISTINCTIONS == {
        MissingnessState.VALID_ZERO,
        MissingnessState.PROVIDER_EMPTY_CONFIRMED,
        MissingnessState.GAP_DETECTED,
        MissingnessState.UNSUPPORTED,
        MissingnessState.HISTORY_UNAVAILABLE,
        MissingnessState.NOT_EXPECTED,
    }
    values = [member.value for member in F7_MISSINGNESS_DISTINCTIONS]
    assert len(set(values)) == 6


def test_valid_zero_is_not_faked_from_an_upstream_missing_reason() -> None:
    upstream = {member.value for member in MissingReason}
    assert "VALID_ZERO" not in upstream
    for state in PRESENCE_STATES:
        if state is MissingnessState.LATE:
            continue
        assert MISSINGNESS_UPSTREAM_CAUSES[state] == frozenset()
    for causes in MISSINGNESS_UPSTREAM_CAUSES.values():
        assert causes <= set(MissingReason)


def test_missingness_composition_covers_every_state() -> None:
    assert set(MISSINGNESS_UPSTREAM_CAUSES) == set(MissingnessState)


def test_gap_layers_are_the_frozen_five() -> None:
    assert [layer.value for layer in GapLayer] == [
        "G0_TRANSPORT",
        "G1_SOURCE_INTERVAL",
        "G2_PROJECTION",
        "G3_T1_NORMALIZATION",
        "G4_CANONICAL_COVERAGE",
    ]


def test_redundancy_vocabulary_is_the_frozen_five() -> None:
    assert {member.value for member in RedundancyClass} == {
        "R0_NONE",
        "R1_SINGLE_INDEPENDENT",
        "R2_TWO_INDEPENDENT",
        "R3_THREE_PLUS_INDEPENDENT",
        "RX_DEPENDENCY_AMBIGUOUS",
    }


def test_comparability_classes_are_the_accepted_bloc_one_four() -> None:
    assert {member.value for member in SemanticEquivalence} == {
        "EXACT_EQUIVALENT",
        "NORMALIZABLE_COMPARABLE",
        "CORROBORATION_ONLY",
        "NOT_COMPARABLE",
    }


def test_sum_eligibility_is_at_least_as_strict_as_comparison() -> None:
    requirements = enums.COMPARABILITY_USE_REQUIREMENTS
    comparison = requirements[ComparabilityUse.STRICT_NUMERIC_COMPARISON]
    summation = requirements[ComparabilityUse.NUMERIC_SUMMATION]
    corroboration = requirements[ComparabilityUse.DIRECTIONAL_CORROBORATION]
    assert summation <= comparison <= corroboration
    assert requirements[ComparabilityUse.NO_COMPARISON] == frozenset()
    assert "CORROBORATION_ONLY" not in comparison


def test_disagreement_and_outlier_vocabularies() -> None:
    assert {member.value for member in DisagreementClass} == FROZEN_DISAGREEMENT
    assert {member.value for member in OutlierDisposition} == {
        "ECONOMIC_OUTLIER_KEEP",
        "DATA_OUTLIER_QUARANTINE",
        "UNKNOWN_REVIEW_REQUIRED",
    }


def test_reconciliation_states_are_the_frozen_ten() -> None:
    assert {member.value for member in ReconciliationState} == FROZEN_RECONCILIATION


def test_t2_operations_are_the_frozen_seven() -> None:
    assert {member.value for member in T2Operation} == FROZEN_T2_OPERATIONS


def test_twelve_quality_dimensions_in_canonical_order() -> None:
    assert (
        tuple(member.value for member in QUALITY_DIMENSIONS)
        == FROZEN_QUALITY_DIMENSIONS
    )
    assert len(QualityDimension) == 12


def test_hard_gates_are_the_frozen_six() -> None:
    assert [gate.value for gate in HardGate] == [
        "ACCESS",
        "INTEGRITY",
        "PIT_VALIDITY",
        "IDENTITY_CONFIDENCE",
        "SEMANTIC_CONFIDENCE",
        "REVISION_STATE",
    ]
    assert {state.value for state in HardGateState} == {
        "PASS",
        "FAIL",
        "NOT_EVALUATED",
    }


def test_operating_modes_and_rank() -> None:
    assert {mode.value for mode in OperatingMode} == {
        "FULL",
        "DEGRADED_REDUNDANT",
        "DEGRADED_PARTIAL",
        "RESEARCH_ONLY",
        "DATA_BLOCKED",
    }
    assert OPERATING_MODE_RANK[OperatingMode.FULL] == max(OPERATING_MODE_RANK.values())
    ranks = [
        OPERATING_MODE_RANK[OperatingMode.DATA_BLOCKED],
        OPERATING_MODE_RANK[OperatingMode.RESEARCH_ONLY],
        OPERATING_MODE_RANK[OperatingMode.DEGRADED_PARTIAL],
        OPERATING_MODE_RANK[OperatingMode.DEGRADED_REDUNDANT],
        OPERATING_MODE_RANK[OperatingMode.FULL],
    ]
    assert ranks == sorted(ranks)


def test_provider_types_and_use_cases_are_the_frozen_unions() -> None:
    assert {member.value for member in ProviderType} == {
        "FIRST_PARTY_EXCHANGE",
        "FIRST_PARTY_PROTOCOL",
        "THIRD_PARTY_AGGREGATOR",
        "COMMUNITY_ARCHIVE",
        "MIRROR",
        "LOCAL_RECONSTRUCTION",
        "DERIVED_PROVIDER_ANALYTIC",
    }
    assert {member.value for member in UseCase} == {
        "STRICT_HISTORICAL_REPLAY",
        "CANONICAL_RESEARCH_PANEL",
        "SHADOW_LIVE_RUNTIME",
        "DESCRIPTIVE_RESEARCH",
        "EXPLORATORY_RESEARCH",
        "CORROBORATION_ONLY",
        "CROSSCHECK",
    }


def test_quality_status_hierarchy() -> None:
    assert [status.value for status in QualityStatus] == [
        "HIGH",
        "GOOD",
        "FAIR",
        "LOW",
        "UNUSABLE",
    ]


def test_every_decision_reason_is_typed() -> None:
    values = [reason.value for reason in DecisionReason]
    assert all(value.strip() for value in values)
    assert len(set(values)) == len(values)


# --- structural laws ------------------------------------------------------


def _quorum_result(build, **overrides: object) -> QuorumResult:
    payload: dict[str, object] = {
        "scope": build.scope(),
        "versions": build.versions(),
        "policy_id": "q-1",
        "raw_source_count": 2,
        "eligible_source_count": 2,
        "independent_source_count": 2,
        "first_party_count": 2,
        "third_party_count": 0,
        "community_count": 0,
        "venue_count": 2,
        "redundancy_class": RedundancyClass.R2_TWO_INDEPENDENT,
        "quorum_met": True,
    }
    payload.update(overrides)
    return QuorumResult(**payload)  # type: ignore[arg-type]


def test_a_decision_cannot_be_built_without_scope_and_versions() -> None:
    with pytest.raises(ValidationError):
        QuorumResult(  # type: ignore[call-arg]
            policy_id="q-1",
            raw_source_count=1,
            eligible_source_count=1,
            independent_source_count=1,
            first_party_count=1,
            third_party_count=0,
            community_count=0,
            venue_count=1,
            redundancy_class=RedundancyClass.R1_SINGLE_INDEPENDENT,
            quorum_met=True,
        )


def test_versions_require_all_four_frozen_axes() -> None:
    with pytest.raises(ValidationError):
        DecisionVersions(  # type: ignore[call-arg]
            quality_policy_version="qp-1",
            dependency_graph_version="dg-1",
            comparability_registry_version="cr-1",
            quorum_policy_id="q-1",
        )


def test_scope_key_is_canonical_for_instrument_order(build) -> None:
    first = build.scope(instruments=("BTCUSDT", "ETHUSDT"))
    second = build.scope(instruments=("ETHUSDT", "BTCUSDT"))
    assert first.key == second.key
    assert first != second


def test_scope_refuses_duplicate_instruments(build) -> None:
    base = build.scope()
    with pytest.raises(ValidationError):
        DecisionScope(
            sensor_family=base.sensor_family,
            instrument_scope=("BTCUSDT", "BTCUSDT"),
            universe_scope=base.universe_scope,
            granularity=base.granularity,
            historical_or_live=base.historical_or_live,
            use_case=base.use_case,
        )


def test_quorum_counts_cannot_exceed_each_other(build) -> None:
    with pytest.raises(ValidationError):
        _quorum_result(
            build,
            raw_source_count=3,
            eligible_source_count=2,
            independent_source_count=3,
        )


def test_unmet_quorum_must_name_its_dimension(build) -> None:
    with pytest.raises(ValidationError):
        _quorum_result(build, quorum_met=False)
    result = _quorum_result(
        build, quorum_met=False, unmet_dimensions=("INDEPENDENT_SOURCES",)
    )
    assert result.unmet_dimensions == ("INDEPENDENT_SOURCES",)


def test_provider_health_refuses_healthy_without_the_free_only_gate(build) -> None:
    payload = {
        "versions": InfrastructureVersions(
            quality_policy_version="qp-1", readiness_matrix_version="rm-1"
        ),
        "provider_id": "KRAKEN_FUTURES",
        "as_of": build.ts(0),
        "reachability_state": HealthStatus.HEALTHY,
        "access_state": HealthStatus.HEALTHY,
        "schema_state": HealthStatus.HEALTHY,
        "rate_limit_state": HealthStatus.HEALTHY,
        "latency_state": HealthStatus.HEALTHY,
        "free_only_gate_state": FreeOnlyState.UNVERIFIED,
        "health_status": HealthStatus.HEALTHY,
    }
    with pytest.raises(ValidationError):
        ProviderHealthSnapshot(**payload)  # type: ignore[arg-type]


def _observation_health(build, **overrides: object) -> ObservationHealthSnapshot:
    payload: dict[str, object] = {
        "scope": build.scope(),
        "versions": build.versions(),
        "provider_id": "KRAKEN_FUTURES",
        "venue_id": "KRAKEN_FUTURES",
        "native_instrument": "BTCUSD",
        "window_start": build.ts(0),
        "window_end": build.ts(5),
        "expected_observation_state": MissingnessState.OBSERVED,
        "observed_row_count": 1,
        "integrity_state": QualityDimensionState.VERIFIED,
        "semantic_state": QualityDimensionState.VERIFIED,
        "revision_state": RevisionState.STABLE,
        "quality_status": HealthStatus.HEALTHY,
        "t1_quality": build.t1_quality(),
    }
    payload.update(overrides)
    return ObservationHealthSnapshot(**payload)  # type: ignore[arg-type]


def test_valid_zero_needs_its_zero_row_not_an_empty_window(build) -> None:
    with pytest.raises(ValidationError):
        _observation_health(
            build,
            expected_observation_state=MissingnessState.VALID_ZERO,
            observed_row_count=0,
        )
    snapshot = _observation_health(
        build,
        expected_observation_state=MissingnessState.VALID_ZERO,
        observed_row_count=1,
    )
    assert snapshot.observed_row_count == 1


def test_absence_state_cannot_carry_rows(build) -> None:
    with pytest.raises(ValidationError):
        _observation_health(
            build,
            expected_observation_state=MissingnessState.GAP_DETECTED,
            observed_row_count=3,
        )


def test_observation_health_preserves_t1_quality_verbatim(build) -> None:
    snapshot = _observation_health(build)
    assert snapshot.t1_quality.identity_quality is QualityDimensionState.VERIFIED
    assert set(type(snapshot.t1_quality).model_fields) == set(T1Quality.model_fields)


def test_gap_record_refuses_a_valid_zero(build) -> None:
    with pytest.raises(ValidationError):
        GapRecord(
            layer=GapLayer.G1_SOURCE_INTERVAL,
            missingness=MissingnessState.VALID_ZERO,
            window_start=build.ts(0),
            window_end=build.ts(5),
            expectation_policy_version="qp-1",
        )


def test_gap_record_carries_its_layer(build) -> None:
    gap = GapRecord(
        layer=GapLayer.G3_T1_NORMALIZATION,
        missingness=MissingnessState.SEMANTIC_BLOCKED,
        window_start=build.ts(0),
        window_end=build.ts(5),
        expectation_policy_version="qp-1",
    )
    assert gap.layer is GapLayer.G3_T1_NORMALIZATION


def test_source_node_refuses_an_unadmitted_real_provenance_claim(build) -> None:
    base = {
        "source_id": "KRAKEN_LIQ",
        "provider_id": "KRAKEN_FUTURES",
        "provider_type": ProviderType.FIRST_PARTY_EXCHANGE,
        "venue_ids": ("KRAKEN_FUTURES",),
        "endpoint_or_archive_id": "synthetic",
        "independence_group_id": "g1",
    }
    with pytest.raises(ValidationError):
        SourceNode(**base, synthetic=False)  # type: ignore[arg-type]
    node = SourceNode(**base)  # type: ignore[arg-type]
    assert node.synthetic is True
    assert node.review_status == "SYNTHETIC"


def test_operating_mode_cannot_upgrade_an_inherited_mode(build) -> None:
    payload = {
        "scope": build.scope(),
        "versions": build.versions(),
        "mode": OperatingMode.FULL,
        "quality_status": QualityStatus.GOOD,
        "quorum_met": True,
        "coverage": build.coverage(),
        "permissions": build.permissions(),
        "inherited_from": OperatingMode.DEGRADED_PARTIAL,
    }
    with pytest.raises(ValidationError):
        OperatingModeDecision(**payload)  # type: ignore[arg-type]


def test_full_requires_a_met_quorum(build) -> None:
    payload = {
        "scope": build.scope(),
        "versions": build.versions(),
        "mode": OperatingMode.FULL,
        "quality_status": QualityStatus.GOOD,
        "quorum_met": False,
        "coverage": build.coverage(),
        "permissions": build.permissions(),
    }
    with pytest.raises(ValidationError):
        OperatingModeDecision(**payload)  # type: ignore[arg-type]


def test_t2_eligibility_carries_no_economic_value_field() -> None:
    names = set(T2Eligibility.model_fields)
    forbidden = {
        "value",
        "composite",
        "notional",
        "open_interest",
        "price",
        "liquidation_usd",
        "weighted_value",
        "mean",
        "median",
        "sum",
    }
    assert names & forbidden == set()
    assert {
        "allowed_operations",
        "eligible_source_ids",
        "reconciliation_state",
    } <= names


def test_t2_eligibility_refuses_a_mismatch_with_operations(build) -> None:
    with pytest.raises(ValidationError):
        T2Eligibility(
            scope=build.scope(),
            versions=build.versions(),
            window_start=build.ts(0),
            window_end=build.ts(5),
            semantic_compatibility=SemanticEquivalence.NOT_COMPARABLE,
            quality_mode=OperatingMode.DEGRADED_PARTIAL,
            coverage=build.coverage(),
            reconciliation_state=ReconciliationState.UNIT_MISMATCH,
            allowed_operations=(T2Operation.NOTIONAL_SUM,),
        )


def test_t2_eligibility_refuses_a_sum_without_comparison(build) -> None:
    with pytest.raises(ValidationError):
        T2Eligibility(
            scope=build.scope(),
            versions=build.versions(),
            window_start=build.ts(0),
            window_end=build.ts(5),
            semantic_compatibility=SemanticEquivalence.EXACT_EQUIVALENT,
            quality_mode=OperatingMode.FULL,
            coverage=build.coverage(),
            reconciliation_state=ReconciliationState.ALIGNED,
            allowed_operations=(T2Operation.NOTIONAL_SUM,),
        )


def test_canonical_serialisation_is_byte_identical_for_equal_decisions(
    build,
) -> None:
    left = _quorum_result(build)
    right = _quorum_result(build)
    assert canonical_decision_bytes(left) == canonical_decision_bytes(right)
    other = _quorum_result(build, policy_id="q-2")
    assert canonical_decision_bytes(left) != canonical_decision_bytes(other)


def test_decision_models_are_frozen(build) -> None:
    result = _quorum_result(build)
    with pytest.raises(ValidationError):
        result.quorum_met = False  # type: ignore[misc]


def test_canonical_sensor_health_requires_a_mode_consistent_with_health(
    build,
) -> None:
    payload = {
        "scope": build.scope(),
        "versions": build.versions(),
        "as_of": build.ts(0),
        "source_count_raw": 3,
        "source_count_eligible": 3,
        "source_count_independent": 2,
        "venue_count": 2,
        "semantic_compatibility_state": SemanticEquivalence.EXACT_EQUIVALENT,
        "redundancy_class": RedundancyClass.R2_TWO_INDEPENDENT,
        "operating_mode": OperatingMode.DEGRADED_PARTIAL,
        "quality_status": QualityStatus.FAIR,
        "health_status": HealthStatus.HEALTHY,
    }
    with pytest.raises(ValidationError):
        CanonicalSensorHealthSnapshot(**payload)  # type: ignore[arg-type]


def test_coverage_summary_reports_the_worst_measured_coordinate(build) -> None:
    coverage = build.coverage(venue_coverage=0.4, time_coverage=0.98)
    assert coverage.worst_measured == 0.4
    assert CoverageSummary(state=CoverageState.NOT_ATTEMPTED).worst_measured is None
