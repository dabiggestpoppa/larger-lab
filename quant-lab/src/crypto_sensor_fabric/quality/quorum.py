"""SENSOR-B6-I07 — independence-aware quorum evaluation.

``bloc_06/02`` §7–§12 freeze three things this module implements:

* **quorum is use-case specific** (F15).  There is no global quorum, so the policy
  must match the requested scope or the evaluation is refused;
* **the exclusion list is closed** (§11).  A source leaves the quorum for a named
  frozen reason and stays VISIBLE in ``excluded_sources``: exclusion is not
  deletion;
* **independent count is not provider count** (F4/F5).  Two sources in one
  independence group are one unit, and a source with ambiguous lineage is
  eligible-but-not-independent, so it corroborates without inflating quorum.

``independent <= eligible <= raw`` is enforced by the model, so no caller can
report redundancy it does not have.
"""

from __future__ import annotations

from collections.abc import Sequence

from ..contracts.enums import EvidenceClass
from .enums import (
    DecisionReason,
    ExclusionReason,
    IndependenceClass,
    OperatingMode,
    RedundancyClass,
    UniverseTier,
)
from .models import (
    DecisionScope,
    DecisionVersions,
    ExcludedSource,
    QuorumPolicy,
    QuorumResult,
    SourceCandidate,
)
from .dependencies import redundancy_class_for

__all__ = [
    "EXCLUSION_ORDER",
    "evaluate_quorum",
    "normalise_for_strict_quorum",
    "source_exclusion",
]

#: Frozen exclusion order of ``bloc_06/02`` §11: (attribute, excluded_value,
#: exclusion reason, decision reason).  A source is excluded by its FIRST failing
#: test, so the reported reason is the most fundamental one (an access block
#: outranks a staleness warning, and both outrank a duplicate-upstream note).
#:
#: The polarity is explicit because three of the frozen conditions are POSITIVE
#: defects (``quarantined``, ``revision_ambiguous``, ``upstream_duplicate``) while
#: the rest are POSITIVE requirements.  Reading one group with the other's
#: polarity would exclude every healthy source, which is why it is data and not a
#: hard-coded ``not getattr(...)``.
EXCLUSION_ORDER: tuple[tuple[str, bool, ExclusionReason, DecisionReason], ...] = (
    (
        "access_allowed",
        False,
        ExclusionReason.ACCESS_DISALLOWED,
        DecisionReason.ACCESS_DISALLOWED,
    ),
    ("quarantined", True, ExclusionReason.QUARANTINED, DecisionReason.QUARANTINED),
    ("fresh", False, ExclusionReason.FRESHNESS_FAILED, DecisionReason.FRESHNESS_STALE),
    (
        "integrity_ok",
        False,
        ExclusionReason.INTEGRITY_FAILED,
        DecisionReason.INTEGRITY_FAILED,
    ),
    ("schema_ok", False, ExclusionReason.SCHEMA_DRIFT, DecisionReason.SCHEMA_DRIFT),
    (
        "semantic_ok",
        False,
        ExclusionReason.SEMANTIC_INSUFFICIENT,
        DecisionReason.SEMANTIC_INCOMPATIBLE,
    ),
    (
        "instrument_resolved",
        False,
        ExclusionReason.INSTRUMENT_UNRESOLVED,
        DecisionReason.IDENTITY_UNRESOLVED,
    ),
    (
        "revision_ambiguous",
        True,
        ExclusionReason.REVISION_AMBIGUOUS,
        DecisionReason.REVISION_AMBIGUOUS,
    ),
    (
        "history_available",
        False,
        ExclusionReason.HISTORY_UNAVAILABLE,
        DecisionReason.HISTORY_UNAVAILABLE,
    ),
    ("pit_ok", False, ExclusionReason.PIT_UNAVAILABLE, DecisionReason.REPLAY_NOT_ELIGIBLE),
    (
        "upstream_duplicate",
        True,
        ExclusionReason.UPSTREAM_DUPLICATE,
        DecisionReason.UPSTREAM_DUPLICATE,
    ),
    (
        "evidence_floor_met",
        False,
        ExclusionReason.EVIDENCE_FLOOR,
        DecisionReason.PARTIAL_COVERAGE,
    ),
)


def source_exclusion(candidate: SourceCandidate) -> ExclusionReason | None:
    """The first frozen exclusion that applies, or ``None`` when admissible."""
    for attribute, excluded_value, reason, _ in EXCLUSION_ORDER:
        if getattr(candidate, attribute) is excluded_value:
            return reason
    return None


def _independent_units(candidates: Sequence[SourceCandidate]) -> tuple[int, bool]:
    """Distinct independence groups, plus whether any lineage was ambiguous.

    An ambiguous-lineage source is eligible evidence but not an independent unit
    (F5), so it is counted in ``eligible`` and not here.  Two candidates in the
    same group are one unit even when their providers differ (F4).
    """
    groups: list[str] = []
    ambiguous = False
    for candidate in candidates:
        if candidate.ambiguous_lineage:
            ambiguous = True
            continue
        if candidate.independence_class not in {
            IndependenceClass.INDEPENDENT_VENUES,
            IndependenceClass.PARTIALLY_DEPENDENT,
        }:
            ambiguous = ambiguous or candidate.independence_class in {
                IndependenceClass.SHARED_UPSTREAM_UNKNOWN,
                IndependenceClass.UNKNOWN,
            }
            continue
        if candidate.independence_group_id not in groups:
            groups.append(candidate.independence_group_id)
    return len(groups), ambiguous


