"""SENSOR-B6-I13 — failover oracle.

Failover is allowed to restore COVERAGE.  It is not allowed to restore FULL, to
relabel a venue, or to continue on nothing.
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
    UniverseTier,
)
from crypto_sensor_fabric.quality.models import (
    FailoverDecision,
    FailoverRoute,
    SelectedSource,
    SourceCandidate,
)
from crypto_sensor_fabric.quality.failover import plan_failover
from pydantic import ValidationError


def _route(**overrides: object) -> FailoverRoute:
    payload: dict[str, object] = {
        "route_id": "r-liq-u0-hist",
        "sensor_family": SensorFamily.MECHANICAL_LIQUIDATION,
        "historical_or_live": HistoricalLive.HISTORICAL,
        "universe_tier": UniverseTier.U0,
        "granularity": Granularity.G5M,
        "instrument_family": "BTC_LINEAR_PERP",
        "preferred_sources": ("KRAKEN_LIQ",),
        "fallback_sources": ("GATE_LIQ", "BYBIT_LIQ"),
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


def _candidate(**overrides: object) -> SourceCandidate:
    payload: dict[str, object] = {
        "source_id": "GATE_LIQ",
        "provider_id": "GATE_FUTURES",
        "venue_id": "GATE_FUTURES",
        "evidence_class": EvidenceClass.FIRST_PARTY_EXCHANGE,
        "semantic_class": SemanticEquivalence.EXACT_EQUIVALENT,
        "independence_group_id": "gate",
        "independence_class": IndependenceClass.INDEPENDENT_VENUES,
    }
    payload.update(overrides)
    return SourceCandidate(**payload)  # type: ignore[arg-type]


def _plan(build, candidates, **overrides):
    params: dict[str, object] = {
        "route": _route(),
        "failed_source": "KRAKEN_LIQ",
        "candidates": candidates,
        "mode_before": OperatingMode.FULL,
        "scope": build.scope(),
        "versions": build.versions(),
        "created_at": build.ts(10),
    }
    params.update(overrides)
    return plan_failover(**params)  # type: ignore[arg-type]


def test_two_fallbacks_continue_at_degraded_redundancy(build) -> None:
    decision = _plan(
        build,
        (
            _candidate(),
            _candidate(
                source_id="BYBIT_LIQ",
                provider_id="BYBIT_LINEAR",
                venue_id="BYBIT_LINEAR",
                independence_group_id="bybit",
            ),
        ),
    )
    assert decision.continuation_allowed is True
    assert decision.mode_after is OperatingMode.DEGRADED_REDUNDANT
    assert decision.human_review_required is False


def test_the_replacement_keeps_its_own_venue(build) -> None:
    decision = _plan(
        build,
        (
            _candidate(),
            _candidate(
                source_id="BYBIT_LIQ",
                provider_id="BYBIT_LINEAR",
                venue_id="BYBIT_LINEAR",
                independence_group_id="bybit",
            ),
        ),
    )
    venues = {source.source_id: source.venue_id for source in decision.selected_sources}
    assert venues == {"GATE_LIQ": "GATE_FUTURES", "BYBIT_LIQ": "BYBIT_LINEAR"}
    # The failed Kraken venue appears nowhere.
    assert "KRAKEN_FUTURES" not in set(venues.values())


def test_one_fallback_plus_a_specialist_requires_review(build) -> None:
    decision = _plan(
        build,
        route=_route(minimum_evidence_class=EvidenceClass.THIRD_PARTY_AGGREGATOR),
        candidates=(
            _candidate(),
            _candidate(
                source_id="COINALYZE_LIQ",
                provider_id="COINALYZE",
                venue_id="AGGREGATED_UNKNOWN",
                evidence_class=EvidenceClass.THIRD_PARTY_AGGREGATOR,
                independence_group_id="coinalyze",
            ),
        ),
    )
    assert decision.continuation_allowed is True
    assert decision.human_review_required is True
    assert decision.mode_after is OperatingMode.DEGRADED_PARTIAL
    roles = {source.source_id: source.role for source in decision.selected_sources}
    assert roles["COINALYZE_LIQ"] is RouteRole.SPECIALIST


def test_no_eligible_replacement_blocks_with_a_reason(build) -> None:
    decision = _plan(
        build,
        (
            _candidate(fresh=False),
            _candidate(
                source_id="COINALYZE_LIQ",
                provider_id="COINALYZE",
                venue_id="AGGREGATED_UNKNOWN",
                evidence_class=EvidenceClass.COMMUNITY_ARCHIVE,
                independence_group_id="coinalyze",
            ),
        ),
    )
    assert decision.continuation_allowed is False
    assert decision.mode_after is OperatingMode.DATA_BLOCKED
    assert decision.selected_sources == ()
    assert {entry.reason for entry in decision.rejected_sources} == {
        ExclusionReason.FRESHNESS_FAILED,
        ExclusionReason.EVIDENCE_FLOOR,
    }


def test_a_blocked_continuation_must_end_in_a_data_wall(build) -> None:
    with pytest.raises(ValidationError):
        FailoverDecision(
            scope=build.scope(),
            versions=build.versions(),
            requested_scope="MECHANICAL_LIQUIDATION:U0:G5M",
            failed_source="KRAKEN_LIQ",
            mode_before=OperatingMode.DEGRADED_REDUNDANT,
            mode_after=OperatingMode.DEGRADED_PARTIAL,
            continuation_allowed=False,
            created_at=build.ts(10),
        )


def test_the_failed_source_cannot_replace_itself(build) -> None:
    with pytest.raises(ValidationError):
        FailoverDecision(
            scope=build.scope(),
            versions=build.versions(),
            requested_scope="MECHANICAL_LIQUIDATION:U0:G5M",
            failed_source="KRAKEN_LIQ",
            selected_sources=(
                SelectedSource(
                    source_id="KRAKEN_LIQ",
                    provider_id="KRAKEN_FUTURES",
                    venue_id="KRAKEN_FUTURES",
                    role=RouteRole.FALLBACK,
                    semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
                    independence_group_id="kraken",
                ),
            ),
            mode_before=OperatingMode.FULL,
            mode_after=OperatingMode.DEGRADED_REDUNDANT,
            continuation_allowed=True,
            created_at=build.ts(10),
        )
