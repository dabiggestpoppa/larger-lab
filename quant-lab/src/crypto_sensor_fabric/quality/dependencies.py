"""SENSOR-B6-I05 — the versioned source dependency graph and independence collapse.

``bloc_06/02`` §2–§4 and F4/F5 freeze the rule this module enforces: **provider
count measures interfaces, independent-source count measures evidence redundancy**.
Two provider names that read one upstream origin are one judgment, and an
aggregator whose constituents are unknown cannot be counted as an extra venue.

The collapse is deliberately NOT transitive.  An aggregator over Binance and Bybit
depends on both, but Binance and Bybit do not depend on each other: the correct
answer is two independent units plus one corroborating aggregator, not one merged
blob.  The algorithm therefore removes every source that derives from another
PRESENT source, then counts the distinct origins that remain.

The graph is PIT-versioned (§15).  Nodes carry ``valid_from`` / ``valid_to`` /
``known_from``, and :func:`collapse_independence` filters by an ``as_of`` moment:
strict historical replay uses the dependency understanding appropriate to the
replay policy, not today's.

Ambiguity is a first-class answer.  A composite source whose origins cannot be
established contributes NO independent unit and the result is
``RX_DEPENDENCY_AMBIGUOUS`` — different from an honest low count, because it says
the independence claim cannot be made at all.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from pydantic import Field, model_validator

from ..contracts.base import coerce_utc
from .enums import (
    IndependenceClass,
    IndependenceConfidence,
    ProviderType,
    RedundancyClass,
)
from .models import (
    DependencyCollapse,
    FrozenQualityModel,
    IndependenceGroup,
    SourceNode,
)

__all__ = [
    "DependencyPolicy",
    "collapse_independence",
    "dependency_groups",
    "independence_relation",
    "independent_roots",
    "redundancy_class_for",
    "strict_independent_units",
]

#: Provider types whose independence depends on knowing their upstream.
_COMPOSITE_TYPES = frozenset(
    {
        ProviderType.THIRD_PARTY_AGGREGATOR,
        ProviderType.MIRROR,
        ProviderType.COMMUNITY_ARCHIVE,
        ProviderType.DERIVED_PROVIDER_ANALYTIC,
    }
)

#: Relations that collapse two roots into ONE origin unit without further
#: evidence: they are provably the same origin, so counting both would inflate.
_ALWAYS_MERGE = frozenset(
    {
        IndependenceClass.SAME_VENUE_DIFFERENT_FEED,
        IndependenceClass.SAME_SOURCE_DIFFERENT_RETRIEVAL,
    }
)


class DependencyPolicy(FrozenQualityModel):
    """Which relations may count as SEPARATE independent units (F4, F5).

    The frozen default is a single member: only ``INDEPENDENT_VENUES`` may be
    counted apart.  ``PARTIALLY_DEPENDENT`` (shared methodology, derived
    analytics) is therefore merged into one unit unless a reviewed policy
    explicitly admits it — the conservative default (``bloc_06/02`` §3).
    """

    policy_version: str = Field(min_length=1)
    separate_classes: tuple[IndependenceClass, ...] = (
        IndependenceClass.INDEPENDENT_VENUES,
    )
    treat_unknown_as_ambiguous: bool = True

    @model_validator(mode="after")
    def _law(self) -> DependencyPolicy:
        for forbidden in (
            IndependenceClass.UNKNOWN,
            IndependenceClass.SHARED_UPSTREAM_UNKNOWN,
        ):
            if forbidden in self.separate_classes:
                raise ValueError(
                    f"{forbidden.value} cannot separate independent units: an "
                    "unknown composition is not evidence of independence (F5)"
                )
        same_origin = set(self.separate_classes) & {
            IndependenceClass.SAME_VENUE_DIFFERENT_FEED,
            IndependenceClass.SAME_SOURCE_DIFFERENT_RETRIEVAL,
        }
        if same_origin:
            raise ValueError(
                "same-venue / same-source relations are the same origin and can "
                f"never be counted apart: {sorted(item.value for item in same_origin)}"
            )
        if len(set(self.separate_classes)) != len(self.separate_classes):
            raise ValueError("separate_classes contains duplicates")
        return self


def _relation_rank(relation: IndependenceClass) -> int:
    order = [
        IndependenceClass.INDEPENDENT_VENUES,
        IndependenceClass.PARTIALLY_DEPENDENT,
        IndependenceClass.MIRROR_DEPENDENT,
        IndependenceClass.AGGREGATOR_DEPENDENT,
        IndependenceClass.SAME_SOURCE_DIFFERENT_RETRIEVAL,
        IndependenceClass.SAME_VENUE_DIFFERENT_FEED,
        IndependenceClass.SHARED_UPSTREAM_UNKNOWN,
        IndependenceClass.UNKNOWN,
    ]
    return order.index(relation)


def independence_relation(a: SourceNode, b: SourceNode) -> IndependenceClass:
    """The relation between two sources, most specific evidence first.

    Order matters.  "Same venue, different feed" is a fact even when both nodes
    also share a methodology; and an explicit aggregator edge is stronger evidence
    than a shared methodology, so the specific relation wins.
    """
    if a.source_id == b.source_id:
        return IndependenceClass.SAME_SOURCE_DIFFERENT_RETRIEVAL
    if set(a.venue_ids) & set(b.venue_ids):
        return IndependenceClass.SAME_VENUE_DIFFERENT_FEED
    if a.independence_group_id == b.independence_group_id:
        return IndependenceClass.SAME_SOURCE_DIFFERENT_RETRIEVAL
    if b.source_id in a.mirrors_source or a.source_id in b.mirrors_source:
        return IndependenceClass.MIRROR_DEPENDENT
    if (
        b.source_id in a.aggregates_sources
        or a.source_id in b.aggregates_sources
        or b.provider_id in a.aggregates_sources
        or a.provider_id in b.aggregates_sources
    ):
        return IndependenceClass.AGGREGATOR_DEPENDENT
    if set(b.upstream_origins) & set(a.venue_ids) or set(a.upstream_origins) & set(
        b.venue_ids
    ):
        return IndependenceClass.AGGREGATOR_DEPENDENT
    if (a.derives_from and b.source_id in a.derives_from) or (
        b.derives_from and a.source_id in b.derives_from
    ):
        return IndependenceClass.PARTIALLY_DEPENDENT
    if set(a.shared_methodology_ids) & set(b.shared_methodology_ids):
        return IndependenceClass.PARTIALLY_DEPENDENT
    if _composite_without_upstream(a) or _composite_without_upstream(b):
        return IndependenceClass.SHARED_UPSTREAM_UNKNOWN
    return IndependenceClass.INDEPENDENT_VENUES


def _composite_without_upstream(node: SourceNode) -> bool:
    if node.provider_type not in _COMPOSITE_TYPES:
        return False
    return not node.upstream_origins and not node.aggregates_sources


def _is_ambiguous(node: SourceNode, policy: DependencyPolicy) -> bool:
    """Whether this node's independence claim cannot be made.

    A first-party venue IS the origin, so an unknown-confidence first-party node is
    still a legitimate independent unit.  A composite provider without upstream
    composition is not, which is exactly F5.
    """
    if not policy.treat_unknown_as_ambiguous:
        return False
    if node.provider_type in _COMPOSITE_TYPES and not node.upstream_origins:
        return node.confidence in {
            IndependenceConfidence.UNKNOWN,
            IndependenceConfidence.PARTIAL,
        }
    if node.provider_type is ProviderType.LOCAL_RECONSTRUCTION:
        return not node.derives_from and not node.upstream_origins
    return False


def _targets(node: SourceNode) -> set[str]:
    return (
        set(node.aggregates_sources)
        | set(node.mirrors_source)
        | set(node.derives_from)
        | set(node.upstream_origins)
    )


def _depends_on_present(node: SourceNode, present: list[SourceNode]) -> bool:
    """Whether this source reads another PRESENT source (so it adds no origin)."""
    targets = _targets(node)
    if not targets:
        return False
    for other in present:
        if other.source_id == node.source_id:
            continue
        if other.source_id in targets or other.provider_id in targets:
            return True
        if set(other.venue_ids) & targets:
            return True
    return False


def _pit_visible(node: SourceNode, as_of: datetime | None) -> bool:
    if as_of is None:
        return True
    moment = coerce_utc(as_of)
    if node.valid_from is not None and moment < node.valid_from:
        return False
    if node.valid_to is not None and moment >= node.valid_to:
        return False
    if node.known_from is not None and moment < node.known_from:
        return False
    return True


def independent_roots(
    nodes: Iterable[SourceNode], *, as_of: datetime | None = None
) -> tuple[SourceNode, ...]:
    """Sources that are not merely re-reading another present source.

    Public because an audit needs to see WHICH sources were treated as origins, not
    only how many units resulted.
    """
    visible = [node for node in nodes if _pit_visible(node, as_of)]
    return tuple(
        sorted(
            (
                node
                for node in visible
                if not _depends_on_present(node, visible)
            ),
            key=lambda node: node.source_id,
        )
    )


def dependency_groups(
    nodes: Iterable[SourceNode],
    *,
    policy: DependencyPolicy,
    as_of: datetime | None = None,
) -> tuple[IndependenceGroup, ...]:
    """The collapsed origin units, deterministic by smallest source id.

    Dependent sources are not units at all; they remain visible through the raw and
    corroboration counts, which is how a specialist or aggregator source stays
    useful without inflating quorum (F17, F18).
    """
    roots = list(independent_roots(nodes, as_of=as_of))
    parent = list(range(len(roots)))

    def find(position: int) -> int:
        while parent[position] != position:
            parent[position] = parent[parent[position]]
            position = parent[position]
        return position

    def union(left: int, right: int) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[max(root_left, root_right)] = min(root_left, root_right)

    relation_by_root: dict[int, IndependenceClass] = {}
    for i, left in enumerate(roots):
        for j in range(i + 1, len(roots)):
            right = roots[j]
            relation = independence_relation(left, right)
            if relation is IndependenceClass.INDEPENDENT_VENUES:
                continue
            if relation in _ALWAYS_MERGE or (
                relation is IndependenceClass.PARTIALLY_DEPENDENT
                and relation not in policy.separate_classes
            ):
                union(i, j)
                root = find(i)
                current = relation_by_root.get(root)
                if current is None or _relation_rank(relation) > _relation_rank(current):
                    relation_by_root[root] = relation
            # Otherwise they stay APART: a relation the policy admits as separate
            # (or one between two genuinely different origins) is not a reason to
            # collapse two units into one.

    buckets: dict[int, list[SourceNode]] = {}
    for position, node in enumerate(roots):
        buckets.setdefault(find(position), []).append(node)

    groups: list[IndependenceGroup] = []
    for root, members in sorted(
        buckets.items(), key=lambda item: min(node.source_id for node in item[1])
    ):
        ordered = sorted(members, key=lambda node: node.source_id)
        relation = relation_by_root.get(root, IndependenceClass.INDEPENDENT_VENUES)
        ambiguous = any(_is_ambiguous(node, policy) for node in ordered)
        if len(ordered) > 1 and relation is IndependenceClass.INDEPENDENT_VENUES:
            ambiguous = True
        groups.append(
            IndependenceGroup(
                group_id=(
                    ordered[0].independence_group_id
                    if len(ordered) == 1
                    else "collapsed:" + "+".join(node.source_id for node in ordered)
                ),
                source_ids=tuple(node.source_id for node in ordered),
                relation=relation,
                confidence=min(
                    (node.confidence for node in ordered),
                    key=lambda item: list(IndependenceConfidence).index(item),
                ),
                contributes_independent_unit=not ambiguous,
                ambiguous=ambiguous,
            )
        )
    return tuple(groups)


def collapse_independence(
    nodes: Iterable[SourceNode],
    *,
    graph_version: str,
    policy: DependencyPolicy,
    as_of: datetime | None = None,
) -> DependencyCollapse:
    """Collapse raw sources into independent evidence units (F4, G3).

    ``ambiguous`` is raised when any unit cannot state its independence; the class
    is then ``RX`` while the KNOWN units still count, and the ambiguous unit
    contributes nothing.  That is the difference between "we have one independent
    source and one unknown aggregator" and "we have two sources".
    """
    source_list = list(nodes)
    visible = [node for node in source_list if _pit_visible(node, as_of)]
    groups = dependency_groups(source_list, policy=policy, as_of=as_of)
    independent = sum(1 for group in groups if group.contributes_independent_unit)
    ambiguous = any(group.ambiguous for group in groups)
    raw = len(visible)
    return DependencyCollapse(
        graph_version=graph_version,
        raw_source_count=raw,
        independent_source_count=independent,
        corroboration_source_count=raw,
        groups=groups,
        ambiguous=ambiguous,
        redundancy_class=redundancy_class_for(
            independent_units=independent, ambiguous=ambiguous
        ),
    )


def redundancy_class_for(
    *, independent_units: int, ambiguous: bool = False
) -> RedundancyClass:
    """The frozen redundancy class for a unit count (§9)."""
    if ambiguous:
        return RedundancyClass.RX_DEPENDENCY_AMBIGUOUS
    if independent_units <= 0:
        return RedundancyClass.R0_NONE
    if independent_units == 1:
        return RedundancyClass.R1_SINGLE_INDEPENDENT
    if independent_units == 2:
        return RedundancyClass.R2_TWO_INDEPENDENT
    return RedundancyClass.R3_THREE_PLUS_INDEPENDENT


def strict_independent_units(collapse: DependencyCollapse) -> int:
    """Independent units a STRICT quorum may count (ambiguous units add none)."""
    return sum(
        1
        for group in collapse.groups
        if group.contributes_independent_unit and not group.ambiguous
    )
