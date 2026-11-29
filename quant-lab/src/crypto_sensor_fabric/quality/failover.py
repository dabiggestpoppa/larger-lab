"""SENSOR-B6-I13 — failover that continues evidence, not a fake market.

``bloc_06/03`` §12–§16 freeze two demands:

* failover restores available COVERAGE without changing the economic
  observation's venue identity.  Each selected source keeps its own ``venue_id``,
  and the failed source can never appear in its own replacement set (the model
  enforces both);
* continuation requires an eligible replacement set.  When no fallback qualifies,
  the honest outcome is ``DATA_BLOCKED`` — never a silently narrower sensor, never
  a substituted universe.

A specialist source can rescue a scope, but only with human review flagged: it
corroborates, it is not a same-sensor substitute.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from .enums import DecisionReason, ExclusionReason, OperatingMode, RouteRole
from .models import (
    DecisionScope,
    DecisionVersions,
    FailoverDecision,
    FailoverRoute,
    RejectedSource,
    SelectedSource,
    SourceCandidate,
)
from .quorum import source_exclusion
from .routing import EVIDENCE_CLASS_RANK, SEMANTIC_CLASS_RANK

__all__ = ["candidate_replacements", "plan_failover"]


def candidate_replacements(route: FailoverRoute, failed_source: str) -> tuple[str, ...]:
    """The configured replacements for a failed source, in declared order."""
    ordered = list(route.fallback_sources) + list(route.specialist_sources)
    return tuple(source for source in ordered if source != failed_source)


def _assess(
    candidate: SourceCandidate, route: FailoverRoute
) -> RejectedSource | None:
    """Why a replacement is refused, or ``None`` when it is eligible."""
    reason = source_exclusion(candidate)
    if reason is not None:
        return RejectedSource(
            source_id=candidate.source_id,
            provider_id=candidate.provider_id,
            reason=reason,
            detail=f"excluded by {reason.value}",
        )
    if (
        SEMANTIC_CLASS_RANK[candidate.semantic_class]
        < SEMANTIC_CLASS_RANK[route.minimum_semantic_class]
    ):
        return RejectedSource(
            source_id=candidate.source_id,
            provider_id=candidate.provider_id,
            reason=ExclusionReason.SEMANTIC_INSUFFICIENT,
            detail="semantic class below the route minimum",
        )
    if (
        EVIDENCE_CLASS_RANK[candidate.evidence_class]
        < EVIDENCE_CLASS_RANK[route.minimum_evidence_class]
    ):
        return RejectedSource(
            source_id=candidate.source_id,
            provider_id=candidate.provider_id,
            reason=ExclusionReason.EVIDENCE_FLOOR,
            detail="evidence class below the route minimum",
        )
    return None


def plan_failover(
    *,
    route: FailoverRoute,
    failed_source: str,
    candidates: Sequence[SourceCandidate],
    mode_before: OperatingMode,
    scope: DecisionScope,
    versions: DecisionVersions,
    created_at: datetime,
    specialist_requires_review: bool = True,
) -> FailoverDecision:
    """Plan the replacement set for one failed source.

    Fallbacks alone restore ``DEGRADED_REDUNDANT``.  A specialist rescue restores
    coverage at ``DEGRADED_PARTIAL`` and requires review.  Nothing restores FULL:
    a failure was observed, and pretending otherwise would erase it.
    """
    remaining = [
        candidate for candidate in candidates if candidate.source_id != failed_source
    ]
    by_id = {candidate.source_id: candidate for candidate in remaining}
    fallbacks: list[SelectedSource] = []
    specialists: list[SelectedSource] = []
    rejected: list[RejectedSource] = []

    for source_id in candidate_replacements(route, failed_source):
        candidate = by_id.get(source_id)
        if candidate is None:
            continue
        rejection = _assess(candidate, route)
        if rejection is not None:
            rejected.append(rejection)
            continue
        role = (
            RouteRole.FALLBACK
            if source_id in route.fallback_sources
            else RouteRole.SPECIALIST
        )
        entry = SelectedSource(
            source_id=candidate.source_id,
            provider_id=candidate.provider_id,
            venue_id=candidate.venue_id,
            role=role,
            semantic_class=candidate.semantic_class,
            independence_group_id=candidate.independence_group_id,
        )
        (fallbacks if role is RouteRole.FALLBACK else specialists).append(entry)

    for candidate in remaining:
        if candidate.source_id in {
            entry.source_id for entry in fallbacks + specialists
        }:
            continue
        if candidate.source_id in candidate_replacements(route, failed_source):
            continue
        rejection = _assess(candidate, route)
        if rejection is not None:
            rejected.append(rejection)

    fallback_groups = {entry.independence_group_id for entry in fallbacks}
    if fallbacks and len(fallback_groups) >= route.minimum_independent_sources:
        selected = tuple(fallbacks)
        mode_after = OperatingMode.DEGRADED_REDUNDANT
        continuation = True
        review = False
        reasons = (
            DecisionReason.FAILOVER_CONTINUATION_ALLOWED,
            DecisionReason.PARTIAL_COVERAGE,
        )
    elif fallbacks or specialists:
        selected = tuple(fallbacks + specialists)
        mode_after = OperatingMode.DEGRADED_PARTIAL
        continuation = True
        review = specialist_requires_review and bool(specialists)
        reasons = (
            DecisionReason.FAILOVER_CONTINUATION_ALLOWED,
            DecisionReason.SPECIALIST_CORROBORATION_ONLY,
        )
    else:
        selected = ()
        mode_after = OperatingMode.DATA_BLOCKED
        continuation = False
        review = False
        reasons = (DecisionReason.FAILOVER_BLOCKED,)

    return FailoverDecision(
        scope=scope,
        versions=versions,
        requested_scope=(
            f"{route.sensor_family.value}:{route.universe_tier.value}:"
            f"{route.granularity.value}"
        ),
        failed_source=failed_source,
        candidate_replacements=candidate_replacements(route, failed_source),
        selected_sources=selected,
        rejected_sources=tuple(rejected),
        mode_before=mode_before,
        mode_after=mode_after,
        continuation_allowed=continuation,
        human_review_required=review,
        created_at=created_at,
        reason_codes=reasons,
    )
