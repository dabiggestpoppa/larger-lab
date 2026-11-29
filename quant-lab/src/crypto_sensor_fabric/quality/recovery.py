"""SENSOR-B6-I14 — anti-flap recovery with frozen stability conditions.

``bloc_06/03`` §17–§18 and F23 freeze the rule this module implements: **one
successful observation never restores HEALTHY.**  A source climbs FAILED →
RECOVERING → HEALTHY only after ``required_consecutive_successes`` AND
``required_good_seconds`` of continuous good behaviour, and a failure anywhere in
that run drops it straight back to FAILED and resets the run.

Transitions are append-only and recorded ONLY when the status changes, so the state
is an auditable history rather than a snapshot of counters.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import Field

from ..contracts.base import coerce_utc
from .enums import DecisionReason, RecoveryStatus
from .models import FrozenQualityModel, RecoveryState, RecoveryTransition

__all__ = [
    "RecoveryPolicy",
    "initial_recovery_state",
    "observe_failure",
    "observe_success",
]


class RecoveryPolicy(FrozenQualityModel):
    """The frozen stability conditions, as versioned policy data."""

    policy_version: str = Field(min_length=1)
    required_consecutive_successes: int = Field(default=3, ge=1)
    required_good_seconds: int = Field(default=1800, ge=0)
    failure_threshold: int = Field(default=2, ge=1)


def initial_recovery_state(
    source_id: str,
    *,
    policy: RecoveryPolicy,
    at: datetime,
    healthy: bool = False,
) -> RecoveryState:
    """A fresh state.  ``healthy=False`` starts FAILED, not HEALTHY.

    Starting HEALTHY would be an unearned claim; a source is HEALTHY only after the
    conditions have been observed.
    """
    moment = coerce_utc(at)
    return RecoveryState(
        source_id=source_id,
        status=RecoveryStatus.HEALTHY if healthy else RecoveryStatus.FAILED,
        consecutive_successes=0,
        consecutive_failures=0,
        good_since=moment if healthy else None,
        last_change_at=moment,
        policy_version=policy.policy_version,
    )


def _transition(
    state: RecoveryState,
    *,
    status: RecoveryStatus,
    at: datetime,
    reason: DecisionReason,
    successes: int,
    failures: int,
    good_since: datetime | None,
) -> RecoveryState:
    moment = coerce_utc(at)
    transition = None
    if status is not state.status:
        transition = RecoveryTransition(
            at=moment,
            from_status=state.status,
            to_status=status,
            reason=reason,
        )
    return RecoveryState(
        source_id=state.source_id,
        status=status,
        consecutive_successes=successes,
        consecutive_failures=failures,
        good_since=good_since,
        last_change_at=moment if transition is not None else state.last_change_at,
        policy_version=state.policy_version,
        transitions=state.transitions + ((transition,) if transition else ()),
    )


def observe_success(
    state: RecoveryState, *, at: datetime, policy: RecoveryPolicy
) -> RecoveryState:
    """Record one successful observation and advance recovery only if earned."""
    moment = coerce_utc(at)
    if state.status is RecoveryStatus.HEALTHY:
        # A healthy source that succeeds stays healthy; the run continues.
        return _transition(
            state,
            status=RecoveryStatus.HEALTHY,
            at=moment,
            reason=DecisionReason.RECOVERY_CONFIRMED,
            successes=state.consecutive_successes + 1,
            failures=0,
            good_since=state.good_since,
        )

    successes = state.consecutive_successes + 1
    good_since = state.good_since or moment
    elapsed = (moment - coerce_utc(good_since)).total_seconds()
    if (
        successes >= policy.required_consecutive_successes
        and elapsed >= policy.required_good_seconds
    ):
        return _transition(
            state,
            status=RecoveryStatus.HEALTHY,
            at=moment,
            reason=DecisionReason.RECOVERY_CONFIRMED,
            successes=successes,
            failures=0,
            good_since=good_since,
        )
    return _transition(
        state,
        status=RecoveryStatus.RECOVERING,
        at=moment,
        reason=DecisionReason.RECOVERY_PENDING,
        successes=successes,
        failures=0,
        good_since=good_since,
    )


def observe_failure(
    state: RecoveryState, *, at: datetime, policy: RecoveryPolicy
) -> RecoveryState:
    """Record one failure: an unearned run is discarded, never carried forward."""
    moment = coerce_utc(at)
    failures = state.consecutive_failures + 1
    if state.status is RecoveryStatus.HEALTHY and failures < policy.failure_threshold:
        # One blip on a healthy source is suppressed: it becomes RECOVERING and
        # must re-earn HEALTHY rather than flapping straight to FAILED.
        return _transition(
            state,
            status=RecoveryStatus.RECOVERING,
            at=moment,
            reason=DecisionReason.RECOVERY_FLAP_SUPPRESSED,
            successes=0,
            failures=failures,
            good_since=None,
        )
    return _transition(
        state,
        status=RecoveryStatus.FAILED,
        at=moment,
        reason=DecisionReason.RECOVERY_PENDING
        if state.status is not RecoveryStatus.FAILED
        else DecisionReason.RECOVERY_PENDING,
        successes=0,
        failures=failures,
        good_since=None,
    )
