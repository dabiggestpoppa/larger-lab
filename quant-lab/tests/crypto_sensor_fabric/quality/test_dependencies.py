"""SENSOR-B6-I05 — independence collapse oracle (scenarios B and E).

Providers are interfaces; independent sources are evidence.  These tests pin the
three collapses that make fake redundancy impossible: an aggregator over two
direct venues, a mirror of a direct venue, and an unknown-lineage aggregator that
must produce ``RX_DEPENDENCY_AMBIGUOUS`` rather than a count.
"""

from __future__ import annotations

import pytest
from crypto_sensor_fabric.quality.dependencies import (
    DependencyPolicy,
    collapse_independence,
    dependency_groups,
    independent_roots,
    independence_relation,
    redundancy_class_for,
    strict_independent_units,
)
from crypto_sensor_fabric.quality.enums import (
    IndependenceClass,
    IndependenceConfidence,
    ProviderType,
    RedundancyClass,
)
from crypto_sensor_fabric.quality.models import SourceDependencyGraph, SourceNode


def _policy() -> DependencyPolicy:
    return DependencyPolicy(policy_version="dp-1")


def _node(**overrides: object) -> SourceNode:
    payload: dict[str, object] = {
        "source_id": "BINANCE_OI",
        "provider_id": "BINANCE_USDM",
        "provider_type": ProviderType.FIRST_PARTY_EXCHANGE,
        "venue_ids": ("BINANCE_USDM",),
        "endpoint_or_archive_id": "synthetic",
        "independence_group_id": "binance",
        "confidence": IndependenceConfidence.VERIFIED,
    }
    payload.update(overrides)
    return SourceNode(**payload)  # type: ignore[arg-type]


def test_two_first_party_venues_are_two_units() -> None:
    nodes = (
        _node(),
        _node(
            source_id="BYBIT_OI",
            provider_id="BYBIT_LINEAR",
            venue_ids=("BYBIT_LINEAR",),
            independence_group_id="bybit",
        ),
    )
    collapse = collapse_independence(nodes, graph_version="dg-1", policy=_policy())
    assert collapse.raw_source_count == 2
    assert collapse.independent_source_count == 2
    assert collapse.redundancy_class is RedundancyClass.R2_TWO_INDEPENDENT


def test_scenario_b_aggregator_does_not_create_third_venue() -> None:
    nodes = (
        _node(),
        _node(
            source_id="BYBIT_OI",
            provider_id="BYBIT_LINEAR",
            venue_ids=("BYBIT_LINEAR",),
            independence_group_id="bybit",
        ),
        _node(
            source_id="COINALYZE_OI",
            provider_id="COINALYZE",
            provider_type=ProviderType.THIRD_PARTY_AGGREGATOR,
            venue_ids=("AGGREGATED_UNKNOWN",),
            independence_group_id="coinalyze",
            upstream_origins=("BINANCE_USDM", "BYBIT_LINEAR"),
            confidence=IndependenceConfidence.PARTIAL,
        ),
    )
    collapse = collapse_independence(nodes, graph_version="dg-1", policy=_policy())
    assert collapse.raw_source_count == 3
    assert collapse.independent_source_count == 2
    assert collapse.redundancy_class is RedundancyClass.R2_TWO_INDEPENDENT
    # The aggregator remains VISIBLE (raw and corroboration counts) and is not an
    # origin unit, but it never manufactures a third venue.
    assert collapse.corroboration_source_count == 3
    roots = independent_roots(nodes)
    assert [node.source_id for node in roots] == ["BINANCE_OI", "BYBIT_OI"]
    assert (
        independence_relation(nodes[0], nodes[2])
        is IndependenceClass.AGGREGATOR_DEPENDENT
    )


def test_scenario_e_unknown_aggregator_lineage_is_rx_and_adds_nothing() -> None:
    nodes = (
        _node(),
        _node(
            source_id="MYSTERY_AGG",
            provider_id="MYSTERY_AGG",
            provider_type=ProviderType.THIRD_PARTY_AGGREGATOR,
            venue_ids=("AGGREGATED_UNKNOWN",),
            independence_group_id="mystery",
            confidence=IndependenceConfidence.UNKNOWN,
        ),
    )
    collapse = collapse_independence(nodes, graph_version="dg-1", policy=_policy())
    assert collapse.ambiguous is True
    assert collapse.redundancy_class is RedundancyClass.RX_DEPENDENCY_AMBIGUOUS
    assert collapse.independent_source_count == 1
    assert strict_independent_units(collapse) == 1


def test_three_names_one_upstream_origin_is_one_unit() -> None:
    nodes = (
        _node(),
        _node(
            source_id="BINANCE_OI_MIRROR",
            provider_id="ARCHIVE_MIRROR",
            provider_type=ProviderType.MIRROR,
            venue_ids=("BINANCE_USDM",),
            independence_group_id="binance",
            mirrors_source=("BINANCE_OI",),
            confidence=IndependenceConfidence.VERIFIED,
        ),
    )
    collapse = collapse_independence(nodes, graph_version="dg-1", policy=_policy())
    assert collapse.independent_source_count == 1
    assert collapse.redundancy_class is RedundancyClass.R1_SINGLE_INDEPENDENT


