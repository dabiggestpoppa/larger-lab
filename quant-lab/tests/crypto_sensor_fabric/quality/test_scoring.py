"""SENSOR-B6-I11 — quality vector and non-compensatory hard gates (G9)."""

from __future__ import annotations

import pytest
from crypto_sensor_fabric.contracts.enums import SemanticEquivalence
from crypto_sensor_fabric.normalization.enums import QualityDimensionState
from crypto_sensor_fabric.quality.enums import (
    DisagreementClass,
    FreeOnlyState,
    FreshnessState,
    HardGate,
    HardGateState,
    OperatingMode,
    QualityDimension,
    QualityStatus,
    RedundancyClass,
)
from crypto_sensor_fabric.quality.models import QualityAssessment
from crypto_sensor_fabric.quality.scoring import (
    QualityInputs,
    QualityScoringPolicy,
    evaluate_quality,
)
from crypto_sensor_fabric.storage.enums import CoverageState, RevisionState
from pydantic import ValidationError


def _policy() -> QualityScoringPolicy:
    return QualityScoringPolicy(policy_version="sp-1")


def _inputs(build, **overrides: object) -> QualityInputs:
    payload: dict[str, object] = {
        "t1_quality": build.t1_quality(),
        "semantic_class": SemanticEquivalence.EXACT_EQUIVALENT,
        "free_only_state": FreeOnlyState.PASS,
        "revision_state": RevisionState.STABLE,
        "freshness": FreshnessState.FRESH,
        "coverage": build.coverage(),
        "independence_units": 3,
        "redundancy_class": RedundancyClass.R3_THREE_PLUS_INDEPENDENT,
        "agreement": DisagreementClass.LOW_EXPECTED,
        "quarantined": False,
        "reproducible": True,
    }
    payload.update(overrides)
    return QualityInputs(**payload)  # type: ignore[arg-type]


def _assess(build, inputs: QualityInputs) -> QualityAssessment:
    return evaluate_quality(
        inputs,
        scope=build.scope(),
        versions=build.versions(),
        policy=_policy(),
    )


def test_a_fully_verified_observation_is_high(build) -> None:
    assessment = _assess(build, _inputs(build))
    assert assessment.quality_status is QualityStatus.HIGH
    assert assessment.blocking_gates == ()
    assert assessment.composite_score == 1.0


def test_a_failed_semantic_gate_is_unusable_despite_a_perfect_score(build) -> None:
    assessment = _assess(
        build,
        _inputs(build, semantic_class=SemanticEquivalence.NOT_COMPARABLE),
    )
    assert assessment.quality_status is QualityStatus.UNUSABLE
    assert assessment.blocking_gates == (HardGate.SEMANTIC_CONFIDENCE,)
    # The vector is still computed, and it is still subordinate.
    assert assessment.composite_score is not None
    assert assessment.composite_score > 0.8


def test_an_unevaluated_gate_caps_the_status_at_low(build) -> None:
    unknown = build.t1_quality(QualityDimensionState.UNKNOWN)
    assessment = _assess(build, _inputs(build, t1_quality=unknown))
    assert assessment.quality_status is QualityStatus.LOW
    pit = [g for g in assessment.hard_gates if g.gate is HardGate.PIT_VALIDITY][0]
    assert pit.state is HardGateState.NOT_EVALUATED


def test_unverified_access_is_not_a_pass(build) -> None:
    assessment = _assess(
        build, _inputs(build, free_only_state=FreeOnlyState.UNVERIFIED)
    )
    access = [g for g in assessment.hard_gates if g.gate is HardGate.ACCESS][0]
    assert access.state is HardGateState.NOT_EVALUATED
    assert assessment.quality_status is QualityStatus.LOW


def test_a_source_mutation_fails_the_revision_gate(build) -> None:
    assessment = _assess(
        build, _inputs(build, revision_state=RevisionState.SOURCE_MUTATION)
    )
    assert assessment.quality_status is QualityStatus.UNUSABLE
    assert HardGate.REVISION_STATE in assessment.blocking_gates


