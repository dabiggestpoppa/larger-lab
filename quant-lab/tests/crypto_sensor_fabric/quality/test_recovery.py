"""SENSOR-B6-I14 — anti-flap recovery oracle (F23).

One good observation is never recovery.  These tests pin both halves of that: the
success COUNT and the good DURATION must both be satisfied, and any failure in the
run discards it.
"""

from __future__ import annotations

from crypto_sensor_fabric.quality.enums import DecisionReason, RecoveryStatus
from crypto_sensor_fabric.quality.recovery import (
    RecoveryPolicy,
    initial_recovery_state,
    observe_failure,
    observe_success,
)


def _policy(**overrides: object) -> RecoveryPolicy:
    payload: dict[str, object] = {
        "policy_version": "rp-1",
        "required_consecutive_successes": 3,
        "required_good_seconds": 1800,
        "failure_threshold": 2,
    }
    payload.update(overrides)
    return RecoveryPolicy(**payload)  # type: ignore[arg-type]


def test_a_new_state_is_failed_not_healthy(build) -> None:
    state = initial_recovery_state("KRAKEN_LIQ", policy=_policy(), at=build.ts(0))
    assert state.status is RecoveryStatus.FAILED
    assert state.good_since is None


def test_one_success_is_recovering_not_healthy(build) -> None:
    policy = _policy()
    state = initial_recovery_state("KRAKEN_LIQ", policy=policy, at=build.ts(0))
    state = observe_success(state, at=build.ts(1), policy=policy)
    assert state.status is RecoveryStatus.RECOVERING
    assert state.consecutive_successes == 1
    assert state.transitions[-1].reason is DecisionReason.RECOVERY_PENDING


def test_recovery_needs_both_the_count_and_the_duration(build) -> None:
    policy = _policy()
    state = initial_recovery_state("KRAKEN_LIQ", policy=policy, at=build.ts(0))
    state = observe_success(state, at=build.ts(0), policy=policy)
    state = observe_success(state, at=build.ts(5), policy=policy)
    state = observe_success(state, at=build.ts(10), policy=policy)
    # Three successes, ten minutes of good behaviour: not yet stable.
    assert state.status is RecoveryStatus.RECOVERING
    state = observe_success(state, at=build.ts(30), policy=policy)
    assert state.status is RecoveryStatus.HEALTHY
    assert state.transitions[-1].reason is DecisionReason.RECOVERY_CONFIRMED


def test_a_failure_discards_the_run(build) -> None:
    policy = _policy()
    state = initial_recovery_state("KRAKEN_LIQ", policy=policy, at=build.ts(0))
    for minute in (0, 5, 10):
        state = observe_success(state, at=build.ts(minute), policy=policy)
    state = observe_failure(state, at=build.ts(12), policy=policy)
    assert state.status is RecoveryStatus.FAILED
    assert state.consecutive_successes == 0
    assert state.good_since is None


def test_a_single_blip_does_not_flap_a_healthy_source(build) -> None:
    policy = _policy()
    state = initial_recovery_state(
        "KRAKEN_LIQ", policy=policy, at=build.ts(0), healthy=True
    )
    state = observe_failure(state, at=build.ts(1), policy=policy)
    assert state.status is RecoveryStatus.RECOVERING
    assert state.transitions[-1].reason is DecisionReason.RECOVERY_FLAP_SUPPRESSED


def test_a_healthy_source_recovers_quickly_because_the_run_continues(build) -> None:
    policy = _policy()
    state = initial_recovery_state(
        "KRAKEN_LIQ", policy=policy, at=build.ts(0), healthy=True
    )
    state = observe_success(state, at=build.ts(1), policy=policy)
    assert state.status is RecoveryStatus.HEALTHY


def test_transitions_are_recorded_only_on_change(build) -> None:
    policy = _policy()
    state = initial_recovery_state("KRAKEN_LIQ", policy=policy, at=build.ts(0))
    state = observe_success(state, at=build.ts(1), policy=policy)
    recorded = len(state.transitions)
    state = observe_success(state, at=build.ts(2), policy=policy)
    assert len(state.transitions) == recorded
    assert state.consecutive_successes == 2
