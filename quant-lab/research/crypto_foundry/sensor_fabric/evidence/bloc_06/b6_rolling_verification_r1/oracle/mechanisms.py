"""Reference mechanisms for Bloc 6 checkpoints I01-I08.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Each function states one frozen law from bloc_06/01-05 executable form.  Where
the book is silent the function REFUSES rather than choosing for the operator:
that refusal is itself part of the contract (fail-closed), not a limitation of
this oracle.
"""

from __future__ import annotations

from statistics import median

from .model import (
    MODE_ORDER,
    Comparability,
    ContractError,
    DisagreementClass,
    Expectation,
    FreshnessState,
    GapLayer,
    IndependenceClass,
    Missingness,
    Observation,
    OperatingMode,
    OutlierVerdict,
    RedundancyClass,
    SourceNode,
    UseCase,
    Versions,
)

# ---------------------------------------------------------------------------
# I02 -- expectations and freshness
# ---------------------------------------------------------------------------

ALLOWED_HEAL_ACTIONS = {
    "RETRY_SAME_PROVIDER",
    "BACKFILL_ARCHIVE",
    "ALTERNATE_ENDPOINT_SAME_PROVIDER",
    "ALTERNATE_PROVIDER_FOR_SENSOR_COVERAGE",
    "MARK_KNOWN_GAP",
    "HUMAN_REVIEW",
}

FORBIDDEN_HEAL_ACTIONS = {"ZERO_FILL", "FORWARD_FILL", "INTERPOLATE", "RELABEL_VENUE"}


def freshness(expectation: Expectation, *, as_of: int, last_published_at: int | None) -> FreshnessState:
    """Freshness is cadence-relative, never one global threshold (03 s2)."""
    if expectation.listing_state != "LISTED":
        return FreshnessState.NOT_EXPECTED
    if expectation.expected_cadence_seconds is None:
        return FreshnessState.UNKNOWN_CADENCE
    if last_published_at is None:
        return FreshnessState.STALE
    elapsed = as_of - last_published_at - expectation.source_publish_delay_seconds
    if elapsed <= expectation.expected_cadence_seconds:
        return FreshnessState.FRESH
    overshoot = elapsed - expectation.expected_cadence_seconds
    if overshoot <= expectation.allowed_lateness_seconds:
        return FreshnessState.LATE_WITHIN_TOLERANCE
    return FreshnessState.STALE


def classify_absence(
    expectation: Expectation,
    *,
    as_of: int,
    last_published_at: int | None,
    row_present: bool,
    transport_ok: bool = True,
    history_available: bool = True,
) -> dict:
    """Missingness, with VALID_ZERO reachable only on declared measured-zero semantics."""
    if expectation.listing_state != "LISTED":
        return {
            "state": Missingness.NOT_EXPECTED,
            "gap_layer": None,
            "why": f"instrument is {expectation.listing_state}; a pre-listing period is not missing data",
        }
    if not history_available:
        return {
            "state": Missingness.HISTORY_UNAVAILABLE,
            "gap_layer": None,
            "why": "the requested as-of predates the provider's declared archive boundary",
        }
    if not transport_ok:
        return {
            "state": Missingness.GAP_DETECTED,
            "gap_layer": GapLayer.G0_TRANSPORT,
            "why": "no fetch/feed heartbeat where one was expected",
        }
    if row_present:
        return {"state": Missingness.OBSERVED, "gap_layer": None, "why": "a row was returned"}

    if expectation.expected_empty_semantics == "CONFIRMED_MEASURED_ZERO":
        return {
            "state": Missingness.VALID_ZERO,
            "gap_layer": None,
            "why": "provider semantics state that zero is a measured zero, and the provider emitted it",
        }
    if expectation.expected_empty_semantics == "CONFIRMED_EMPTY":
        return {
            "state": Missingness.PROVIDER_EMPTY_CONFIRMED,
            "gap_layer": None,
            "why": "the endpoint's empty semantics are confirmed: an empty interval is a statement, not an absence",
        }

    state = freshness(expectation, as_of=as_of, last_published_at=last_published_at)
    if state is FreshnessState.LATE_WITHIN_TOLERANCE:
        return {
            "state": Missingness.LATE,
            "gap_layer": None,
            "why": "inside the configured lateness tolerance",
        }
    layer = GapLayer.G1_SOURCE_INTERVAL
    return {
        "state": Missingness.GAP_DETECTED,
        "gap_layer": layer,
        "why": "the response exists but the expected interval is absent and no empty semantics apply",
    }


