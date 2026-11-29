"""SENSOR-B6-I08 — disagreement diagnostics and economic/data conflict classification.

``bloc_06/03`` §8–§11 and F12/G7 freeze two rules this module implements:

* **only comparable observations enter the numeric set.**  An observation that
  fails time alignment, semantic comparability, unit alignment or integrity is
  reported as an exclusion and never contributes to a centre, a spread or a
  disagreement class (G4);
* **no blind majority vote.**  Peer disagreement alone can never quarantine a
  source.  An outlier leaves the strict comparison set only when a DIAGNOSTIC
  fires (unit error, parser/integrity failure, impossible value), and the model
  refuses a non-``ECONOMIC_OUTLIER_KEEP`` disposition without one.

High dispersion with clean data is ``HIGH_ECONOMIC_HETEROGENEITY``, not
corruption: different venues genuinely liquidate, fund and hold different amounts
(``bloc_06/03`` §10).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal

from pydantic import Field

from ..contracts.base import coerce_utc
from ..contracts.enums import SemanticEquivalence
from .enums import (
    DecisionReason,
    DisagreementClass,
    ExclusionReason,
    OutlierDisposition,
)
from .models import (
    DecisionScope,
    DecisionVersions,
    DisagreementResult,
    ExcludedSource,
    FrozenQualityModel,
    OutlierAssessment,
    PairwiseDifference,
)

__all__ = [
    "DisagreementObservation",
    "DisagreementPolicy",
    "diagnose_disagreement",
]


class DisagreementPolicy(FrozenQualityModel):
    """Versioned dispersion thresholds and outlier multiples.

    Every threshold is policy data: the frozen book says disagreement classes exist
    but does not freeze the numeric cut-offs, so they are named, versioned and
    reviewable rather than buried in this module (``bloc_06/04`` §19).
    """

    policy_version: str = Field(min_length=1)
    low_max_dispersion: float = Field(default=0.02, ge=0.0)
    moderate_max_dispersion: float = Field(default=0.10, ge=0.0)
    outlier_multiple: float = Field(default=3.0, gt=0.0)
    impossible_multiple: float = Field(default=25.0, gt=0.0)
    minimum_comparable_sources: int = Field(default=2, ge=2)

    def model_post_init(self, __context: object) -> None:  # pragma: no cover
        if self.moderate_max_dispersion < self.low_max_dispersion:
            raise ValueError(
                "moderate_max_dispersion must be >= low_max_dispersion"
            )


class DisagreementObservation(FrozenQualityModel):
    """One candidate value, with the alignment facts that decide eligibility.

    ``diagnostics`` is where a MEASURED defect is recorded.  It is deliberately the
    only route to a quarantine disposition: a source that merely disagrees has no
    diagnostic and therefore cannot be removed by majority vote.
    """

    source_id: str = Field(min_length=1)
    provider_id: str = Field(min_length=1)
    value: Decimal
    semantic_class: SemanticEquivalence
    time_aligned: bool = True
    unit_aligned: bool = True
    integrity_ok: bool = True
    diagnostics: tuple[DecisionReason, ...] = ()


def _median(values: Sequence[Decimal]) -> Decimal:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / Decimal(2)


def _exclusion_for(observation: DisagreementObservation) -> ExclusionReason | None:
    if not observation.time_aligned:
        return ExclusionReason.TIME_ALIGNMENT_FAILED
    if observation.semantic_class not in {
        SemanticEquivalence.EXACT_EQUIVALENT,
        SemanticEquivalence.NORMALIZABLE_COMPARABLE,
    }:
        return ExclusionReason.SEMANTIC_INSUFFICIENT
    if not observation.unit_aligned:
        return ExclusionReason.UNIT_MISMATCH
    if not observation.integrity_ok:
        return ExclusionReason.INTEGRITY_FAILED
    return None


def _dispersion(spread: Decimal, center: Decimal) -> float | None:
    if center == 0:
        return None
    return float(abs(spread) / abs(center))


def diagnose_disagreement(
    observations: Sequence[DisagreementObservation],
    *,
    policy: DisagreementPolicy,
    scope: DecisionScope,
    versions: DecisionVersions,
    window_start: datetime,
    window_end: datetime,
) -> DisagreementResult:
    """Diagnose cross-source disagreement for one window.

    The eligible set is exactly the comparable set; everything else is reported as
    an exclusion with the frozen reason.  Fewer than two comparable sources is
    ``INSUFFICIENT_COMPARABLE_SOURCES`` — never a fabricated consensus of one.
    """
    excluded: list[ExcludedSource] = []
    eligible: list[DisagreementObservation] = []
    for observation in observations:
        reason = _exclusion_for(observation)
        if reason is None:
            eligible.append(observation)
        else:
            excluded.append(
                ExcludedSource(
                    source_id=observation.source_id,
                    provider_id=observation.provider_id,
                    reason=reason,
                    detail=f"excluded by {reason.value}",
                )
            )

    semantic_only = bool(excluded) and all(
        entry.reason is ExclusionReason.SEMANTIC_INSUFFICIENT for entry in excluded
    )
    reasons: list[DecisionReason] = []

    if len(eligible) < policy.minimum_comparable_sources:
        return DisagreementResult(
            scope=scope,
            versions=versions,
            window_start=coerce_utc(window_start),
            window_end=coerce_utc(window_end),
            eligible_sources=tuple(observation.source_id for observation in eligible),
            excluded_sources=tuple(excluded),
            comparison_method="NONE",
            center=None,
            spread=None,
            normalized_dispersion=None,
            pairwise_differences=(),
            sign_agreement=None,
            rank_agreement=None,
            outliers=(),
            disagreement_class=(
                DisagreementClass.SEMANTIC_MISMATCH
                if semantic_only and not eligible
                else DisagreementClass.INSUFFICIENT_COMPARABLE_SOURCES
            ),
            disagreement_interpretation="UNKNOWN",
            reason_codes=(DecisionReason.INSUFFICIENT_COMPARABLE_SOURCES,),
        )

    values = [observation.value for observation in eligible]
    center = _median(values)
    spread = max(values) - min(values)
    dispersion = _dispersion(spread, center)

    pairwise: list[PairwiseDifference] = []
    for index, left in enumerate(eligible):
        for right in eligible[index + 1 :]:
            pairwise.append(
                PairwiseDifference(
                    source_a=left.source_id,
                    source_b=right.source_id,
                    difference=left.value - right.value,
                )
            )

    signs = {1 if value > 0 else -1 if value < 0 else 0 for value in values}
    sign_agreement = len(signs) == 1

    outliers: list[OutlierAssessment] = []
    threshold = abs(center) * Decimal(str(policy.outlier_multiple))
    impossible = abs(center) * Decimal(str(policy.impossible_multiple))
    for observation in eligible:
        departure = observation.value - center
        if abs(departure) <= threshold:
            continue
        diagnostics = observation.diagnostics
        if diagnostics:
            disposition = OutlierDisposition.DATA_OUTLIER_QUARANTINE
        elif abs(departure) > impossible and not sign_agreement:
            # Large AND structurally impossible while peers disagree in sign: a
            # review is required, but no source is removed on suspicion alone.
            disposition = OutlierDisposition.UNKNOWN_REVIEW_REQUIRED
            diagnostics = (DecisionReason.SUSPECT_DATA_DIVERGENCE,)
        else:
            disposition = OutlierDisposition.ECONOMIC_OUTLIER_KEEP
        outliers.append(
            OutlierAssessment(
                source_id=observation.source_id,
                departure=departure,
                disposition=disposition,
                diagnostics=diagnostics,
            )
        )

    quarantining = any(
        outlier.disposition is OutlierDisposition.DATA_OUTLIER_QUARANTINE
        for outlier in outliers
    )
    if quarantining:
        disagreement_class = DisagreementClass.SUSPECT_DATA_DIVERGENCE
        interpretation = "SUSPECT_DATA"
        reasons.append(DecisionReason.SUSPECT_DATA_DIVERGENCE)
    elif dispersion is not None and dispersion <= policy.low_max_dispersion:
        disagreement_class = DisagreementClass.LOW_EXPECTED
        interpretation = "EXPECTED_ECONOMIC"
        reasons.append(DecisionReason.COMPARISON_ELIGIBLE)
    elif dispersion is not None and dispersion <= policy.moderate_max_dispersion:
        disagreement_class = DisagreementClass.MODERATE_EXPECTED
        interpretation = "EXPECTED_ECONOMIC"
        reasons.append(DecisionReason.ECONOMIC_DISPERSION)
    else:
        disagreement_class = DisagreementClass.HIGH_ECONOMIC_HETEROGENEITY
        interpretation = "EXPECTED_ECONOMIC"
        reasons.append(DecisionReason.HIGH_ECONOMIC_HETEROGENEITY)

    return DisagreementResult(
        scope=scope,
        versions=versions,
        window_start=coerce_utc(window_start),
        window_end=coerce_utc(window_end),
        eligible_sources=tuple(observation.source_id for observation in eligible),
        excluded_sources=tuple(excluded),
        comparison_method="MEDIAN_ABSOLUTE_DISPERSION",
        center=center,
        spread=spread,
        normalized_dispersion=dispersion,
        pairwise_differences=tuple(pairwise),
        sign_agreement=sign_agreement,
        rank_agreement=None,
        outliers=tuple(outliers),
        disagreement_class=disagreement_class,
        disagreement_interpretation=interpretation,
        reason_codes=tuple(dict.fromkeys(reasons)),
    )
