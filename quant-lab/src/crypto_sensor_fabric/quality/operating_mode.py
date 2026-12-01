"""SENSOR-B6-I12 — the single authoritative operating-mode decision.

Every rule of ``bloc_06/04`` §6 lives here, in order, so two callers cannot reach
two different modes for one scope.  The book's ordering matters:

1. a failed hard gate collapses the mode to research-or-blocked — degraded is NOT
   a licence to use unusable evidence;
2. a met quorum is necessary but not sufficient: incomplete coverage needs an
   explicit permission, otherwise the honest answer is a data wall;
3. a full quorum with every preferred source present is the only route to FULL;
4. an inherited mode is a CEILING.  A child scope may hold or lower it, never lift
   it (F14), and the model refuses the upgrade rather than trusting callers.

``QuorumResult`` deliberately carries no mode: two mode computations would be able
to disagree, so this module is the only producer of ``OperatingModeDecision``.
"""

from __future__ import annotations

from ..storage.enums import CoverageState
from .enums import (
    DecisionReason,
    DisagreementClass,
    HealthStatus,
    OperatingMode,
    QualityStatus,
    RedundancyClass,
)
from ..contracts.base import coerce_utc
from ..contracts.enums import SemanticEquivalence
from .models import (
    CanonicalSensorHealthSnapshot,
    ContinuationPermissions,
    CoverageSummary,
    DecisionScope,
    DecisionVersions,
    OperatingModeDecision,
    QualityAssessment,
    QuorumResult,
)
from .scoring import coverage_is_complete

__all__ = [
    "MODE_ORDER",
    "assemble_canonical_sensor_health",
    "decide_operating_mode",
    "mode_rank",
    "weaker_mode",
]


#: Total order of the five modes, strongest first.  Written out rather than taken
#: from enum order, so reordering the enum cannot silently change a decision.
MODE_ORDER: tuple[OperatingMode, ...] = (
    OperatingMode.FULL,
    OperatingMode.DEGRADED_REDUNDANT,
    OperatingMode.DEGRADED_PARTIAL,
    OperatingMode.RESEARCH_ONLY,
    OperatingMode.DATA_BLOCKED,
)


def mode_rank(mode: OperatingMode) -> int:
    return MODE_ORDER.index(mode)


def weaker_mode(left: OperatingMode, right: OperatingMode) -> OperatingMode:
    """The weaker of two modes: the inheritance ceiling in one function."""
    return left if mode_rank(left) >= mode_rank(right) else right


def _reachable(permissions: ContinuationPermissions) -> tuple[OperatingMode, ...]:
    """Modes a caller's explicit permissions can reach."""
    modes: list[OperatingMode] = [OperatingMode.DATA_BLOCKED]
    if permissions.allow_research_only:
        modes.append(OperatingMode.RESEARCH_ONLY)
    if permissions.allow_partial_coverage:
        modes.append(OperatingMode.DEGRADED_PARTIAL)
    if permissions.allow_reduced_quorum:
        modes.append(OperatingMode.DEGRADED_REDUNDANT)
    return tuple(modes)


