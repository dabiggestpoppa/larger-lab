"""SENSOR-B6-I12 — operating-mode oracle (F14, G8).

The ladder is one-way: quorum, coverage and permissions can hold a mode down, and
inheritance can only cap it.  Nothing here can raise a mode.
"""

from __future__ import annotations

import pytest
from crypto_sensor_fabric.contracts.enums import EvidenceClass, SemanticEquivalence, SensorFamily
from crypto_sensor_fabric.normalization.enums import QualityDimensionState
from crypto_sensor_fabric.probes.enums import Granularity
from crypto_sensor_fabric.quality.enums import (
    FreeOnlyState,
    FreshnessState,
    HardGate,
    IndependenceClass,
    OperatingMode,
    QualityStatus,
    RedundancyClass,
    UniverseTier,
    UseCase,
    DecisionReason,
)
from crypto_sensor_fabric.quality.models import (
    ContinuationPermissions,
    OperatingModeDecision,
    QuorumPolicy,
    SourceCandidate,
)
from crypto_sensor_fabric.quality.operating_mode import decide_operating_mode
from crypto_sensor_fabric.quality.quorum import evaluate_quorum
from crypto_sensor_fabric.quality.scoring import QualityInputs, QualityScoringPolicy, evaluate_quality
from crypto_sensor_fabric.storage.enums import CoverageState, RevisionState
from pydantic import ValidationError


def _policy(**overrides: object) -> QuorumPolicy:
    payload: dict[str, object] = {
        "policy_id": "q-liq-u0",
        "version": "1",
        "sensor_family": SensorFamily.MECHANICAL_LIQUIDATION,
        "universe_tier": UniverseTier.U0,
        "use_case": UseCase.STRICT_HISTORICAL_REPLAY,
        "historical_or_live": "HISTORICAL",
        "granularity": Granularity.G5M,
        "instrument_family": "BTC_LINEAR_PERP",
        "minimum_eligible_sources": 2,
        "minimum_independent_sources": 2,
        "minimum_first_party_sources": 1,
        "allowed_modes": (
            OperatingMode.FULL,
            OperatingMode.DEGRADED_REDUNDANT,
            OperatingMode.DEGRADED_PARTIAL,
            OperatingMode.RESEARCH_ONLY,
            OperatingMode.DATA_BLOCKED,
        ),
    }
    payload.update(overrides)
    return QuorumPolicy(**payload)  # type: ignore[arg-type]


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


def _quorum(build, **overrides):
    candidates = overrides.pop("candidates", None) or (
        _candidate(),
        _candidate(
            source_id="GATE_LIQ",
            provider_id="GATE_FUTURES",
            venue_id="GATE_FUTURES",
            independence_group_id="gate",
        ),
    )
    return evaluate_quorum(
        _policy(**overrides),
        candidates,
        scope=build.scope(),
        versions=build.versions(),
    )


def _quality(build, **overrides):
    payload: dict[str, object] = {
        "t1_quality": build.t1_quality(),
        "semantic_class": SemanticEquivalence.EXACT_EQUIVALENT,
        "free_only_state": FreeOnlyState.PASS,
        "revision_state": RevisionState.STABLE,
        "freshness": FreshnessState.FRESH,
        "coverage": build.coverage(),
        "independence_units": 2,
        "redundancy_class": RedundancyClass.R2_TWO_INDEPENDENT,
    }
    payload.update(overrides)
    return evaluate_quality(
        QualityInputs(**payload),  # type: ignore[arg-type]
        scope=build.scope(),
        versions=build.versions(),
        policy=QualityScoringPolicy(policy_version="sp-1"),
    )


def _decide(build, *, quality=None, quorum=None, coverage=None, permissions=None, inherited=None):
    return decide_operating_mode(
        scope=build.scope(),
        versions=build.versions(),
        quality=quality,
        quorum=quorum,
        coverage=coverage or build.coverage(),
        permissions=permissions or ContinuationPermissions(),
        inherited_from=inherited,
    )


def test_full_needs_a_met_quorum_complete_coverage_and_high_quality(build) -> None:
    decision = _decide(build, quality=_quality(build), quorum=_quorum(build))
    assert decision.mode is OperatingMode.FULL
    assert decision.quality_status is QualityStatus.HIGH
    assert decision.blockers == ()


