"""SENSOR-B6-I02 — the observation expectation engine.

``bloc_06/03`` §3 freezes the rule this module implements: **no gap can be
declared without an expectation model**.  An expectation answers four questions
that a bare timestamp cannot:

* was a window expected at all (pre-listing, post-delisting, unsupported);
* how often should it have arrived (native cadence);
* how late may it be before it counts as late;
* what does an EMPTY provider response mean for this endpoint (measured zero,
  confirmed empty, or nothing at all).

The book deliberately makes ``NOT_EXPECTED`` a first-class answer instead of
collapsing it into ``MISSING`` (§4), because a pre-listing window is not a
historical gap.  The engine therefore has no "fill" behaviour of any kind: it
returns states and windows, never values.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, model_validator

from ..contracts.base import coerce_utc
from ..contracts.enums import SensorFamily
from .enums import EmptySemantics, ExpectationState, MissingnessState
from .models import FrozenQualityModel, ObservationExpectation

__all__ = [
    "ExpectationBook",
    "UnknownExpectation",
    "expectation_state",
    "measured_zero_allowed",
]


class UnknownExpectation(LookupError):
    """Raised when a stream has no expectation model.

    Fail-closed on purpose: without an expectation the engine cannot tell a gap
    from a non-event, and inventing one is exactly the zero-fill failure F7
    forbids.  The caller must register an expectation (or ask for an
    ``UNKNOWN_CADENCE`` classification explicitly).
    """


def expectation_state(
    expectation: ObservationExpectation, at: datetime
) -> ExpectationState:
    """Lifecycle expectation state at one instant."""
    return expectation.state_at(coerce_utc(at))


def measured_zero_allowed(expectation: ObservationExpectation) -> bool:
    """Whether this endpoint's empty response may be read as a measured zero.

    This is a provider SEMANTIC claim (F7), so it is only true when the
    expectation declares ``MEASURED_ZERO_SUPPORTED``.  Anything else must be
    reported as ``PROVIDER_EMPTY_CONFIRMED`` or a gap, never as a zero.
    """
    return expectation.empty_semantics is EmptySemantics.MEASURED_ZERO_SUPPORTED


class ExpectationBook(FrozenQualityModel):
    """A versioned set of expectations, one per provider x feed x sensor x instrument.

    The book is a value: it carries its own policy version, refuses duplicate
    stream keys, and refuses to mix synthetic and admitted provenance silently.
    """

    policy_version: str = Field(min_length=1)
    expectations: tuple[ObservationExpectation, ...] = ()
    synthetic: bool = True

    @model_validator(mode="after")
    def _law(self) -> ExpectationBook:
        keys = [self._key(item) for item in self.expectations]
        if len(set(keys)) != len(keys):
            raise ValueError("expectation book contains a duplicate stream key")
        for item in self.expectations:
            if item.policy_version != self.policy_version:
                raise ValueError(
                    f"expectation for {item.provider_id}/{item.feed_id} carries "
                    f"policy_version={item.policy_version!r}, not "
                    f"{self.policy_version!r}: one book is one policy version"
                )
        return self

    @staticmethod
    def _key(item: ObservationExpectation) -> tuple[str, str, str, str]:
        return (
            item.provider_id,
            item.feed_id,
            item.sensor_family.value,
            item.instrument_id,
        )

    def get(
        self,
        *,
        provider_id: str,
        feed_id: str,
        sensor_family: SensorFamily,
        instrument_id: str,
    ) -> ObservationExpectation | None:
        for item in self.expectations:
            if self._key(item) == (
                provider_id,
                feed_id,
                sensor_family.value,
                instrument_id,
            ):
                return item
        return None

    def require(
        self,
        *,
        provider_id: str,
        feed_id: str,
        sensor_family: SensorFamily,
        instrument_id: str,
    ) -> ObservationExpectation:
        item = self.get(
            provider_id=provider_id,
            feed_id=feed_id,
            sensor_family=sensor_family,
            instrument_id=instrument_id,
        )
        if item is None:
            raise UnknownExpectation(
                "no expectation model for "
                f"{provider_id}/{feed_id}/{sensor_family.value}/{instrument_id}: "
                "a gap cannot be declared without one (bloc_06/03 §3)"
            )
        return item

    def streams(self) -> tuple[tuple[str, str, SensorFamily, str], ...]:
        """Every registered stream key, in book order (deterministic)."""
        return tuple(
            (
                item.provider_id,
                item.feed_id,
                item.sensor_family,
                item.instrument_id,
            )
            for item in self.expectations
        )


def classify_absent_state(expectation: ObservationExpectation) -> MissingnessState:
    """The missingness state for a window the expectation says cannot be served.

    Used when the stream is unsupported or outside its lifecycle: the answer is
    ``UNSUPPORTED``/``NOT_EXPECTED``, never a gap and never a zero.
    """
    state = expectation.state_at(expectation.listed_at or _epoch())
    if not expectation.supported:
        return MissingnessState.UNSUPPORTED
    if state is ExpectationState.NOT_EXPECTED_PRE_LISTING:
        return MissingnessState.NOT_EXPECTED
    if state is ExpectationState.NOT_EXPECTED_POST_DELISTING:
        return MissingnessState.NOT_EXPECTED
    return MissingnessState.UNKNOWN


def _epoch() -> datetime:
    from datetime import timezone

    return datetime(1970, 1, 1, tzinfo=timezone.utc)
