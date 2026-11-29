"""Wave 3 observation corrections and end-to-end (I21) chain controls.

Two informational findings from the independent audit are material at the point
of use and are corrected here rather than recorded as acceptable:

* **W2-O3** - ``DUPLICATE_CANDIDATE`` is not in the ratified blocking set, so a
  soft-fingerprint candidate was returned by the strict research default.  I17
  refuses to collapse it; the query now refuses to present it as a confirmed row.
* **W2-O5** - ``include_native_only`` defaulted to ``True``, so a row asserting no
  canonical value was returned by default.  The default is now fail-closed.

The remaining observations are limitations, not repairs: O2 (equal knowledge
times are ordered deterministically, not temporally), O4 (``CUTOFF_REQUIRED`` is
declared but the model refuses first), O6 (``LINEAGE_GATE`` cannot close while the
replay binding is deferred).  They are recorded in the Wave 3 evidence, not
turned into six repair projects.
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
    LineageState,
    NormalizationQualityFlag,
    NormalizationStatus,
    QualityDimensionState,
    TimestampPrecision,
)
from crypto_sensor_fabric.normalization.generation import (
    GenerationPublicationError,
    GenerationRefusal,
    T1GenerationWriter,
    stage_generation,
)
from crypto_sensor_fabric.normalization.lineage import assemble_lineage
from crypto_sensor_fabric.normalization.models import (
    ObservationTimeEnvelope,
    T1Quality,
)
from crypto_sensor_fabric.normalization.query import (
    QualityMinimum,
    QueryRevisionMode,
    T1Query,
    query_t1,
)
from crypto_sensor_fabric.normalization.sensors import (
    PositioningMetricType,
    T1PositioningRecord,
)
from crypto_sensor_fabric.storage import CoverageState

_AT = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)
_CUTOFF = datetime(2026, 3, 1, 13, 0, tzinfo=timezone.utc)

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
    status: NormalizationStatus = NormalizationStatus.NORMALIZED,
    flags: tuple[NormalizationQualityFlag, ...] = (
        NormalizationQualityFlag.LINEAGE_COMPLETE,
    ),
    generation=None,
) -> T1PositioningRecord:
    generation = generation or wave2.generation()
    point = wave2.chain.add(
        acquisition_ref=f"acq-{tag}", projection_ref=f"proj-{tag}"
    )
    envelope = wave2.envelope(
        point,
        generation=generation,
        native_event_id=f"EV-{tag}",
        normalization_status=status,
        quality_flags=flags,
        time=ObservationTimeEnvelope(
            source_event_at=_AT,
            observed_at=_AT,
            market_available_at=_AT,
            availability_basis=AvailabilityBasis.REALTIME_PUBLIC_SNAPSHOT,
            source_precision=TimestampPrecision.SECOND,
        ),
        quality=_quality(),
    )
    stamped, verdict = assemble_lineage(
        envelope, generation=generation, source=wave2.chain.source()
    )
    assert stamped is not None, verdict.refusal
    payload = stamped.model_dump()
    payload.update(_POSITIONING)
    return T1PositioningRecord(**payload)


def _writer(wave2, name: str = "obs") -> T1GenerationWriter:
    return T1GenerationWriter(wave2.chain.store.root.parent / name)


def _publish(wave2, rows, *, generation=None, corrections_of=None, writer=None):
    writer = writer or _writer(wave2)
    staged = stage_generation(
        descriptor=generation or wave2.generation(),
        records=list(rows),
        corrections_of=corrections_of,
    )
    receipt = writer.publish(
        staged,
        input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")],
    )
    return writer, receipt


def _query(**overrides) -> T1Query:
    base = dict(
        generation_id="gen-1",
        sensor_family=SensorFamily.MECHANICAL_POSITIONING,
        revision_mode=QueryRevisionMode.LATEST_VERIFIED,
        knowledge_cutoff=_CUTOFF,
    )
    base.update(overrides)
    return T1Query(**base)


# ---------------------------------------------------------------------------
# W2-O3 - a duplicate candidate is not a confirmed row
# ---------------------------------------------------------------------------


def test_o3_a_duplicate_candidate_is_excluded_by_the_strict_default(wave2) -> None:
    row = _row(
        wave2,
        "dup",
        flags=(
            NormalizationQualityFlag.DUPLICATE_CANDIDATE,
            NormalizationQualityFlag.LINEAGE_COMPLETE,
        ),
    )
    writer, _ = _publish(wave2, [row])
    strict = query_t1(_query(), generations=writer)
    assert strict.row_count == 0
    assert strict.absences == ()
    assert strict.exclusion_for(
        reason="QUALITY_BELOW_MINIMUM", provider="BINANCE_USDM", venue="BINANCE"
    ).record_count == 1

    relaxed = query_t1(
        _query(minimum_quality=QualityMinimum.ANY_RECORDED), generations=writer
    )
    assert relaxed.record_ids() == (row.t1_record_id,)


# ---------------------------------------------------------------------------
# W2-O5 - native-only is opt-in, never the default
# ---------------------------------------------------------------------------


def test_o5_a_native_only_row_is_not_returned_by_default(wave2) -> None:
    row = _row(wave2, "native", status=NormalizationStatus.NATIVE_ONLY)
    writer, _ = _publish(wave2, [row])
    default = query_t1(_query(), generations=writer)
    assert default.row_count == 0
    assert default.absences == ()
    assert default.exclusion_for(
        reason="NATIVE_ONLY_EXCLUDED", provider="BINANCE_USDM", venue="BINANCE"
    ).record_count == 1

    explicit = query_t1(_query(include_native_only=True), generations=writer)
    assert explicit.record_ids() == (row.t1_record_id,)


# ---------------------------------------------------------------------------
# I21 end-to-end: additive correction, no borrowing, no foreign generation
# ---------------------------------------------------------------------------


def test_e_a_corrected_generation_is_queryable_under_its_own_id(wave2) -> None:
    original = _row(wave2, "orig")
    first, first_receipt = _publish(wave2, [original])

    corrected_descriptor = wave2.generation(generation_id="gen-2")
    corrected = _row(wave2, "fixed", generation=corrected_descriptor)
    second, second_receipt = _publish(
        wave2,
        [corrected],
        generation=corrected_descriptor,
        corrections_of="gen-1",
    )

    assert second_receipt.corrections_of == "gen-1"
    assert second.verify("gen-1").verified
    assert second.verify("gen-2").verified

    original_query = query_t1(_query(), generations=second)
    assert original_query.record_ids() == (original.t1_record_id,)
    corrected_query = query_t1(_query(generation_id="gen-2"), generations=second)
    assert corrected_query.record_ids() == (corrected.t1_record_id,)
    assert original.t1_record_id not in corrected_query.record_ids()


def test_e_a_foreign_generation_row_cannot_enter_a_generation(wave2) -> None:
    original = _row(wave2, "foreign")
    other = wave2.generation(generation_id="gen-2")
    with pytest.raises(GenerationPublicationError) as raised:
        stage_generation(descriptor=other, records=[original])
    assert raised.value.refusal is GenerationRefusal.RECORD_GENERATION_MISMATCH


def test_e_a_removed_scope_is_typed_and_never_a_zero(wave2) -> None:
    row = _row(wave2, "scope")
    writer, _ = _publish(wave2, [row])
    result = query_t1(
        _query(venues=("DERIBIT",), providers=("BINANCE_USDM",)), generations=writer
    )
    assert result.row_count == 0
    absence = result.absence_for(provider="BINANCE_USDM", venue="DERIBIT")
    assert absence.reason == "SCOPE_NOT_OBSERVED"
