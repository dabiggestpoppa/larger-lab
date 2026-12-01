"""SENSOR-B6-I13 — route selection oracle (F10, F11, F24).

The tests pin the two substitutions the fabric refuses to make implicitly: a
time-resolution downgrade and an instrument-universe swap.
"""

from __future__ import annotations

import pytest
from crypto_sensor_fabric.contracts.enums import EvidenceClass, SemanticEquivalence, SensorFamily
from crypto_sensor_fabric.probes.enums import Granularity
from crypto_sensor_fabric.quality.enums import (
    ExclusionReason,
    HistoricalLive,
    IndependenceClass,
    OperatingMode,
    RouteRole,
    ScopeClaim,
    UniverseTier,
)
from crypto_sensor_fabric.quality.models import (
    ContinuationPermissions,
    FailoverRoute,
    RouteTable,
    SourceCandidate,
)
from crypto_sensor_fabric.quality.routing import (
    RoutingRequest,
    route_for,
    select_sources,
)


def _route(**overrides: object) -> FailoverRoute:
    payload: dict[str, object] = {
        "route_id": "r-liq-u0-hist",
        "sensor_family": SensorFamily.MECHANICAL_LIQUIDATION,
        "historical_or_live": HistoricalLive.HISTORICAL,
        "universe_tier": UniverseTier.U0,
        "granularity": Granularity.G5M,
        "instrument_family": "BTC_LINEAR_PERP",
        "preferred_sources": ("KRAKEN_LIQ", "GATE_LIQ"),
        "fallback_sources": ("BYBIT_LIQ",),
        "specialist_sources": ("COINALYZE_LIQ",),
        "minimum_semantic_class": SemanticEquivalence.EXACT_EQUIVALENT,
        "minimum_evidence_class": EvidenceClass.FIRST_PARTY_EXCHANGE,
        "minimum_independent_sources": 2,
        "allowed_operating_modes": (
            OperatingMode.FULL,
            OperatingMode.DEGRADED_REDUNDANT,
            OperatingMode.DEGRADED_PARTIAL,
            OperatingMode.DATA_BLOCKED,
        ),
    }
    payload.update(overrides)
    return FailoverRoute(**payload)  # type: ignore[arg-type]


def _table(**overrides: object) -> RouteTable:
    return RouteTable(version="rt-1", historical=(_route(**overrides),))


def _request(**overrides: object) -> RoutingRequest:
    payload: dict[str, object] = {
        "sensor_family": SensorFamily.MECHANICAL_LIQUIDATION,
        "historical_or_live": HistoricalLive.HISTORICAL,
        "universe_tier": UniverseTier.U0,
        "granularity": Granularity.G5M,
        "instrument_family": "BTC_LINEAR_PERP",
    }
    payload.update(overrides)
    return RoutingRequest(**payload)  # type: ignore[arg-type]


def _candidate(**overrides: object) -> SourceCandidate:
    payload: dict[str, object] = {
        "source_id": "KRAKEN_LIQ",
        "provider_id": "KRAKEN_FUTURES",
        "venue_id": "KRAKEN_FUTURES",
        "evidence_class": EvidenceClass.FIRST_PARTY_EXCHANGE,
        "semantic_class": SemanticEquivalence.EXACT_EQUIVALENT,
        "independence_group_id": "kraken",
        "independence_class": IndependenceClass.INDEPENDENT_VENUES,
    }
    payload.update(overrides)
    return SourceCandidate(**payload)  # type: ignore[arg-type]


def _select(build, candidates, **overrides):
    params: dict[str, object] = {
        "request": _request(),
        "table": _table(),
        "candidates": candidates,
        "permissions": ContinuationPermissions(),
        "scope": build.scope(),
        "versions": build.versions(),
    }
    params.update(overrides)
    return select_sources(**params)  # type: ignore[arg-type]


def test_a_fully_available_route_is_full_and_cross_venue(build) -> None:
    decision = _select(
        build,
        (
            _candidate(),
            _candidate(
                source_id="GATE_LIQ",
                provider_id="GATE_FUTURES",
                venue_id="GATE_FUTURES",
                independence_group_id="gate",
            ),
        ),
    )
    assert decision.mode is OperatingMode.FULL
    assert decision.claim is ScopeClaim.CROSS_VENUE_VALID
    assert decision.venue_ids == ("KRAKEN_FUTURES", "GATE_FUTURES")
    assert all(source.role is RouteRole.PREFERRED for source in decision.selected_sources)


