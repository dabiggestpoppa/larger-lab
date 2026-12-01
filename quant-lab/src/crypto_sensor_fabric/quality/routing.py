"""SENSOR-B6-I13 — historical and live route selection.

``bloc_06/03`` §12–§14 and F10/F11/F24 freeze the rules this module implements:

* route tables are configuration data, and historical and live tables are
  separate objects (``RouteTable``);
* a route never substitutes an instrument universe, and a resolution downgrade is
  used ONLY when the caller explicitly permitted it — otherwise the honest result
  is ``DATA_BLOCKED`` with the requested granularity reported beside the available
  one;
* a selected source keeps its OWN venue identity.  There is no field for "the
  venue that failed", so relabelled evidence is unrepresentable.
"""

from __future__ import annotations

from collections.abc import Sequence

from ..contracts.enums import EvidenceClass, SemanticEquivalence, SensorFamily
from ..probes.enums import Granularity
from .enums import (
    DecisionReason,
    ExclusionReason,
    HistoricalLive,
    OperatingMode,
    RouteRole,
    ScopeClaim,
    UniverseTier,
)
from .models import (
    ContinuationPermissions,
    DecisionScope,
    DecisionVersions,
    FailoverRoute,
    FrozenQualityModel,
    RejectedSource,
    RouteTable,
    RoutingDecision,
    SelectedSource,
    SourceCandidate,
)
from .operating_mode import weaker_mode
from .quorum import source_exclusion
from pydantic import Field

__all__ = [
    "EVIDENCE_CLASS_RANK",
    "SEMANTIC_CLASS_RANK",
    "RoutingRequest",
    "route_for",
    "select_sources",
]

#: Higher is stronger.  Used for the route's ``minimum_*`` requirements only.
EVIDENCE_CLASS_RANK: dict[EvidenceClass, int] = {
    EvidenceClass.COMMUNITY_ARCHIVE: 1,
    EvidenceClass.THIRD_PARTY_AGGREGATOR: 2,
    EvidenceClass.RECONSTRUCTED_INTERNAL: 3,
    EvidenceClass.FIRST_PARTY_AGGREGATOR: 4,
    EvidenceClass.FIRST_PARTY_EXCHANGE: 5,
}

SEMANTIC_CLASS_RANK: dict[SemanticEquivalence, int] = {
    SemanticEquivalence.NOT_COMPARABLE: 0,
    SemanticEquivalence.CORROBORATION_ONLY: 1,
    SemanticEquivalence.NORMALIZABLE_COMPARABLE: 2,
    SemanticEquivalence.EXACT_EQUIVALENT: 3,
}


class RoutingRequest(FrozenQualityModel):
    """A request for one sensor in one scope (the route table's lookup key)."""

    sensor_family: SensorFamily
    historical_or_live: HistoricalLive
    universe_tier: UniverseTier
    granularity: Granularity
    instrument_family: str = Field(min_length=1)


def route_for(request: RoutingRequest, table: RouteTable) -> FailoverRoute:
    """The configured route for a request, or a refusal.

    A missing route is NOT answered by a default route: defaulting would substitute
    an instrument universe or a granularity the caller never accepted.
    """
    candidates = [
        route
        for route in table.routes_for(request.historical_or_live)
        if route.sensor_family is request.sensor_family
        and route.universe_tier is request.universe_tier
        and route.instrument_family == request.instrument_family
    ]
    for route in candidates:
        if route.granularity is request.granularity:
            return route
    if candidates:
        # The family/universe route exists at another resolution.  Returning it
        # leaves the downgrade decision to ``select_sources``, which reports the
        # available granularity and refuses unless the caller permitted it.
        return candidates[0]
    raise KeyError(
        f"no {request.historical_or_live.value} route for "
        f"{request.sensor_family.value}/{request.universe_tier.value}/"
        f"{request.granularity.value}/{request.instrument_family}"
    )


def _role_for(source_id: str, route: FailoverRoute) -> RouteRole | None:
    if source_id in route.preferred_sources:
        return RouteRole.PREFERRED
    if source_id in route.fallback_sources:
        return RouteRole.FALLBACK
    if source_id in route.specialist_sources:
        return RouteRole.SPECIALIST
    return None


def _in_declared_order(
    candidates: Sequence[SourceCandidate], order: Sequence[str]
) -> list[SourceCandidate]:
    by_id = {candidate.source_id: candidate for candidate in candidates}
    return [by_id[source_id] for source_id in order if source_id in by_id]


def _rejection(candidate: SourceCandidate, route: FailoverRoute) -> RejectedSource | None:
    reason = source_exclusion(candidate)
    if reason is not None:
        return RejectedSource(
            source_id=candidate.source_id,
            provider_id=candidate.provider_id,
            reason=reason,
            detail=f"excluded by {reason.value}",
        )
    if SEMANTIC_CLASS_RANK[candidate.semantic_class] < SEMANTIC_CLASS_RANK[route.minimum_semantic_class]:
        return RejectedSource(
            source_id=candidate.source_id,
            provider_id=candidate.provider_id,
            reason=ExclusionReason.SEMANTIC_INSUFFICIENT,
            detail=(
                f"semantic class {candidate.semantic_class.value} is below the "
                f"route minimum {route.minimum_semantic_class.value}"
            ),
        )
    if EVIDENCE_CLASS_RANK[candidate.evidence_class] < EVIDENCE_CLASS_RANK[route.minimum_evidence_class]:
        return RejectedSource(
            source_id=candidate.source_id,
            provider_id=candidate.provider_id,
            reason=ExclusionReason.EVIDENCE_FLOOR,
            detail=(
                f"evidence class {candidate.evidence_class.value} is below the "
                f"route minimum {route.minimum_evidence_class.value}"
            ),
        )
    return None


