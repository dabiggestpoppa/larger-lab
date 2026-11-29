"""SENSOR-B6-I02 — sensor-specific freshness assessment.

``bloc_06/03`` §2 freezes the reason a single stale threshold is invalid: a trade
stream is expected in seconds, OI every few minutes, realized funding every few
hours, and a monthly archive is not "stale" for being monthly.  Freshness is
therefore always judged against an :class:`ObservationExpectation`.

Two laws hold here:

* **no silent stale substitution** — the function classifies an observation and
  returns a state; it never returns a replacement value;
* **thresholds are policy data** — the late-tolerance and stale-boundary
  multiples arrive from :class:`FreshnessPolicy`, never from a literal in this
  module, and the policy version travels with every answer (F22).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, model_validator

from ..contracts.base import coerce_utc
from .enums import DecisionReason, ExpectationState, FreshnessState
from .models import FreshnessAssessment, FrozenQualityModel, ObservationExpectation

__all__ = ["FreshnessPolicy", "assess_freshness"]


class FreshnessPolicy(FrozenQualityModel):
    """Versioned freshness thresholds.

    ``late_cadence_multiple`` and ``stale_cadence_multiple`` are multiples of the
    expectation's OWN cadence, so one policy serves every sensor family without
    encoding a per-family constant.  ``absolute_late_tolerance_seconds`` is the
    policy-wide publication allowance added on top of the expectation's own
    ``allowed_lateness_seconds``.
    """

    policy_version: str = Field(min_length=1)
    late_cadence_multiple: float = Field(default=1.0, ge=1.0)
    stale_cadence_multiple: float = Field(default=2.0, ge=1.0)
    absolute_late_tolerance_seconds: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _law(self) -> FreshnessPolicy:
        if self.stale_cadence_multiple < self.late_cadence_multiple:
            raise ValueError(
                "stale_cadence_multiple must be >= late_cadence_multiple: the "
                "stale boundary cannot be inside the late window"
            )
        return self

    def allowed_lateness(self, expectation: ObservationExpectation) -> int:
        return (
            expectation.allowed_lateness_seconds
            + self.absolute_late_tolerance_seconds
        )

    def fresh_boundary(self, expectation: ObservationExpectation) -> int:
        cadence = expectation.expected_cadence_seconds
        lateness = self.allowed_lateness(expectation)
        return int(round(cadence * self.late_cadence_multiple)) + lateness

    def stale_boundary(self, expectation: ObservationExpectation) -> int:
        cadence = expectation.expected_cadence_seconds
        return max(
            self.fresh_boundary(expectation),
            int(round(cadence * self.stale_cadence_multiple)),
        )


def assess_freshness(
    *,
    expectation: ObservationExpectation,
    observed_at: datetime,
    as_of: datetime,
    policy: FreshnessPolicy,
) -> FreshnessAssessment:
    """Classify one observation's freshness.

    ``observed_at`` is the observation's own event/interval time and ``as_of`` the
    moment being asked about.  An observation from the future is refused rather
    than treated as fresh: a negative age is not evidence of anything.
    """
    observed = coerce_utc(observed_at)
    moment = coerce_utc(as_of)
    if observed > moment:
        raise ValueError(
            f"observed_at {observed.isoformat()} is after as_of "
            f"{moment.isoformat()}: a future observation cannot be assessed"
        )
    lifecycle = expectation.state_at(moment)
    lateness = policy.allowed_lateness(expectation)
    stale_boundary = policy.stale_boundary(expectation)

    if lifecycle is not ExpectationState.EXPECTED:
        return FreshnessAssessment(
            state=FreshnessState.NOT_EXPECTED,
            expectation_state=lifecycle,
            age_seconds=(moment - observed).total_seconds(),
            allowed_lateness_seconds=lateness,
            stale_boundary_seconds=stale_boundary,
            policy_version=policy.policy_version,
            reason=_reason_for(lifecycle),
        )

    age = (moment - observed).total_seconds()
    fresh_boundary = policy.fresh_boundary(expectation)
    if age <= fresh_boundary:
        return FreshnessAssessment(
            state=FreshnessState.FRESH,
            expectation_state=lifecycle,
            age_seconds=age,
            allowed_lateness_seconds=lateness,
            stale_boundary_seconds=stale_boundary,
            policy_version=policy.policy_version,
            reason=DecisionReason.EXPECTED_OBSERVATION_PRESENT,
        )
    if age <= stale_boundary:
        return FreshnessAssessment(
            state=FreshnessState.LATE_WITHIN_TOLERANCE,
            expectation_state=lifecycle,
            age_seconds=age,
            allowed_lateness_seconds=lateness,
            stale_boundary_seconds=stale_boundary,
            policy_version=policy.policy_version,
            reason=DecisionReason.FRESHNESS_LATE,
        )
    return FreshnessAssessment(
        state=FreshnessState.STALE,
        expectation_state=lifecycle,
        age_seconds=age,
        allowed_lateness_seconds=lateness,
        stale_boundary_seconds=stale_boundary,
        policy_version=policy.policy_version,
        reason=DecisionReason.FRESHNESS_STALE,
    )


def _reason_for(lifecycle: ExpectationState) -> DecisionReason:
    if lifecycle is ExpectationState.NOT_EXPECTED_PRE_LISTING:
        return DecisionReason.PRE_LISTING
    if lifecycle is ExpectationState.NOT_EXPECTED_POST_DELISTING:
        return DecisionReason.POST_DELISTING
    if lifecycle is ExpectationState.NOT_EXPECTED_UNSUPPORTED:
        return DecisionReason.SENSOR_UNSUPPORTED
    return DecisionReason.CADENCE_UNKNOWN