def heal(action: str) -> str:
    """Gap healing refuses fabrication (03 s7)."""
    if action in FORBIDDEN_HEAL_ACTIONS:
        raise ContractError(
            f"{action} is forbidden: zero-fill, forward-fill, interpolation and venue relabelling are not healing"
        )
    if action not in ALLOWED_HEAL_ACTIONS:
        raise ContractError(f"{action} is not an allowed healing action")
    return action


def gap_layer(case: dict) -> GapLayer:
    """G0-G4, stated by the case rather than inferred from a boolean."""
    layer = case["layer"]
    if layer not in {member.value for member in GapLayer}:
        raise ContractError(f"unknown gap layer {layer}")
    return GapLayer(layer)


# ---------------------------------------------------------------------------
# I05 -- independence collapse
# ---------------------------------------------------------------------------

_NON_INDEPENDENT = {
    IndependenceClass.SAME_VENUE_DIFFERENT_FEED,
    IndependenceClass.SAME_SOURCE_DIFFERENT_RETRIEVAL,
    IndependenceClass.AGGREGATOR_DEPENDENT,
    IndependenceClass.MIRROR_DEPENDENT,
    IndependenceClass.SHARED_UPSTREAM_UNKNOWN,
    IndependenceClass.PARTIALLY_DEPENDENT,
    IndependenceClass.UNKNOWN,
}


def independence_pair(left: SourceNode, right: SourceNode) -> IndependenceClass:
    """How two apparent sources relate (02 s3-s4, s14)."""
    if left.source_id == right.source_id:
        return IndependenceClass.SAME_SOURCE_DIFFERENT_RETRIEVAL
    if right.mirrors_source == left.source_id or left.mirrors_source == right.source_id:
        return IndependenceClass.MIRROR_DEPENDENT
    if (
        left.independence_group_id
        and left.independence_group_id == right.independence_group_id
    ):
        return IndependenceClass.SAME_VENUE_DIFFERENT_FEED
    for aggregator, origin in ((left, right), (right, left)):
        if aggregator.provider_type == "THIRD_PARTY_AGGREGATOR":
            if not aggregator.upstream_origins:
                return IndependenceClass.SHARED_UPSTREAM_UNKNOWN
            if origin.provider_id in aggregator.upstream_origins:
                return IndependenceClass.AGGREGATOR_DEPENDENT
    if set(left.venue_ids) & set(right.venue_ids):
        return IndependenceClass.SAME_VENUE_DIFFERENT_FEED
    shared_methodology = set(left.shared_methodology_ids) & set(right.shared_methodology_ids)
    if shared_methodology and "UNKNOWN" in {
        left.confidence.upper(),
        right.confidence.upper(),
    }:
        return IndependenceClass.SHARED_UPSTREAM_UNKNOWN
    if (
        left.provider_type == "FIRST_PARTY_EXCHANGE"
        and right.provider_type == "FIRST_PARTY_EXCHANGE"
    ):
        return IndependenceClass.INDEPENDENT_VENUES
    if left.confidence.upper() == "UNKNOWN" or right.confidence.upper() == "UNKNOWN":
        return IndependenceClass.UNKNOWN
    return IndependenceClass.PARTIALLY_DEPENDENT


_INDEPENDENT_PROVIDER_TYPES = {"FIRST_PARTY_EXCHANGE", "FIRST_PARTY_PROTOCOL"}


