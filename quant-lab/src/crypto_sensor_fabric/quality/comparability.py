"""SENSOR-B6-I06 — semantic comparability eligibility.

``bloc_06/02`` §5/§16 and F6/F20 freeze the rule this module implements:
comparability is an **eligibility filter, not a score**.  The four classes come
from the accepted Bloc 1 vocabulary (``SemanticEquivalence``); what Bloc 6 adds is
the USE, because a pair of sources can be comparable without being summable.

Two laws are enforced structurally:

* **sum eligibility is at least as strict as comparison eligibility.**  The
  requirement tables make ``NUMERIC_SUMMATION`` a subset of
  ``STRICT_NUMERIC_COMPARISON``, and a sum additionally requires distinct
  dependency groups, because an aggregator over an already-counted source is
  comparable but never additive (F18, F20);
* **``NOT_COMPARABLE`` never becomes usable.**  It cannot enter a numeric
  comparison and it cannot be turned into corroboration by requesting less.

The registry seeds from the accepted ``SemanticEquivalenceRegistry`` instead of
inventing a new mapping format, and every entry can be labelled ``SYNTHETIC``: a
bounded offline build must not claim a real provider's semantics.
"""

from __future__ import annotations

from pydantic import Field, model_validator

from ..contracts.enums import SemanticEquivalence, SensorFamily
from ..registry.semantic_equivalence import SemanticEquivalenceRegistry
from .enums import COMPARABILITY_USE_REQUIREMENTS, ComparabilityUse, DecisionReason
from .models import ComparabilityVerdict, FrozenQualityModel

__all__ = [
    "ComparabilityEntry",
    "ComparabilityRegistry",
    "comparability_verdict",
    "numeric_uses",
    "required_classes",
]

#: Uses that compare values numerically.  These are the only ones that need unit
#: and methodology alignment.
_NUMERIC_USES = frozenset(
    {
        ComparabilityUse.STRICT_NUMERIC_COMPARISON,
        ComparabilityUse.CROSS_VENUE_COMPOSITE,
        ComparabilityUse.NUMERIC_SUMMATION,
    }
)


def numeric_uses() -> frozenset[ComparabilityUse]:
    """The uses that require numeric alignment (exported for auditability)."""
    return _NUMERIC_USES


def required_classes(use: ComparabilityUse) -> tuple[SemanticEquivalence, ...]:
    """The frozen class set a use requires, in canonical enum order."""
    allowed = COMPARABILITY_USE_REQUIREMENTS[use]
    return tuple(
        member for member in SemanticEquivalence if member.value in allowed
    )


class ComparabilityEntry(FrozenQualityModel):
    """One provider/sensor comparability record.

    ``synthetic`` defaults to true: the bounded build registers synthetic
    semantics only, and an entry may only claim otherwise with an operator
    admission label.
    """

    provider_id: str = Field(min_length=1)
    sensor_family: SensorFamily
    semantic_class: SemanticEquivalence
    unit_methodology_id: str | None = None
    evidence_reference: str | None = None
    synthetic: bool = True
    admission_label: str = "SYNTHETIC"

    @model_validator(mode="after")
    def _law(self) -> ComparabilityEntry:
        if (
            self.semantic_class is SemanticEquivalence.NORMALIZABLE_COMPARABLE
            and not self.unit_methodology_id
        ):
            raise ValueError(
                "NORMALIZABLE_COMPARABLE requires a unit methodology: an "
                "unattributed normalization is not comparable"
            )
        if not self.synthetic and self.admission_label != "OPERATOR_ADMITTED":
            raise ValueError(
                "a non-synthetic comparability entry requires an operator "
                "admission label"
            )
        return self


