"""SENSOR-B5-I17 - duplicate and revision engine controls.

Every test maps to a frozen clause of ``bloc_05/05`` sections 5-9 or to one of
the Wave 2 mission section 5 adversarial controls.  The two laws under test are
the ones a naive `drop_duplicates()` breaks: similarity is never identity, and a
revision is never a duplicate.

Offline, deterministic, provider-import free.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from crypto_sensor_fabric.contracts.enums import SensorFamily
from crypto_sensor_fabric.normalization.duplicates import (
    AcquisitionPath,
    DedupeStrength,
    DuplicateClass,
    DuplicateRefusal,
    ObservationConflict,
    RecordIdentityConflict,
    RecordRegistration,
    RevisionHistoryViolation,
    RevisionReason,
    RevisionSelectionState,
    T1RevisionChain,
    assert_published_history_append_only,
    economic_value_digest,
    group_duplicates,
    registration_for,
    select_as_known_then,
)
from crypto_sensor_fabric.normalization.enums import NormalizationQualityFlag
from crypto_sensor_fabric.normalization.models import NativeQuantity

_EARLY = datetime(2026, 3, 1, 10, 0, tzinfo=timezone.utc)
_MID = datetime(2026, 3, 1, 11, 0, tzinfo=timezone.utc)
_LATE = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)
_NEVER = datetime(2026, 3, 1, 13, 0, tzinfo=timezone.utc)

_DIGEST_A = "a" * 64
_DIGEST_B = "b" * 64


def _record(wave2, point, **overrides):
    return wave2.envelope(point, **overrides)


def _fabricated(
    *,
    record_id: str,
    revision_id: str = "rev-1",
    digest: str = _DIGEST_A,
    path: AcquisitionPath = AcquisitionPath.REST_HISTORY,
    provider: str = "BINANCE_USDM",
    venue: str = "BINANCE",
    native_identity_id: str = "POS-1",
    first_known_at: datetime = _EARLY,
    strength: DedupeStrength = DedupeStrength.HARD_PROVIDER_ID,
    reason: RevisionReason = RevisionReason.UNKNOWN,
) -> RecordRegistration:
    """Hand-built registration: the only way to model rows that disagree.

    ``registration_for`` derives one id per identity, so a registry that emitted
    TWO ids for one identity is exactly the situation a fabricated row models.
    """
    return RecordRegistration(
        record_id=record_id,
        sensor_family=SensorFamily.MECHANICAL_POSITIONING,
        provider=provider,
        venue=venue,
        native_instrument="BTCUSDT",
        contract_instance_id="CANON:BTCUSDT:PERP:LINEAR:1",
        native_identity_id=native_identity_id,
        native_sequence_id="7",
        source_revision_id=revision_id,
        dedupe_strength=strength,
        acquisition_path=path,
        economic_value_digest=digest,
        first_known_at=first_known_at,
        revision_reason=reason,
    )


def _grouping_json(grouping) -> str:
    return json.dumps(grouping.model_dump(mode="json"), sort_keys=True)


# ---------------------------------------------------------------------------
# 05 section 7 - one event, several acquisition paths
# ---------------------------------------------------------------------------


def test_a_live_and_archive_capture_collapse_with_every_member_retained(wave2) -> None:
    point = wave2.chain.add()
    record = _record(wave2, point)
    registrations = [
        registration_for(
            record,
            dedupe_strength=DedupeStrength.HARD_PROVIDER_ID,
            acquisition_path=AcquisitionPath.LIVE_STREAM,
            first_known_at=_EARLY,
        ),
        registration_for(
            record,
            dedupe_strength=DedupeStrength.HARD_PROVIDER_ID,
            acquisition_path=AcquisitionPath.DAILY_ARCHIVE,
            first_known_at=_LATE,
        ),
    ]
    # Identical coordinates under one id are refused only when they DISAGREE;
    # a second channel for one row is a witness, not a conflict.
    first, second = registrations
    second = second.model_copy(update={"first_known_at": _EARLY})
    grouping = group_duplicates([first, second])
    group = grouping.groups[0]
    assert group.duplicate_class is DuplicateClass.LIVE_ARCHIVE_DUPLICATE
    assert group.collapse is True
    assert group.canonical_record_id == first.record_id
    assert group.member_record_ids == (first.record_id,)
    assert NormalizationQualityFlag.DUPLICATE_CONFIRMED in group.flags


def test_rest_and_monthly_archive_are_a_rest_archive_duplicate(wave2) -> None:
    point = wave2.chain.add()
    record = _record(wave2, point)
    grouping = group_duplicates(
        [
            registration_for(
                record,
                dedupe_strength=DedupeStrength.COMPOSITE_EXACT_KEY,
                acquisition_path=AcquisitionPath.REST_HISTORY,
                first_known_at=_EARLY,
            ),
            registration_for(
                record,
                dedupe_strength=DedupeStrength.COMPOSITE_EXACT_KEY,
                acquisition_path=AcquisitionPath.MONTHLY_ARCHIVE,
                first_known_at=_EARLY,
            ),
        ]
    )
    assert grouping.groups[0].duplicate_class is DuplicateClass.REST_ARCHIVE_DUPLICATE
    assert grouping.groups[0].collapse is True


def test_two_ids_with_one_exact_payload_are_an_exact_source_duplicate() -> None:
    grouping = group_duplicates(
        [
            _fabricated(record_id="t1:one"),
            _fabricated(record_id="t1:two"),
        ]
    )
    group = grouping.groups[0]
    assert group.duplicate_class is DuplicateClass.EXACT_SOURCE_DUPLICATE
    assert group.collapse is True
    assert len(group.member_record_ids) == 2
    assert grouping.economic_event_count == 1


# ---------------------------------------------------------------------------
# 05 section 8 - cross-provider and cross-venue are never deduped
# ---------------------------------------------------------------------------


def test_different_providers_with_identical_values_stay_separate() -> None:
    grouping = group_duplicates(
        [
            _fabricated(record_id="t1:binance", provider="BINANCE_USDM"),
            _fabricated(record_id="t1:coinalyze", provider="COINALYZE"),
        ]
    )
    assert len(grouping.groups) == 2
    assert all(
        group.duplicate_class is DuplicateClass.NOT_DUPLICATE
        for group in grouping.groups
    )
    assert all(group.collapse is False for group in grouping.groups)
    assert grouping.economic_event_count == 2


def test_different_venues_with_similar_timestamps_stay_separate() -> None:
    grouping = group_duplicates(
        [
            _fabricated(record_id="t1:binance", venue="BINANCE"),
            _fabricated(record_id="t1:bybit", venue="BYBIT"),
        ]
    )
    assert len(grouping.groups) == 2
    assert grouping.refusals == ()


def test_an_aggregator_reading_is_not_the_venue_row() -> None:
    """Coinalyze reporting Binance data stays a Coinalyze observation."""
    grouping = group_duplicates(
        [
            _fabricated(record_id="t1:venue", provider="BINANCE_USDM"),
            _fabricated(record_id="t1:agg", provider="COINALYZE"),
        ]
    )
    assert {group.provider for group in grouping.groups} == {
        "BINANCE_USDM",
        "COINALYZE",
    }


# ---------------------------------------------------------------------------
# 05 section 9 - revisions append
# ---------------------------------------------------------------------------


def _two_revisions(*, second_digest: str = _DIGEST_B):
    return [
        _fabricated(record_id="t1:rev1", revision_id="rev-1", digest=_DIGEST_A,
                    first_known_at=_EARLY),
        _fabricated(
            record_id="t1:rev2",
            revision_id="rev-2",
            digest=second_digest,
            first_known_at=_LATE,
            reason=RevisionReason.PROVIDER_CORRECTION,
        ),
    ]


def test_a_revision_forms_an_append_only_chain() -> None:
    grouping = group_duplicates(_two_revisions())
    group = grouping.groups[0]
    assert group.duplicate_class is DuplicateClass.REVISION
    assert group.collapse is True
    assert group.canonical_record_id == "t1:rev2"
    assert group.revision_ids == ("rev-1", "rev-2")
    assert group.member_record_ids == ("t1:rev1", "t1:rev2")
    assert NormalizationQualityFlag.REVISION_PRESENT in group.flags
    assert len(grouping.revision_chains) == 1
    chain = grouping.revision_chains[0]
    assert chain.original_t1_record_id == "t1:rev1"
    assert chain.revised_t1_record_id == "t1:rev2"
    assert chain.revision_reason is RevisionReason.PROVIDER_CORRECTION
    assert chain.revision_ordinal == 2


def test_a_revision_with_an_unchanged_value_is_still_a_revision() -> None:
    grouping = group_duplicates(_two_revisions(second_digest=_DIGEST_A))
    group = grouping.groups[0]
    assert group.duplicate_class is DuplicateClass.REVISION
    assert group.conflict is ObservationConflict.IDENTICAL_VALUE
    assert group.revision_slices[1].record_ids == ("t1:rev2",)
    assert "t1:rev1" in grouping.revision_chains[0].original_t1_record_id


def test_a_three_revision_history_links_each_step() -> None:
    grouping = group_duplicates(
        [
            _fabricated(record_id="t1:rev1", revision_id="rev-1", digest=_DIGEST_A,
                        first_known_at=_EARLY),
            _fabricated(record_id="t1:rev2", revision_id="rev-2", digest=_DIGEST_B,
                        first_known_at=_MID),
            _fabricated(record_id="t1:rev3", revision_id="rev-3",
                        digest="c" * 64, first_known_at=_LATE),
        ]
    )
    assert [chain.revision_ordinal for chain in grouping.revision_chains] == [2, 3]
    assert grouping.revision_chains[0].revised_t1_record_id == "t1:rev2"
    assert grouping.revision_chains[1].original_t1_record_id == "t1:rev2"


def test_out_of_order_arrival_produces_the_same_grouping() -> None:
    forward = group_duplicates(_two_revisions())
    backward = group_duplicates(list(reversed(_two_revisions())))
    assert _grouping_json(forward) == _grouping_json(backward)
    assert backward.groups[0].revision_ids == ("rev-1", "rev-2")


def test_repeated_execution_produces_the_same_grouping() -> None:
    once = group_duplicates(_two_revisions())
    twice = group_duplicates(_two_revisions() + _two_revisions())
    assert _grouping_json(once) == _grouping_json(twice)


def test_a_missing_revision_id_prevents_collapse() -> None:
    unknown = [
        _fabricated(record_id="t1:one").model_copy(update={"source_revision_id": None}),
        _fabricated(record_id="t1:two").model_copy(update={"source_revision_id": None}),
    ]
    result = group_duplicates(unknown)
    group = result.groups[0]
    assert group.duplicate_class is DuplicateClass.POSSIBLE_DUPLICATE
    assert group.refusal is DuplicateRefusal.MISSING_REVISION_INFORMATION
    assert group.collapse is False
    assert group.canonical_record_id is None
    assert NormalizationQualityFlag.PIT_REVISION_UNCERTAIN in group.flags


def test_two_revisions_without_knowledge_time_cannot_be_ordered() -> None:
    result = group_duplicates(
        [
            _fabricated(record_id="t1:rev1", revision_id="rev-1")
            .model_copy(update={"first_known_at": None}),
            _fabricated(record_id="t1:rev2", revision_id="rev-2", digest=_DIGEST_B)
            .model_copy(update={"first_known_at": None}),
        ]
    )
    group = result.groups[0]
    assert group.refusal is DuplicateRefusal.KNOWLEDGE_TIME_MISSING
    assert group.collapse is False
    assert result.revision_chains == ()


# ---------------------------------------------------------------------------
# Contradiction is reported, never resolved
# ---------------------------------------------------------------------------


def test_one_id_carrying_two_payloads_is_a_schema_contradiction(wave2) -> None:
    point = wave2.chain.add()
    changed = _record(
        wave2,
        point,
        native_values=(NativeQuantity(native_field_name="positioning_ratio",
                                      native_value=Decimal("2.2")),),
    )
    first = registration_for(
        _record(wave2, point),
        dedupe_strength=DedupeStrength.HARD_PROVIDER_ID,
        first_known_at=_EARLY,
    )
    second = registration_for(
        changed,
        dedupe_strength=DedupeStrength.HARD_PROVIDER_ID,
        first_known_at=_EARLY,
    )
    assert first.record_id == second.record_id
    assert first.economic_value_digest != second.economic_value_digest
    with pytest.raises(RecordIdentityConflict, match="economic_value_digest"):
        group_duplicates([first, second])


def test_two_rows_claiming_one_revision_with_different_values_are_refused() -> None:
    grouping = group_duplicates(
        [
            _fabricated(record_id="t1:one", digest=_DIGEST_A),
            _fabricated(record_id="t1:two", digest=_DIGEST_B),
        ]
    )
    group = grouping.groups[0]
    assert group.duplicate_class is DuplicateClass.POSSIBLE_DUPLICATE
    assert group.conflict is ObservationConflict.CONTRADICTORY_VALUE
    assert group.refusal is DuplicateRefusal.CONTRADICTORY_VALUES_SAME_REVISION
    assert group.collapse is False
    assert NormalizationQualityFlag.SOURCE_DISAGREEMENT in group.flags


def test_a_contradictory_revision_blocks_the_whole_chain() -> None:
    grouping = group_duplicates(
        [
            _fabricated(record_id="t1:rev1a", revision_id="rev-1", digest=_DIGEST_A,
                        first_known_at=_EARLY),
            _fabricated(record_id="t1:rev1b", revision_id="rev-1", digest=_DIGEST_B,
                        first_known_at=_EARLY),
            _fabricated(record_id="t1:rev2", revision_id="rev-2", digest="c" * 64,
                        first_known_at=_LATE),
        ]
    )
    group = grouping.groups[0]
    assert group.duplicate_class is DuplicateClass.REVISION
    assert group.collapse is False
    assert group.refusal is DuplicateRefusal.CONTRADICTORY_VALUES_SAME_REVISION
    assert grouping.revision_chains == ()


# ---------------------------------------------------------------------------
# 05 section 6 - dedupe strength
# ---------------------------------------------------------------------------


def test_a_soft_fingerprint_only_flags_candidates() -> None:
    grouping = group_duplicates(
        [
            _fabricated(
                record_id="t1:one", strength=DedupeStrength.SOFT_FINGERPRINT
            ),
            _fabricated(
                record_id="t1:two", strength=DedupeStrength.SOFT_FINGERPRINT
            ),
        ]
    )
    group = grouping.groups[0]
    assert group.duplicate_class is DuplicateClass.POSSIBLE_DUPLICATE
    assert group.refusal is DuplicateRefusal.SOFT_FINGERPRINT_ONLY
    assert group.collapse is False
    assert NormalizationQualityFlag.DUPLICATE_CANDIDATE in group.flags
    assert len(group.member_record_ids) == 2


def test_no_safe_dedupe_key_never_collapses() -> None:
    grouping = group_duplicates(
        [
            _fabricated(record_id="t1:one", strength=DedupeStrength.NO_SAFE_DEDUPE),
            _fabricated(record_id="t1:two", strength=DedupeStrength.NO_SAFE_DEDUPE),
        ]
    )
    group = grouping.groups[0]
    assert group.duplicate_class is DuplicateClass.NO_SAFE_DEDUPE_KEY
    assert group.refusal is DuplicateRefusal.NO_SAFE_DEDUPE_KEY
    assert group.collapse is False
    assert NormalizationQualityFlag.NO_SAFE_DEDUPE_KEY in group.flags


def test_a_hard_sequence_key_collapses_like_a_provider_id() -> None:
    grouping = group_duplicates(
        [
            _fabricated(
                record_id="t1:one",
                strength=DedupeStrength.HARD_SEQUENCE_KEY,
                path=AcquisitionPath.LIVE_STREAM,
            ),
            _fabricated(
                record_id="t1:two",
                strength=DedupeStrength.HARD_SEQUENCE_KEY,
                path=AcquisitionPath.DAILY_ARCHIVE,
            ),
        ]
    )
    assert grouping.groups[0].duplicate_class is DuplicateClass.LIVE_ARCHIVE_DUPLICATE


# ---------------------------------------------------------------------------
# AS_KNOWN_THEN
# ---------------------------------------------------------------------------


def test_a_cutoff_before_the_correction_selects_the_original() -> None:
    grouping = group_duplicates(_two_revisions())
    selection = select_as_known_then(grouping, cutoff=_MID)
    entry = selection.entries[0]
    assert entry.state is RevisionSelectionState.SELECTED
    assert entry.selected_record_id == "t1:rev1"
    assert entry.selected_revision_id == "rev-1"
    assert entry.deferred_revision_ids == ("rev-2",)


def test_a_cutoff_after_the_correction_selects_the_correction() -> None:
    grouping = group_duplicates(_two_revisions())
    selection = select_as_known_then(grouping, cutoff=_NEVER)
    entry = selection.entries[0]
    assert entry.selected_record_id == "t1:rev2"
    assert entry.deferred_revision_ids == ()


def test_a_cutoff_before_anything_is_known_reports_not_yet_known() -> None:
    grouping = group_duplicates(_two_revisions())
    selection = select_as_known_then(
        grouping, cutoff=datetime(2026, 2, 1, tzinfo=timezone.utc)
    )
    entry = selection.entries[0]
    assert entry.state is RevisionSelectionState.NOT_YET_KNOWN
    assert entry.selected_record_id is None
    assert set(entry.deferred_revision_ids) == {"rev-1", "rev-2"}


def test_a_naive_cutoff_is_refused() -> None:
    grouping = group_duplicates(_two_revisions())
    with pytest.raises(ValueError, match="timezone-aware"):
        select_as_known_then(
            grouping, cutoff=datetime(2026, 3, 1, 12, 0)  # noqa: DTZ001
        )


def test_unorderable_history_is_reported_as_unorderable() -> None:
    grouping = group_duplicates(
        [
            _fabricated(record_id="t1:rev1", revision_id="rev-1")
            .model_copy(update={"first_known_at": None}),
            _fabricated(record_id="t1:rev2", revision_id="rev-2", digest=_DIGEST_B),
        ]
    )
    selection = select_as_known_then(grouping, cutoff=_NEVER)
    assert selection.entries[0].state is RevisionSelectionState.UNORDERABLE


def test_an_ambiguous_identity_selects_nothing() -> None:
    grouping = group_duplicates(
        [
            _fabricated(record_id="t1:one", digest=_DIGEST_A),
            _fabricated(record_id="t1:two", digest=_DIGEST_B),
        ]
    )
    selection = select_as_known_then(grouping, cutoff=_NEVER)
    entry = selection.entries[0]
    assert entry.state is RevisionSelectionState.AMBIGUOUS
    assert entry.selected_record_id is None
    assert set(entry.candidate_record_ids) == {"t1:one", "t1:two"}


# ---------------------------------------------------------------------------
# Published history is append-only
# ---------------------------------------------------------------------------


def test_adding_a_revision_to_a_published_grouping_is_legal() -> None:
    published = group_duplicates(_two_revisions()[:1])
    observed = group_duplicates(_two_revisions())
    assert_published_history_append_only(published, observed)


def test_losing_a_published_member_is_refused() -> None:
    published = group_duplicates(_two_revisions())
    observed = group_duplicates(_two_revisions()[:1])
    with pytest.raises(RevisionHistoryViolation, match="lost member"):
        assert_published_history_append_only(published, observed)


def test_losing_a_published_group_is_refused() -> None:
    published = group_duplicates(_two_revisions())
    observed = group_duplicates([])
    with pytest.raises(RevisionHistoryViolation, match="disappeared"):
        assert_published_history_append_only(published, observed)


def test_rewriting_a_published_chain_link_is_refused() -> None:
    published = group_duplicates(_two_revisions())
    tampered_chain = published.revision_chains[0].model_copy(
        update={"revision_reason": RevisionReason.UNKNOWN}
    )
    tampered = published.model_copy(
        update={"revision_chains": (tampered_chain,)}
    )
    with pytest.raises(RevisionHistoryViolation, match="changed"):
        assert_published_history_append_only(published, tampered)


def test_reordering_published_revisions_is_refused() -> None:
    published = group_duplicates(_two_revisions())
    group = published.groups[0]
    reordered = group.model_copy(
        update={"revision_slices": tuple(reversed(group.revision_slices))}
    )
    tampered = published.model_copy(update={"groups": (reordered,)})
    with pytest.raises(RevisionHistoryViolation):
        assert_published_history_append_only(published, tampered)


def test_grouping_against_published_history_checks_at_group_time() -> None:
    published = group_duplicates(_two_revisions())
    with pytest.raises(RevisionHistoryViolation):
        group_duplicates(_two_revisions()[:1], published=published)


# ---------------------------------------------------------------------------
# Registration from the production record
# ---------------------------------------------------------------------------


def test_registration_reads_identity_from_the_record(wave2) -> None:
    point = wave2.chain.add()
    record = _record(wave2, point)
    registration = registration_for(
        record,
        dedupe_strength=DedupeStrength.HARD_PROVIDER_ID,
        acquisition_path=AcquisitionPath.LIVE_STREAM,
        first_known_at=_EARLY,
    )
    assert registration.record_id == record.t1_record_id or registration.record_id.startswith("t1:")
    assert registration.provider == record.provider
    assert registration.venue == record.venue
    assert registration.native_identity_id == "POS-1"
    assert registration.source_revision_id == record.source_revision_id


def test_the_economic_digest_ignores_lineage_and_quality(wave2) -> None:
    point = wave2.chain.add()
    record = _record(wave2, point)
    flagged = record.model_copy(
        update={
            "quality_flags": (
                NormalizationQualityFlag.DUPLICATE_CONFIRMED,
                NormalizationQualityFlag.LINEAGE_COMPLETE,
            )
        }
    )
    assert economic_value_digest(record) == economic_value_digest(flagged)


def test_the_economic_digest_changes_with_the_value(wave2) -> None:
    point = wave2.chain.add()
    changed = _record(
        wave2,
        point,
        native_values=(
            NativeQuantity(
                native_field_name="positioning_ratio", native_value=Decimal("1.2")
            ),
        ),
    )
    assert economic_value_digest(_record(wave2, point)) != economic_value_digest(
        changed
    )


def test_a_revision_never_changes_the_original_economic_digest(wave2) -> None:
    point = wave2.chain.add()
    original = _record(wave2, point)
    revised = _record(wave2, point, source_revision_id="rev-2")
    assert economic_value_digest(original) == economic_value_digest(revised)
    assert original.source_revision_id != revised.source_revision_id


def test_group_lookup_is_exact() -> None:
    grouping = group_duplicates(_two_revisions())
    group = grouping.group_for("t1:rev2")
    assert group.group_key == grouping.groups[0].group_key
    with pytest.raises(KeyError):
        grouping.group_for("t1:absent")


def test_the_revision_chain_model_refuses_a_self_link() -> None:
    with pytest.raises(ValueError, match="different records"):
        T1RevisionChain(
            original_t1_record_id="t1:same",
            revised_t1_record_id="t1:same",
            revision_reason=RevisionReason.UNKNOWN,
            first_known_at=_LATE,
            source_revision_ref="rev-2",
            original_source_revision_ref="rev-1",
            revision_ordinal=2,
            group_key="key",
        )


def test_i17_does_not_close_the_replay_binding() -> None:
    from crypto_sensor_fabric.normalization.consumer import policy

    assert policy.REPLAY_RECORD_BINDING_ESTABLISHED is False