def _independent_capable(node: SourceNode) -> bool:
    """Only a first-party venue/ protocol with known lineage can carry a unit."""
    return (
        node.provider_type in _INDEPENDENT_PROVIDER_TYPES
        and not node.mirrors_source
        and not node.aggregates_sources
        and node.confidence.upper() not in {"UNKNOWN", "PARTIAL"}
    )


def collapse(nodes: list[SourceNode]) -> dict:
    """Raw count is interfaces; independent count is evidence redundancy (02 s12).

    A dependent source NEVER merges the sources it depends on: an aggregator of two
    first-party venues is one extra interface over the same two origins, so it
    cannot reduce the venue count to one and cannot raise it to three.  Unknown
    lineage cannot increase strict quorum, and the ambiguity is reported rather
    than folded into a number.
    """
    groups: dict[str, list[str]] = {}
    dependent: list[str] = []
    ambiguous = False

    for node in nodes:
        if _independent_capable(node):
            key = node.independence_group_id or (
                node.venue_ids[0] if node.venue_ids else node.provider_id
            )
            groups.setdefault(key, []).append(node.source_id)
        else:
            dependent.append(node.source_id)
            if node.provider_type == "THIRD_PARTY_AGGREGATOR" and not node.upstream_origins:
                ambiguous = True
            if node.confidence.upper() in {"UNKNOWN", "PARTIAL"}:
                ambiguous = True
            if node.shared_methodology_ids and node.confidence.upper() == "UNKNOWN":
                ambiguous = True

    ordered = sorted((sorted(members) for members in groups.values()), key=lambda members: members[0])
    return {
        "raw_source_count": len(nodes),
        "independent_source_count": len(ordered),
        "groups": ordered,
        "dependent_sources": sorted(dependent),
        "ambiguous": ambiguous,
    }


def redundancy_class(independent: int, *, ambiguous: bool, strict: bool) -> RedundancyClass:
    if ambiguous and strict:
        return RedundancyClass.RX_DEPENDENCY_AMBIGUOUS
    if independent <= 0:
        return RedundancyClass.R0_NONE
    if independent == 1:
        return RedundancyClass.R1_SINGLE_INDEPENDENT
    if independent == 2:
        return RedundancyClass.R2_TWO_INDEPENDENT
    return RedundancyClass.R3_THREE_PLUS_INDEPENDENT


# ---------------------------------------------------------------------------
# I06 -- comparability
# ---------------------------------------------------------------------------

_CLAIM_CLASSES = {
    "STRICT_NUMERIC": {Comparability.EXACT_EQUIVALENT, Comparability.NORMALIZABLE_COMPARABLE},
    "CROSS_VENUE_COMPOSITE": {
        Comparability.EXACT_EQUIVALENT,
        Comparability.NORMALIZABLE_COMPARABLE,
    },
    "DIRECTIONAL_CORROBORATION": {
        Comparability.EXACT_EQUIVALENT,
        Comparability.NORMALIZABLE_COMPARABLE,
        Comparability.CORROBORATION_ONLY,
    },
}


def comparability_allows(cls: Comparability, claim: str) -> bool:
    """Comparability is an eligibility filter, never a score (02 s5)."""
    if claim not in _CLAIM_CLASSES:
        raise ContractError(f"unknown comparison claim {claim}")
    return cls in _CLAIM_CLASSES[claim]


def funding_comparability(intervals_hours: set[int], *, interval_methodology_frozen: bool) -> Comparability:
    """Native funding rates at different intervals need frozen interval semantics (02 s6)."""
    if len(intervals_hours) <= 1:
        return Comparability.EXACT_EQUIVALENT
    return (
        Comparability.NORMALIZABLE_COMPARABLE
        if interval_methodology_frozen
        else Comparability.CORROBORATION_ONLY
    )


def depth_comparability(shape_a: str, shape_b: str) -> Comparability:
    """Top-N levels vs fixed-bps depth are not the same statistic (02 s6)."""
    return Comparability.EXACT_EQUIVALENT if shape_a == shape_b else Comparability.NOT_COMPARABLE


