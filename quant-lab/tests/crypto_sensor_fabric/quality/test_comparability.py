"""SENSOR-B6-I06 — comparability eligibility oracle.

The tests pin the four classes to their uses, the two refusals that matter for
safety (a NOT_COMPARABLE source and a non-summable aggregator), and the registry
seeding from the accepted Bloc 1 registry.
"""

from __future__ import annotations

import pytest
from crypto_sensor_fabric.contracts.enums import SemanticEquivalence, SensorFamily
from crypto_sensor_fabric.quality.comparability import (
    ComparabilityEntry,
    ComparabilityRegistry,
    comparability_verdict,
    required_classes,
)
from crypto_sensor_fabric.quality.enums import ComparabilityUse
from crypto_sensor_fabric.registry.semantic_equivalence import (
    EquivalenceMapping,
    SemanticEquivalenceRegistry,
)

FAMILY = SensorFamily.MECHANICAL_OPEN_INTEREST


def _registry(
    semantic_class: SemanticEquivalence = SemanticEquivalence.EXACT_EQUIVALENT,
    *,
    methodology: str | None = "M-OI-1",
) -> ComparabilityRegistry:
    return ComparabilityRegistry(
        registry_version="cr-1",
        entries=(
            ComparabilityEntry(
                provider_id="BYBIT_LINEAR",
                sensor_family=FAMILY,
                semantic_class=semantic_class,
                unit_methodology_id=methodology,
            ),
        ),
    )


def _verdict(registry: ComparabilityRegistry, use: ComparabilityUse, **kwargs: object):
    return comparability_verdict(
        registry=registry,
        policy_version="qp-1",
        provider_id="BYBIT_LINEAR",
        sensor_family=FAMILY,
        use=use,
        **kwargs,  # type: ignore[arg-type]
    )


def test_exact_equivalent_supports_numeric_comparison_and_summation() -> None:
    registry = _registry()
    assert _verdict(registry, ComparabilityUse.STRICT_NUMERIC_COMPARISON).allowed
    assert _verdict(registry, ComparabilityUse.NUMERIC_SUMMATION).allowed


def test_normalizable_comparable_compares_but_does_not_sum() -> None:
    registry = _registry(SemanticEquivalence.NORMALIZABLE_COMPARABLE)
    assert _verdict(registry, ComparabilityUse.STRICT_NUMERIC_COMPARISON).allowed
    summation = _verdict(registry, ComparabilityUse.NUMERIC_SUMMATION)
    assert summation.allowed is False
    assert summation.required_classes == (SemanticEquivalence.EXACT_EQUIVALENT,)


def test_corroboration_only_is_never_a_numeric_source() -> None:
    registry = _registry(SemanticEquivalence.CORROBORATION_ONLY)
    comparison = _verdict(registry, ComparabilityUse.STRICT_NUMERIC_COMPARISON)
    assert comparison.allowed is False
    assert _verdict(registry, ComparabilityUse.DIRECTIONAL_CORROBORATION).allowed


def test_not_comparable_is_usable_for_nothing() -> None:
    registry = _registry(SemanticEquivalence.NOT_COMPARABLE, methodology=None)
    for use in ComparabilityUse:
        assert _verdict(registry, use).allowed is False


def test_unit_mismatch_blocks_numeric_but_allows_corroboration() -> None:
    registry = _registry()
    numeric = _verdict(
        registry, ComparabilityUse.STRICT_NUMERIC_COMPARISON, unit_comparable=False
    )
    assert numeric.allowed is False
    corroboration = _verdict(
        registry,
        ComparabilityUse.DIRECTIONAL_CORROBORATION,
        unit_comparable=False,
    )
    assert corroboration.allowed is True


def test_an_aggregator_is_comparable_but_not_summable() -> None:
    registry = _registry()
    assert _verdict(registry, ComparabilityUse.STRICT_NUMERIC_COMPARISON).allowed
    summation = _verdict(
        registry, ComparabilityUse.NUMERIC_SUMMATION, dependency_group_distinct=False
    )
    assert summation.allowed is False
    assert summation.reasons[0].value == "SUM_NOT_ELIGIBLE"


def test_unregistered_semantics_fail_closed() -> None:
    registry = _registry()
    with pytest.raises(KeyError):
        comparability_verdict(
            registry=registry,
            policy_version="qp-1",
            provider_id="KRAKEN_FUTURES",
            sensor_family=FAMILY,
            use=ComparabilityUse.STRICT_NUMERIC_COMPARISON,
        )


def test_registry_seeds_from_the_accepted_bloc_one_registry() -> None:
    accepted = SemanticEquivalenceRegistry(
        mappings=[
            EquivalenceMapping(
                provider="BYBIT_LINEAR",
                source_metric="openInterest",
                canonical_sensor=FAMILY,
                canonical_field="open_interest",
                equivalence=SemanticEquivalence.NORMALIZABLE_COMPARABLE,
                methodology_id="M-OI-1",
            ),
            EquivalenceMapping(
                provider="BYBIT_LINEAR",
                source_metric="openInterestValue",
                canonical_sensor=FAMILY,
                canonical_field="open_interest_value",
                equivalence=SemanticEquivalence.CORROBORATION_ONLY,
            ),
        ]
    )
    registry = ComparabilityRegistry.from_semantic_registry(
        accepted, registry_version="cr-1"
    )
    entry = registry.entry_for(provider_id="BYBIT_LINEAR", sensor_family=FAMILY)
    # The weakest field wins: a family claim cannot be stronger than its weakest
    # member.
    assert entry.semantic_class is SemanticEquivalence.CORROBORATION_ONLY
    assert entry.synthetic is True


def test_required_class_sets_are_frozen_order() -> None:
    assert required_classes(ComparabilityUse.NUMERIC_SUMMATION) == (
        SemanticEquivalence.EXACT_EQUIVALENT,
    )
    assert required_classes(ComparabilityUse.DIRECTIONAL_CORROBORATION) == (
        SemanticEquivalence.EXACT_EQUIVALENT,
        SemanticEquivalence.NORMALIZABLE_COMPARABLE,
        SemanticEquivalence.CORROBORATION_ONLY,
    )
    assert required_classes(ComparabilityUse.NO_COMPARISON) == ()


def test_normalizable_entry_needs_a_methodology() -> None:
    with pytest.raises(ValueError):
        ComparabilityEntry(
            provider_id="BYBIT_LINEAR",
            sensor_family=FAMILY,
            semantic_class=SemanticEquivalence.NORMALIZABLE_COMPARABLE,
        )
