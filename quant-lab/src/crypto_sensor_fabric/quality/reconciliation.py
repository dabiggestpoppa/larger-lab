"""SENSOR-B6-I09 — cross-provider reconciliation and T2 eligibility.

``bloc_06/05`` and F3/F19/G11 freeze the boundary this module implements:

> the quality plane answers "are these observations mutually usable as evidence
> for the same economic sensor", never "what is the market-wide value".

The output is therefore :class:`T2Eligibility` — eligible source identity plus the
allowed OPERATIONS.  There is no numeric cross-venue field anywhere in it, so a
composite cannot be produced here even accidentally.

The ten frozen reconciliation states are all reachable, and each is earned by a
specific measurement: a unit mismatch requires a non-aligned unit axis (the model
enforces that), a time failure requires a failed time axis, and a dependency
conflict requires an ambiguous collapse.  Nothing is inferred from disagreement
alone.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from ..contracts.base import coerce_utc
from ..contracts.enums import SemanticEquivalence
from .enums import (
    AlignmentState,
    DecisionReason,
    ExclusionReason,
    OperatingMode,
    ReconciliationState,
    T2Operation,
)
from .models import (
    CoverageSummary,
    CrossProviderReconciliation,
    DecisionScope,
    DependencyCollapse,
    DecisionVersions,
    DisagreementResult,
    ExcludedSource,
    MetricEntry,
    ObservationRef,
    T2Eligibility,
)

__all__ = [
    "allowed_operations",
    "reconcile",
]

#: Class order from weakest to strongest, used to report the WEAKEST class in a
#: mixed eligible set (a set is never stronger than its weakest member).
_CLASS_ORDER = [
    SemanticEquivalence.NOT_COMPARABLE,
    SemanticEquivalence.CORROBORATION_ONLY,
    SemanticEquivalence.NORMALIZABLE_COMPARABLE,
    SemanticEquivalence.EXACT_EQUIVALENT,
]


def _weakest(classes: Sequence[SemanticEquivalence]) -> SemanticEquivalence:
    if not classes:
        return SemanticEquivalence.NOT_COMPARABLE
    return min(classes, key=_CLASS_ORDER.index)


def allowed_operations(
    *,
    observations: Sequence[ObservationRef],
    unit_alignment_state: AlignmentState,
    dependency_groups: Sequence[str],
) -> tuple[T2Operation, ...]:
    """The operations the eligible evidence supports (F19, F20).

    ``NOTIONAL_SUM`` and ``WEIGHTED_AGGREGATION`` require the stricter conditions:
    every contributing observation ``EXACT_EQUIVALENT``, aligned units, and at
    least two DISTINCT dependency groups.  A set that is merely comparable gets
    breadth/consensus/dispersion and venue-local features only.
    """
    if not observations or unit_alignment_state is AlignmentState.FAILED:
        return ()
    operations: list[T2Operation] = [T2Operation.VENUE_LOCAL_FEATURES]
    if all(
        observation.semantic_class is SemanticEquivalence.CORROBORATION_ONLY
        for observation in observations
    ):
        operations.append(T2Operation.CORROBORATION_ONLY)
        return tuple(operations)
    comparable = [
        observation
        for observation in observations
        if observation.semantic_class
        in {
            SemanticEquivalence.EXACT_EQUIVALENT,
            SemanticEquivalence.NORMALIZABLE_COMPARABLE,
        }
    ]
    distinct_groups = {observation.independence_group_id for observation in comparable}
    if len(comparable) >= 2 and len(distinct_groups) >= 2:
        operations.extend(
            (
                T2Operation.CROSS_VENUE_BREADTH,
                T2Operation.CROSS_VENUE_CONSENSUS,
                T2Operation.CROSS_VENUE_DISPERSION,
            )
        )
    if (
        len(comparable) >= 2
        and len(distinct_groups) == len(comparable)
        and len({observation.independence_group_id for observation in observations})
        == len(observations)
        and all(
            observation.semantic_class is SemanticEquivalence.EXACT_EQUIVALENT
            for observation in observations
        )
        and unit_alignment_state is AlignmentState.ALIGNED
    ):
        operations.extend(
            (T2Operation.NOTIONAL_SUM, T2Operation.WEIGHTED_AGGREGATION)
        )
    return tuple(operations)


def reconcile(
    observations: Sequence[ObservationRef],
    *,
    scope: DecisionScope,
    versions: DecisionVersions,
    window_start: datetime,
    window_end: datetime,
    time_alignment_state: AlignmentState,
    unit_alignment_state: AlignmentState,
    methodology_alignment_state: AlignmentState,
    quality_mode: OperatingMode,
    coverage: CoverageSummary,
    dependency_collapse: DependencyCollapse | None = None,
    disagreement: DisagreementResult | None = None,
    comparison_metrics: tuple[MetricEntry, ...] = (),
) -> tuple[CrossProviderReconciliation, T2Eligibility]:
    """Reconcile one window and emit eligibility for Bloc 9.

    Every exclusion is either the observation's own declared ``exclusion_reason``
    or the semantic class the candidate itself reports (B6 R4): a
    ``NOT_COMPARABLE`` observation leaves the eligible set even when the caller
    declared no exclusion, because eligibility is what downstream consumers
    read.  Reconciliation still never removes a comparable observation because
    peers disagree with it.
    """
    eligible = tuple(
        observation
        for observation in observations
        if observation.exclusion_reason is None
        and observation.semantic_class is not SemanticEquivalence.NOT_COMPARABLE
    )
    excluded = tuple(
        ExcludedSource(
            source_id=observation.source_id,
            provider_id=observation.provider_id,
            reason=(
                observation.exclusion_reason
                if observation.exclusion_reason is not None
                else ExclusionReason.SEMANTIC_INSUFFICIENT
            ),
            detail=(
                f"excluded by {observation.exclusion_reason.value}"
                if observation.exclusion_reason is not None
                else (
                    "excluded because the observation is NOT_COMPARABLE; the "
                    "semantic class, not a caller flag, removes it"
                )
            ),
        )
        for observation in observations
        if observation.exclusion_reason is not None
        or observation.semantic_class is SemanticEquivalence.NOT_COMPARABLE
    )
    groups: list[str] = []
    for observation in eligible:
        if observation.independence_group_id not in groups:
            groups.append(observation.independence_group_id)

    semantic_excluded = any(
        entry.reason is ExclusionReason.SEMANTIC_INSUFFICIENT for entry in excluded
    )
    blocked_revision = any(
        entry.reason is ExclusionReason.REVISION_AMBIGUOUS for entry in excluded
    )
    ambiguous_dependency = bool(dependency_collapse and dependency_collapse.ambiguous)

    if unit_alignment_state is AlignmentState.FAILED:
        state = ReconciliationState.UNIT_MISMATCH
    elif time_alignment_state is AlignmentState.FAILED:
        state = ReconciliationState.TIME_ALIGNMENT_FAILED
    elif semantic_excluded and len(eligible) < 2:
        state = ReconciliationState.SEMANTIC_MISMATCH
    elif blocked_revision or not eligible or len(eligible) < 2:
        state = ReconciliationState.INSUFFICIENT_EVIDENCE
    elif ambiguous_dependency:
        state = ReconciliationState.DEPENDENCY_AMBIGUOUS
    elif (
        disagreement is not None
        and disagreement.disagreement_class.value == "SUSPECT_DATA_DIVERGENCE"
    ):
        state = ReconciliationState.DATA_QUALITY_CONFLICT
    elif all(
        observation.semantic_class is SemanticEquivalence.CORROBORATION_ONLY
        for observation in eligible
    ):
        state = ReconciliationState.CORROBORATION_ONLY
    elif (
        disagreement is not None
        and disagreement.disagreement_class.value == "HIGH_ECONOMIC_HETEROGENEITY"
    ):
        state = ReconciliationState.ALIGNED_WITH_ECONOMIC_DISPERSION
    elif (
        time_alignment_state is AlignmentState.PARTIALLY_ALIGNED
        or methodology_alignment_state is AlignmentState.PARTIALLY_ALIGNED
        or semantic_excluded
    ):
        state = ReconciliationState.PARTIALLY_ALIGNED
    else:
        state = ReconciliationState.ALIGNED

    operations: tuple[T2Operation, ...] = ()
    if state in {
        ReconciliationState.ALIGNED,
        ReconciliationState.ALIGNED_WITH_ECONOMIC_DISPERSION,
        ReconciliationState.PARTIALLY_ALIGNED,
        ReconciliationState.CORROBORATION_ONLY,
    }:
        operations = allowed_operations(
            observations=eligible,
            unit_alignment_state=unit_alignment_state,
            dependency_groups=groups,
        )
        if state is ReconciliationState.CORROBORATION_ONLY:
            operations = tuple(
                operation
                for operation in operations
                if operation
                in {
                    T2Operation.VENUE_LOCAL_FEATURES,
                    T2Operation.CORROBORATION_ONLY,
                }
            )

    reasons: list[DecisionReason] = []
    if state is ReconciliationState.UNIT_MISMATCH:
        reasons.append(DecisionReason.UNIT_MISMATCH)
    elif state is ReconciliationState.TIME_ALIGNMENT_FAILED:
        reasons.append(DecisionReason.TIME_ALIGNMENT_FAILED)
    elif state is ReconciliationState.SEMANTIC_MISMATCH:
        reasons.append(DecisionReason.SEMANTIC_INCOMPATIBLE)
    elif state is ReconciliationState.DEPENDENCY_AMBIGUOUS:
        reasons.append(DecisionReason.DEPENDENCY_AMBIGUOUS)
    elif state is ReconciliationState.DATA_QUALITY_CONFLICT:
        reasons.append(DecisionReason.SUSPECT_DATA_DIVERGENCE)
    elif state is ReconciliationState.INSUFFICIENT_EVIDENCE:
        reasons.append(DecisionReason.INSUFFICIENT_COMPARABLE_SOURCES)
    elif state is ReconciliationState.CORROBORATION_ONLY:
        reasons.append(DecisionReason.SPECIALIST_CORROBORATION_ONLY)
    elif state is ReconciliationState.ALIGNED_WITH_ECONOMIC_DISPERSION:
        reasons.append(DecisionReason.HIGH_ECONOMIC_HETEROGENEITY)
    else:
        reasons.append(DecisionReason.COMPARISON_ELIGIBLE)
    if T2Operation.NOTIONAL_SUM not in operations and eligible:
        reasons.append(DecisionReason.SUM_NOT_ELIGIBLE)

    reconciliation = CrossProviderReconciliation(
        scope=scope,
        versions=versions,
        window_start=coerce_utc(window_start),
        window_end=coerce_utc(window_end),
        input_observations=tuple(observations),
        eligible_observation_ids=tuple(
            observation.observation_id for observation in eligible
        ),
        excluded_observations=excluded,
        time_alignment_state=time_alignment_state,
        unit_alignment_state=unit_alignment_state,
        methodology_alignment_state=methodology_alignment_state,
        dependency_groups=tuple(groups),
        comparison_metrics=tuple(comparison_metrics),
        reconciliation_state=state,
        reason_codes=tuple(dict.fromkeys(reasons)),
    )
    eligibility = T2Eligibility(
        scope=scope,
        versions=versions,
        window_start=coerce_utc(window_start),
        window_end=coerce_utc(window_end),
        eligible_source_ids=tuple(
            observation.source_id for observation in eligible
        ),
        eligible_independent_groups=tuple(groups),
        excluded_source_ids=tuple(entry.source_id for entry in excluded),
        semantic_compatibility=_weakest(
            [observation.semantic_class for observation in eligible]
        ),
        quality_mode=quality_mode,
        coverage=coverage,
        reconciliation_state=state,
        allowed_operations=operations,
        reason_codes=tuple(dict.fromkeys(reasons)),
    )
    return reconciliation, eligibility