# ---------------------------------------------------------------------------
# I07 -- quorum
# ---------------------------------------------------------------------------

DEFAULT_POLICY = {
    "policy_id": "SYNTH-U0",
    "minimum_eligible_sources": 2,
    "minimum_independent_sources": 2,
    "minimum_first_party_sources": 1,
    "strict_independence": True,
    "permits_reduced_quorum": False,
    "permits_single_source_descriptive": False,
}

U2_POLICY = {
    "policy_id": "SYNTH-U2",
    "minimum_eligible_sources": 1,
    "minimum_independent_sources": 1,
    "minimum_first_party_sources": 0,
    "strict_independence": False,
    "permits_reduced_quorum": True,
    "permits_single_source_descriptive": True,
}


def _exclusion_reasons(observation: Observation, expectation: Expectation | None, freshness_state) -> list[str]:
    reasons: list[str] = []
    if freshness_state is FreshnessState.STALE:
        reasons.append("FRESHNESS_FAILED")
    if freshness_state is FreshnessState.UNKNOWN_CADENCE:
        reasons.append("CADENCE_UNKNOWN")
    if not observation.integrity_ok:
        reasons.append("INTEGRITY_FAILED")
    if not observation.unit_ok:
        reasons.append("UNIT_UNRESOLVED")
    if observation.comparability is Comparability.NOT_COMPARABLE:
        reasons.append("SEMANTIC_EQUIVALENCE_INSUFFICIENT")
    if observation.revision_ambiguous:
        reasons.append("REVISION_AMBIGUITY_UNRESOLVED")
    if not observation.first_party and observation.extra.get("evidence_level") == "BELOW_FLOOR":
        reasons.append("EVIDENCE_LEVEL_BELOW_FLOOR")
    return reasons


def quorum(
    policy: dict,
    observations: list[Observation],
    nodes: dict[str, SourceNode],
    *,
    freshness_by_source: dict[str, FreshnessState] | None = None,
) -> dict:
    """QuorumResult (02 s10) with exclusions that never delete evidence (02 s11)."""
    missing_keys = {
        "policy_id",
        "minimum_eligible_sources",
        "minimum_independent_sources",
        "minimum_first_party_sources",
    } - set(policy)
    if missing_keys:
        raise ContractError(
            f"quorum policy is missing {sorted(missing_keys)}; a policy that does not state its floors is not a policy"
        )
    freshness_by_source = freshness_by_source or {}
    excluded: list[dict] = []
    eligible: list[Observation] = []
    for observation in observations:
        reasons = _exclusion_reasons(
            observation, None, freshness_by_source.get(observation.source_id, FreshnessState.FRESH)
        )
        if reasons:
            excluded.append(
                {
                    "source_id": observation.source_id,
                    "reasons": reasons,
                    "value_retained": observation.value,
                }
            )
        else:
            eligible.append(observation)

    eligible_nodes = [nodes[item.source_id] for item in eligible if item.source_id in nodes]
    collapsed = collapse(eligible_nodes)
    strict = bool(policy.get("strict_independence", True))
    redundancy = redundancy_class(
        collapsed["independent_source_count"], ambiguous=collapsed["ambiguous"], strict=strict
    )
    first_party = sum(1 for item in eligible if item.first_party)

    quorum_met = (
        len(eligible) >= policy["minimum_eligible_sources"]
        and collapsed["independent_source_count"] >= policy["minimum_independent_sources"]
        and first_party >= policy["minimum_first_party_sources"]
        and not (redundancy is RedundancyClass.RX_DEPENDENCY_AMBIGUOUS)
    )

    if quorum_met:
        mode = OperatingMode.FULL
        if (
            collapsed["independent_source_count"] < 2
            and policy.get("permits_single_source_descriptive")
        ):
            mode = OperatingMode.RESEARCH_ONLY
    elif policy.get("permits_reduced_quorum") and eligible:
        mode = OperatingMode.DEGRADED_PARTIAL
    elif policy.get("permits_single_source_descriptive") and len(eligible) == 1:
        mode = OperatingMode.RESEARCH_ONLY
    else:
        mode = OperatingMode.DATA_BLOCKED

    return {
        "policy_id": policy["policy_id"],
        "raw_source_count": len(observations),
        "eligible_source_count": len(eligible),
        "independent_source_count": collapsed["independent_source_count"],
        "independent_groups": collapsed["groups"],
        "first_party_count": first_party,
        "venue_count": len({item.venue_id for item in eligible}),
        "excluded_sources": [item["source_id"] for item in excluded],
        "exclusion_reasons": [reason for item in excluded for reason in item["reasons"]],
        "quorum_required": {
            "eligible": policy["minimum_eligible_sources"],
            "independent": policy["minimum_independent_sources"],
            "first_party": policy["minimum_first_party_sources"],
        },
        "quorum_met": quorum_met,
        "redundancy_class": redundancy.value,
        "operating_mode": mode.value,
        "dependency_ambiguous": collapsed["ambiguous"],
    }