def test_same_venue_different_feed_is_one_unit() -> None:
    nodes = (
        _node(venue_ids=("BINANCE_USDM",), independence_group_id="g-a"),
        _node(source_id="BINANCE_FUNDING", venue_ids=("BINANCE_USDM",), independence_group_id="g-b"),
    )
    collapse = collapse_independence(nodes, graph_version="dg-1", policy=_policy())
    assert collapse.independent_source_count == 1
    relation = independence_relation(nodes[0], nodes[1])
    assert relation is IndependenceClass.SAME_VENUE_DIFFERENT_FEED


def test_shared_methodology_is_partially_dependent_not_independent() -> None:
    nodes = (
        _node(shared_methodology_ids=("M-1",)),
        _node(
            source_id="BYBIT_OI",
            provider_id="BYBIT_LINEAR",
            venue_ids=("BYBIT_LINEAR",),
            independence_group_id="bybit",
            shared_methodology_ids=("M-1",),
        ),
    )
    collapse = collapse_independence(nodes, graph_version="dg-1", policy=_policy())
    assert collapse.independent_source_count == 1
    group = collapse.groups[0]
    assert group.relation is IndependenceClass.PARTIALLY_DEPENDENT


def test_partially_dependent_can_be_admitted_by_an_explicit_policy() -> None:
    nodes = (
        _node(shared_methodology_ids=("M-1",)),
        _node(
            source_id="BYBIT_OI",
            provider_id="BYBIT_LINEAR",
            venue_ids=("BYBIT_LINEAR",),
            independence_group_id="bybit",
            shared_methodology_ids=("M-1",),
        ),
    )
    permissive = DependencyPolicy(
        policy_version="dp-2",
        separate_classes=(
            IndependenceClass.INDEPENDENT_VENUES,
            IndependenceClass.PARTIALLY_DEPENDENT,
        ),
    )
    collapse = collapse_independence(nodes, graph_version="dg-1", policy=permissive)
    assert collapse.independent_source_count == 2
    assert all(group.contributes_independent_unit for group in collapse.groups)


def test_unknown_cannot_be_declared_strict() -> None:
    with pytest.raises(ValueError):
        DependencyPolicy(
            policy_version="dp-bad",
            separate_classes=(IndependenceClass.UNKNOWN,),
        )


def test_dependency_edges_are_point_in_time() -> None:
    nodes = (
        _node(),
        _node(
            source_id="BYBIT_OI",
            provider_id="BYBIT_LINEAR",
            venue_ids=("BYBIT_LINEAR",),
            independence_group_id="bybit",
            valid_from=None,
            known_from="2026-06-01T00:00:00+00:00",
        ),
    )
    early = collapse_independence(
        nodes,
        graph_version="dg-1",
        policy=_policy(),
        as_of=__import__("datetime").datetime(
            2026, 1, 1, tzinfo=__import__("datetime").timezone.utc
        ),
    )
    assert early.raw_source_count == 1
    assert early.independent_source_count == 1


def test_groups_are_deterministic() -> None:
    nodes = (
        _node(source_id="B_BINANCE"),
        _node(source_id="A_BYBIT", venue_ids=("BYBIT_LINEAR",), independence_group_id="bybit"),
    )
    first = dependency_groups(nodes, policy=_policy())
    second = dependency_groups(tuple(reversed(nodes)), policy=_policy())
    assert [group.source_ids for group in first] == [group.source_ids for group in second]


def test_graph_refuses_duplicate_node_ids() -> None:
    node = _node()
    with pytest.raises(ValueError):
        SourceDependencyGraph(version="dg-1", nodes=(node, node))


def test_redundancy_class_mapping() -> None:
    assert redundancy_class_for(independent_units=0) is RedundancyClass.R0_NONE
    assert (
        redundancy_class_for(independent_units=1)
        is RedundancyClass.R1_SINGLE_INDEPENDENT
    )
    assert (
        redundancy_class_for(independent_units=2)
        is RedundancyClass.R2_TWO_INDEPENDENT
    )
    assert (
        redundancy_class_for(independent_units=3)
        is RedundancyClass.R3_THREE_PLUS_INDEPENDENT
    )
    assert (
        redundancy_class_for(independent_units=3, ambiguous=True)
        is RedundancyClass.RX_DEPENDENCY_AMBIGUOUS
    )


def test_independent_count_can_never_exceed_raw_count() -> None:
    nodes = tuple(
        _node(source_id=f"SRC_{index}", venue_ids=(f"V{index}",), independence_group_id=f"g{index}")
        for index in range(3)
    )
    collapse = collapse_independence(nodes, graph_version="dg-1", policy=_policy())
    assert collapse.independent_source_count <= collapse.raw_source_count
