"""Layer-separated health for SENSOR-B6-I04.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

F1: provider, feed, observation and canonical-sensor health are four separate
statements.  There is no single ``healthy`` boolean, and a lower layer can never
report better than the layer above it.
"""

from __future__ import annotations

from .model import FreshnessState

HEALTH = {
    "HEALTHY",
    "PARTIAL",
    "DEGRADED",
    "STALE",
    "GAPPED",
    "SCHEMA_DRIFT",
    "SEMANTIC_REVIEW_REQUIRED",
    "ACCESS_BLOCKED",
    "RATE_LIMITED",
    "PROVIDER_DOWN",
    "HISTORY_INCOMPLETE",
    "INTEGRITY_FAILURE",
    "REVISION_CONFLICT",
    "UNVERIFIED",
    "DATA_BLOCKED",
}


def provider_health(*, reachable: bool, schema_ok: bool, access_free: bool = True, rate_limited: bool = False) -> str:
    if not access_free:
        return "ACCESS_BLOCKED"
    if not reachable:
        return "PROVIDER_DOWN"
    if rate_limited:
        return "RATE_LIMITED"
    if not schema_ok:
        return "SCHEMA_DRIFT"
    return "HEALTHY"


def feed_health(*, provider_state: str, freshness: FreshnessState, pagination_ok: bool = True) -> str:
    """A feed is never healthier than its provider."""
    if provider_state != "HEALTHY":
        return provider_state
    if freshness is FreshnessState.STALE:
        return "STALE"
    if freshness is FreshnessState.UNKNOWN_CADENCE:
        return "UNVERIFIED"
    if not pagination_ok:
        return "PARTIAL"
    return "HEALTHY"


def observation_health(
    *,
    feed_state: str,
    integrity_ok: bool = True,
    semantic_review_required: bool = False,
    revision_ambiguous: bool = False,
) -> str:
    if not integrity_ok:
        return "INTEGRITY_FAILURE"
    if semantic_review_required:
        return "SEMANTIC_REVIEW_REQUIRED"
    if revision_ambiguous:
        return "REVISION_CONFLICT"
    if feed_state != "HEALTHY":
        return feed_state
    return "HEALTHY"


def canonical_sensor_health(observations: list[dict]) -> dict:
    """The economic sensor is adjudicated across sources, not per provider (01 s3.4)."""
    healthy = [item for item in observations if item["state"] == "HEALTHY"]
    if not healthy:
        return {
            "status": "DATA_BLOCKED",
            "healthy_sources": 0,
            "detail": "no eligible source remains for this scope",
        }
    if len(healthy) >= 2:
        return {
            "status": "HEALTHY",
            "healthy_sources": len(healthy),
            "detail": "at least two independent sources still cover the sensor",
        }
    return {
        "status": "DEGRADED",
        "healthy_sources": 1,
        "detail": "one source remains: coverage is reduced, not absent",
    }


def scoped_health(scopes: dict[str, dict]) -> dict:
    """Health is always scoped: a healthy U0 never speaks for a partial U1 (03 s16)."""
    return {
        scope: {"status": value["status"], "universe": value.get("universe", scope)}
        for scope, value in scopes.items()
    }
