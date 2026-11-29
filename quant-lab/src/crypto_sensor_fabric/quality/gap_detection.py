"""SENSOR-B6-I03 — layered gap detection and missingness mapping.

``bloc_06/03`` §5–§7 freeze three rules this module implements literally:

* **no liquidation event != no liquidation data**.  An empty window is classified
  as ``VALID_ZERO`` only when the expectation declares measured-zero semantics
  AND the provider produced a zero/empty evidence row; otherwise it is
  ``PROVIDER_EMPTY_CONFIRMED`` (the provider confirmed nothing to send) or
  ``GAP_DETECTED`` (an expected window produced no evidence).
* **every gap states its layer** (G0 transport … G4 canonical coverage).  A gap
  record without a layer hides whether the repair is a retry, a projection fix or
  a normalization fix.
* **no healing by invention**.  The healing actions are the frozen six
  (``RETRY_SAME_PROVIDER`` … ``HUMAN_REVIEW``); zero-fill, forward-fill,
  interpolation and relabelling are not representable here.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, model_validator

from ..contracts.base import coerce_utc
from ..contracts.enums import SensorFamily
from .enums import (
    DecisionReason,
    EmptySemantics,
    ExpectationState,
    GapLayer,
    MissingnessState,
    PRESENCE_STATES,
)
from .models import FrozenQualityModel, GapRecord, ObservationExpectation

__all__ = [
    "GAP_HEALING_ACTIONS",
    "WindowEvidence",
    "WindowClassification",
    "ZeroSemanticsError",
    "classify_window",
    "coverage_gap",
    "detect_gaps",
    "gap_layer_for",
]


#: The frozen healing vocabulary of ``bloc_06/03`` §7.  Zero-fill, forward-fill,
#: interpolation and cross-venue relabelling are absent by construction.
GAP_HEALING_ACTIONS: tuple[str, ...] = (
    "RETRY_SAME_PROVIDER",
    "BACKFILL_ARCHIVE",
    "ALTERNATE_ENDPOINT_SAME_PROVIDER",
    "ALTERNATE_PROVIDER_FOR_SENSOR_COVERAGE",
    "MARK_KNOWN_GAP",
    "HUMAN_REVIEW",
)

#: Which layer a missingness state normally belongs to.  ``GAP_DETECTED`` is
#: refined by :func:`classify_window` from the evidence (G1/G2/G3); this table is
#: the default and the answer for every other absence state.
_LAYER_BY_STATE: dict[MissingnessState, GapLayer | None] = {
    MissingnessState.OBSERVED: None,
    MissingnessState.VALID_ZERO: None,
    MissingnessState.LATE: None,
    MissingnessState.GAP_DETECTED: GapLayer.G1_SOURCE_INTERVAL,
    MissingnessState.PROVIDER_EMPTY_CONFIRMED: GapLayer.G1_SOURCE_INTERVAL,
    MissingnessState.NOT_EXPECTED: None,
    MissingnessState.UNSUPPORTED: GapLayer.G1_SOURCE_INTERVAL,
    MissingnessState.HISTORY_UNAVAILABLE: GapLayer.G1_SOURCE_INTERVAL,
    MissingnessState.ACCESS_BLOCKED: GapLayer.G0_TRANSPORT,
    MissingnessState.INTEGRITY_BLOCKED: GapLayer.G3_T1_NORMALIZATION,
    MissingnessState.SEMANTIC_BLOCKED: GapLayer.G3_T1_NORMALIZATION,
    MissingnessState.REVISION_BLOCKED: GapLayer.G3_T1_NORMALIZATION,
    MissingnessState.UNKNOWN: GapLayer.G1_SOURCE_INTERVAL,
}


def gap_layer_for(state: MissingnessState) -> GapLayer | None:
    """The canonical layer for a state; ``None`` when the state is not a gap."""
    return _LAYER_BY_STATE[state]


class ZeroSemanticsError(ValueError):
    """Raised when a caller claims a measured zero the endpoint cannot produce.

    ``VALID_ZERO`` requires provider semantics proving zero means measured zero
    (F7).  A caller that asserts a zero without that declaration would be
    fabricating the one distinction the whole taxonomy exists to protect.
    """


class WindowEvidence(FrozenQualityModel):
    """What was actually observed for one expected window.

    Every field is evidence, not inference.  ``measured_zero`` means the provider
    returned an explicit zero row; ``empty_confirmed`` means the provider stated
    there was nothing to send; neither can be set by a caller that did not see it.
    """

    window_start: datetime
    window_end: datetime
    row_count: int = Field(ge=0)
    measured_zero: bool = False
    empty_confirmed: bool = False
    projection_missed: bool = False
    normalization_blocked: MissingnessState | None = None
    late: bool = False
    detail: str | None = None

    @model_validator(mode="after")
    def _law(self) -> WindowEvidence:
        if self.window_end <= self.window_start:
            raise ValueError("window_end must be after window_start")
        if self.measured_zero and self.row_count == 0:
            raise ValueError(
                "a measured zero is an OBSERVED row: zero rows means no evidence, "
                "not zero events"
            )
        if self.measured_zero and self.empty_confirmed:
            raise ValueError(
                "measured_zero and empty_confirmed are different claims and cannot "
                "both hold for one window"
            )
        if self.projection_missed and self.row_count > 0:
            raise ValueError(
                "a projection gap means the projection missed the window; it cannot "
                "also have produced rows"
            )
        if (
            self.normalization_blocked is not None
            and self.normalization_blocked in PRESENCE_STATES
        ):
            raise ValueError(
                f"{self.normalization_blocked.value} is not a normalization block"
            )
        return self


class WindowClassification(FrozenQualityModel):
    """One window's missingness state, layer and reason."""

    window_start: datetime
    window_end: datetime
    missingness: MissingnessState
    layer: GapLayer | None = None
    reason: DecisionReason
    detail: str | None = None

    @property
    def is_observation(self) -> bool:
        return self.missingness in PRESENCE_STATES