def select_sources(
    *,
    request: RoutingRequest,
    table: RouteTable,
    candidates: Sequence[SourceCandidate],
    permissions: ContinuationPermissions,
    scope: DecisionScope,
    versions: DecisionVersions,
    authoritative_mode: OperatingMode | None = None,
) -> RoutingDecision:
    """Select the eligible source set for one route, with reasons for every refusal.

    ``authoritative_mode`` is the I12 decision this route serves.  When given, the
    routing mode is capped by it, so routing can never state a stronger mode than
    the authoritative decision produced (B6 I13-08).
    """
    route = route_for(request, table)

    downgrade_available = (
        route.granularity is not request.granularity
        or route.granularity is not scope.granularity
    )
    downgrade_allowed = downgrade_available and permissions.allow_granularity_downgrade

    if downgrade_available and not downgrade_allowed:
        return RoutingDecision(
            scope=scope,
            versions=versions,
            route_id=route.route_id,
            requested_granularity=request.granularity,
            available_granularity=route.granularity,
            granularity_downgrade_used=False,
            selected_sources=(),
            rejected_sources=tuple(
                RejectedSource(
                    source_id=candidate.source_id,
                    provider_id=candidate.provider_id,
                    reason=ExclusionReason.HISTORY_UNAVAILABLE,
                    detail=(
                        f"requested {request.granularity.value} is unavailable and a "
                        "downgrade was not permitted"
                    ),
                )
                for candidate in candidates
            ),
            mode=(
                weaker_mode(OperatingMode.DATA_BLOCKED, authoritative_mode)
                if authoritative_mode is not None
                else OperatingMode.DATA_BLOCKED
            ),
            claim=ScopeClaim.VENUE_LOCAL_VALID,
            venue_ids=(),
            reason_codes=(
                DecisionReason.GRANULARITY_REQUIREMENT_UNMET,
                DecisionReason.FAILOVER_BLOCKED,
            ),
        )

    preferred = _in_declared_order(candidates, route.preferred_sources)
    fallbacks = _in_declared_order(candidates, route.fallback_sources)
    specialists = _in_declared_order(candidates, route.specialist_sources)
    ordered = preferred + fallbacks + specialists

    selected: list[SelectedSource] = []
    rejected: list[RejectedSource] = []
    for candidate in ordered:
        if selected and candidate.source_id in {item.source_id for item in selected}:
            continue
        rejection = _rejection(candidate, route)
        if rejection is not None:
            rejected.append(rejection)
            continue
        selected.append(
            SelectedSource(
                source_id=candidate.source_id,
                provider_id=candidate.provider_id,
                venue_id=candidate.venue_id,
                role=_role_for(candidate.source_id, route) or RouteRole.FALLBACK,
                semantic_class=candidate.semantic_class,
                independence_group_id=candidate.independence_group_id,
            )
        )

    reasons: list[DecisionReason] = []
    if not selected:
        mode = OperatingMode.DATA_BLOCKED
        reasons.append(DecisionReason.FAILOVER_BLOCKED)
    elif downgrade_allowed:
        mode = OperatingMode.DEGRADED_PARTIAL
        reasons.append(DecisionReason.GRANULARITY_DOWNGRADE_USED)
    else:
        # B6 I13-08: a healthy configured fallback is REDUNDANCY, not
        # degradation.  Only an ACTIVATED fallback -- one selected because the
        # preferred set could not cover the route -- lowers the mode.
        preferred_selected = [
            source for source in selected if source.role is RouteRole.PREFERRED
        ]
        preferred_groups = {
            source.independence_group_id for source in preferred_selected
        }
        fallback_activated = bool(selected) and (
            len(preferred_selected) < len(route.preferred_sources)
            or len(preferred_groups) < route.minimum_independent_sources
        )
        standby = [
            source for source in selected if source.role is not RouteRole.PREFERRED
        ]
        if fallback_activated:
            mode = OperatingMode.DEGRADED_REDUNDANT
            reasons.append(DecisionReason.PARTIAL_COVERAGE)
        elif (
            len({source.independence_group_id for source in selected})
            < route.minimum_independent_sources
        ):
            mode = OperatingMode.DEGRADED_REDUNDANT
            reasons.append(DecisionReason.COVERAGE_INCOMPLETE)
        else:
            mode = OperatingMode.FULL
            reasons.append(DecisionReason.QUORUM_MET)
            if standby:
                reasons.append(DecisionReason.STANDBY_REDUNDANCY_AVAILABLE)

    # Bind the routing mode to the authoritative I12 decision: routing may hold
    # a mode down, never raise it above the decision it is serving.
    if authoritative_mode is not None:
        mode = weaker_mode(mode, authoritative_mode)

    venues = tuple(dict.fromkeys(source.venue_id for source in selected))
    claim = (
        ScopeClaim.CROSS_VENUE_VALID
        if len(venues) >= 2
        else ScopeClaim.VENUE_LOCAL_VALID
    )

    return RoutingDecision(
        scope=scope,
        versions=versions,
        route_id=route.route_id,
        requested_granularity=request.granularity,
        available_granularity=route.granularity,
        granularity_downgrade_used=downgrade_allowed,
        selected_sources=tuple(selected),
        rejected_sources=tuple(rejected),
        mode=mode,
        claim=claim,
        venue_ids=venues,
        reason_codes=tuple(dict.fromkeys(reasons)),
    )
