"""SENSOR-B5-I19 - canonical query boundary and leakage controls.

Every test maps to a frozen clause of ``bloc_05/05`` sections 18-19 or to one of
the Wave 2 mission section 7 leakage controls.  Rows are real family records
(``T1PositioningRecord``) published through the real generation writer, so the
query reads exactly what production would publish.

Offline, deterministic, provider-import free.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from crypto_sensor_fabric.contracts.enums import SemanticEquivalence, SensorFamily
from crypto_sensor_fabric.normalization.enums import (
    LineageState,
    NormalizationQualityFlag,
    NormalizationStatus,
)
from crypto_sensor_fabric.normalization.generation import (
    GenerationPublicationError,
    T1GenerationWriter,
    stage_generation,
)
from crypto_sensor_fabric.normalization.lineage import (
    assemble_lineage,
    compute_record_identity,
    compute_t1_record_id,
)
from crypto_sensor_fabric.normalization.query import (
    CoverageRequirement,
    QueryRefusal,
    QueryRevisionMode,
    QualityMinimum,
    T1Query,
    query_t1,
)
from crypto_sensor_fabric.normalization.sensors import (
    PositioningMetricType,
    T1PositioningRecord,
)
from crypto_sensor_fabric.storage import CoverageState

_AT = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)
_BEFORE = datetime(2026, 3, 1, 11, 0, tzinfo=timezone.utc)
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


def _row(wave2, *, chain_kwargs=None, **overrides) -> T1PositioningRecord:
    """One positioning row through the real assembly path, then as its record."""
    point = wave2.chain.add(**(chain_kwargs or {}))
    envelope = wave2.envelope(point, **overrides)
    stamped, verdict = assemble_lineage(
        envelope, generation=wave2.generation(), source=wave2.chain.source()
    )
    assert stamped is not None, verdict.refusal
    payload = stamped.model_dump()
    payload.update(_POSITIONING)
    return T1PositioningRecord(**payload)


def _restamp(row: T1PositioningRecord, **overrides) -> T1PositioningRecord:
    """Apply an identity-bearing override and re-derive the record id."""
    updated = row.model_copy(update=overrides)
    key = compute_record_identity(
        updated, generation_id=updated.normalization_generation
    )
    return updated.model_copy(update={"t1_record_id": compute_t1_record_id(key)})


def _available(row: T1PositioningRecord, moment: datetime) -> T1PositioningRecord:
    return row.model_copy(
        update={"time": row.time.model_copy(update={"market_available_at": moment})}
    )


def _writer(wave2, name: str = "t1") -> T1GenerationWriter:
    return T1GenerationWriter(wave2.chain.store.root.parent / name)


def _publish(wave2, rows, *, writer=None):
    writer = writer or _writer(wave2)
    staged = stage_generation(descriptor=wave2.generation(), records=list(rows))
    receipt = writer.publish(
        staged, input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")]
    )
    return writer, receipt


def _query(**overrides) -> T1Query:
    base = dict(
        generation_id="gen-1",
        sensor_family=SensorFamily.MECHANICAL_POSITIONING,
        require_lineage_verified=True,
    )
    base.update(overrides)
    return T1Query(**base)


# ---------------------------------------------------------------------------
# The happy path, with an explicit projection
# ---------------------------------------------------------------------------


def test_a_published_row_is_returned_with_its_source_revision(wave2) -> None:
    row = _row(wave2)
    writer, _ = _publish(wave2, [row])
    result = query_t1(_query(), generations=writer)
    assert result.refusals == ()
    assert result.row_count == 1
    assert result.record_ids() == (row.t1_record_id,)
    assert result.rows[0].revision_id == "rev-1"
    assert result.source_revision_mode == "ERROR_ON_AMBIGUITY"


def test_an_authorized_field_projects_its_recorded_value(wave2) -> None:
    row = _row(wave2)
    writer, _ = _publish(wave2, [row])
    result = query_t1(
        _query(requested_fields=("provider", "positioning_metric_type")),
        generations=writer,
    )
    assert result.rows[0].projection == {
        "provider": "BINANCE_USDM",
        "positioning_metric_type": "ACCOUNT_LONG_SHORT_RATIO",
    }


def test_an_unauthorized_field_is_refused(wave2) -> None:
    row = _row(wave2)
    writer, _ = _publish(wave2, [row])
    result = query_t1(
        _query(requested_fields=("positioning_usd_notional",)), generations=writer
    )
    assert result.refusals == (QueryRefusal.UNAUTHORIZED_SEMANTIC_FIELD,)
    assert result.row_count == 0


# ---------------------------------------------------------------------------
# Generation scope
# ---------------------------------------------------------------------------


def test_an_unpublished_generation_is_refused(wave2) -> None:
    writer = _writer(wave2)
    result = query_t1(_query(generation_id="gen-absent"), generations=writer)
    assert result.refusals == (QueryRefusal.GENERATION_NOT_PUBLISHED,)
    assert result.row_count == 0


def test_a_corrupted_generation_is_refused(wave2) -> None:
    row = _row(wave2)
    writer, receipt = _publish(wave2, [row])
    record = writer.read(receipt.generation_id)
    checksum = record.partitions[0].checksum
    target = next(
        path
        for path in writer.store.root.rglob("*")
        if path.is_file() and checksum in path.name
    )
    target.write_bytes(b'{"tampered":true}\n')
    result = query_t1(_query(), generations=writer)
    assert result.refusals == (QueryRefusal.GENERATION_UNVERIFIED,)


def test_a_family_without_a_partition_is_refused(wave2) -> None:
    row = _row(wave2)
    writer, _ = _publish(wave2, [row])
    result = query_t1(
        _query(sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST),
        generations=writer,
    )
    assert result.refusals == (QueryRefusal.NO_PARTITION_FOR_FAMILY,)
    assert result.row_count == 0


# ---------------------------------------------------------------------------
# No substitution of provider, venue or scope
# ---------------------------------------------------------------------------


def test_a_provider_filter_selects_only_that_provider(wave2) -> None:
    binance = _row(wave2)
    other = _row(
        wave2,
        chain_kwargs={
            "acquisition_ref": "acq-coin",
            "projection_ref": "proj-coin",
            "provider": "COINALYZE",
        },
        provider="COINALYZE",
        native_event_id="POS-2",
    )
    writer, _ = _publish(wave2, [binance, other])
    result = query_t1(_query(providers=("BINANCE_USDM",)), generations=writer)
    assert result.record_ids() == (binance.t1_record_id,)


def test_a_venue_filter_does_not_return_another_venue(wave2) -> None:
    binance = _row(wave2)
    bybit = _row(
        wave2,
        chain_kwargs={
            "acquisition_ref": "acq-bybit",
            "projection_ref": "proj-bybit",
            "venue": "BYBIT",
        },
        venue="BYBIT",
        native_event_id="POS-3",
    )
    writer, _ = _publish(wave2, [binance, bybit])
    result = query_t1(_query(venues=("BYBIT",)), generations=writer)
    assert result.record_ids() == (bybit.t1_record_id,)


def test_an_unobserved_scope_is_a_typed_absence_not_a_zero(wave2) -> None:
    row = _row(wave2)
    writer, _ = _publish(wave2, [row])
    result = query_t1(_query(providers=("DERIBIT",)), generations=writer)
    assert result.row_count == 0
    assert result.refusals == ()
    absence = result.absence_for(provider="DERIBIT", venue="BINANCE")
    assert absence.reason == "SCOPE_NOT_OBSERVED"


# ---------------------------------------------------------------------------
# Point-in-time visibility
# ---------------------------------------------------------------------------


def _two_revisions(wave2):
    original = _row(wave2)
    corrected = _restamp(
        _available(original, _AFTER),
        source_revision_id="rev-2",
    )
    assert corrected.source_revision_id == "rev-2"
    assert corrected.t1_record_id != original.t1_record_id
    return original, corrected


def test_as_known_then_before_the_correction_returns_the_original(wave2) -> None:
    original, corrected = _two_revisions(wave2)
    writer, _ = _publish(wave2, [original, corrected])
    result = query_t1(
        _query(
            revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
            knowledge_cutoff=_AT,
        ),
        generations=writer,
    )
    assert result.record_ids() == (original.t1_record_id,)
    # The correction is reported as withheld, not silently dropped.
    assert result.deferred_record_ids == (corrected.t1_record_id,)
    assert result.refusals == ()


def test_as_known_then_after_the_correction_returns_the_correction(wave2) -> None:
    original, corrected = _two_revisions(wave2)
    writer, _ = _publish(wave2, [original, corrected])
    result = query_t1(
        _query(
            revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
            knowledge_cutoff=_AFTER,
        ),
        generations=writer,
    )
    assert result.record_ids() == (corrected.t1_record_id,)


def test_latest_verified_never_leaks_a_future_revision(wave2) -> None:
    original, corrected = _two_revisions(wave2)
    writer, _ = _publish(wave2, [original, corrected])
    result = query_t1(
        _query(
            revision_mode=QueryRevisionMode.LATEST_VERIFIED,
            knowledge_cutoff=_AT,
        ),
        generations=writer,
    )
    assert result.record_ids() == (original.t1_record_id,)


def test_latest_verified_without_a_cutoff_takes_the_newest_revision(wave2) -> None:
    original, corrected = _two_revisions(wave2)
    writer, _ = _publish(wave2, [original, corrected])
    result = query_t1(
        _query(revision_mode=QueryRevisionMode.LATEST_VERIFIED), generations=writer
    )
    assert result.record_ids() == (corrected.t1_record_id,)


def test_error_on_ambiguity_refuses_two_visible_revisions(wave2) -> None:
    original, corrected = _two_revisions(wave2)
    writer, _ = _publish(wave2, [original, corrected])
    result = query_t1(_query(), generations=writer)
    assert result.refusals == (QueryRefusal.AMBIGUOUS_REVISION,)
    assert result.row_count == 0


def test_as_known_then_requires_a_cutoff() -> None:
    with pytest.raises(ValidationError, match="knowledge_cutoff"):
        T1Query(
            generation_id="gen-1",
            sensor_family=SensorFamily.MECHANICAL_POSITIONING,
            revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
        )


def test_a_row_without_market_availability_cannot_enter_a_cutoff_query(wave2) -> None:
    row = _row(wave2)
    timeless = row.model_copy(
        update={"time": row.time.model_copy(update={"market_available_at": None})}
    )
    writer, _ = _publish(wave2, [timeless])
    result = query_t1(
        _query(
            revision_mode=QueryRevisionMode.AS_KNOWN_THEN, knowledge_cutoff=_AFTER
        ),
        generations=writer,
    )
    assert result.row_count == 0
    # W2-F3: the scope produced a row, so its exclusion is a RECORD fact and
    # the scope itself is never reported absent.
    assert result.absences == ()
    assert result.exclusion_for(
        reason="TIME_BLOCKED", provider="BINANCE_USDM", venue="BINANCE"
    ).contains_future_records is False


def test_a_stale_row_is_excluded_by_the_freshness_bound(wave2) -> None:
    row = _available(_row(wave2), _BEFORE)
    writer, _ = _publish(wave2, [row])
    result = query_t1(
        _query(
            revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
            knowledge_cutoff=_AFTER,
            freshness_bound_seconds=3600,
        ),
        generations=writer,
    )
    assert result.row_count == 0
    assert result.absences == ()
    assert result.exclusion_for(
        reason="STALE_OBSERVATION", provider="BINANCE_USDM", venue="BINANCE"
    ).record_count == 1


# ---------------------------------------------------------------------------
# Quality, coverage and lineage minimums
# ---------------------------------------------------------------------------


def _native_only(row: T1PositioningRecord, *flags) -> T1PositioningRecord:
    quality_flags = (NormalizationQualityFlag.LINEAGE_COMPLETE, *flags)
    ordered = tuple(
        flag
        for flag in NormalizationQualityFlag
        if flag in set(quality_flags)
    )
    return row.model_copy(
        update={
            "normalization_status": NormalizationStatus.NATIVE_ONLY,
            "quality_flags": ordered,
        }
    )


def test_native_only_rows_are_excluded_on_request(wave2) -> None:
    row = _row(wave2)
    native = _native_only(row)
    writer, _ = _publish(wave2, [native])
    # W2-O5: native-only is opt-in.  The default is now fail-closed, so the
    # returning query must ask for it explicitly.
    assert query_t1(_query(), generations=writer).row_count == 0
    included = query_t1(_query(include_native_only=True), generations=writer)
    assert included.row_count == 1
    excluded = query_t1(_query(include_native_only=False), generations=writer)
    assert excluded.row_count == 0
    assert excluded.absences == ()
    assert excluded.exclusion_for(
        reason="NATIVE_ONLY_EXCLUDED", provider="BINANCE_USDM", venue="BINANCE"
    ).record_count == 1


def test_a_blocking_flag_fails_the_default_quality_minimum(wave2) -> None:
    row = _row(wave2)
    blocked = _native_only(row, NormalizationQualityFlag.SEMANTICS_UNVERIFIED)
    writer, _ = _publish(wave2, [blocked])
    # The fixture is also native-only.  W2-O5 makes that opt-in, so both queries
    # ask for it: this test measures the QUALITY minimum, not the status filter.
    strict = query_t1(
        _query(
            minimum_quality=QualityMinimum.NO_BLOCKING_FLAGS,
            include_native_only=True,
        ),
        generations=writer,
    )
    assert strict.row_count == 0
    assert strict.absences == ()
    assert strict.exclusion_for(
        reason="QUALITY_BELOW_MINIMUM", provider="BINANCE_USDM", venue="BINANCE"
    ).record_count == 1
    permissive = query_t1(
        _query(
            minimum_quality=QualityMinimum.ANY_RECORDED,
            include_native_only=True,
        ),
        generations=writer,
    )
    assert permissive.row_count == 1


def test_a_verified_core_rows_are_required_by_the_strictest_minimum(wave2) -> None:
    row = _row(wave2)
    writer, _ = _publish(wave2, [row])
    strict = query_t1(
        _query(minimum_quality=QualityMinimum.VERIFIED_CORE), generations=writer
    )
    # coverage/source integrity are VERIFIED in the fixture; identity is not.
    assert strict.row_count == 1


def test_incomplete_coverage_is_excluded(wave2) -> None:
    row = _row(wave2, source_coverage_state=CoverageState.KNOWN_GAP)
    writer, _ = _publish(wave2, [row])
    result = query_t1(
        _query(coverage_requirement=CoverageRequirement.COMPLETE_SOURCE_BOUNDARY),
        generations=writer,
    )
    assert result.row_count == 0
    assert result.absences == ()
    assert result.exclusion_for(
        reason="COVERAGE_BELOW_MINIMUM", provider="BINANCE_USDM", venue="BINANCE"
    ).record_count == 1


def test_unverified_lineage_is_excluded(wave2) -> None:
    row = _row(wave2)
    broken = row.model_copy(
        update={
            "lineage_state": LineageState.LINEAGE_PARTIAL,
            "quality_flags": (
                NormalizationQualityFlag.LINEAGE_PARTIAL,
            ),
        }
    )
    writer, _ = _publish(wave2, [broken])
    result = query_t1(_query(require_lineage_verified=True), generations=writer)
    assert result.row_count == 0
    assert result.absences == ()
    assert result.exclusion_for(
        reason="LINEAGE_NOT_VERIFIED", provider="BINANCE_USDM", venue="BINANCE"
    ).record_count == 1


# ---------------------------------------------------------------------------
# Supersession and the deferred replay binding
# ---------------------------------------------------------------------------


def test_a_supersession_pair_is_refused_not_double_counted(wave2) -> None:
    original = _row(wave2)
    # A corrected event that carries its own identifier AND claims supersession:
    # the two rows land in different identity groups, so revision selection
    # cannot merge them -- the supersedes link is the only signal.
    successor = _restamp(
        _available(original, _AFTER),
        source_revision_id="rev-2",
        native_event_id="POS-9",
        supersedes_t1_record_id=original.t1_record_id,
    )
    writer, _ = _publish(wave2, [original, successor])
    result = query_t1(
        _query(
            revision_mode=QueryRevisionMode.LATEST_VERIFIED, knowledge_cutoff=_AFTER
        ),
        generations=writer,
    )
    assert QueryRefusal.SUPERSESSION_DOUBLE_COUNT in result.refusals


def test_replay_eligibility_cannot_be_granted_while_the_binding_is_deferred(
    wave2,
) -> None:
    row = _row(wave2)
    writer, _ = _publish(wave2, [row])
    result = query_t1(
        _query(require_replay_eligibility=True), generations=writer
    )
    assert result.refusals == (QueryRefusal.REPLAY_BINDING_UNRESOLVED,)
    assert result.integration_state == "INTEGRATION_REQUIRED"
    assert result.row_count == 0
    assert result.absences == ()
    assert result.exclusion_for(
        reason="REPLAY_BINDING_UNRESOLVED",
        provider="BINANCE_USDM",
        venue="BINANCE",
    ).record_count == 1


def test_the_binding_flag_is_still_false() -> None:
    from crypto_sensor_fabric.normalization.consumer import policy

    assert policy.REPLAY_RECORD_BINDING_ESTABLISHED is False


# ---------------------------------------------------------------------------
# Boundary hygiene
# ---------------------------------------------------------------------------


def test_the_query_needs_a_verified_generation_to_read_rows(wave2) -> None:
    row = _row(wave2)
    writer = _writer(wave2)
    staged = stage_generation(descriptor=wave2.generation(), records=[row])
    with pytest.raises(GenerationPublicationError):
        writer.publish(staged)  # no input manifest supplied
    result = query_t1(_query(), generations=writer)
    assert result.refusals == (QueryRefusal.GENERATION_NOT_PUBLISHED,)


def test_the_query_reads_the_partition_it_reports(wave2) -> None:
    row = _row(wave2)
    writer, _ = _publish(wave2, [row])
    result = query_t1(_query(), generations=writer)
    assert result.partitions_examined == 1
    assert result.rows_examined == 1
    assert result.generation_digest is not None


def test_a_row_from_another_family_in_the_partition_is_corruption(wave2) -> None:
    row = _row(wave2)
    foreign = row.model_copy(update={"sensor_family": SensorFamily.MECHANICAL_BASIS})
    writer, receipt = _publish(wave2, [row])
    record = writer.read(receipt.generation_id)
    checksum = record.partitions[0].checksum
    target = next(
        path
        for path in writer.store.root.rglob("*")
        if path.is_file() and checksum in path.name
    )
    target.write_bytes(foreign.canonical_json() + b"\n")
    result = query_t1(_query(), generations=writer)
    assert QueryRefusal.GENERATION_UNVERIFIED in result.refusals
