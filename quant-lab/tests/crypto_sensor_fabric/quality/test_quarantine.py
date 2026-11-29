"""SENSOR-B6-I10 — scoped quarantine oracle (F21).

The whole point is scope: one broken family is one broken family.  These tests
pin that, plus the two evidence laws (no silent release, no repair).
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from crypto_sensor_fabric.contracts.enums import EvidenceClass, SemanticEquivalence, SensorFamily
from crypto_sensor_fabric.quality.enums import (
    DecisionReason,
    IndependenceClass,
    QuarantineCause,
)
from crypto_sensor_fabric.quality.models import QuarantineRecord, SourceCandidate
from crypto_sensor_fabric.quality.quarantine import (
    QuarantineRegistry,
    apply_quarantine,
    impossible_value_diagnostics,
)


def _record(build, **overrides: object) -> QuarantineRecord:
    payload: dict[str, object] = {
        "quarantine_id": "Q-1",
        "provider_id": "KRAKEN_FUTURES",
        "venue_id": "KRAKEN_FUTURES",
        "sensor_family": SensorFamily.MECHANICAL_OPEN_INTEREST,
        "cause": QuarantineCause.UNIT_ERROR,
        "evidence_refs": ("EV-UNIT-1",),
        "remediation": "fix contract-to-BTC conversion",
        "created_at": build.ts(0),
        "policy_version": "qp-1",
    }
    payload.update(overrides)
    return QuarantineRecord(**payload)  # type: ignore[arg-type]


def _candidate(**overrides: object) -> SourceCandidate:
    payload: dict[str, object] = {
        "source_id": "KRAKEN_OI",
        "provider_id": "KRAKEN_FUTURES",
        "venue_id": "KRAKEN_FUTURES",
        "evidence_class": EvidenceClass.FIRST_PARTY_EXCHANGE,
        "semantic_class": SemanticEquivalence.EXACT_EQUIVALENT,
        "independence_group_id": "kraken",
        "independence_class": IndependenceClass.INDEPENDENT_VENUES,
    }
    payload.update(overrides)
    return SourceCandidate(**payload)  # type: ignore[arg-type]


def test_a_quarantined_family_does_not_quarantine_the_provider(build) -> None:
    registry = QuarantineRegistry(policy_version="qp-1")
    registry.add(_record(build))
    assert (
        registry.is_quarantined(
            provider_id="KRAKEN_FUTURES",
            sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
            as_of=build.ts(5),
        )
        is True
    )
    assert (
        registry.is_quarantined(
            provider_id="KRAKEN_FUTURES",
            sensor_family=SensorFamily.MECHANICAL_FUNDING,
            as_of=build.ts(5),
        )
        is False
    )


def test_a_feed_scoped_record_does_not_cover_the_whole_family(build) -> None:
    registry = QuarantineRegistry(policy_version="qp-1")
    registry.add(_record(build, feed_id="kraken_oi_rest"))
    assert (
        registry.is_quarantined(
            provider_id="KRAKEN_FUTURES",
            sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
            feed_id="kraken_oi_rest",
            as_of=build.ts(5),
        )
        is True
    )
    assert (
        registry.is_quarantined(
            provider_id="KRAKEN_FUTURES",
            sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
            as_of=build.ts(5),
        )
        is False
    )


def test_an_instrument_scoped_record_stays_narrow(build) -> None:
    registry = QuarantineRegistry(policy_version="qp-1")
    registry.add(_record(build, instrument_id="BTCUSD"))
    assert (
        registry.is_quarantined(
            provider_id="KRAKEN_FUTURES",
            sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
            instrument_id="BTCUSD",
            as_of=build.ts(5),
        )
        is True
    )
    assert (
        registry.is_quarantined(
            provider_id="KRAKEN_FUTURES",
            sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
            instrument_id="ETHUSD",
            as_of=build.ts(5),
        )
        is False
    )


def test_a_record_is_not_retroactive_before_its_creation(build) -> None:
    registry = QuarantineRegistry(policy_version="qp-1")
    registry.add(_record(build, created_at=build.ts(30)))
    assert (
        registry.is_quarantined(
            provider_id="KRAKEN_FUTURES",
            sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
            as_of=build.ts(0),
        )
        is False
    )


def test_release_requires_evidence(build) -> None:
    registry = QuarantineRegistry(policy_version="qp-1")
    registry.add(_record(build))
    with pytest.raises(ValueError):
        registry.release("Q-1", released_at=build.ts(10), evidence_refs=())
    released = registry.release(
        "Q-1", released_at=build.ts(10), evidence_refs=("EV-FIX-1",)
    )
    assert released.active is False
    assert (
        registry.is_quarantined(
            provider_id="KRAKEN_FUTURES",
            sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
            as_of=build.ts(20),
        )
        is False
    )
    assert len(registry.records()) == 1


def test_release_twice_is_refused(build) -> None:
    registry = QuarantineRegistry(policy_version="qp-1")
    registry.add(_record(build))
    registry.release("Q-1", released_at=build.ts(10), evidence_refs=("EV-FIX-1",))
    with pytest.raises(ValueError):
        registry.release("Q-1", released_at=build.ts(20), evidence_refs=("EV-FIX-2",))


def test_a_duplicate_active_scope_is_refused(build) -> None:
    registry = QuarantineRegistry(policy_version="qp-1")
    registry.add(_record(build))
    with pytest.raises(ValueError):
        registry.add(_record(build, quarantine_id="Q-2"))


def test_a_record_from_another_policy_version_is_refused(build) -> None:
    registry = QuarantineRegistry(policy_version="qp-1")
    with pytest.raises(ValueError):
        registry.add(_record(build, policy_version="qp-2"))


def test_apply_quarantine_marks_only_the_matching_candidate(build) -> None:
    registry = QuarantineRegistry(policy_version="qp-1")
    registry.add(_record(build))
    funding = _candidate(
        source_id="KRAKEN_FUNDING",
        independence_group_id="kraken-funding",
    )
    funding_marked = apply_quarantine(
        (funding,),
        registry=registry,
        sensor_family=SensorFamily.MECHANICAL_FUNDING,
        as_of=build.ts(5),
    )
    # The record is scoped to OPEN_INTEREST, so a funding stream is untouched.
    assert funding_marked[0].quarantined is False
    marked_oi = apply_quarantine(
        (_candidate(),),
        registry=registry,
        sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
        as_of=build.ts(5),
    )
    assert marked_oi[0].quarantined is True


def test_impossible_values_are_flagged_not_repaired() -> None:
    assert impossible_value_diagnostics(value=Decimal("-5")) == (
        DecisionReason.IMPOSSIBLE_VALUE,
    )
    assert impossible_value_diagnostics(
        value=Decimal("1000"), previous_value=Decimal("10")
    ) == (DecisionReason.IMPOSSIBLE_VALUE,)
    assert impossible_value_diagnostics(value=Decimal("100"), previous_value=Decimal("99")) == ()