def transition_mode(
    before: OperatingMode,
    requested: OperatingMode,
    *,
    downgrade_permitted: bool,
    upgrade_permitted: bool = False,
) -> dict:
    """Modes are inherited and non-upgradable (F14); a downgrade needs permission (03 s15).

    Both directions are refusals by default: the fabric continues in the mode the
    evidence supports, and a caller may move it only with explicit permission.
    """
    if MODE_ORDER[requested] < MODE_ORDER[before] and not upgrade_permitted:
        return {
            "mode_after": before.value,
            "refused": True,
            "reason": "MODE_UPGRADE_REFUSED",
        }
    if MODE_ORDER[requested] > MODE_ORDER[before] and not downgrade_permitted:
        return {
            "mode_after": before.value,
            "refused": True,
            "reason": "MODE_DOWNGRADE_NOT_PERMITTED",
        }
    return {"mode_after": requested.value, "refused": False, "reason": None}


# ---------------------------------------------------------------------------
# I08 -- disagreement
# ---------------------------------------------------------------------------

def disagreement(observations: list[Observation], *, dispersion_threshold: float = 0.15) -> dict:
    """Disagreement classes (03 s8-s11).  Nothing is discarded to make a number."""
    usable = [
        item
        for item in observations
        if item.value is not None
        and item.integrity_ok
        and item.unit_ok
        and comparability_allows(item.comparability, "STRICT_NUMERIC")
    ]
    listed = [item.source_id for item in observations]
    if any(item.comparability is Comparability.NOT_COMPARABLE for item in observations):
        return {
            "eligible_sources": [item.source_id for item in usable],
            "all_sources": listed,
            "disagreement_class": DisagreementClass.SEMANTIC_MISMATCH.value,
            "center": None,
            "spread": None,
            "normalized_dispersion": None,
            "outliers": [],
            "why": "a source is NOT_COMPARABLE for this use; its inclusion would compare different statistics",
        }
    if len(usable) < 2:
        return {
            "eligible_sources": [item.source_id for item in usable],
            "all_sources": listed,
            "disagreement_class": DisagreementClass.INSUFFICIENT_COMPARABLE_SOURCES.value,
            "center": usable[0].value if usable else None,
            "spread": None,
            "normalized_dispersion": None,
            "outliers": [],
            "why": "fewer than two comparable sources: dispersion would be a statement about one source",
        }

    values = [item.value for item in usable]
    center = median(values)
    low, high = min(values), max(values)
    dispersion = (high - low) / center if center else None

    # A unit or parser defect shows up as a scale break, not as tension.
    scale_break = center != 0 and (high / center >= 10 or (low > 0 and center / low >= 10))
    if scale_break:
        outlier = next(item for item in usable if abs(item.value - center) >= 9 * center)
        return {
            "eligible_sources": [item.source_id for item in usable],
            "all_sources": listed,
            "disagreement_class": DisagreementClass.SUSPECT_DATA_DIVERGENCE.value,
            "center": center,
            "spread": high - low,
            "normalized_dispersion": dispersion,
            "outliers": [
                {
                    "source_id": outlier.source_id,
                    "verdict": OutlierVerdict.DATA_OUTLIER_QUARANTINE.value,
                    "reason": "scale break of ~10x from the centre: a unit/parser defect signature, not venue economics",
                }
            ],
            "why": "one source reports an order-of-magnitude different value; unit integrity is the first hypothesis",
        }

    if dispersion is not None and dispersion >= dispersion_threshold:
        event_plausible = any(item.event_context == "KNOWN_VENUE_EVENT" for item in usable)
        verdict = (
            OutlierVerdict.ECONOMIC_OUTLIER_KEEP.value
            if event_plausible
            else OutlierVerdict.UNKNOWN_REVIEW_REQUIRED.value
        )
        return {
            "eligible_sources": [item.source_id for item in usable],
            "all_sources": listed,
            "disagreement_class": DisagreementClass.HIGH_ECONOMIC_HETEROGENEITY.value,
            "center": center,
            "spread": high - low,
            "normalized_dispersion": dispersion,
            "outliers": [
                {
                    "source_id": item.source_id,
                    "verdict": verdict,
                    "reason": "high dispersion among comparable, integrity-passing sources",
                }
                for item in usable
                if abs(item.value - center) / center >= dispersion_threshold
            ],
            "why": (
                "funding, OI and liquidation levels legitimately differ by venue; a plausible venue event "
                "makes the outlier economic evidence, not an error"
            ),
        }

    return {
        "eligible_sources": [item.source_id for item in usable],
        "all_sources": listed,
        "disagreement_class": (
            DisagreementClass.LOW_EXPECTED.value
            if dispersion is None or dispersion < dispersion_threshold / 3
            else DisagreementClass.MODERATE_EXPECTED.value
        ),
        "center": center,
        "spread": high - low,
        "normalized_dispersion": dispersion,
        "outliers": [],
        "why": "dispersion is inside the expected band",
    }


