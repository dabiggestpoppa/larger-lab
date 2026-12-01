"""SENSOR-B6-I09 — reconciliation oracle (F3, F19, G11).

The assertions are mostly about what the output does NOT contain: no cross-venue
value, no operation a mismatched set could justify, and no silent "aligned" when an
axis failed.
"""

from __future__ import annotations

import pytest
from crypto_sensor_fabric.contracts.enums import SemanticEquivalence
from crypto_sensor_fabric.quality.enums import (
    AlignmentState,
    ExclusionReason,
    IndependenceClass,
    IndependenceConfidence,
    OperatingMode,
    ReconciliationState,
    RedundancyClass,
    T2Operation,
)
from crypto_sensor_fabric.quality.models import (
    DependencyCollapse,
    IndependenceGroup,
    ObservationRef,
    T2Eligibility,
)
from crypto_sensor_fabric.quality.reconciliation import reconcile
from pydantic import ValidationError


def _ref(**overrides: object) -> ObservationRef:
    payload: dict[str, object] = {
        "observation_id": "obs-kraken",
        "source_id": "KRAKEN_LIQ",
        "provider_id": "KRAKEN_FUTURES",
        "venue_id": "KRAKEN_FUTURES",
        "semantic_class": SemanticEquivalence.EXACT_EQUIVALENT,
        "independence_group_id": "kraken",
    }
    payload.update(overrides)
    return ObservationRef(**payload)  # type: ignore[arg-type]


def _reconcile(build, observations, **overrides):
    params: dict[str, object] = {
        "scope": build.scope(),
        "versions": build.versions(),
        "window_start": build.ts(0),
        "window_end": build.ts(5),
        "time_alignment_state": AlignmentState.ALIGNED,
        "unit_alignment_state": AlignmentState.ALIGNED,
        "methodology_alignment_state": AlignmentState.ALIGNED,
        "quality_mode": OperatingMode.FULL,
        "coverage": build.coverage(),
    }
    params.update(overrides)
    return reconcile(observations, **params)  # type: ignore[arg-type]


def _pair_all(**overrides: object):
    """Two venue-distinct observations with the SAME semantic class."""
    return (
        _ref(**overrides),
        _ref(
            observation_id="obs-gate",
            source_id="GATE_LIQ",
            provider_id="GATE_FUTURES",
            venue_id="GATE_FUTURES",
            independence_group_id="gate",
            **overrides,
        ),
    )


def _pair(**second: object):
    return (
        _ref(),
        _ref(
            observation_id="obs-gate",
            source_id="GATE_LIQ",
            provider_id="GATE_FUTURES",
            venue_id="GATE_FUTURES",
            independence_group_id="gate",
            **second,
        ),
    )


def test_two_exact_first_party_sources_are_aligned_and_summable(build) -> None:
    reconciliation, eligibility = _reconcile(build, _pair())
    assert reconciliation.reconciliation_state is ReconciliationState.ALIGNED
    assert T2Operation.NOTIONAL_SUM in eligibility.allowed_operations
    assert eligibility.semantic_compatibility is SemanticEquivalence.EXACT_EQUIVALENT


def test_the_eligibility_object_carries_no_cross_venue_value(build) -> None:
    _, eligibility = _reconcile(build, _pair())
    fields = set(T2Eligibility.model_fields)
    assert not fields & {
        "value",
        "center",
        "weighted_value",
        "notional",
        "composite",
        "cross_venue_value",
    }


def test_corroboration_only_sources_never_earn_numeric_operations(build) -> None:
    _, eligibility = _reconcile(
        build,
        _pair_all(semantic_class=SemanticEquivalence.CORROBORATION_ONLY),
        quality_mode=OperatingMode.DEGRADED_PARTIAL,
    )
    assert eligibility.reconciliation_state is ReconciliationState.CORROBORATION_ONLY
    assert set(eligibility.allowed_operations) <= {
        T2Operation.VENUE_LOCAL_FEATURES,
        T2Operation.CORROBORATION_ONLY,
    }