def test_a_failed_quorum_blocks_without_permission(build) -> None:
    quorum = _quorum(build, candidates=(_candidate(),))
    decision = _decide(build, quality=_quality(build), quorum=quorum)
    assert decision.mode is OperatingMode.DATA_BLOCKED
    assert DecisionReason.QUORUM_NOT_MET in decision.blockers
    assert decision.quality_status is QualityStatus.HIGH


def test_a_reduced_quorum_needs_the_explicit_permission(build) -> None:
    quorum = _quorum(build, candidates=(_candidate(),))
    decision = _decide(
        build,
        quality=_quality(build),
        quorum=quorum,
        permissions=ContinuationPermissions(allow_reduced_quorum=True),
    )
    assert decision.mode is OperatingMode.DEGRADED_REDUNDANT


def test_incomplete_coverage_blocks_unless_partial_is_permitted(build) -> None:
    partial = build.coverage(time_coverage=0.5, state=CoverageState.PARTIAL)
    blocked = _decide(build, quality=_quality(build), quorum=_quorum(build), coverage=partial)
    assert blocked.mode is OperatingMode.DATA_BLOCKED
    permitted = _decide(
        build,
        quality=_quality(build),
        quorum=_quorum(build),
        coverage=partial,
        permissions=ContinuationPermissions(allow_partial_coverage=True),
    )
    assert permitted.mode is OperatingMode.DEGRADED_PARTIAL
    assert DecisionReason.PARTIAL_COVERAGE in permitted.blockers


def test_lost_redundancy_degrades_rather_than_blocks(build) -> None:
    quorum = _quorum(
        build,
        candidates=(
            _candidate(),
            _candidate(
                source_id="GATE_LIQ",
                provider_id="GATE_FUTURES",
                venue_id="GATE_FUTURES",
                independence_group_id="gate",
                fresh=False,
            ),
        ),
        minimum_eligible_sources=1,
        minimum_independent_sources=1,
        minimum_first_party_sources=1,
    )
    decision = _decide(build, quality=_quality(build), quorum=quorum)
    assert quorum.quorum_met is True
    assert decision.mode is OperatingMode.DEGRADED_REDUNDANT


def test_unusable_quality_never_degrades_gently(build) -> None:
    unusable = _quality(build, semantic_class=SemanticEquivalence.NOT_COMPARABLE)
    blocked = _decide(build, quality=unusable, quorum=_quorum(build))
    assert blocked.mode is OperatingMode.DATA_BLOCKED
    research = _decide(
        build,
        quality=unusable,
        quorum=_quorum(build),
        permissions=ContinuationPermissions(allow_research_only=True),
    )
    assert research.mode is OperatingMode.RESEARCH_ONLY


def test_a_low_quality_cannot_reach_full(build) -> None:
    low = _quality(build, t1_quality=build.t1_quality(QualityDimensionState.UNKNOWN))
    decision = _decide(
        build,
        quality=low,
        quorum=_quorum(build),
        permissions=ContinuationPermissions(allow_partial_coverage=True),
    )
    assert low.quality_status is QualityStatus.LOW
    assert decision.mode is OperatingMode.DEGRADED_PARTIAL


def test_inheritance_is_a_ceiling(build) -> None:
    decision = _decide(
        build,
        quality=_quality(build),
        quorum=_quorum(build),
        inherited=OperatingMode.RESEARCH_ONLY,
    )
    assert decision.mode is OperatingMode.RESEARCH_ONLY
    assert DecisionReason.MODE_INHERITED in decision.blockers


def test_an_upgrade_over_an_inherited_mode_is_unrepresentable(build) -> None:
    with pytest.raises(ValidationError):
        OperatingModeDecision(
            scope=build.scope(),
            versions=build.versions(),
            mode=OperatingMode.FULL,
            quality_status=QualityStatus.HIGH,
            quorum_met=True,
            coverage=build.coverage(),
            permissions=ContinuationPermissions(),
            inherited_from=OperatingMode.DEGRADED_PARTIAL,
        )


def test_full_without_a_quorum_is_unrepresentable(build) -> None:
    with pytest.raises(ValidationError):
        OperatingModeDecision(
            scope=build.scope(),
            versions=build.versions(),
            mode=OperatingMode.FULL,
            quality_status=QualityStatus.HIGH,
            quorum_met=False,
            coverage=build.coverage(),
            permissions=ContinuationPermissions(),
        )
