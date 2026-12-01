"""SENSOR-B6-I07 — quorum oracle (scenario B in quorum terms).

Every test here is about a count that must not inflate: provider names are not
sources, sources in one group are one unit, and an ambiguous lineage is eligible
but not independent.
"""

from __future__ import annotations

import pytest
from crypto_sensor_fabric.contracts.enums import EvidenceClass, SemanticEquivalence, SensorFamily
from crypto_sensor_fabric.quality.enums import (
    ExclusionReason,
    IndependenceClass,
    OperatingMode,
    RedundancyClass,
    UniverseTier,
    UseCase,
)
from crypto_sensor_fabric.quality.models import QuorumPolicy, SourceCandidate
from crypto_sensor_fabric.quality.quorum import (
    evaluate_quorum,
    normalise_for_strict_quorum,
    partial_mode_for,
)
from pydantic import ValidationError


def _policy(**overrides: object) -> QuorumPolicy:
    payload: dict[str, object] = {
        "policy_id": "q-liq-u0",
        "version": "1",
        "sensor_family": SensorFamily.MECHANICAL_LIQUIDATION,
        "universe_tier": UniverseTier.U0,
        "use_case": UseCase.STRICT_HISTORICAL_REPLAY,
        "historical_or_live": "HISTORICAL",
        "granularity": "5m",
        "instrument_family": "BTC_LINEAR_PERP",
        "minimum_eligible_sources": 2,
        "minimum_independent_sources": 2,
        "minimum_first_party_sources": 1,
        "allowed_modes": (
            OperatingMode.FULL,
            OperatingMode.DEGRADED_PARTIAL,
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
    }
    payload.update(overrides)
    return SourceCandidate(**payload)  # type: ignore[arg-type]


def test_two_independent_venues_meet_a_two_source_quorum(build) -> None:
    result = evaluate_quorum(
        _policy(),
        (
            _candidate(),
            _candidate(
                source_id="GATE_LIQ",
                provider_id="GATE_FUTURES",
                venue_id="GATE_FUTURES",
                independence_group_id="gate",
            ),
        ),
        scope=build.scope(),
        versions=build.versions(),
    )
    assert result.quorum_met is True
    assert result.independent_source_count == 2
    assert result.redundancy_class is RedundancyClass.R2_TWO_INDEPENDENT


def test_an_aggregator_is_eligible_but_not_independent(build) -> None:
    result = evaluate_quorum(
        _policy(minimum_eligible_sources=2, minimum_independent_sources=2),
        (
            _candidate(),
            _candidate(
                source_id="GATE_LIQ",
                provider_id="GATE_FUTURES",
                venue_id="GATE_FUTURES",
                independence_group_id="gate",
            ),
            _candidate(
                source_id="COINALYZE_LIQ",
                provider_id="COINALYZE",
                venue_id="AGGREGATED_UNKNOWN",
                evidence_class=EvidenceClass.THIRD_PARTY_AGGREGATOR,
                independence_group_id="coinalyze",
                independence_class=IndependenceClass.AGGREGATOR_DEPENDENT,
            ),
        ),
        scope=build.scope(),
        versions=build.versions(),
    )
    assert result.raw_source_count == 3
    assert result.eligible_source_count == 3
    assert result.independent_source_count == 2
    assert result.third_party_count == 1


def test_unknown_lineage_is_rx_and_adds_no_unit(build) -> None:
    result = evaluate_quorum(
        _policy(),
        (
            _candidate(),
            _candidate(
                source_id="MYSTERY_AGG",
                provider_id="MYSTERY_AGG",
                venue_id="AGGREGATED_UNKNOWN",
                evidence_class=EvidenceClass.THIRD_PARTY_AGGREGATOR,
                independence_group_id="mystery",
                ambiguous_lineage=True,
            ),
        ),
        scope=build.scope(),
        versions=build.versions(),
    )
    assert result.independent_source_count == 1
    assert result.redundancy_class is RedundancyClass.RX_DEPENDENCY_AMBIGUOUS
    assert result.quorum_met is False
    assert "INDEPENDENT_SOURCES" in result.unmet_dimensions


def test_same_group_sources_are_one_unit(build) -> None:
    result = evaluate_quorum(
        _policy(),
        (
            _candidate(),
            _candidate(
                source_id="KRAKEN_LIQ_MIRROR",
                provider_id="ARCHIVE",
                venue_id="KRAKEN_FUTURES",
                evidence_class=EvidenceClass.COMMUNITY_ARCHIVE,
                independence_group_id="kraken",
            ),
        ),
        scope=build.scope(),
        versions=build.versions(),
    )
    assert result.independent_source_count == 1
    assert result.excluded_sources[0].reason is ExclusionReason.UPSTREAM_DUPLICATE


def test_normalise_marks_later_duplicates(build) -> None:
    first = _candidate()
    second = _candidate(source_id="KRAKEN_LIQ_2")
    normalised = normalise_for_strict_quorum((first, second))
    assert normalised[0].upstream_duplicate is False
    assert normalised[1].upstream_duplicate is True


def test_a_quarantined_source_is_excluded_with_its_reason(build) -> None:
    result = evaluate_quorum(
        _policy(),
        (
            _candidate(),
            _candidate(
                source_id="GATE_LIQ",
                provider_id="GATE_FUTURES",
                venue_id="GATE_FUTURES",
                independence_group_id="gate",
                quarantined=True,
            ),
        ),
        scope=build.scope(),
        versions=build.versions(),
    )
    assert result.eligible_source_count == 1
    assert result.excluded_sources[0].reason is ExclusionReason.QUARANTINED
    assert result.quorum_met is False


def test_access_block_outranks_staleness(build) -> None:
    result = evaluate_quorum(
        _policy(),
        (
            _candidate(access_allowed=False, fresh=False),
            _candidate(
                source_id="GATE_LIQ",
                provider_id="GATE_FUTURES",
                venue_id="GATE_FUTURES",
                independence_group_id="gate",
            ),
        ),
        scope=build.scope(),
        versions=build.versions(),
    )
    assert result.excluded_sources[0].reason is ExclusionReason.ACCESS_DISALLOWED


def test_a_policy_for_another_scope_is_refused(build) -> None:
    with pytest.raises(ValueError):
        evaluate_quorum(
            _policy(universe_tier=UniverseTier.U2),
            (_candidate(),),
            scope=build.scope(),
            versions=build.versions(),
        )


def test_unmet_quorum_names_its_dimension(build) -> None:
    result = evaluate_quorum(
        _policy(minimum_first_party_sources=2),
        (
            _candidate(),
            _candidate(
                source_id="COINALYZE_LIQ",
                provider_id="COINALYZE",
                venue_id="AGGREGATED_UNKNOWN",
                evidence_class=EvidenceClass.THIRD_PARTY_AGGREGATOR,
                independence_group_id="coinalyze",
            ),
        ),
        scope=build.scope(),
        versions=build.versions(),
    )
    assert result.quorum_met is False
    assert result.unmet_dimensions == ("FIRST_PARTY_SOURCES",)


def test_policy_refuses_an_independent_minimum_above_eligible() -> None:
    with pytest.raises(ValidationError):
        _policy(minimum_eligible_sources=1, minimum_independent_sources=2)


def test_partial_mode_never_reaches_full(build) -> None:
    assert (
        partial_mode_for(_policy())
        is OperatingMode.DEGRADED_PARTIAL
    )
    assert (
        partial_mode_for(_policy(allowed_modes=(OperatingMode.FULL, OperatingMode.DATA_BLOCKED)))
        is OperatingMode.DATA_BLOCKED
    )


# ---------------------------------------------------------------------------
# B6 adjacent control -- a whitespace-only identity is not a source
# ---------------------------------------------------------------------------


def test_a_whitespace_only_identity_is_refused() -> None:
    from crypto_sensor_fabric.quality.models import SourceCandidate
    from pydantic import ValidationError

    base = dict(
        source_id="KRAKEN_LIQ",
        provider_id="KRAKEN_FUTURES",
        venue_id="KRAKEN_FUTURES",
        evidence_class=EvidenceClass.FIRST_PARTY_EXCHANGE,
        semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
        independence_group_id="kraken",
        independence_class=IndependenceClass.INDEPENDENT_VENUES,
    )
    for name in ("source_id", "provider_id", "venue_id", "independence_group_id"):
        payload = dict(base)
        payload[name] = "   "
        with pytest.raises(ValidationError, match="whitespace-only"):
            SourceCandidate(**payload)