def normalise_for_strict_quorum(
    candidates: Sequence[SourceCandidate],
) -> tuple[SourceCandidate, ...]:
    """Mark same-group duplicates so only one of them can be a unit.

    The first appearance of an independence group survives; later ones are marked
    ``upstream_duplicate`` so they still appear in the result with the reason that
    they do not add evidence.  Deterministic because the input order is the
    caller's explicit source order.
    """
    seen: list[str] = []
    normalised: list[SourceCandidate] = []
    for candidate in candidates:
        if candidate.independence_group_id in seen:
            normalised.append(
                candidate.model_copy(update={"upstream_duplicate": True})
            )
        else:
            seen.append(candidate.independence_group_id)
            normalised.append(candidate)
    return tuple(normalised)


def evaluate_quorum(
    policy: QuorumPolicy,
    candidates: Sequence[SourceCandidate],
    *,
    scope: DecisionScope,
    versions: DecisionVersions,
) -> QuorumResult:
    """Evaluate one quorum for one scope.

    The policy must belong to the requested scope: applying a U2 policy to a U0
    request would silently answer a different question, so it is refused.
    """
    if not policy.matches(scope):
        raise ValueError(
            f"quorum policy {policy.policy_id!r} does not match the requested "
            f"scope {scope.key}: quorum is use-case, universe and granularity "
            "specific (F15)"
        )

    normalised = normalise_for_strict_quorum(candidates)
    excluded: list[ExcludedSource] = []
    eligible: list[SourceCandidate] = []
    for candidate in normalised:
        reason = source_exclusion(candidate)
        if reason is None:
            eligible.append(candidate)
        else:
            excluded.append(
                ExcludedSource(
                    source_id=candidate.source_id,
                    provider_id=candidate.provider_id,
                    reason=reason,
                    detail=f"excluded by {reason.value}",
                )
            )

    independent, ambiguous = _independent_units(eligible)
    first_party = sum(1 for candidate in eligible if candidate.first_party)
    third_party = sum(
        1
        for candidate in eligible
        if candidate.evidence_class is EvidenceClass.THIRD_PARTY_AGGREGATOR
    )
    community = sum(
        1
        for candidate in eligible
        if candidate.evidence_class is EvidenceClass.COMMUNITY_ARCHIVE
    )
    venues = {candidate.venue_id for candidate in eligible}

    unmet: list[str] = []
    if len(eligible) < policy.minimum_eligible_sources:
        unmet.append("ELIGIBLE_SOURCES")
    if independent < policy.minimum_independent_sources:
        unmet.append("INDEPENDENT_SOURCES")
    if first_party < policy.minimum_first_party_sources:
        unmet.append("FIRST_PARTY_SOURCES")
    if ambiguous:
        # B6 I07-01: ``RX`` is a quorum REFUSAL.  Reporting an ambiguous
        # dependency set beside ``quorum_met=True`` stated two contradictory
        # things; the ambiguity now fails the quorum it belongs to.
        unmet.append("INDEPENDENCE_RESOLVABLE")
    quorum_met = not unmet
    # B6 I07-04: one independent source is a research-only classification.
    single_source_research_only = bool(eligible) and independent <= 1

    reasons: list[DecisionReason] = []
    if quorum_met:
        reasons.append(DecisionReason.QUORUM_MET)
    else:
        reasons.append(DecisionReason.QUORUM_NOT_MET)
        if "ELIGIBLE_SOURCES" in unmet:
            reasons.append(DecisionReason.ELIGIBLE_QUORUM_NOT_MET)
        if "INDEPENDENT_SOURCES" in unmet:
            reasons.append(DecisionReason.INDEPENDENT_QUORUM_NOT_MET)
        if "FIRST_PARTY_SOURCES" in unmet:
            reasons.append(DecisionReason.FIRST_PARTY_QUORUM_NOT_MET)
    if ambiguous:
        reasons.append(DecisionReason.DEPENDENCY_AMBIGUOUS)
    if single_source_research_only:
        reasons.append(DecisionReason.R1_SINGLE_SOURCE_RESEARCH_ONLY)

    return QuorumResult(
        scope=scope,
        versions=versions,
        policy_id=policy.policy_id,
        raw_source_count=len(normalised),
        eligible_source_count=len(eligible),
        independent_source_count=independent,
        first_party_count=first_party,
        third_party_count=third_party,
        community_count=community,
        venue_count=len(venues),
        excluded_sources=tuple(excluded),
        redundancy_class=redundancy_class_for(
            independent_units=independent, ambiguous=ambiguous
        ),
        quorum_met=quorum_met,
        unmet_dimensions=tuple(unmet),
        single_source_research_only=single_source_research_only,
        reason_codes=tuple(reasons),
    )


def partial_mode_for(policy: QuorumPolicy) -> OperatingMode:
    """The best mode a FAILED quorum may still reach, from the policy alone.

    Modes are the operating-mode policy's job (I12); this helper exists so a
    caller reading a quorum result cannot invent ``FULL`` out of a failed quorum.
    """
    if policy.allow_partial_mode and OperatingMode.DEGRADED_PARTIAL in policy.allowed_modes:
        return OperatingMode.DEGRADED_PARTIAL
    if policy.allow_research_only and OperatingMode.RESEARCH_ONLY in policy.allowed_modes:
        return OperatingMode.RESEARCH_ONLY
    return OperatingMode.DATA_BLOCKED