def majority_is_not_evidence(
    votes: list[tuple[str, bool]], upstream_groups: dict[str, str]
) -> dict:
    """No blind majority vote (01 s11, F12)."""
    tally: dict[str, int] = {}
    for source_id, side in votes:
        group = upstream_groups.get(source_id, source_id)
        tally[group] = tally.get(group, 0) + (1 if side else -1)
    groups_for = sum(1 for value in tally.values() if value > 0)
    groups_against = sum(1 for value in tally.values() if value < 0)
    raw_for = sum(1 for _, side in votes if side)
    raw_against = len(votes) - raw_for
    return {
        "raw_tally": {"for": raw_for, "against": raw_against},
        "independent_groups_for": groups_for,
        "independent_groups_against": groups_against,
        "majority_by_raw_count": raw_for > raw_against,
        "majority_by_independent_group": groups_for > groups_against,
        "usable_as_evidence": groups_for > groups_against,
        "why": "votes from one upstream origin count once, so a raw majority can be one source repeated",
    }


def decisions_are_versioned(versions: Versions | None, scope: object) -> dict:
    """F22: no decision object is constructible without versions and scope."""
    if versions is None:
        raise ContractError("a decision without policy/graph/registry/generation versions is not a decision")
    if scope is None:
        raise ContractError("a decision without its full scope key is not scoped")
    return {"versions": versions, "scope_digest": getattr(scope, "key", lambda: None)()}


def research_only_label(policy: dict, use_case: UseCase, independent: int) -> str:
    """U2 single-source descriptive sensors stay explicitly labelled (02 s8)."""
    if policy.get("permits_single_source_descriptive") and independent == 1:
        return "R1_SINGLE_SOURCE_RESEARCH_ONLY"
    return "SCOPED_CLAIM"
