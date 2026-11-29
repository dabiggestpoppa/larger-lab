"""W2-F3 closure - a record exclusion is not a scope absence.

The Wave 3 repair reported a withheld later revision as an ABSENCE of the scope
that contained it, so a scope which had produced an eligible row was described as
absent, and the multiple reasons a scope can exclude records for were collapsed
into the most frequent one.  This suite pins the corrected contract:

* ``absences`` describe scopes that produced NO row at all;
* ``record_exclusions`` describe individual records that were observed in a
  scope but did not become rows, each with its own typed reason and identifier;
* an observed scope is never absent;
* distinct reasons are never collapsed;
* a withheld future revision is marked ``contains_future_records`` and is
  audit-only, never a substitute for an observation.

The F4 scope controls are re-executed here because the two repairs share the
scope derivation.

Synthetic records through the real assembly path; no provider claim is made.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

from crypto_sensor_fabric.contracts.enums import SemanticEquivalence, SensorFamily
from crypto_sensor_fabric.normalization.enums import (
    AvailabilityBasis,
    QualityDimensionState,
    TimestampPrecision,
)
from crypto_sensor_fabric.normalization.generation import (
    T1GenerationWriter,
    stage_generation,
)
from crypto_sensor_fabric.normalization.lineage import assemble_lineage
from crypto_sensor_fabric.normalization.models import (
    ObservationTimeEnvelope,
    T1Quality,
)
from crypto_sensor_fabric.normalization.query import (
    QueryRevisionMode,
    T1Query,
    query_t1,
)
from crypto_sensor_fabric.normalization.sensors import (
    PositioningMetricType,
    T1PositioningRecord,
)

_AT = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)
_BEFORE = datetime(2026, 3, 1, 11, 0, tzinfo=timezone.utc)
_CUTOFF = datetime(2026, 3, 1, 13, 0, tzinfo=timezone.utc)
_AFTER = datetime(2026, 3, 1, 14, 0, tzinfo=timezone.utc)

_POSITIONING = dict(
    positioning_metric_type=PositioningMetricType.ACCOUNT_LONG_SHORT_RATIO,
    numerator_definition="LONG_ACCOUNTS",
    denominator_definition="SHORT_ACCOUNTS",
    population_scope="ALL_ACCOUNTS",
    population_size=None,
    value_native=Decimal("1.1"),
    value_unit="RATIO",
    provider_metric_name=None,
    provider_methodology_ref=None,
    canonical_metric_family=None,
    semantic_equivalence=SemanticEquivalence.NORMALIZABLE_COMPARABLE,
)


def _quality() -> T1Quality:
    return T1Quality(
        identity_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
        time_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
        semantic_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
        unit_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
        lineage_quality=QualityDimensionState.VERIFIED,
        source_integrity_quality=QualityDimensionState.VERIFIED,
        coverage_quality=QualityDimensionState.VERIFIED,
        replay_quality=QualityDimensionState.UNKNOWN,
    )


def _row(
    wave2,
    tag: str,
    *,
    provider: str = "BINANCE_USDM",
    venue: str = "BINANCE",
    instrument: str | None = None,
    event: str | None = None,
    revision: str | None = None,
    available: datetime | None = _AT,
) -> T1PositioningRecord:
    point = wave2.chain.add(
        acquisition_ref=f"acq-{tag}",
        projection_ref=f"proj-{tag}",
        provider=provider,
        venue=venue,
        revision_id=revision or f"rev-{tag}",
    )
    envelope = wave2.envelope(
        point,
        provider=provider,
        venue=venue,
        native_event_id=event or f"EV-{tag}",
        time=ObservationTimeEnvelope(
            source_event_at=_AT,
            observed_at=_AT,
            market_available_at=available,
            availability_basis=AvailabilityBasis.REALTIME_PUBLIC_SNAPSHOT,
            source_precision=TimestampPrecision.SECOND,
        ),
        quality=_quality(),
    )
    stamped, verdict = assemble_lineage(
        envelope, generation=wave2.generation(), source=wave2.chain.source()
    )
    assert stamped is not None, verdict.refusal
    payload = stamped.model_dump()
    payload.update(_POSITIONING)
    record = T1PositioningRecord(**payload)
    if instrument is not None:
        record = record.model_copy(update={"native_instrument": instrument})
    return record


def _writer(wave2, name: str = "t1") -> T1GenerationWriter:
    return T1GenerationWriter(wave2.chain.store.root.parent / name)


def _publish(wave2, rows, *, writer=None):
    writer = writer or _writer(wave2)
    staged = stage_generation(descriptor=wave2.generation(), records=list(rows))
    receipt = writer.publish(
        staged,
        input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")],
    )
    return writer, receipt


def _query(**overrides) -> T1Query:
    base = dict(
        generation_id="gen-1",
        sensor_family=SensorFamily.MECHANICAL_POSITIONING,
        require_lineage_verified=True,
        revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
        knowledge_cutoff=_CUTOFF,
    )
    base.update(overrides)
    return T1Query(**base)


# ---------------------------------------------------------------------------
# 1. One eligible row
# ---------------------------------------------------------------------------


def test_control_1_one_eligible_row_is_selected_and_the_scope_is_not_absent(
    wave2,
) -> None:
    row = _row(wave2, "only", event="EV-1")
    writer, _ = _publish(wave2, [row])
    result = query_t1(_query(), generations=writer)
    assert result.record_ids() == (row.t1_record_id,)
    assert result.absences == ()
    assert result.record_exclusions == ()


# ---------------------------------------------------------------------------
# 2 and 4. One withheld later revision; the entire scope withheld
# ---------------------------------------------------------------------------


def test_control_2_a_single_withheld_revision_is_a_record_exclusion(wave2) -> None:
    future = _row(wave2, "future", event="EV-1", available=_AFTER)
    writer, _ = _publish(wave2, [future])
    result = query_t1(_query(), generations=writer)
    assert result.row_count == 0
    # The scope is OBSERVED: a record exists, it is simply not knowable yet.
    assert result.absences == ()
    withheld = result.exclusion_for(
        reason="REVISION_NOT_YET_KNOWN",
        provider="BINANCE_USDM",
        venue="BINANCE",
    )
    assert withheld.record_ids == (future.t1_record_id,)
    assert withheld.contains_future_records is True
    assert withheld.audit_only is True


def test_control_4_an_entire_scope_withheld_is_never_named_absent(wave2) -> None:
    first = _row(wave2, "f1", event="EV-1", available=_AFTER)
    second = _row(wave2, "f2", event="EV-2", available=_AFTER)
    writer, _ = _publish(wave2, [first, second])
    result = query_t1(_query(), generations=writer)
    assert result.row_count == 0
    assert result.absences == ()
    withheld = result.exclusion_for(
        reason="REVISION_NOT_YET_KNOWN",
        provider="BINANCE_USDM",
        venue="BINANCE",
    )
    assert set(withheld.record_ids) == {first.t1_record_id, second.t1_record_id}
    assert withheld.record_count == 2


# ---------------------------------------------------------------------------
# 3. Eligible and withheld in one scope
# ---------------------------------------------------------------------------


def test_control_3_eligible_and_withheld_coexist_in_one_observed_scope(wave2) -> None:
    eligible = _row(wave2, "ok", event="EV-1", revision="rev-1")
    later = _row(wave2, "late", event="EV-1", revision="rev-2", available=_AFTER)
    writer, _ = _publish(wave2, [eligible, later])
    result = query_t1(_query(), generations=writer)
    assert result.record_ids() == (eligible.t1_record_id,)
    assert result.absences == ()
    withheld = result.exclusion_for(
        reason="REVISION_NOT_YET_KNOWN",
        provider="BINANCE_USDM",
        venue="BINANCE",
    )
    assert withheld.record_ids == (later.t1_record_id,)


# ---------------------------------------------------------------------------
# 5. Multiple instruments under one provider/venue
# ---------------------------------------------------------------------------


def test_control_5_instruments_keep_their_own_tuple(wave2) -> None:
    eligible = _row(wave2, "a", instrument="PERP-A", event="EV-1")
    withheld = _row(
        wave2, "b", instrument="PERP-B", event="EV-2", available=_AFTER
    )
    writer, _ = _publish(wave2, [eligible, withheld])
    result = query_t1(_query(), generations=writer)
    assert result.record_ids() == (eligible.t1_record_id,)
    assert result.absences == ()
    exclusion = result.exclusion_for(
        reason="REVISION_NOT_YET_KNOWN",
        provider="BINANCE_USDM",
        venue="BINANCE",
        native_instrument="PERP-B",
    )
    assert exclusion.record_ids == (withheld.t1_record_id,)
    # The eligible instrument is not accused with the other's exclusion.
    assert result.exclusions_in(provider="BINANCE_USDM", venue="BINANCE") == (
        exclusion,
    )


# ---------------------------------------------------------------------------
# 6. Multiple distinct exclusion reasons in one scope
# ---------------------------------------------------------------------------


def test_control_6_distinct_reasons_are_not_collapsed(wave2) -> None:
    future = _row(wave2, "future", event="EV-1", available=_AFTER)
    stale = _row(wave2, "stale", event="EV-2", available=_BEFORE)
    writer, _ = _publish(wave2, [future, stale])
    result = query_t1(_query(freshness_bound_seconds=3600), generations=writer)
    assert result.row_count == 0
    reasons = {entry.reason for entry in result.record_exclusions}
    assert reasons == {"REVISION_NOT_YET_KNOWN", "STALE_OBSERVATION"}

    withheld = result.exclusion_for(
        reason="REVISION_NOT_YET_KNOWN",
        provider="BINANCE_USDM",
        venue="BINANCE",
    )
    stale_entry = result.exclusion_for(
        reason="STALE_OBSERVATION", provider="BINANCE_USDM", venue="BINANCE"
    )
    assert withheld.record_ids == (future.t1_record_id,)
    assert stale_entry.record_ids == (stale.t1_record_id,)
    assert stale_entry.contains_future_records is False


# ---------------------------------------------------------------------------
# 7. Exact cutoff equality
# ---------------------------------------------------------------------------


def test_control_7_a_row_available_exactly_at_the_cutoff_is_selected(wave2) -> None:
    row = _row(wave2, "edge", event="EV-1", available=_CUTOFF)
    writer, _ = _publish(wave2, [row])
    result = query_t1(_query(), generations=writer)
    assert result.record_ids() == (row.t1_record_id,)
    assert result.exclusion_reasons() == ()


# ---------------------------------------------------------------------------
# 8. Future information stays out of research-facing outputs
# ---------------------------------------------------------------------------


def test_control_8_future_content_is_never_returned_as_an_observation(wave2) -> None:
    future = _row(wave2, "future", event="EV-1", available=_AFTER)
    eligible = _row(wave2, "ok", event="EV-2")
    writer, _ = _publish(wave2, [future, eligible])
    result = query_t1(_query(), generations=writer)
    assert future.t1_record_id not in result.record_ids()
    # The exclusion is audit metadata: identifiers only, no economic field.
    withheld = result.exclusion_for(
        reason="REVISION_NOT_YET_KNOWN",
        provider="BINANCE_USDM",
        venue="BINANCE",
    )
    assert withheld.audit_only is True
    assert set(withheld.model_dump()) == {
        "provider",
        "venue",
        "native_instrument",
        "reason",
        "record_ids",
        "record_count",
        "audit_only",
    }


# ---------------------------------------------------------------------------
# 9. No fabricated scopes under partial dimension filters
# ---------------------------------------------------------------------------


def test_control_9_a_partial_instrument_filter_invents_no_scope(wave2) -> None:
    row = _row(wave2, "only", instrument="PERP-A", event="EV-1")
    writer, _ = _publish(wave2, [row])
    result = query_t1(_query(instruments=("PERP-MISSING",)), generations=writer)
    assert result.row_count == 0
    # The requested instrument is typed; no other provider/venue pairing appears.
    assert {(entry.native_instrument, entry.reason) for entry in result.absences} == {
        ("PERP-MISSING", "SCOPE_NOT_OBSERVED")
    }
    assert result.absences[0].record_ids == ()


def test_control_9_a_provider_filter_uses_only_published_venues(wave2) -> None:
    row = _row(wave2, "only", event="EV-1")
    writer, _ = _publish(wave2, [row])
    result = query_t1(_query(providers=("DERIBIT",)), generations=writer)
    scopes = {(entry.provider, entry.venue) for entry in result.absences}
    assert scopes == {("DERIBIT", "BINANCE")}


# ---------------------------------------------------------------------------
# 10. Deterministic output under permutation
# ---------------------------------------------------------------------------


def test_control_10_permuted_input_gives_identical_typed_output(wave2) -> None:
    eligible = _row(wave2, "ok", event="EV-1")
    future = _row(wave2, "future", event="EV-2", available=_AFTER)
    stale = _row(wave2, "stale", event="EV-3", available=_BEFORE)
    rows = [eligible, future, stale]
    first_writer, _ = _publish(wave2, rows, writer=_writer(wave2, "a"))
    second_writer, _ = _publish(
        wave2, list(reversed(rows)), writer=_writer(wave2, "b")
    )
    query = _query(freshness_bound_seconds=3600)
    left = query_t1(query, generations=first_writer)
    right = query_t1(query, generations=second_writer)
    assert left.record_ids() == right.record_ids()
    assert left.record_exclusions == right.record_exclusions
    assert left.absences == right.absences


# ---------------------------------------------------------------------------
# W2-F4 re-execution: exact coverage scopes
# ---------------------------------------------------------------------------


def test_f4_no_cross_product_absence_for_diagonal_scopes(wave2) -> None:
    okx = _row(wave2, "okx", provider="OKX", venue="OKX", event="EV-OKX")
    binance = _row(wave2, "bin", event="EV-BIN")
    writer, _ = _publish(wave2, [okx, binance])
    result = query_t1(_query(), generations=writer)
    assert result.row_count == 2
    assert result.absences == ()


def test_f4_the_denominator_is_the_published_partition_count(wave2) -> None:
    okx = _row(wave2, "okx", provider="OKX", venue="OKX", event="EV-OKX")
    binance = _row(wave2, "bin", event="EV-BIN")
    writer, _ = _publish(wave2, [okx, binance])
    result = query_t1(_query(), generations=writer)
    record = writer.require_verified("gen-1")
    assert result.partitions_examined == len(record.partitions)


def test_f4_mixed_eligible_and_withheld_keep_both_facts(wave2) -> None:
    eligible = _row(wave2, "ok", provider="OKX", venue="OKX", event="EV-1")
    withheld = _row(
        wave2, "late", provider="OKX", venue="OKX", event="EV-2", available=_AFTER
    )
    writer, _ = _publish(wave2, [eligible, withheld])
    result = query_t1(_query(), generations=writer)
    assert result.record_ids() == (eligible.t1_record_id,)
    assert result.absences == ()
    assert result.exclusion_for(
        reason="REVISION_NOT_YET_KNOWN", provider="OKX", venue="OKX"
    ).record_ids == (withheld.t1_record_id,)