def classify_window(
    *, expectation: ObservationExpectation, evidence: WindowEvidence
) -> WindowClassification:
    """Classify one expected window.

    The order is the frozen order: lifecycle first (a pre-listing window is not a
    gap), then projection/normalization layers (the evidence existed but did not
    become a canonical row), then presence, then absence.
    """
    lifecycle = expectation.state_at(coerce_utc(evidence.window_start))
    if not expectation.supported:
        return _classification(
            evidence,
            MissingnessState.UNSUPPORTED,
            DecisionReason.SENSOR_UNSUPPORTED,
        )
    if lifecycle is ExpectationState.NOT_EXPECTED_PRE_LISTING:
        return _classification(
            evidence, MissingnessState.NOT_EXPECTED, DecisionReason.PRE_LISTING
        )
    if lifecycle is ExpectationState.NOT_EXPECTED_POST_DELISTING:
        return _classification(
            evidence, MissingnessState.NOT_EXPECTED, DecisionReason.POST_DELISTING
        )
    if lifecycle is not ExpectationState.EXPECTED:
        return _classification(
            evidence, MissingnessState.UNKNOWN, DecisionReason.CADENCE_UNKNOWN
        )

    if evidence.normalization_blocked is not None:
        return _classification(
            evidence,
            evidence.normalization_blocked,
            _blocked_reason(evidence.normalization_blocked),
        )
    if evidence.projection_missed:
        return _classification(
            evidence,
            MissingnessState.GAP_DETECTED,
            DecisionReason.INTEGRITY_FAILED,
            layer=GapLayer.G2_PROJECTION,
        )

    if evidence.row_count > 0:
        if evidence.measured_zero:
            if expectation.empty_semantics is not EmptySemantics.MEASURED_ZERO_SUPPORTED:
                raise ZeroSemanticsError(
                    "VALID_ZERO requires MEASURED_ZERO_SUPPORTED semantics for "
                    f"{expectation.provider_id}/{expectation.feed_id}; the "
                    f"expectation declares {expectation.empty_semantics.value}"
                )
            return _classification(
                evidence, MissingnessState.VALID_ZERO, DecisionReason.VALID_ZERO_CONFIRMED
            )
        if evidence.late:
            return _classification(
                evidence, MissingnessState.LATE, DecisionReason.FRESHNESS_LATE
            )
        return _classification(
            evidence,
            MissingnessState.OBSERVED,
            DecisionReason.EXPECTED_OBSERVATION_PRESENT,
        )

    # Zero rows: the empty-response semantics decide the answer.
    if evidence.empty_confirmed:
        if expectation.empty_semantics is EmptySemantics.MEASURED_ZERO_SUPPORTED:
            # A confirmed-empty must still be a zero ROW to be VALID_ZERO; an
            # empty response with no row is not a measured zero.
            return _classification(
                evidence,
                MissingnessState.PROVIDER_EMPTY_CONFIRMED,
                DecisionReason.PROVIDER_EMPTY_CONFIRMED,
            )
        if expectation.empty_semantics is EmptySemantics.EMPTY_CONFIRMED_SUPPORTED:
            return _classification(
                evidence,
                MissingnessState.PROVIDER_EMPTY_CONFIRMED,
                DecisionReason.PROVIDER_EMPTY_CONFIRMED,
            )
    return _classification(
        evidence,
        MissingnessState.GAP_DETECTED,
        DecisionReason.EXPECTED_EVIDENCE_ABSENT,
    )


