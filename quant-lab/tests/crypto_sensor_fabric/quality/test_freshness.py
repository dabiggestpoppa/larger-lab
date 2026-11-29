"""SENSOR-B6-I02 — expectation and freshness oracle.

The matrix these tests build is the frozen one: family x cadence x lifecycle x
mode.  Thresholds come from the policy object, never from this test or from the
module, so a policy change is visible as a different state rather than a
different literal.
"""

from __future__ import annotations

import pytest
from crypto_sensor_fabric.contracts.enums import SensorFamily
from crypto_sensor_fabric.quality.enums import (
    EmptySemantics,
    ExpectationState,
    FreshnessState,
)
from crypto_sensor_fabric.quality.expectations import (
    ExpectationBook,
    UnknownExpectation,
    classify_absent_state,
    measured_zero_allowed,
)
from crypto_sensor_fabric.quality.freshness import FreshnessPolicy, assess_freshness
from crypto_sensor_fabric.quality.models import ObservationExpectation
from pydantic import ValidationError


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


def test_lifecycle_states_are_distinct(build) -> None:
    expectation = _expectation(build, listed_at=build.ts(100), delisted_at=build.ts(200))
    assert expectation.state_at(build.ts(50)) is ExpectationState.NOT_EXPECTED_PRE_LISTING
    assert expectation.state_at(build.ts(100)) is ExpectationState.EXPECTED
    assert expectation.state_at(build.ts(199)) is ExpectationState.EXPECTED
    assert (
        expectation.state_at(build.ts(200))
        is ExpectationState.NOT_EXPECTED_POST_DELISTING
    )


def test_unsupported_stream_is_not_expected(build) -> None:
    expectation = _expectation(build, supported=False)
    assert expectation.state_at(build.ts(0)) is ExpectationState.NOT_EXPECTED_UNSUPPORTED
    assert classify_absent_state(expectation).value == "UNSUPPORTED"


def test_expected_windows_follow_the_declared_cadence(build) -> None:
    expectation = _expectation(build)
    windows = expectation.expected_windows(build.ts(0), build.ts(15))
    assert len(windows) == 3
    assert windows[0][0] == build.ts(0)
    assert windows[0][1] == build.ts(5)
    assert windows[-1][1] == build.ts(15)


def test_pre_listing_windows_are_not_emitted_at_all(build) -> None:
    expectation = _expectation(build, listed_at=build.ts(10))
    windows = expectation.expected_windows(build.ts(0), build.ts(15))
    assert [start for start, _ in windows] == [build.ts(10)]


def test_a_partial_trailing_window_is_not_invented(build) -> None:
    expectation = _expectation(build)
    windows = expectation.expected_windows(build.ts(0), build.ts(7))
    assert len(windows) == 1


def test_freshness_is_fresh_late_or_stale_by_policy(build) -> None:
    expectation = _expectation(build)
    policy = FreshnessPolicy(policy_version="fp-1")
    observed = build.ts(0)
    # fresh boundary = 300 * 1.0 + 30 = 330s
    assert (
        assess_freshness(
            expectation=expectation, observed_at=observed, as_of=build.ts_seconds(300),
            policy=policy,
        ).state
        is FreshnessState.FRESH
    )
    assert (
        assess_freshness(
            expectation=expectation, observed_at=observed, as_of=build.ts_seconds(400),
            policy=policy,
        ).state
        is FreshnessState.LATE_WITHIN_TOLERANCE
    )
    # stale boundary = 300 * 2.0 = 600s
    stale = assess_freshness(
        expectation=expectation, observed_at=observed, as_of=build.ts_seconds(700),
        policy=policy,
    )
    assert stale.state is FreshnessState.STALE
    assert stale.stale_boundary_seconds == 600