class ComparabilityRegistry(FrozenQualityModel):
    """The versioned comparability registry Bloc 6 decisions cite (F22)."""

    registry_version: str = Field(min_length=1)
    entries: tuple[ComparabilityEntry, ...] = ()
    synthetic: bool = True

    @model_validator(mode="after")
    def _law(self) -> ComparabilityRegistry:
        keys = [(entry.provider_id, entry.sensor_family.value) for entry in self.entries]
        if len(set(keys)) != len(keys):
            raise ValueError("comparability registry contains a duplicate entry")
        return self

    def entry_for(
        self, *, provider_id: str, sensor_family: SensorFamily
    ) -> ComparabilityEntry:
        for entry in self.entries:
            if (
                entry.provider_id == provider_id
                and entry.sensor_family is sensor_family
            ):
                return entry
        raise KeyError(
            f"no comparability entry for {provider_id}/{sensor_family.value}: "
            "unregistered semantics fail closed rather than defaulting to comparable"
        )

    @classmethod
    def from_semantic_registry(
        cls,
        registry: SemanticEquivalenceRegistry,
        *,
        registry_version: str,
        synthetic: bool = True,
    ) -> ComparabilityRegistry:
        """Seed from the ACCEPTED Bloc 1 registry instead of a new format.

        One mapping becomes one entry keyed by provider and canonical sensor.  A
        provider that maps two fields to the same family keeps the WEAKEST class,
        because a family-level claim cannot be stronger than its weakest field.
        """
        order = [
            SemanticEquivalence.NOT_COMPARABLE,
            SemanticEquivalence.CORROBORATION_ONLY,
            SemanticEquivalence.NORMALIZABLE_COMPARABLE,
            SemanticEquivalence.EXACT_EQUIVALENT,
        ]
        weakest: dict[tuple[str, SensorFamily], SemanticEquivalence] = {}
        methodology: dict[tuple[str, SensorFamily], str | None] = {}
        for mapping in registry.mappings:
            key = (mapping.provider, mapping.canonical_sensor)
            current = weakest.get(key)
            if current is None or order.index(mapping.equivalence) < order.index(current):
                weakest[key] = mapping.equivalence
            if mapping.methodology_id:
                methodology[key] = mapping.methodology_id
        entries: list[ComparabilityEntry] = []
        for (provider_id, family), semantic_class in sorted(
            weakest.items(), key=lambda item: (item[0][0], item[0][1].value)
        ):
            entries.append(
                ComparabilityEntry(
                    provider_id=provider_id,
                    sensor_family=family,
                    semantic_class=semantic_class,
                    unit_methodology_id=methodology.get((provider_id, family)),
                    synthetic=synthetic,
                )
            )
        return cls(
            registry_version=registry_version,
            entries=tuple(entries),
            synthetic=synthetic,
        )


def comparability_verdict(
    *,
    registry: ComparabilityRegistry,
    policy_version: str,
    provider_id: str,
    sensor_family: SensorFamily,
    use: ComparabilityUse,
    semantic_class: SemanticEquivalence | None = None,
    unit_comparable: bool = True,
    methodology_aligned: bool = True,
    dependency_group_distinct: bool = True,
) -> ComparabilityVerdict:
    """Decide whether one source supports one use.

    An unregistered provider/sensor pair raises: defaulting to "comparable" is the
    silent promotion F6 forbids.  A caller that genuinely measured the class may
    pass it explicitly, but then the unit and methodology flags still have to hold
    for a numeric use.
    """
    entry = None
    if semantic_class is None:
        entry = registry.entry_for(
            provider_id=provider_id, sensor_family=sensor_family
        )
        semantic_class = entry.semantic_class
        if entry.unit_methodology_id is None and use in _NUMERIC_USES:
            unit_comparable = unit_comparable and False
        methodology_aligned = methodology_aligned and entry.unit_methodology_id is not None

    allowed_classes = COMPARABILITY_USE_REQUIREMENTS[use]
    class_ok = semantic_class.value in allowed_classes
    numeric = use in _NUMERIC_USES
    units_ok = unit_comparable if numeric else True
    methodology_ok = methodology_aligned if numeric else True
    distinct_ok = dependency_group_distinct if numeric else True

    reasons: list[DecisionReason] = []
    if not class_ok:
        reasons.append(DecisionReason.SEMANTIC_INCOMPATIBLE)
    if numeric and not units_ok:
        reasons.append(DecisionReason.UNIT_MISMATCH)
    if numeric and not methodology_ok:
        reasons.append(DecisionReason.SEMANTIC_REVIEW_REQUIRED)
    if numeric and not distinct_ok:
        reasons.append(DecisionReason.SUM_NOT_ELIGIBLE)
    allowed = class_ok and units_ok and methodology_ok and distinct_ok
    if allowed:
        reasons.append(
            DecisionReason.COMPARISON_ELIGIBLE
            if numeric
            else DecisionReason.SPECIALIST_CORROBORATION_ONLY
        )

    return ComparabilityVerdict(
        policy_version=policy_version,
        registry_version=registry.registry_version,
        use=use,
        semantic_class=semantic_class,
        unit_comparable=unit_comparable,
        methodology_aligned=methodology_aligned,
        dependency_group_distinct=dependency_group_distinct,
        allowed=allowed,
        required_classes=required_classes(use),
        reasons=tuple(dict.fromkeys(reasons)),
    )