def decide_operating_mode(
    *,
    scope: DecisionScope,
    versions: DecisionVersions,
    quality: QualityAssessment | None,
    quorum: QuorumResult | None,
    coverage: CoverageSummary,
    permissions: ContinuationPermissions,
    inherited_from: OperatingMode | None = None,
) -> OperatingModeDecision:
    """Decide the one mode for this scope, then apply the inheritance ceiling."""
    status = quality.quality_status if quality is not None else QualityStatus.LOW
    blockers: list[DecisionReason] = []

    if quality is not None and quality.quality_status is QualityStatus.UNUSABLE:
        blockers.append(DecisionReason.HARD_GATE_FAILED)
        mode = (
            OperatingMode.RESEARCH_ONLY
            if permissions.allow_research_only
            else OperatingMode.DATA_BLOCKED
        )
    elif quorum is None:
        blockers.append(DecisionReason.QUORUM_NOT_MET)
        mode = OperatingMode.DATA_BLOCKED
    elif not quorum.quorum_met:
        blockers.append(DecisionReason.QUORUM_NOT_MET)
        if (
            permissions.allow_reduced_quorum
            and OperatingMode.DEGRADED_REDUNDANT in _reachable(permissions)
        ):
            mode = OperatingMode.DEGRADED_REDUNDANT
        elif permissions.allow_partial_coverage:
            mode = OperatingMode.DEGRADED_PARTIAL
        elif permissions.allow_research_only:
            mode = OperatingMode.RESEARCH_ONLY
        else:
            mode = OperatingMode.DATA_BLOCKED
    elif not coverage_is_complete(coverage):
        blockers.append(DecisionReason.PARTIAL_COVERAGE)
        if permissions.allow_partial_coverage:
            mode = OperatingMode.DEGRADED_PARTIAL
        else:
            mode = OperatingMode.DATA_BLOCKED
    elif quorum.excluded_sources:
        blockers.append(DecisionReason.COVERAGE_INCOMPLETE)
        mode = OperatingMode.DEGRADED_REDUNDANT
    elif quality is not None and quality.quality_status is QualityStatus.LOW:
        # LOW means a gate was not evaluated or the measured average is poor: it
        # cannot reach FULL, and it is not silently a data wall either.
        blockers.append(DecisionReason.HARD_GATE_NOT_EVALUATED)
        mode = (
            OperatingMode.DEGRADED_PARTIAL
            if permissions.allow_partial_coverage
            else OperatingMode.DATA_BLOCKED
        )
    else:
        mode = OperatingMode.FULL

    if (
        coverage.state is CoverageState.ACCESS_BLOCKED
        and mode is not OperatingMode.DATA_BLOCKED
    ):
        mode = weaker_mode(mode, OperatingMode.RESEARCH_ONLY)
        blockers.append(DecisionReason.ACCESS_DISALLOWED)

    if (
        quorum is not None
        and quorum.single_source_research_only
        and mode is not OperatingMode.DATA_BLOCKED
    ):
        # B6 I07-04: a single independent source cannot be compared with itself.
        mode = weaker_mode(mode, OperatingMode.RESEARCH_ONLY)
        blockers.append(DecisionReason.R1_SINGLE_SOURCE_RESEARCH_ONLY)

    if inherited_from is not None:
        ceiling = weaker_mode(mode, inherited_from)
        if ceiling is not mode:
            blockers.append(DecisionReason.MODE_INHERITED)
        mode = ceiling

    return OperatingModeDecision(
        scope=scope,
        versions=versions,
        mode=mode,
        quality_status=status,
        quorum_met=bool(quorum is not None and quorum.quorum_met),
        coverage=coverage,
        permissions=permissions,
        blockers=tuple(dict.fromkeys(blockers)),
        inherited_from=inherited_from,
    )


def assemble_canonical_sensor_health(
    *,
    scope: DecisionScope,
    versions: DecisionVersions,
    as_of: object,
    quorum: QuorumResult,
    quality: QualityAssessment,
    mode: OperatingModeDecision,
    coverage: CoverageSummary,
    semantic_compatibility: SemanticEquivalence,
    eligible_sources: tuple[str, ...] = (),
    independent_groups: tuple[str, ...] = (),
    agreement: DisagreementClass | None = None,
    disagreement_score: float | None = None,
    freshness_score: float | None = None,
    completeness_score: float | None = None,
) -> CanonicalSensorHealthSnapshot:
    """The canonical sensor statement: the first object allowed to say "usable".

    It composes decisions that were made elsewhere and adds no new judgement of
    its own.  ``HEALTHY`` is reachable only at ``FULL`` mode, so a degraded
    coverage can never be reported as a healthy sensor (the model enforces it).
    """
    if mode.mode is OperatingMode.DATA_BLOCKED:
        health = HealthStatus.DATA_BLOCKED
    elif mode.mode is OperatingMode.RESEARCH_ONLY:
        health = HealthStatus.UNVERIFIED
    elif mode.mode is OperatingMode.FULL:
        health = (
            HealthStatus.HEALTHY
            if quality.quality_status is QualityStatus.HIGH
            else HealthStatus.PARTIAL
        )
    else:
        health = HealthStatus.DEGRADED
    if agreement is DisagreementClass.SUSPECT_DATA_DIVERGENCE:
        health = HealthStatus.INTEGRITY_FAILURE

    return CanonicalSensorHealthSnapshot(
        scope=scope,
        versions=versions,
        as_of=coerce_utc(as_of),  # type: ignore[arg-type]
        eligible_sources=eligible_sources,
        independent_source_groups=independent_groups,
        source_count_raw=quorum.raw_source_count,
        source_count_eligible=quorum.eligible_source_count,
        source_count_independent=quorum.independent_source_count,
        venue_count=quorum.venue_count,
        coverage_ratio=coverage.worst_measured,
        freshness_score=freshness_score,
        completeness_score=completeness_score,
        independence_score=min(quorum.independent_source_count / 3.0, 1.0),
        agreement_state=agreement,
        disagreement_score=disagreement_score,
        semantic_compatibility_state=semantic_compatibility,
        redundancy_class=quorum.redundancy_class or RedundancyClass.R0_NONE,
        operating_mode=mode.mode,
        quality_status=quality.quality_status,
        health_status=health,
    )