def test_a_unit_mismatch_is_reported_as_a_unit_mismatch(build) -> None:
    reconciliation, eligibility = _reconcile(
        build,
        _pair(),
        unit_alignment_state=AlignmentState.FAILED,
    )
    assert reconciliation.reconciliation_state is ReconciliationState.UNIT_MISMATCH
    assert eligibility.allowed_operations == ()


def test_one_comparable_source_against_one_incomparable_is_a_semantic_mismatch(build) -> None:
    reconciliation, _ = _reconcile(
        build,
        _pair(exclusion_reason=ExclusionReason.SEMANTIC_INSUFFICIENT),
    )
    assert reconciliation.reconciliation_state is ReconciliationState.SEMANTIC_MISMATCH


def test_a_revision_conflict_blocks_rather_than_guesses(build) -> None:
    reconciliation, eligibility = _reconcile(
        build,
        _pair(exclusion_reason=ExclusionReason.REVISION_AMBIGUOUS),
    )
    assert reconciliation.reconciliation_state is ReconciliationState.INSUFFICIENT_EVIDENCE
    assert eligibility.allowed_operations == ()


def test_an_ambiguous_dependency_graph_blocks_pooling(build) -> None:
    collapse = DependencyCollapse(
        graph_version="dg-1",
        raw_source_count=2,
        independent_source_count=0,
        corroboration_source_count=2,
        groups=(
            IndependenceGroup(
                group_id="unknown",
                source_ids=("KRAKEN_LIQ", "GATE_LIQ"),
                relation=IndependenceClass.UNKNOWN,
                confidence=IndependenceConfidence.UNKNOWN,
                contributes_independent_unit=False,
                ambiguous=True,
            ),
        ),
        ambiguous=True,
        redundancy_class=RedundancyClass.RX_DEPENDENCY_AMBIGUOUS,
    )
    reconciliation, eligibility = _reconcile(build, _pair(), dependency_collapse=collapse)
    assert reconciliation.reconciliation_state is ReconciliationState.DEPENDENCY_AMBIGUOUS
    assert T2Operation.NOTIONAL_SUM not in eligibility.allowed_operations


def test_a_blocked_reconciliation_cannot_carry_operations(build) -> None:
    with pytest.raises(ValidationError):
        T2Eligibility(
            scope=build.scope(),
            versions=build.versions(),
            window_start=build.ts(0),
            window_end=build.ts(5),
            semantic_compatibility=SemanticEquivalence.NOT_COMPARABLE,
            quality_mode=OperatingMode.FULL,
            coverage=build.coverage(),
            reconciliation_state=ReconciliationState.UNIT_MISMATCH,
            allowed_operations=(T2Operation.NOTIONAL_SUM,),
        )


def test_a_data_blocked_mode_cannot_carry_operations(build) -> None:
    with pytest.raises(ValidationError):
        T2Eligibility(
            scope=build.scope(),
            versions=build.versions(),
            window_start=build.ts(0),
            window_end=build.ts(5),
            semantic_compatibility=SemanticEquivalence.EXACT_EQUIVALENT,
            quality_mode=OperatingMode.DATA_BLOCKED,
            coverage=build.coverage(),
            reconciliation_state=ReconciliationState.ALIGNED,
            allowed_operations=(T2Operation.VENUE_LOCAL_FEATURES,),
        )


# ---------------------------------------------------------------------------
# B6 R4 control -- NOT_COMPARABLE leaves the eligible set
# ---------------------------------------------------------------------------


def test_a_not_comparable_observation_leaves_the_eligible_set(build) -> None:
    observations = (
        _ref(),
        _ref(
            observation_id="obs-gate",
            source_id="GATE_LIQ",
            provider_id="GATE_FUTURES",
            venue_id="GATE_FUTURES",
            independence_group_id="gate",
            semantic_class=SemanticEquivalence.NOT_COMPARABLE,
        ),
    )
    reconciliation, eligibility = _reconcile(build, observations)
    assert reconciliation.eligible_observation_ids == ("obs-kraken",)
    assert reconciliation.reconciliation_state is ReconciliationState.SEMANTIC_MISMATCH
    assert any(
        excluded.source_id == "GATE_LIQ" for excluded in reconciliation.excluded_observations
    )
    assert eligibility.allowed_operations == ()
