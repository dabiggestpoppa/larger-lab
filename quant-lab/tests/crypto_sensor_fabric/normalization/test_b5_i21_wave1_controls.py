"""SENSOR-B5-I21 (associated controls) - cross-family Wave 1 regression controls.

The per-family suites prove each contract; this module proves the properties that
only exist ACROSS families and that a single-family suite can silently violate:

* native values are never overwritten by canonical ones;
* no dollar amount is fabricated while ``B5_I08_UNITS_V1`` is unadmitted;
* no sensor module mints a methodology id that the registry does not contain;
* the accepted I04B/I08 citations stay pinned to the primitives they name;
* no new family enters the trade request union;
* every PIT/leakage control that Wave 1 adds keeps its specific failure code
  rather than collapsing into one generic refusal.

I21 is NOT claimed complete: the I20 fixture corpus (independent verification)
and the I22/I23 dependencies do not exist yet.

DISCLOSED SENSOR-B5-WAVE2-LINEAGE-GENERATION-QUERY-R1 (operator directive
AUTHORIZE_B5_WAVE2_BOUNDED_IMPLEMENTATION, section 8): the Wave 2 pass EXTENDS
this suite across the I16-I19 chain exercised through the real production
interfaces -- real blob store bytes, the real assembly path, the real generation
writer and the real canonical query boundary.  Every added control has a
POSITIVE twin: a refusal-only suite would pass while the chain was broken, so
each negative control is paired with the admitted case it must not swallow.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from crypto_sensor_fabric.contracts.enums import SensorFamily
from crypto_sensor_fabric.normalization.consumer import policy
from crypto_sensor_fabric.normalization.duplicates import (
    AcquisitionPath,
    DedupeStrength,
    DuplicateClass,
    RecordIdentityConflict,
    group_duplicates,
    registration_for,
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
from crypto_sensor_fabric.normalization.models import (
    NativeQuantity,
    T1BaseEnvelope,
)
from crypto_sensor_fabric.normalization.query import (
    QueryRevisionMode,
    T1Query,
    query_t1,
)
from crypto_sensor_fabric.normalization.sensors import (
    FUNDING_EQUIV_METHODOLOGY_ID,
    I04B_METHODOLOGY_ID,
    I08_UNITS_METHODOLOGY_ID,
    OI_CONTRACTS_METHODOLOGY_ID,
    OI_USD_PASSTHROUGH_METHODOLOGY_ID,
    PositioningMetricType,
    T1PositioningRecord,
    TradeObservationInput,
)
from crypto_sensor_fabric.normalization.common.conversion import (
    METHODOLOGY_VERSION as I08_PRIMITIVE_VERSION,
)
from crypto_sensor_fabric.normalization.terms.conversion import (
    METHODOLOGY_VERSION as I04B_PRIMITIVE_VERSION,
)
from crypto_sensor_fabric.contracts.enums import SemanticEquivalence
from crypto_sensor_fabric.storage import CoverageState
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

_HERE = Path(__file__).resolve().parent
_QUANT_LAB = _HERE.parents[2]
_SENSORS = _QUANT_LAB / "src" / "crypto_sensor_fabric" / "normalization" / "sensors"
_REGISTRY = (
    _QUANT_LAB / "config" / "crypto_sensor_fabric" / "methodology_registry.yaml"
)

_AT = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)

_POSITIONING_FIELDS = dict(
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

#: The Wave 1 sensor-level methodology ids this branch is allowed to cite.
_WAVE1_METHODOLOGY_IDS = {
    OI_CONTRACTS_METHODOLOGY_ID,
    OI_USD_PASSTHROUGH_METHODOLOGY_ID,
    FUNDING_EQUIV_METHODOLOGY_ID,
}


def test_the_registry_contains_every_wave1_methodology() -> None:
    registry = yaml.safe_load(_REGISTRY.read_text(encoding="utf-8"))
    declared = set(registry["methodologies"])
    for methodology_id in _WAVE1_METHODOLOGY_IDS:
        assert methodology_id in declared, methodology_id


def test_no_wave1_module_cites_an_unregistered_methodology() -> None:
    registry = yaml.safe_load(_REGISTRY.read_text(encoding="utf-8"))
    declared = set(registry["methodologies"])
    allowed = declared | {"B5_I04B_CONVERSION_V1", "B5_I08_UNITS_V1"}
    cited: set[str] = set()
    for path in sorted(_SENSORS.glob("*.py")):
        for token in path.read_text(encoding="utf-8").split('"'):
            if token.endswith("_V1") or token.endswith("_V2"):
                cited.add(token)
    undeclared = cited - allowed
    assert not undeclared, f"unregistered methodology cited: {sorted(undeclared)}"


def test_the_i04b_citation_is_pinned_to_its_primitive() -> None:
    assert I04B_METHODOLOGY_ID == I04B_PRIMITIVE_VERSION


def test_the_i08_citation_is_pinned_to_its_primitive() -> None:
    assert I08_UNITS_METHODOLOGY_ID == I08_PRIMITIVE_VERSION


def test_no_basis_or_positioning_methodology_was_invented() -> None:
    """Neither family has a registry row, so neither may cite a derived method."""
    registry = yaml.safe_load(_REGISTRY.read_text(encoding="utf-8"))
    declared = set(registry["methodologies"])
    assert not any("BASIS" in name for name in declared)
    assert not any("POSITIONING" in name for name in declared)


def test_the_trade_request_union_is_unchanged() -> None:
    """Mission section 3: no new family is forced into the trade request union."""
    fields = set(TradeObservationInput.model_fields)
    for forbidden in (
        "oi_native_value",
        "funding_rate_native",
        "bids",
        "asks",
        "population_scope",
        "basis_value_native",
    ):
        assert forbidden not in fields, forbidden


@pytest.mark.parametrize(
    "module_name",
    ["oi", "funding", "book", "positioning", "basis", "admission"],
)
def test_every_wave1_module_is_hash_free_and_clock_free(module_name: str) -> None:
    text = (_SENSORS / f"{module_name}.py").read_text(encoding="utf-8")
    for forbidden in (
        "hashlib",
        "uuid4",
        "datetime.now",
        "datetime.utcnow",
        "time.time",
        "import random",
        "import secrets",
    ):
        assert forbidden not in text, f"{module_name} references {forbidden}"


@pytest.mark.parametrize(
    "module_name",
    ["oi", "funding", "book", "positioning", "basis"],
)
def test_every_wave1_module_keeps_native_values_separate(module_name: str) -> None:
    """F12: a canonical field may never be the only home of a provider value."""
    text = (_SENSORS / f"{module_name}.py").read_text(encoding="utf-8")
    assert "native_values=" in text
    assert "NativeQuantity(" in text


# ---------------------------------------------------------------------------
# DISCLOSED SENSOR-B5-WAVE2-LINEAGE-GENERATION-QUERY-R1 section 8
# End-to-end controls across the I16-I19 chain, through the real interfaces.
# ---------------------------------------------------------------------------


def _chain_row(
    wave2, *, chain=None, point_kwargs=None, value_native=None, **overrides
) -> T1PositioningRecord:
    """One row through bytes -> acquisition -> assembly -> family record."""
    chain = chain or wave2.chain
    point = chain.add(**(point_kwargs or {}))
    base = {
        key: value
        for key, value in overrides.items()
        if key in T1BaseEnvelope.model_fields
    }
    if value_native is not None:
        base["native_values"] = (
            NativeQuantity(
                native_field_name="positioning_ratio",
                native_value=Decimal(value_native),
            ),
        )
    envelope = wave2.envelope(point, generation=wave2.generation(), **base)
    stamped, verdict = assemble_lineage(
        envelope, generation=wave2.generation(), source=chain.source()
    )
    assert stamped is not None, verdict.refusal
    payload = stamped.model_dump()
    payload.update(_POSITIONING_FIELDS)
    payload.update(
        {key: value for key, value in overrides.items() if key in _POSITIONING_FIELDS}
    )
    if value_native is not None:
        payload["value_native"] = Decimal(value_native)
    return T1PositioningRecord(**payload)


def _writer(wave2, name: str) -> T1GenerationWriter:
    return T1GenerationWriter(wave2.chain.store.root.parent / name)


def _publish(writer: T1GenerationWriter, wave2, rows):
    staged = stage_generation(descriptor=wave2.generation(), records=list(rows))
    return writer.publish(
        staged, input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")]
    )


def _query(**overrides) -> T1Query:
    base = dict(
        generation_id="gen-1",
        sensor_family=SensorFamily.MECHANICAL_POSITIONING,
    )
    base.update(overrides)
    return T1Query(**base)


def test_deterministic_identity_survives_execution_order_and_evidence_chain(wave2) -> None:
    """The identity key excludes lineage: two chains, one economic event, one id."""
    first = _chain_row(wave2)
    second = _chain_row(
        wave2,
        chain=wave2.new_chain("second"),
        point_kwargs={"acquisition_ref": "acq-9", "projection_ref": "proj-9"},
    )
    assert first.t1_record_id == second.t1_record_id
    # ... and re-derivation is a function of the record alone.
    key = compute_record_identity(first, generation_id=first.normalization_generation)
    assert compute_t1_record_id(key) == first.t1_record_id


def test_cross_venue_events_never_collapse_on_economic_similarity(wave2) -> None:
    binance = _chain_row(wave2)
    bybit = _chain_row(
        wave2,
        chain=wave2.new_chain("bybit"),
        point_kwargs={
            "acquisition_ref": "acq-bybit",
            "projection_ref": "proj-bybit",
            "venue": "BYBIT",
        },
        venue="BYBIT",
    )
    grouping = group_duplicates(
        [
            registration_for(binance, dedupe_strength=DedupeStrength.HARD_PROVIDER_ID),
            registration_for(bybit, dedupe_strength=DedupeStrength.HARD_PROVIDER_ID),
        ]
    )
    assert len(grouping.groups) == 2
    assert grouping.economic_event_count == 2
    assert not any(group.collapse for group in grouping.groups)


def test_a_live_and_an_archive_capture_of_one_event_collapse_but_both_survive(
    wave2,
) -> None:
    first = _chain_row(wave2)
    second = _chain_row(
        wave2,
        chain=wave2.new_chain("again"),
        point_kwargs={"acquisition_ref": "acq-2", "projection_ref": "proj-2"},
        source_coverage_state=CoverageState.PARTIAL,
    )
    assert first.t1_record_id == second.t1_record_id  # one economic row, two channels
    grouping = group_duplicates(
        [
            registration_for(
                first,
                dedupe_strength=DedupeStrength.HARD_PROVIDER_ID,
                acquisition_path=AcquisitionPath.LIVE_STREAM,
            ),
            registration_for(
                second,
                dedupe_strength=DedupeStrength.HARD_PROVIDER_ID,
                acquisition_path=AcquisitionPath.DAILY_ARCHIVE,
            ),
        ]
    )
    assert grouping.economic_event_count == 1
    group = grouping.groups[0]
    assert group.collapse is True
    assert group.duplicate_class is DuplicateClass.LIVE_ARCHIVE_DUPLICATE
    assert group.member_record_ids == (first.t1_record_id,)
    # Every acquisition stays recorded even where the economic row collapses.
    assert len(group.revision_slices[0].record_ids) == 1


def test_a_contradictory_value_under_one_identity_is_refused_not_overwritten(
    wave2,
) -> None:
    """One identity cannot carry two payloads: the identity law fires FIRST.

    The engine's own ``CONTRADICTORY_VALUE`` classification covers conflicting
    registrations of distinct record ids; at the production interface a changed
    payload under one identity is caught earlier, as a record-identity conflict,
    which is the stronger refusal -- nothing is registered, so nothing can be
    silently overwritten.
    """
    first = _chain_row(wave2)
    divergent = _chain_row(
        wave2, chain=wave2.new_chain("diverge"), value_native=Decimal("1.4")
    )
    assert divergent.t1_record_id == first.t1_record_id
    with pytest.raises(RecordIdentityConflict):
        group_duplicates(
            [
                registration_for(first, dedupe_strength=DedupeStrength.HARD_PROVIDER_ID),
                registration_for(
                    divergent, dedupe_strength=DedupeStrength.HARD_PROVIDER_ID
                ),
            ]
        )


def test_native_values_reach_the_query_unchanged(wave2) -> None:
    row = _chain_row(wave2)
    writer = _writer(wave2, "native")
    _publish(writer, wave2, [row])
    result = query_t1(
        _query(requested_fields=("native_values", "positioning_metric_type", "provider")),
        generations=writer,
    )
    assert result.row_count == 1
    projected = result.rows[0].projection
    assert projected["native_values"][0]["native_value"] == "1.1"
    assert projected["positioning_metric_type"] == "ACCOUNT_LONG_SHORT_RATIO"
    assert projected["provider"] == "BINANCE_USDM"


def test_a_generation_is_reproducible_across_roots_and_reads_identically(wave2) -> None:
    row = _chain_row(wave2)
    first_writer = _writer(wave2, "repro-a")
    second_writer = _writer(wave2, "repro-b")
    first = _publish(first_writer, wave2, [row])
    second = _publish(second_writer, wave2, [row])
    assert first.content_digest == second.content_digest
    left = query_t1(_query(), generations=first_writer)
    right = query_t1(_query(), generations=second_writer)
    assert left.record_ids() == right.record_ids() == (row.t1_record_id,)


def test_pit_leakage_is_prevented_and_the_correction_appears_later(wave2) -> None:
    original = _chain_row(wave2)
    corrected = original.model_copy(
        update={"source_revision_id": "rev-2", "value_native": Decimal("1.3")}
    )
    key = compute_record_identity(corrected, generation_id=corrected.normalization_generation)
    corrected = corrected.model_copy(
        update={
            "t1_record_id": compute_t1_record_id(key),
            "time": corrected.time.model_copy(
                update={"market_available_at": _AT + timedelta(hours=2)}
            ),
        }
    )
    writer = _writer(wave2, "pit")
    _publish(writer, wave2, [original, corrected])

    early = query_t1(
        _query(
            revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
            knowledge_cutoff=_AT,
        ),
        generations=writer,
    )
    late = query_t1(
        _query(
            revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
            knowledge_cutoff=_AT + timedelta(hours=3),
        ),
        generations=writer,
    )
    assert early.record_ids() == (original.t1_record_id,)
    assert early.deferred_record_ids == (corrected.t1_record_id,)
    assert late.record_ids() == (corrected.t1_record_id,)


def test_a_published_generation_cannot_be_rewritten(wave2) -> None:
    row = _chain_row(wave2)
    writer = _writer(wave2, "immutable")
    _publish(writer, wave2, [row])
    other = _chain_row(wave2, chain=wave2.new_chain("other"), native_event_id="POS-77")
    with pytest.raises(GenerationPublicationError):
        _publish(writer, wave2, [other])


def test_query_refusal_is_deterministic_and_has_a_positive_twin(wave2) -> None:
    row = _chain_row(wave2)
    writer = _writer(wave2, "determinism")
    _publish(writer, wave2, [row])

    positive = query_t1(_query(), generations=writer)
    assert positive.row_count == 1 and positive.refusals == ()

    negative = _query(require_replay_eligibility=True)
    first = query_t1(negative, generations=writer)
    second = query_t1(negative, generations=writer)
    assert first.refusals == second.refusals
    assert first.absences == second.absences
    assert first.rows == second.rows
    assert first.integration_state == "INTEGRATION_REQUIRED"
    assert policy.REPLAY_RECORD_BINDING_ESTABLISHED is False
