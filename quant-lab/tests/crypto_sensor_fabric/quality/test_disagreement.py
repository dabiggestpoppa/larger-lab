"""SENSOR-B6-I08 — disagreement oracle (scenarios C and D).

Scenario C: high but legitimate economic dispersion must stay usable.
Scenario D: a unit bug must produce a data-conflict classification with a
diagnostic — and even then the outlier is not deleted by majority vote.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from crypto_sensor_fabric.contracts.enums import SemanticEquivalence
from crypto_sensor_fabric.quality.disagreement import (
    DisagreementObservation,
    DisagreementPolicy,
    diagnose_disagreement,
)
from crypto_sensor_fabric.quality.enums import (
    DecisionReason,
    DisagreementClass,
    ExclusionReason,
    OutlierDisposition,
)
from crypto_sensor_fabric.quality.models import OutlierAssessment
from pydantic import ValidationError


def _policy(**overrides: object) -> DisagreementPolicy:
    payload: dict[str, object] = {"policy_version": "dp-1"}
    payload.update(overrides)
    return DisagreementPolicy(**payload)  # type: ignore[arg-type]


def _observation(**overrides: object) -> DisagreementObservation:
    payload: dict[str, object] = {
        "source_id": "GATE_FUNDING",
        "provider_id": "GATE_FUTURES",
        "value": Decimal("0.0001"),
        "semantic_class": SemanticEquivalence.EXACT_EQUIVALENT,
    }
    payload.update(overrides)
    return DisagreementObservation(**payload)  # type: ignore[arg-type]


def _diagnose(build, observations, policy=None):
    return diagnose_disagreement(
        observations,
        policy=policy or _policy(),
        scope=build.scope(),
        versions=build.versions(),
        window_start=build.ts(0),
        window_end=build.ts(5),
    )


def test_close_sources_are_low_expected(build) -> None:
    result = _diagnose(
        build,
        (
            _observation(),
            _observation(source_id="KRAKEN_FUNDING", provider_id="KRAKEN_FUTURES", value=Decimal("0.000101")),
        ),
    )
    assert result.disagreement_class is DisagreementClass.LOW_EXPECTED
    assert result.disagreement_interpretation == "EXPECTED_ECONOMIC"


def test_scenario_c_high_economic_dispersion_is_not_corruption(build) -> None:
    result = _diagnose(
        build,
        (
            _observation(value=Decimal("0.0001")),
            _observation(source_id="BYBIT_FUNDING", provider_id="BYBIT_LINEAR", value=Decimal("0.0003")),
            _observation(source_id="OKX_FUNDING", provider_id="OKX_SWAP", value=Decimal("0.0002")),
        ),
    )
    assert result.disagreement_class is DisagreementClass.HIGH_ECONOMIC_HETEROGENEITY
    assert result.disagreement_interpretation == "EXPECTED_ECONOMIC"
    assert len(result.eligible_sources) == 3
    assert all(
        outlier.disposition is OutlierDisposition.ECONOMIC_OUTLIER_KEEP
        for outlier in result.outliers
    )


def test_scenario_d_unit_bug_is_a_data_conflict_with_a_diagnostic(build) -> None:
    result = _diagnose(
        build,
        (
            _observation(value=Decimal("100")),
            _observation(
                source_id="BYBIT_OI",
                provider_id="BYBIT_LINEAR",
                value=Decimal("100"),
            ),
            _observation(
                source_id="GATE_OI",
                provider_id="GATE_FUTURES",
                value=Decimal("1000000"),
                diagnostics=(DecisionReason.UNIT_MISMATCH,),
            ),
        ),
    )
    assert result.disagreement_class is DisagreementClass.SUSPECT_DATA_DIVERGENCE
    assert result.disagreement_interpretation == "SUSPECT_DATA"
    flagged = [outlier for outlier in result.outliers if outlier.disposition is OutlierDisposition.DATA_OUTLIER_QUARANTINE]
    assert len(flagged) == 1
    assert flagged[0].source_id == "GATE_OI"


def test_an_outlier_stays_in_the_eligible_set(build) -> None:
    result = _diagnose(
        build,
        (
            _observation(value=Decimal("100")),
            _observation(source_id="BYBIT_OI", provider_id="BYBIT_LINEAR", value=Decimal("100")),
            _observation(
                source_id="GATE_OI",
                provider_id="GATE_FUTURES",
                value=Decimal("1000000"),
                diagnostics=(DecisionReason.UNIT_MISMATCH,),
            ),
        ),
    )
    # No blind majority vote: the source is diagnosed, not erased.
    assert "GATE_OI" in result.eligible_sources


def test_non_comparable_sources_never_enter_the_numeric_set(build) -> None:
    result = _diagnose(
        build,
        (
            _observation(value=Decimal("100")),
            _observation(source_id="BYBIT_OI", provider_id="BYBIT_LINEAR", value=Decimal("100")),
            _observation(
                source_id="DERIBIT_LIQ",
                provider_id="DERIBIT",
                value=Decimal("999999"),
                semantic_class=SemanticEquivalence.CORROBORATION_ONLY,
            ),
        ),
    )
    assert "DERIBIT_LIQ" not in result.eligible_sources
    reasons = {entry.reason for entry in result.excluded_sources}
    assert ExclusionReason.SEMANTIC_INSUFFICIENT in reasons
    # And the incomparable value did not move the centre.
    assert result.center == Decimal("100")


def test_unit_misalignment_excludes_a_source(build) -> None:
    result = _diagnose(
        build,
        (
            _observation(),
            _observation(source_id="BYBIT_OI", provider_id="BYBIT_LINEAR", value=Decimal("100")),
            _observation(
                source_id="GATE_OI",
                provider_id="GATE_FUTURES",
                value=Decimal("100"),
                unit_aligned=False,
            ),
        ),
    )
    assert "GATE_OI" not in result.eligible_sources
    assert result.excluded_sources[0].reason is ExclusionReason.UNIT_MISMATCH


def test_a_single_comparable_source_is_insufficient(build) -> None:
    result = _diagnose(
        build,
        (
            _observation(),
            _observation(
                source_id="DERIBIT_LIQ",
                provider_id="DERIBIT",
                value=Decimal("1"),
                semantic_class=SemanticEquivalence.NOT_COMPARABLE,
            ),
        ),
    )
    assert result.disagreement_class is DisagreementClass.INSUFFICIENT_COMPARABLE_SOURCES
    assert result.center is None
    assert result.spread is None


def test_only_semantically_excluded_sources_report_a_semantic_mismatch(build) -> None:
    result = _diagnose(
        build,
        (
            _observation(semantic_class=SemanticEquivalence.NOT_COMPARABLE),
            _observation(
                source_id="DERIBIT_LIQ",
                provider_id="DERIBIT",
                value=Decimal("1"),
                semantic_class=SemanticEquivalence.CORROBORATION_ONLY,
            ),
        ),
    )
    assert result.disagreement_class is DisagreementClass.SEMANTIC_MISMATCH
    assert result.eligible_sources == ()


def test_a_quarantine_disposition_requires_a_diagnostic() -> None:
    with pytest.raises(ValidationError):
        OutlierAssessment(
            source_id="GATE_OI",
            departure=Decimal("999"),
            disposition=OutlierDisposition.DATA_OUTLIER_QUARANTINE,
        )
    allowed = OutlierAssessment(
        source_id="GATE_OI",
        departure=Decimal("999"),
        disposition=OutlierDisposition.ECONOMIC_OUTLIER_KEEP,
    )
    assert allowed.diagnostics == ()


def test_pairwise_differences_are_complete(build) -> None:
    result = _diagnose(
        build,
        (
            _observation(value=Decimal("1")),
            _observation(source_id="B", provider_id="BYBIT_LINEAR", value=Decimal("2")),
            _observation(source_id="C", provider_id="OKX_SWAP", value=Decimal("3")),
        ),
    )
    assert len(result.pairwise_differences) == 3