def test_a_failed_preferred_source_falls_back_and_degrades(build) -> None:
    decision = _select(
        build,
        (
            _candidate(fresh=False),
            _candidate(
                source_id="GATE_LIQ",
                provider_id="GATE_FUTURES",
                venue_id="GATE_FUTURES",
                independence_group_id="gate",
            ),
            _candidate(
                source_id="BYBIT_LIQ",
                provider_id="BYBIT_LINEAR",
                venue_id="BYBIT_LINEAR",
                independence_group_id="bybit",
            ),
        ),
    )
    assert decision.mode is OperatingMode.DEGRADED_REDUNDANT
    roles = {source.source_id: source.role for source in decision.selected_sources}
    assert roles["BYBIT_LIQ"] is RouteRole.FALLBACK
    assert "KRAKEN_LIQ" not in roles


def test_a_granularity_downgrade_is_refused_by_default(build) -> None:
    decision = _select(build, (_candidate(),), request=_request(granularity=Granularity.G1M))
    assert decision.mode is OperatingMode.DATA_BLOCKED
    assert decision.selected_sources == ()
    assert decision.granularity_downgrade_used is False
    assert decision.available_granularity is Granularity.G5M
    assert all(
        entry.detail and "not permitted" in entry.detail
        for entry in decision.rejected_sources
    )


def test_an_explicitly_permitted_downgrade_is_reported(build) -> None:
    decision = _select(
        build,
        (_candidate(),),
        request=_request(granularity=Granularity.G1M),
        permissions=ContinuationPermissions(allow_granularity_downgrade=True),
    )
    assert decision.granularity_downgrade_used is True
    assert decision.available_granularity is Granularity.G5M
    assert decision.mode is OperatingMode.DEGRADED_PARTIAL


def test_a_tampered_route_table_cannot_be_looked_up_silently(build) -> None:
    with pytest.raises(KeyError):
        route_for(_request(universe_tier=UniverseTier.U2), _table())


def test_an_archive_source_is_rejected_below_the_evidence_floor(build) -> None:
    decision = _select(
        build,
        (
            _candidate(),
            _candidate(
                source_id="GATE_LIQ",
                provider_id="GATE_FUTURES",
                venue_id="GATE_FUTURES",
                independence_group_id="gate",
                evidence_class=EvidenceClass.COMMUNITY_ARCHIVE,
            ),
        ),
        table=_table(
            fallback_sources=("GATE_LIQ",),
            preferred_sources=("KRAKEN_LIQ",),
            specialist_sources=(),
        ),
    )
    reasons = {entry.source_id: entry.reason for entry in decision.rejected_sources}
    assert reasons["GATE_LIQ"] is ExclusionReason.EVIDENCE_FLOOR


def test_preferred_and_fallback_overlap_is_refused_by_the_route_model() -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        _route(fallback_sources=("KRAKEN_LIQ",))


# ---------------------------------------------------------------------------
# B6 R6 controls -- redundancy is not degradation; routing obeys the ceiling
# ---------------------------------------------------------------------------


def _redundant_set():
    return (
        _candidate(),
        _candidate(
            source_id="GATE_LIQ",
            provider_id="GATE_FUTURES",
            venue_id="GATE_FUTURES",
            independence_group_id="gate",
        ),
        _candidate(
            source_id="BYBIT_LIQ",
            provider_id="BYBIT_FUTURES",
            venue_id="BYBIT_FUTURES",
            independence_group_id="bybit",
        ),
    )


def test_a_healthy_configured_fallback_is_redundancy_not_degradation(build) -> None:
    from crypto_sensor_fabric.quality.enums import DecisionReason

    decision = _select(build, _redundant_set())
    assert decision.mode is OperatingMode.FULL
    assert DecisionReason.PARTIAL_COVERAGE not in decision.reason_codes
    assert DecisionReason.STANDBY_REDUNDANCY_AVAILABLE in decision.reason_codes


def test_routing_cannot_exceed_the_authoritative_mode(build) -> None:
    decision = _select(
        build,
        _redundant_set(),
        authoritative_mode=OperatingMode.RESEARCH_ONLY,
    )
    assert decision.mode is OperatingMode.RESEARCH_ONLY