def test_thresholds_are_policy_data_not_code_literals(build) -> None:
    expectation = _expectation(build)
    strict = FreshnessPolicy(policy_version="fp-strict")
    lenient = FreshnessPolicy(policy_version="fp-lenient", stale_cadence_multiple=10.0)
    as_of = build.ts_seconds(900)
    strict_answer = assess_freshness(
        expectation=expectation, observed_at=build.ts(0), as_of=as_of, policy=strict
    )
    lenient_answer = assess_freshness(
        expectation=expectation, observed_at=build.ts(0), as_of=as_of, policy=lenient
    )
    assert strict_answer.state is FreshnessState.STALE
    assert lenient_answer.state is FreshnessState.LATE_WITHIN_TOLERANCE
    # The answer names the policy that judged it (F22).
    assert strict_answer.policy_version == "fp-strict"
    assert lenient_answer.policy_version == "fp-lenient"


def test_a_future_observation_is_refused(build) -> None:
    expectation = _expectation(build)
    policy = FreshnessPolicy(policy_version="fp-1")
    with pytest.raises(ValueError):
        assess_freshness(
            expectation=expectation,
            observed_at=build.ts(10),
            as_of=build.ts(0),
            policy=policy,
        )


def test_not_expected_is_not_stale(build) -> None:
    expectation = _expectation(build, listed_at=build.ts(100))
    policy = FreshnessPolicy(policy_version="fp-1")
    answer = assess_freshness(
        expectation=expectation,
        observed_at=build.ts(0),
        as_of=build.ts(10),
        policy=policy,
    )
    assert answer.state is FreshnessState.NOT_EXPECTED
    assert answer.expectation_state is ExpectationState.NOT_EXPECTED_PRE_LISTING


def test_freshness_returns_a_state_and_never_a_value(build) -> None:
    expectation = _expectation(build)
    answer = assess_freshness(
        expectation=expectation,
        observed_at=build.ts(0),
        as_of=build.ts_seconds(10_000),
        policy=FreshnessPolicy(policy_version="fp-1"),
    )
    assert set(type(answer).model_fields) == {
        "state",
        "expectation_state",
        "age_seconds",
        "allowed_lateness_seconds",
        "stale_boundary_seconds",
        "policy_version",
        "reason",
    }


def test_measured_zero_requires_declared_semantics(build) -> None:
    assert measured_zero_allowed(_expectation(build)) is True
    assert (
        measured_zero_allowed(
            _expectation(build, empty_semantics=EmptySemantics.NO_EMPTY_SIGNAL)
        )
        is False
    )


def test_expectation_book_refuses_duplicate_streams(build) -> None:
    expectation = _expectation(build)
    with pytest.raises(ValidationError):
        ExpectationBook(policy_version="qp-1", expectations=(expectation, expectation))


def test_expectation_book_refuses_mixed_policy_versions(build) -> None:
    with pytest.raises(ValidationError):
        ExpectationBook(
            policy_version="qp-1",
            expectations=(_expectation(build, policy_version="qp-2"),),
        )


def test_expectation_book_require_fails_closed_when_a_stream_is_unknown(build) -> None:
    book = ExpectationBook(policy_version="qp-1", expectations=(_expectation(build),))
    resolved = book.require(
        provider_id="GATE_FUTURES",
        feed_id="gate_futures_liquidations",
        sensor_family=SensorFamily.MECHANICAL_LIQUIDATION,
        instrument_id="BTCUSDT",
    )
    assert resolved.expected_cadence_seconds == 300
    with pytest.raises(UnknownExpectation):
        book.require(
            provider_id="KRAKEN_FUTURES",
            feed_id="kraken_liquidations",
            sensor_family=SensorFamily.MECHANICAL_LIQUIDATION,
            instrument_id="BTCUSDT",
        )


def test_freshness_policy_refuses_an_inverted_late_stale_order() -> None:
    with pytest.raises(ValidationError):
        FreshnessPolicy(
            policy_version="fp-1",
            late_cadence_multiple=3.0,
            stale_cadence_multiple=2.0,
        )
