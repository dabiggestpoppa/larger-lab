"""SENSOR-B6-I03 — layered gap detection oracle (scenarios G and H included).

The central distinction under test is the frozen one: **no liquidation event is
not no liquidation data**.  Every absence state must be reachable, and a valid
zero must never be turned into a gap or into a number.
"""

from __future__ import annotations

import pytest
from crypto_sensor_fabric.contracts.enums import SensorFamily
from crypto_sensor_fabric.quality.enums import (
    EmptySemantics,
    GapLayer,
    MissingnessState,
)
from crypto_sensor_fabric.quality.gap_detection import (
    GAP_HEALING_ACTIONS,
    WindowEvidence,
    ZeroSemanticsError,
    classify_window,
    coverage_gap,
    detect_gaps,
    gap_layer_for,
)
from crypto_sensor_fabric.quality.models import ObservationExpectation


def _expectation(build, **overrides: object) -> ObservationExpectation:
    payload: dict[str, object] = {
        "provider_id": "GATE_FUTURES",
        "feed_id": "gate_futures_liquidations",
        "sensor_family": SensorFamily.MECHANICAL_LIQUIDATION,
        "instrument_id": "BTCUSDT",
        "expected_cadence_seconds": 300,
        "allowed_lateness_seconds": 30,
        "empty_semantics": EmptySemantics.MEASURED_ZERO_SUPPORTED,
        "policy_version": "qp-1",
    }
    payload.update(overrides)
    return ObservationExpectation(**payload)  # type: ignore[arg-type]


def _window(build, **overrides: object) -> WindowEvidence:
    payload: dict[str, object] = {
        "window_start": build.ts(0),
        "window_end": build.ts(5),
        "row_count": 1,
    }
    payload.update(overrides)
    return WindowEvidence(**payload)  # type: ignore[arg-type]


def test_valid_zero_is_an_observation_not_a_gap(build) -> None:
    expectation = _expectation(build)
    evidence = _window(build, measured_zero=True)
    classification = classify_window(expectation=expectation, evidence=evidence)
    assert classification.missingness is MissingnessState.VALID_ZERO
    assert classification.layer is None
    assert detect_gaps(expectation=expectation, evidence_windows=(evidence,)) == ()


def test_no_row_produces_a_gap_not_a_zero(build) -> None:
    expectation = _expectation(build)
    evidence = _window(build, row_count=0)
    classification = classify_window(expectation=expectation, evidence=evidence)
    assert classification.missingness is MissingnessState.GAP_DETECTED
    assert classification.layer is GapLayer.G1_SOURCE_INTERVAL
    gaps = detect_gaps(expectation=expectation, evidence_windows=(evidence,))
    assert len(gaps) == 1
    assert gaps[0].missingness is MissingnessState.GAP_DETECTED
    assert gaps[0].layer is GapLayer.G1_SOURCE_INTERVAL


def test_provider_confirmed_empty_is_distinct_from_a_gap(build) -> None:
    expectation = _expectation(build, empty_semantics=EmptySemantics.EMPTY_CONFIRMED_SUPPORTED)
    evidence = _window(build, row_count=0, empty_confirmed=True)
    classification = classify_window(expectation=expectation, evidence=evidence)
    assert classification.missingness is MissingnessState.PROVIDER_EMPTY_CONFIRMED
    assert classification.missingness is not MissingnessState.GAP_DETECTED


def test_confirmed_empty_is_never_promoted_to_a_valid_zero(build) -> None:
    expectation = _expectation(build)
    evidence = _window(build, row_count=0, empty_confirmed=True)
    classification = classify_window(expectation=expectation, evidence=evidence)
    assert classification.missingness is MissingnessState.PROVIDER_EMPTY_CONFIRMED


def test_a_claimed_zero_without_semantics_is_refused(build) -> None:
    expectation = _expectation(build, empty_semantics=EmptySemantics.NO_EMPTY_SIGNAL)
    with pytest.raises(ZeroSemanticsError):
        classify_window(
            expectation=expectation,
            evidence=_window(build, measured_zero=True),
        )


def test_pre_listing_interval_is_not_expected(build) -> None:
    expectation = _expectation(build, listed_at=build.ts(30))
    evidence = _window(build)
    classification = classify_window(expectation=expectation, evidence=evidence)
    assert classification.missingness is MissingnessState.NOT_EXPECTED
    assert classification.layer is None
    assert detect_gaps(expectation=expectation, evidence_windows=(evidence,)) == ()


