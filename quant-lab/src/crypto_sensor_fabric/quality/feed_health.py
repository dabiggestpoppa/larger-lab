"""SENSOR-B6-I04 — feed health (``provider x sensor family``).

``bloc_06/01`` §4.2 freezes the feed as the middle level of the four-level health
hierarchy.  A feed can be reachable, fresh and still unusable for strict history,
so schema state, pagination state, coverage state and freshness stay separate
fields here instead of collapsing into one status.

The inputs are the recorded readiness rows of ONE provider; the filter is a pure
grouping, so no network call is implied or performed.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from ..contracts.base import coerce_utc
from ..contracts.enums import SensorFamily
from ..providers.readiness import AdapterReadinessRecord
from ..storage.enums import CoverageState
from .enums import DecisionReason, FreshnessState, HealthStatus
from .models import FeedHealthSnapshot, InfrastructureVersions
from .provider_health import health_precedence

__all__ = ["evaluate_feed_health", "feed_id_for"]


def feed_id_for(record: AdapterReadinessRecord) -> str:
    """The stable feed identity: provider plus sensor family.

    Not the adapter id: one adapter can serve several families, and one family can
    be served by several access paths, so the family is what the feed MEANS.
    """
    return f"{record.provider_id}:{record.sensor_family.value}"


def _coverage_state(records: Sequence[AdapterReadinessRecord]) -> CoverageState:
    states: list[CoverageState] = []
    for record in records:
        completion = (record.completion_status or "").upper()
        history = (record.history_scope or "").strip()
        if not history:
            states.append(CoverageState.HISTORY_UNAVAILABLE)
        elif "UNAVAILABLE" in completion:
            states.append(CoverageState.HISTORY_UNAVAILABLE)
        elif "LIMITED" in completion or "PARTIAL" in completion:
            states.append(CoverageState.PARTIAL)
        elif "SUPPORTED" in completion or "COMPLETE" in completion:
            states.append(CoverageState.COMPLETE_SOURCE_BOUNDARY)
        else:
            states.append(CoverageState.KNOWN_GAP)
    for state in (
        CoverageState.HISTORY_UNAVAILABLE,
        CoverageState.PARTIAL,
        CoverageState.KNOWN_GAP,
        CoverageState.COMPLETE_SOURCE_BOUNDARY,
    ):
        if state in states:
            return state
    return CoverageState.NOT_ATTEMPTED


def _coverage_axis(state: CoverageState) -> HealthStatus:
    if state is CoverageState.COMPLETE_SOURCE_BOUNDARY:
        return HealthStatus.HEALTHY
    if state is CoverageState.PARTIAL:
        return HealthStatus.PARTIAL
    if state is CoverageState.HISTORY_UNAVAILABLE:
        return HealthStatus.HISTORY_INCOMPLETE
    return HealthStatus.UNVERIFIED


def evaluate_feed_health(
    records: Sequence[AdapterReadinessRecord],
    *,
    as_of: datetime,
    versions: InfrastructureVersions,
    freshness_state: FreshnessState = FreshnessState.UNKNOWN_CADENCE,
    latency_ms: float | None = None,
    error_rate: float | None = None,
) -> tuple[FeedHealthSnapshot, ...]:
    """One snapshot per ``provider x sensor family`` present in ``records``.

    Ordering is by sensor family value so two runs over the same input produce
    the same sequence (the determinism gate of ``bloc_06/06`` §7).
    """
    if not records:
        raise ValueError("feed health requires at least one recorded readiness row")
    providers = {record.provider_id for record in records}
    if len(providers) != 1:
        raise ValueError(
            f"records span several providers {sorted(providers)}; evaluate one at a time"
        )

    groups: dict[SensorFamily, list[AdapterReadinessRecord]] = {}
    for record in records:
        groups.setdefault(record.sensor_family, []).append(record)

    snapshots: list[FeedHealthSnapshot] = []
    for family in sorted(groups, key=lambda item: item.value):
        group = groups[family]
        schema_state = (
            HealthStatus.HEALTHY
            if all(record.schema_pass for record in group)
            else HealthStatus.SCHEMA_DRIFT
        )
        access_state = (
            HealthStatus.HEALTHY
            if all(record.free_only_pass for record in group)
            else HealthStatus.ACCESS_BLOCKED
        )
        coverage_state = _coverage_state(group)
        coverage_axis = _coverage_axis(coverage_state)
        freshness_axis = (
            HealthStatus.HEALTHY
            if freshness_state is FreshnessState.FRESH
            else HealthStatus.STALE
            if freshness_state is FreshnessState.STALE
            else HealthStatus.PARTIAL
            if freshness_state is FreshnessState.LATE_WITHIN_TOLERANCE
            else HealthStatus.UNVERIFIED
        )
        health_status = health_precedence(
            access_state, schema_state, coverage_axis, freshness_axis
        )
        reasons: list[DecisionReason] = []
        if access_state is HealthStatus.ACCESS_BLOCKED:
            reasons.append(DecisionReason.ACCESS_DISALLOWED)
        if schema_state is HealthStatus.SCHEMA_DRIFT:
            reasons.append(DecisionReason.SCHEMA_DRIFT)
        if freshness_state is FreshnessState.STALE:
            reasons.append(DecisionReason.FRESHNESS_STALE)
        if coverage_state is CoverageState.HISTORY_UNAVAILABLE:
            reasons.append(DecisionReason.HISTORY_UNAVAILABLE)
        elif coverage_state is CoverageState.PARTIAL:
            reasons.append(DecisionReason.PARTIAL_COVERAGE)

        evidence_refs: list[str] = []
        for record in group:
            for ref in record.evidence_refs:
                if ref not in evidence_refs:
                    evidence_refs.append(ref)

        snapshots.append(
            FeedHealthSnapshot(
                versions=versions,
                provider_id=group[0].provider_id,
                feed_id=feed_id_for(group[0]),
                sensor_families=(family,),
                as_of=coerce_utc(as_of),
                freshness_state=freshness_state,
                schema_state=schema_state,
                pagination_state=(
                    group[0].pagination_mode or group[0].resume_status or "UNKNOWN"
                ),
                coverage_state=coverage_state,
                latency_ms=latency_ms,
                error_rate=error_rate,
                health_status=health_status,
                evidence_refs=tuple(evidence_refs),
                reason_codes=tuple(reasons),
            )
        )
    return tuple(snapshots)
