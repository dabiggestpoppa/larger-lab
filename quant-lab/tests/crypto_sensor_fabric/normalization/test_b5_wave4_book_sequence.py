"""I14 range-aware sequence correction.

The previous law compared one token with one predecessor token with a bare
``+1``.  A provider update that covers several messages -- ``u=1001..1005``
following ``u=1000`` -- was therefore ``CONTIGUOUS`` when the adapter passed its
head and ``GAP_DETECTED`` when it passed its tail.  Both cannot be true of the
same update, and the false gap discarded a valid, complete range.

The law is now stated over inclusive ranges: an update is contiguous when the
FIRST number it covers is exactly one past the LAST number its predecessor
covered.  A bare tail without a declared start cannot prove that, so it is
``UNKNOWN_SEQUENCE`` -- never a claimed gap.

Provider conventions are explicit.  No universal exchange sequence law is
invented here, and gap reconstruction stays the recorder's work.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from crypto_sensor_fabric.normalization.sensors import (
    BookSequenceStatus,
    ProviderSequenceConvention,
    classify_sequence,
)


# ---------------------------------------------------------------------------
# The defect: head and tail of one contiguous range must agree
# ---------------------------------------------------------------------------


def test_a_contiguous_range_is_contiguous_from_its_head() -> None:
    assert (
        classify_sequence("1001", "1000") is BookSequenceStatus.CONTIGUOUS
    )


def test_a_contiguous_range_is_contiguous_when_both_endpoints_arrive() -> None:
    assert (
        classify_sequence("1001", "1000", sequence_end="1005")
        is BookSequenceStatus.CONTIGUOUS
    )
    # The predecessor may itself be a range; only its END matters.
    assert (
        classify_sequence(
            "1001", "995", previous_sequence_end="1000"
        )
        is BookSequenceStatus.CONTIGUOUS
    )


def test_a_range_token_is_parsed_as_one_update() -> None:
    assert (
        classify_sequence("1001..1005", "1000")
        is BookSequenceStatus.CONTIGUOUS
    )


def test_a_bare_tail_never_claims_a_gap() -> None:
    # The adapter reports only the tail under a TAIL convention.  Where the range
    # began is unprovable, so the law fails closed instead of inventing a gap.
    assert (
        classify_sequence(
            "1005", "1000", convention=ProviderSequenceConvention.TAIL
        )
        is BookSequenceStatus.UNKNOWN_SEQUENCE
    )


def test_an_undocumented_convention_makes_no_claim() -> None:
    assert (
        classify_sequence(
            "1001", "1000", convention=ProviderSequenceConvention.UNKNOWN
        )
        is BookSequenceStatus.UNKNOWN_SEQUENCE
    )


# ---------------------------------------------------------------------------
# The frozen supported cases
# ---------------------------------------------------------------------------


def test_valid_contiguous_range() -> None:
    assert (
        classify_sequence("41", "40", sequence_end="44")
        is BookSequenceStatus.CONTIGUOUS
    )


def test_missing_predecessor_is_unknown_not_contiguous() -> None:
    assert classify_sequence("41", None) is BookSequenceStatus.UNKNOWN_SEQUENCE
    assert (
        classify_sequence("41..44", None) is BookSequenceStatus.UNKNOWN_SEQUENCE
    )


def test_reversed_range_is_refused() -> None:
    with pytest.raises(ValueError, match="reversed"):
        classify_sequence("44", "40", sequence_end="41")


def test_duplicate_range_is_refused() -> None:
    with pytest.raises(ValueError, match="did not advance"):
        classify_sequence("40..44", "40")


def test_overlapping_range_is_refused() -> None:
    with pytest.raises(ValueError, match="did not advance"):
        classify_sequence("43..46", "40", previous_sequence_end="44")


def test_explicit_predecessor_mismatch_is_a_gap() -> None:
    assert (
        classify_sequence("45", "40", previous_sequence_end="42")
        is BookSequenceStatus.GAP_DETECTED
    )


def test_backward_update_is_refused() -> None:
    with pytest.raises(ValueError, match="did not advance"):
        classify_sequence("38", "40")


def test_missing_sequence_information_is_unknown() -> None:
    assert classify_sequence(None, "40") is BookSequenceStatus.UNKNOWN_SEQUENCE
    assert (
        classify_sequence("forty-one", "40")
        is BookSequenceStatus.UNKNOWN_SEQUENCE
    )


def test_unresolved_reset_is_unknown_rather_than_contradictory() -> None:
    # A restart at the beginning of the sequence space is an epoch reset.  It
    # cannot be told apart from a contradiction here, so it fails closed.
    assert classify_sequence("1", "1000") is BookSequenceStatus.UNKNOWN_SEQUENCE


def test_a_range_gap_is_recorded_as_a_gap() -> None:
    assert (
        classify_sequence("1006..1010", "1000")
        is BookSequenceStatus.GAP_DETECTED
    )


# ---------------------------------------------------------------------------
# The input contract carries the range, and normalization consumes it
# ---------------------------------------------------------------------------


def test_the_input_model_declares_the_range_and_the_convention(wave1) -> None:
    from crypto_sensor_fabric.normalization.sensors import (
        BookSnapshotObservationInput,
    )

    fields = set(BookSnapshotObservationInput.model_fields)
    assert {"sequence_end", "previous_sequence_end", "sequence_convention"} <= fields
    assert (
        BookSnapshotObservationInput.model_fields["sequence_convention"].default
        is ProviderSequenceConvention.HEAD
    )


def _payload(wave1, **overrides: object):
    from crypto_sensor_fabric.normalization.sensors import (
        BookLevelInput,
        BookQuantityUnit,
        BookSide,
        BookSnapshotObservationInput,
        BookUpdateSemantics,
    )
    from crypto_sensor_fabric.storage.enums import CoverageState, RevisionState

    def level(side: BookSide, price: str) -> BookLevelInput:
        return BookLevelInput(
            side=side,
            price_native=Decimal(price),
            quantity_native=Decimal("10"),
            native_unit_token="CONTRACTS",
            unit_reading=BookQuantityUnit.CONTRACTS,
        )

    base: dict[str, object] = dict(
        provider="DERIBIT",
        venue="DERIBIT",
        native_instrument="BTC-PERPETUAL",
        contract_instance_id="CANON:BTCUSDT:PERP:LINEAR:1",
        snapshot_id="BOOK-1",
        sequence="1001",
        previous_sequence="1000",
        update_semantics=BookUpdateSemantics.FULL_SNAPSHOT,
        bids=(level(BookSide.BID, "61230.0"),),
        asks=(level(BookSide.ASK, "61231.5"),),
        provider_level_count=1,
        native_unit_field="contracts",
        source_revision_id="rev-1",
        source_revision_state=RevisionState.STABLE,
        source_coverage_state=CoverageState.COMPLETE_SOURCE_BOUNDARY,
        normalization_generation="gen-1",
        raw_projection_refs=("proj-1",),
        acquisition_refs=("acq-1",),
        evidence_blob_hashes=("c" * 64,),
        code_version="code-1",
        config_version="cfg-1",
        event_at=wave1.AT,
    )
    base.update(overrides)
    return BookSnapshotObservationInput(**base)  # type: ignore[arg-type]


def test_normalization_uses_the_range_so_a_range_is_certified(wave1) -> None:
    from crypto_sensor_fabric.normalization.sensors import normalize_book_snapshot

    payload = _payload(wave1, sequence_end="1005")
    record = normalize_book_snapshot(payload)
    assert record.sequence_status is BookSequenceStatus.CONTIGUOUS
    assert record.provider_sequence == "1001"


def test_without_the_range_the_same_update_is_not_claimed_contiguous(
    wave1,
) -> None:
    from crypto_sensor_fabric.normalization.sensors import normalize_book_snapshot

    # Only the tail is reported: the law must not claim either a gap or
    # contiguity it cannot prove.
    payload = _payload(
        wave1,
        sequence="1005",
        sequence_convention=ProviderSequenceConvention.TAIL,
    )
    record = normalize_book_snapshot(payload)
    assert record.sequence_status is BookSequenceStatus.UNKNOWN_SEQUENCE
    assert record.book_state_certified is False
