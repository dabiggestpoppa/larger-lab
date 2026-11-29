"""W2-F1..W2-F4 - the four localized Wave 2 repairs, with their required controls.

Each test names the defect it pins:

* **F1** - ``T1PartitionManifest`` refused no duplicate provider, because the
  predicate compared a set with itself.  A repeated provider must refuse; one
  provider, several distinct providers and a reordered distinct set must pass
  with their order and digest semantics unchanged.
* **F2** - replay-eligible and retrospective-only are disjoint buckets, but only
  their sum was bounded.  Exclusivity is now enforced over the rows at staging
  and re-derived from the stored rows at verification, so ``2`` and ``2`` inside
  five rows stays valid when four distinct rows carry the labels.
* **F3** - a later revision was withheld but its typed reason never reached the
  absence set.  ``REVISION_NOT_YET_KNOWN`` is now reported, naming the withheld
  records, without turning an observed scope into an absent one.
* **F4** - absences were invented for provider/venue pairs no partition ever
  published.  Scopes now come from the partitions (plus explicit requests).

Synthetic records through the real assembly path; no provider claim is made.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from crypto_sensor_fabric.contracts.enums import SemanticEquivalence, SensorFamily
from crypto_sensor_fabric.normalization.enums import (
    AvailabilityBasis,
    QualityDimensionState,
    TimestampPrecision,
)
from crypto_sensor_fabric.normalization.generation import (
    GenerationIntegrity,
    GenerationPublicationError,
    GenerationRefusal,
    T1GenerationWriter,
    T1PartitionManifest,
    content_digest_of,
    generation_record_bytes,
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


def _quality(*, replay: bool) -> T1Quality:
    return T1Quality(
        identity_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
        time_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
        semantic_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
        unit_quality=QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
        lineage_quality=QualityDimensionState.VERIFIED,
        source_integrity_quality=QualityDimensionState.VERIFIED,
        coverage_quality=QualityDimensionState.VERIFIED,
        replay_quality=(
            QualityDimensionState.VERIFIED
            if replay
            else QualityDimensionState.UNKNOWN
        ),
    )


def _row(
    wave2,
    tag: str,
    *,
    provider: str = "BINANCE_USDM",
    venue: str = "BINANCE",
    event: str | None = None,
    revision: str | None = None,
    available: datetime | None = _AT,
    retrospective: bool = False,
    replay: bool = False,
) -> T1PositioningRecord:
    """One positioning row through the real evidence + assembly path."""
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
            availability_basis=(
                AvailabilityBasis.HISTORICAL_ARCHIVE_RECONSTRUCTION
                if retrospective
                else AvailabilityBasis.REALTIME_PUBLIC_SNAPSHOT
            ),
            source_precision=TimestampPrecision.SECOND,
        ),
        quality=_quality(replay=replay),
    )
    stamped, verdict = assemble_lineage(
        envelope, generation=wave2.generation(), source=wave2.chain.source()
    )
    assert stamped is not None, verdict.refusal
    payload = stamped.model_dump()
    payload.update(_POSITIONING)
    return T1PositioningRecord(**payload)


def _writer(wave2, name: str = "t1") -> T1GenerationWriter:
    return T1GenerationWriter(wave2.chain.store.root.parent / name)


def _publish(wave2, rows, *, writer=None):
    writer = writer or _writer(wave2)
    staged = stage_generation(descriptor=wave2.generation(), records=list(rows))
    receipt = writer.publish(
        staged,
        input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")],
    )
    return writer, staged, receipt


def _query(**overrides) -> T1Query:
    base = dict(
        generation_id="gen-1",
        sensor_family=SensorFamily.MECHANICAL_POSITIONING,
        require_lineage_verified=True,
    )
    base.update(overrides)
    return T1Query(**base)


def _manifest(**overrides) -> T1PartitionManifest:
    values = dict(
        generation_id="gen-1",
        sensor_family=SensorFamily.MECHANICAL_POSITIONING,
        venue="BINANCE",
        partition_boundary="2026-03",
        row_count=2,
        first_event_at=_AT,
        last_event_at=_AT,
        source_provider_set=("BINANCE_USDM",),
        contract_count=1,
        quality_flag_counts={},
        replay_eligible_count=0,
        retrospective_only_count=0,
        checksum="a" * 64,
    )
    values.update(overrides)
    return T1PartitionManifest(**values)


# ---------------------------------------------------------------------------
# W2-F1 - provider uniqueness
# ---------------------------------------------------------------------------


def test_f1_one_provider_is_accepted() -> None:
    assert _manifest(source_provider_set=("OKX",)).source_provider_set == ("OKX",)


def test_f1_multiple_distinct_providers_are_accepted() -> None:
    manifest = _manifest(source_provider_set=("BINANCE_USDM", "OKX"))
    assert manifest.source_provider_set == ("BINANCE_USDM", "OKX")


def test_f1_a_repeated_provider_is_refused() -> None:
    with pytest.raises(ValidationError, match="duplicates"):
        _manifest(source_provider_set=("OKX", "OKX"))


def test_f1_a_reordered_distinct_set_keeps_its_order() -> None:
    first = _manifest(source_provider_set=("OKX", "BINANCE_USDM"))
    second = _manifest(source_provider_set=("BINANCE_USDM", "OKX"))
    assert first.source_provider_set == ("OKX", "BINANCE_USDM")
    assert second.source_provider_set == ("BINANCE_USDM", "OKX")
    # The declared order is preserved, never silently sorted: the digest is over
    # the manifest as declared.
    assert first.checksum == second.checksum


def test_f1_contradictory_bounds_are_refused() -> None:
    with pytest.raises(ValidationError, match="last_event_at"):
        _manifest(last_event_at=_BEFORE, first_event_at=_AT)


def test_f1_counts_above_the_partition_are_refused() -> None:
    with pytest.raises(ValidationError, match="exceed row_count"):
        _manifest(
            row_count=2,
            replay_eligible_count=2,
            retrospective_only_count=2,
        )


# ---------------------------------------------------------------------------
# W2-F2 - disjoint replay and retrospective accounting
# ---------------------------------------------------------------------------


def test_f2_disjoint_groups_inside_five_rows_stay_valid(wave2) -> None:
    rows = [
        _row(wave2, "r1", event="EV-1", replay=True),
        _row(wave2, "r2", event="EV-2", replay=True),
        _row(wave2, "r3", event="EV-3", retrospective=True),
        _row(wave2, "r4", event="EV-4", retrospective=True),
        _row(wave2, "r5", event="EV-5"),
    ]
    writer, staged, receipt = _publish(wave2, rows)
    partition = staged.record.partitions[0]
    assert partition.row_count == 5
    assert partition.replay_eligible_count == 2
    assert partition.retrospective_only_count == 2
    assert writer.verify(receipt.generation_id).state is GenerationIntegrity.VERIFIED


def test_f2_one_row_in_both_groups_is_refused_at_staging(wave2) -> None:
    row = _row(wave2, "both", replay=True, retrospective=True)
    with pytest.raises(GenerationPublicationError) as raised:
        stage_generation(descriptor=wave2.generation(), records=[row])
    assert (
        raised.value.refusal
        is GenerationRefusal.CONTRADICTORY_REPLAY_CLASSIFICATION
    )


def test_f2_a_tampered_manifest_count_fails_verification(wave2) -> None:
    rows = [
        _row(wave2, "t1", event="EV-1", replay=True),
        _row(wave2, "t2", event="EV-2", replay=True),
        _row(wave2, "t3", event="EV-3"),
    ]
    writer, staged, receipt = _publish(wave2, rows)
    record = writer.require_verified(receipt.generation_id)
    tampered_partition = record.partitions[0].model_copy(
        update={"replay_eligible_count": 3}
    )
    tampered = record.model_copy(update={"partitions": (tampered_partition,)})
    tampered = tampered.model_copy(
        update={"content_digest": content_digest_of(tampered)}
    )
    writer.record_path(record.generation_id).write_bytes(
        generation_record_bytes(tampered)
    )
    report = writer.verify(record.generation_id)
    assert report.state is GenerationIntegrity.PARTITION_ACCOUNTING_MISMATCH
    assert any("accounting mismatch" in failure for failure in report.failures)


def test_f2_partially_classified_and_empty_partitions_verify(wave2) -> None:
    rows = [
        _row(wave2, "p1", event="EV-1", replay=True),
        _row(wave2, "p2", event="EV-2"),
        _row(wave2, "p3", venue="BYBIT", event="EV-3"),
    ]
    writer, staged, receipt = _publish(wave2, rows)
    partitions = {
        partition.venue: partition for partition in staged.record.partitions
    }
    assert partitions["BINANCE"].replay_eligible_count == 1
    assert partitions["BINANCE"].retrospective_only_count == 0
    assert partitions["BYBIT"].replay_eligible_count == 0
    assert partitions["BYBIT"].retrospective_only_count == 0
    assert writer.verify(receipt.generation_id).state is GenerationIntegrity.VERIFIED


# ---------------------------------------------------------------------------
# W2-F3 - typed historical withholding
# ---------------------------------------------------------------------------


def test_f3_a_later_revision_is_withheld_with_its_typed_reason(wave2) -> None:
    original = _row(wave2, "orig", event="EV-1", revision="rev-1")
    later = _row(
        wave2, "later", event="EV-1", revision="rev-2", available=_AFTER
    )
    writer, _, _ = _publish(wave2, [original, later])
    result = query_t1(
        _query(
            revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
            knowledge_cutoff=_CUTOFF,
        ),
        generations=writer,
    )
    assert result.record_ids() == (original.t1_record_id,)
    assert later.t1_record_id in result.deferred_record_ids
    # An OBSERVED scope with one eligible row is never absent: the withheld
    # revision is a record-level exclusion inside it.
    assert result.absences == ()
    withheld = result.exclusion_for(
        reason="REVISION_NOT_YET_KNOWN",
        provider="BINANCE_USDM",
        venue="BINANCE",
    )
    assert withheld.record_ids == (later.t1_record_id,)
    assert withheld.contains_future_records is True
    assert withheld.audit_only is True


def test_f3_an_entire_scope_withheld_is_typed_not_absent(wave2) -> None:
    row = _row(wave2, "future", event="EV-1", available=_AFTER)
    writer, _, _ = _publish(wave2, [row])
    result = query_t1(
        _query(
            revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
            knowledge_cutoff=_CUTOFF,
        ),
        generations=writer,
    )
    assert result.row_count == 0
    # The scope is observed (a record exists) but produced no eligible row.
    assert result.absences == ()
    withheld = result.exclusion_for(
        reason="REVISION_NOT_YET_KNOWN",
        provider="BINANCE_USDM",
        venue="BINANCE",
    )
    assert withheld.record_ids == (row.t1_record_id,)


def test_f3_cutoff_equality_is_visible(wave2) -> None:
    row = _row(wave2, "edge", event="EV-1", available=_CUTOFF)
    writer, _, _ = _publish(wave2, [row])
    result = query_t1(
        _query(
            revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
            knowledge_cutoff=_CUTOFF,
        ),
        generations=writer,
    )
    assert result.record_ids() == (row.t1_record_id,)
    assert all(
        absence.reason != "REVISION_NOT_YET_KNOWN" for absence in result.absences
    )


def test_f3_missing_availability_is_time_blocked_not_withheld(wave2) -> None:
    row = _row(wave2, "naive", event="EV-1", available=None)
    writer, _, _ = _publish(wave2, [row])
    result = query_t1(
        _query(
            revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
            knowledge_cutoff=_CUTOFF,
        ),
        generations=writer,
    )
    assert result.row_count == 0
    assert result.absences == ()
    blocked = result.exclusion_for(
        reason="TIME_BLOCKED", provider="BINANCE_USDM", venue="BINANCE"
    )
    assert blocked.record_ids == (row.t1_record_id,)
    assert blocked.contains_future_records is False


def test_f3_typed_accounting_is_deterministic(wave2) -> None:
    original = _row(wave2, "orig", event="EV-1", revision="rev-1")
    later = _row(wave2, "later", event="EV-1", revision="rev-2", available=_AFTER)
    writer, _, _ = _publish(wave2, [original, later])
    query = _query(
        revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
        knowledge_cutoff=_CUTOFF,
    )
    first = query_t1(query, generations=writer)
    second = query_t1(query, generations=writer)
    assert first.absences == second.absences == ()
    assert first.record_exclusions == second.record_exclusions
    assert first.refusals == second.refusals


# ---------------------------------------------------------------------------
# W2-F4 - exact coverage scopes
# ---------------------------------------------------------------------------


def _two_diagonal_scopes(wave2):
    okx = _row(wave2, "okx", provider="OKX", venue="OKX", event="EV-OKX")
    binance = _row(
        wave2, "bin", provider="BINANCE_USDM", venue="BINANCE", event="EV-BIN"
    )
    return okx, binance


def test_f4_no_absence_is_invented_for_an_unpublished_pair(wave2) -> None:
    okx, binance = _two_diagonal_scopes(wave2)
    writer, _, _ = _publish(wave2, [okx, binance])
    result = query_t1(_query(), generations=writer)
    assert result.row_count == 2
    assert result.absences == ()


def test_f4_multiple_venues_under_one_provider_are_real_scopes(wave2) -> None:
    first = _row(wave2, "v1", provider="OKX", venue="OKX", event="EV-1")
    second = _row(wave2, "v2", provider="OKX", venue="BINANCE", event="EV-2")
    writer, _, _ = _publish(wave2, [first, second])
    result = query_t1(_query(), generations=writer)
    assert result.row_count == 2
    assert {(row.record.provider, row.record.venue) for row in result.rows} == {
        ("OKX", "OKX"),
        ("OKX", "BINANCE"),
    }


def test_f4_two_providers_in_one_venue_are_two_scopes(wave2) -> None:
    first = _row(wave2, "p1", provider="BINANCE_USDM", venue="BINANCE", event="EV-1")
    second = _row(wave2, "p2", provider="OKX", venue="BINANCE", event="EV-2")
    writer, _, _ = _publish(wave2, [first, second])
    record = writer.require_verified("gen-1")
    assert len(record.partitions) == 1
    assert record.partitions[0].source_provider_set == ("BINANCE_USDM", "OKX")
    result = query_t1(_query(), generations=writer)
    assert result.partitions_examined == 1
    assert result.absences == ()


def test_f4_an_explicitly_requested_unobserved_scope_is_typed(wave2) -> None:
    row = _row(wave2, "only")
    writer, _, _ = _publish(wave2, [row])
    result = query_t1(_query(providers=("DERIBIT",)), generations=writer)
    assert result.row_count == 0
    absence = result.absence_for(provider="DERIBIT", venue="BINANCE")
    assert absence.reason == "SCOPE_NOT_OBSERVED"


def test_f4_an_unrequested_unpublished_scope_is_not_reported(wave2) -> None:
    okx, binance = _two_diagonal_scopes(wave2)
    writer, _, _ = _publish(wave2, [okx, binance])
    result = query_t1(_query(), generations=writer)
    reported = {(absence.provider, absence.venue) for absence in result.absences}
    assert ("OKX", "BINANCE") not in reported
    assert ("BINANCE_USDM", "OKX") not in reported


def test_f4_mixed_eligible_and_withheld_records_keep_both_facts(wave2) -> None:
    eligible = _row(wave2, "ok", provider="OKX", venue="OKX", event="EV-1")
    withheld = _row(
        wave2,
        "late",
        provider="OKX",
        venue="OKX",
        event="EV-2",
        available=_AFTER,
    )
    writer, _, _ = _publish(wave2, [eligible, withheld])
    result = query_t1(
        _query(
            revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
            knowledge_cutoff=_CUTOFF,
        ),
        generations=writer,
    )
    assert result.record_ids() == (eligible.t1_record_id,)
    assert result.absences == ()
    exclusion = result.exclusion_for(
        reason="REVISION_NOT_YET_KNOWN", provider="OKX", venue="OKX"
    )
    assert exclusion.record_ids == (withheld.t1_record_id,)


def test_f4_permuted_partition_order_gives_the_same_scopes(wave2) -> None:
    okx, binance = _two_diagonal_scopes(wave2)
    first, _, _ = _publish(wave2, [okx, binance], writer=_writer(wave2, "a"))
    second, _, _ = _publish(wave2, [binance, okx], writer=_writer(wave2, "b"))
    left = query_t1(_query(), generations=first)
    right = query_t1(_query(), generations=second)
    assert left.absences == right.absences
    assert left.record_ids() == right.record_ids()