def _blocked_reason(state: MissingnessState) -> DecisionReason:
    if state is MissingnessState.SEMANTIC_BLOCKED:
        return DecisionReason.SEMANTIC_INCOMPATIBLE
    if state is MissingnessState.REVISION_BLOCKED:
        return DecisionReason.REVISION_AMBIGUOUS
    if state is MissingnessState.ACCESS_BLOCKED:
        return DecisionReason.ACCESS_DISALLOWED
    return DecisionReason.INTEGRITY_FAILED


def _classification(
    evidence: WindowEvidence,
    state: MissingnessState,
    reason: DecisionReason,
    *,
    layer: GapLayer | None | object = ...,
) -> WindowClassification:
    resolved = gap_layer_for(state) if layer is ... else layer  # type: ignore[assignment]
    return WindowClassification(
        window_start=evidence.window_start,
        window_end=evidence.window_end,
        missingness=state,
        layer=resolved,  # type: ignore[arg-type]
        reason=reason,
        detail=evidence.detail,
    )


def detect_gaps(
    *,
    expectation: ObservationExpectation,
    evidence_windows: tuple[WindowEvidence, ...],
    healing_action: str | None = None,
) -> tuple[GapRecord, ...]:
    """The gap records for every NON-observation window.

    A presence state never produces a gap — which is how a valid zero stays an
    observation — and ``NOT_EXPECTED`` produces none either, because a pre-listing
    window was never missing.
    """
    if healing_action is not None and healing_action not in GAP_HEALING_ACTIONS:
        raise ValueError(
            f"{healing_action!r} is not a frozen healing action: "
            f"allowed={list(GAP_HEALING_ACTIONS)}"
        )
    records: list[GapRecord] = []
    for evidence in evidence_windows:
        classification = classify_window(expectation=expectation, evidence=evidence)
        if classification.is_observation:
            continue
        if classification.missingness is MissingnessState.NOT_EXPECTED:
            continue
        if classification.layer is None:  # pragma: no cover - defensive
            continue
        records.append(
            GapRecord(
                layer=classification.layer,
                missingness=classification.missingness,
                provider_id=expectation.provider_id,
                feed_id=expectation.feed_id,
                instrument_id=expectation.instrument_id,
                window_start=classification.window_start,
                window_end=classification.window_end,
                expectation_policy_version=expectation.policy_version,
                detail=classification.detail,
                healing_action=healing_action,
            )
        )
    return tuple(records)


def coverage_gap(
    *,
    sensor_family: SensorFamily,
    instrument_id: str,
    window_start: datetime,
    window_end: datetime,
    independent_source_count: int,
    required_independent_sources: int,
    expectation_policy_version: str,
) -> GapRecord | None:
    """A G4 canonical-coverage gap when independence falls below the requirement.

    This is the layer that separates "we have the data" from "we have enough
    independent data" (``bloc_06/03`` §6 G4).
    """
    if independent_source_count >= required_independent_sources:
        return None
    return GapRecord(
        layer=GapLayer.G4_CANONICAL_COVERAGE,
        missingness=MissingnessState.GAP_DETECTED,
        instrument_id=instrument_id,
        window_start=coerce_utc(window_start),
        window_end=coerce_utc(window_end),
        expectation_policy_version=expectation_policy_version,
        detail=(
            f"{sensor_family.value}: {independent_source_count} independent "
            f"sources < required {required_independent_sources}"
        ),
        healing_action="ALTERNATE_PROVIDER_FOR_SENSOR_COVERAGE",
    )