def test_post_delisting_interval_is_not_expected(build) -> None:
    expectation = _expectation(build, delisted_at=build.ts(0))
    evidence = _window(build)
    classification = classify_window(expectation=expectation, evidence=evidence)
    assert classification.missingness is MissingnessState.NOT_EXPECTED


def test_projection_gap_is_layer_g2(build) -> None:
    expectation = _expectation(build)
    evidence = _window(build, row_count=0, projection_missed=True)
    classification = classify_window(expectation=expectation, evidence=evidence)
    assert classification.layer is GapLayer.G2_PROJECTION


def test_normalization_block_is_layer_g3_with_its_cause(build) -> None:
    expectation = _expectation(build)
    for state in (
        MissingnessState.SEMANTIC_BLOCKED,
        MissingnessState.REVISION_BLOCKED,
        MissingnessState.INTEGRITY_BLOCKED,
    ):
        classification = classify_window(
            expectation=expectation,
            evidence=_window(build, row_count=0, normalization_blocked=state),
        )
        assert classification.missingness is state
        assert classification.layer is GapLayer.G3_T1_NORMALIZATION


def test_late_observation_is_still_an_observation(build) -> None:
    expectation = _expectation(build)
    classification = classify_window(
        expectation=expectation, evidence=_window(build, late=True)
    )
    assert classification.missingness is MissingnessState.LATE
    assert classification.is_observation is True


def test_every_absence_state_has_a_layer_except_non_expectation(build) -> None:
    assert gap_layer_for(MissingnessState.NOT_EXPECTED) is None
    assert gap_layer_for(MissingnessState.VALID_ZERO) is None
    assert gap_layer_for(MissingnessState.OBSERVED) is None
    assert gap_layer_for(MissingnessState.ACCESS_BLOCKED) is GapLayer.G0_TRANSPORT
    assert gap_layer_for(MissingnessState.UNSUPPORTED) is GapLayer.G1_SOURCE_INTERVAL
    assert (
        gap_layer_for(MissingnessState.HISTORY_UNAVAILABLE)
        is GapLayer.G1_SOURCE_INTERVAL
    )
    assert (
        gap_layer_for(MissingnessState.SEMANTIC_BLOCKED)
        is GapLayer.G3_T1_NORMALIZATION
    )


def test_unsupported_stream_reports_unsupported_not_a_gap(build) -> None:
    expectation = _expectation(build, supported=False)
    classification = classify_window(
        expectation=expectation, evidence=_window(build, row_count=0)
    )
    assert classification.missingness is MissingnessState.UNSUPPORTED


def test_coverage_gap_is_layer_g4(build) -> None:
    gap = coverage_gap(
        sensor_family=SensorFamily.MECHANICAL_LIQUIDATION,
        instrument_id="BTCUSDT",
        window_start=build.ts(0),
        window_end=build.ts(5),
        independent_source_count=1,
        required_independent_sources=2,
        expectation_policy_version="qp-1",
    )
    assert gap is not None
    assert gap.layer is GapLayer.G4_CANONICAL_COVERAGE
    assert gap.healing_action == "ALTERNATE_PROVIDER_FOR_SENSOR_COVERAGE"
    assert (
        coverage_gap(
            sensor_family=SensorFamily.MECHANICAL_LIQUIDATION,
            instrument_id="BTCUSDT",
            window_start=build.ts(0),
            window_end=build.ts(5),
            independent_source_count=2,
            required_independent_sources=2,
            expectation_policy_version="qp-1",
        )
        is None
    )


def test_healing_actions_never_include_a_fill(build) -> None:
    assert GAP_HEALING_ACTIONS == (
        "RETRY_SAME_PROVIDER",
        "BACKFILL_ARCHIVE",
        "ALTERNATE_ENDPOINT_SAME_PROVIDER",
        "ALTERNATE_PROVIDER_FOR_SENSOR_COVERAGE",
        "MARK_KNOWN_GAP",
        "HUMAN_REVIEW",
    )
    for forbidden in ("ZERO_FILL", "FORWARD_FILL", "INTERPOLATE", "RELABEL"):
        assert forbidden not in GAP_HEALING_ACTIONS
    with pytest.raises(ValueError):
        detect_gaps(
            expectation=_expectation(build),
            evidence_windows=(_window(build, row_count=0),),
            healing_action="ZERO_FILL",
        )


def test_a_gap_record_carries_no_numeric_value(build) -> None:
    gaps = detect_gaps(
        expectation=_expectation(build),
        evidence_windows=(_window(build, row_count=0),),
    )
    assert "value" not in type(gaps[0]).model_fields
    assert "native_value" not in type(gaps[0]).model_fields