def test_stale_freshness_is_a_warning_not_a_pass(build) -> None:
    assessment = _assess(build, _inputs(build, freshness=FreshnessState.STALE))
    assert assessment.quality_status is not QualityStatus.UNUSABLE
    assert QualityDimension.FRESHNESS in assessment.vector.warning_dimensions


def test_measured_zero_is_distinct_from_not_measured(build) -> None:
    zero = _assess(
        build,
        _inputs(
            build,
            t1_quality=build.t1_quality(QualityDimensionState.BLOCKED),
        ),
    )
    unknown = _assess(
        build,
        _inputs(build, t1_quality=build.t1_quality(QualityDimensionState.UNKNOWN)),
    )
    assert zero.vector.integrity_score == 0.0
    assert unknown.vector.integrity_score is None


def test_high_with_a_failed_gate_is_unrepresentable(build) -> None:
    assessment = _assess(
        build, _inputs(build, semantic_class=SemanticEquivalence.NOT_COMPARABLE)
    )
    with pytest.raises(ValidationError):
        QualityAssessment(
            scope=assessment.scope,
            versions=assessment.versions,
            vector=assessment.vector,
            hard_gates=assessment.hard_gates,
            quality_status=QualityStatus.HIGH,
            blocking_gates=assessment.blocking_gates,
            composite_score=assessment.composite_score,
        )


def test_coverage_state_and_measurement_both_decide_completeness(build) -> None:
    from crypto_sensor_fabric.quality.scoring import coverage_is_complete

    assert coverage_is_complete(build.coverage()) is True
    assert (
        coverage_is_complete(build.coverage(time_coverage=0.5)) is False
    )
    assert (
        coverage_is_complete(build.coverage(state=CoverageState.PARTIAL)) is False
    )


def test_a_partial_axis_is_partially_measured_not_verified(build) -> None:
    """B6 R3 correction: PARTIAL is not a passing hard-gate state.

    The frozen blocker law (bloc_06/04 section 4, F13) names hard failures and
    grants no provision admitting a partially measured axis, so PARTIAL must
    stay visibly *partially measured* instead of being reported as verified.
    """
    from crypto_sensor_fabric.quality.scoring import (
        _identity_gate,
        _pit_gate,
        _semantic_gate,
        mode_ceiling_for,
    )

    def gate_inputs(dimension: str, state: QualityDimensionState) -> QualityInputs:
        t1 = build.t1_quality().model_copy(update={dimension: state})
        return _inputs(build, t1_quality=t1)

    cases = (
        ("replay_quality", _pit_gate),
        ("time_quality", _pit_gate),
        ("identity_quality", _identity_gate),
        ("semantic_quality", _semantic_gate),
    )
    for dimension, gate in cases:
        # Negative control: partially measured is not a pass.
        partial = gate(gate_inputs(dimension, QualityDimensionState.PARTIAL))
        assert partial.state is HardGateState.NOT_EVALUATED, dimension
        assert "PARTIAL" in partial.detail, dimension

        # Positive control: the same axis VERIFIED still passes, and the detail
        # names VERIFIED rather than a generic "verified".
        verified = gate(gate_inputs(dimension, QualityDimensionState.VERIFIED))
        assert verified.state is HardGateState.PASS, dimension
        assert "VERIFIED" in verified.detail, dimension

    assessment = _assess(
        build,
        _inputs(
            build,
            t1_quality=build.t1_quality().model_copy(
                update={"replay_quality": QualityDimensionState.PARTIAL}
            ),
        ),
    )
    assert assessment.quality_status is QualityStatus.LOW
    assert assessment.blocking_gates == ()
    assert mode_ceiling_for(assessment.quality_status) is OperatingMode.DEGRADED_PARTIAL
