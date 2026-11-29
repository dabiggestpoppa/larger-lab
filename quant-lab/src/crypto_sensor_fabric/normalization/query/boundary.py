"""SENSOR-B5-I19 - the canonical T1 query boundary (``bloc_05/05`` §18-§19).

Research code calls :func:`query_t1`; it does not read a Parquet file under a
provider directory.  The boundary applies, in this order and with no bypass:

1. **Generation verification.**  A generation that does not measure up to its
   own record is not queried at all.
2. **Family scope.**  A family with no published partition is a typed refusal,
   never an empty success.
3. **PIT visibility.**  A row whose market availability is after the cutoff is
   not visible: this is where a later correction is prevented from leaking
   backward.
4. **Quality, coverage and lineage minimums.**  Each exclusion is recorded with
   its own reason.
5. **Revision policy.**  ``AS_KNOWN_THEN`` picks the newest revision available at
   the cutoff; ``ERROR_ON_AMBIGUITY`` refuses instead of picking; a supersession
   pair is refused rather than double-counted.
6. **Field authority.**  A requested field that is not a field of the family's
   canonical record is refused; nothing is invented to satisfy a projection.
7. **The deferred replay binding.**  Requesting replay eligibility while
   ``REPLAY_RECORD_BINDING_ESTABLISHED`` is ``False`` terminates in
   ``INTEGRATION_REQUIRED`` instead of granting the flag.

What the boundary never does: substitute the latest revision for the historically
available one, substitute another provider or generation, turn a missing
observation into a zero, promote a provisional value into a canonical field, or
confer provider authority.  Every one of those is a named refusal here.

No network, no wall clock, no filesystem write.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Iterable

from ...contracts.enums import SensorFamily
from ...storage import CoverageState, StorageEncoding
from ..consumer import policy
from ..enums import (
    BLOCKING_QUALITY_FLAGS,
    LineageState,
    NormalizationQualityFlag,
    NormalizationStatus,
    QualityDimensionState,
)
from ..generation import GenerationIntegrity, T1GenerationWriter
from ..models import T1BaseEnvelope
from ..sensors import (
    T1BasisRecord,
    T1BookMetricRecord,
    T1BookSnapshotRecord,
    T1FundingRecord,
    T1LiquidationRecord,
    T1OpenInterestRecord,
    T1PositioningRecord,
    T1TradeRecord,
)
from .models import (
    CoverageRequirement,
    QualityMinimum,
    QueryAbsence,
    QueryRefusal,
    QueryRevisionMode,
    T1Query,
    T1QueryResult,
    T1QueryRow,
)

__all__ = ["CANONICAL_QUERY_VERSION", "query_t1"]

#: Version of the query boundary contract.  A change to what a query GUARANTEES
#: is a new version, never a silent strengthening or weakening.
CANONICAL_QUERY_VERSION = "b5-i19-canonical-query-1"

#: W2-O3: a soft-fingerprint duplicate candidate is not a confirmed row.  I17
#: refuses to collapse it, and the strict research default must not hand it to a
#: consumer that cannot tell it apart from a confirmed observation.  The
#: ratified primitive set is reused, never forked; this is the QUERY's minimum.
_STRICT_RESEARCH_BLOCKING_FLAGS = BLOCKING_QUALITY_FLAGS | {
    NormalizationQualityFlag.DUPLICATE_CANDIDATE
}

#: The canonical record model per frozen sensor family.  Field authority is read
#: from these models, so a caller cannot ask for a field that does not exist.
_FAMILY_RECORDS: dict[SensorFamily, type[T1BaseEnvelope]] = {
    SensorFamily.MECHANICAL_TRADE: T1TradeRecord,
    SensorFamily.MECHANICAL_LIQUIDATION: T1LiquidationRecord,
    SensorFamily.MECHANICAL_OPEN_INTEREST: T1OpenInterestRecord,
    SensorFamily.MECHANICAL_FUNDING: T1FundingRecord,
    SensorFamily.MECHANICAL_BOOK_SNAPSHOT: T1BookSnapshotRecord,
    SensorFamily.MECHANICAL_BOOK_METRIC: T1BookMetricRecord,
    SensorFamily.MECHANICAL_POSITIONING: T1PositioningRecord,
    SensorFamily.MECHANICAL_BASIS: T1BasisRecord,
}


def _refusal_order(refusals: Iterable[QueryRefusal]) -> tuple[QueryRefusal, ...]:
    seen: list[QueryRefusal] = []
    for refusal in refusals:
        if refusal not in seen:
            seen.append(refusal)
    return tuple(seen)


def _identity_key(record: T1BaseEnvelope) -> tuple[str, ...]:
    return (
        record.provider,
        record.venue,
        record.native_instrument,
        record.contract_instance_id or "",
        record.native_event_id or record.t1_record_id or "",
    )


def _authorized_fields(family: SensorFamily) -> frozenset[str]:
    model = _FAMILY_RECORDS.get(family)
    names = set(T1BaseEnvelope.model_fields)
    if model is not None:
        names |= set(model.model_fields)
    return frozenset(names)


def query_t1(query: T1Query, *, generations: T1GenerationWriter) -> T1QueryResult:
    """Resolve one canonical T1 query.  Every refusal is named, none is silent."""
    report = generations.verify(query.generation_id)
    if not report.verified:
        refusal = (
            QueryRefusal.GENERATION_NOT_PUBLISHED
            if report.state is GenerationIntegrity.FILE_MISSING
            else QueryRefusal.GENERATION_UNVERIFIED
        )
        return T1QueryResult(
            generation_id=query.generation_id,
            sensor_family=query.sensor_family,
            revision_mode=query.revision_mode,
            knowledge_cutoff=query.knowledge_cutoff,
            refusals=(refusal,),
        )
    record = generations.require_verified(query.generation_id)

    unknown = [
        name
        for name in query.requested_fields
        if name not in _authorized_fields(query.sensor_family)
    ]
    if unknown:
        return T1QueryResult(
            generation_id=query.generation_id,
            generation_digest=record.content_digest,
            sensor_family=query.sensor_family,
            revision_mode=query.revision_mode,
            knowledge_cutoff=query.knowledge_cutoff,
            refusals=(QueryRefusal.UNAUTHORIZED_SEMANTIC_FIELD,),
            source_revision_mode=record.descriptor.source_revision_mode,
        )

    partitions = [
        partition
        for partition in record.partitions
        if partition.sensor_family is query.sensor_family
    ]
    if not partitions:
        return T1QueryResult(
            generation_id=query.generation_id,
            generation_digest=record.content_digest,
            sensor_family=query.sensor_family,
            revision_mode=query.revision_mode,
            knowledge_cutoff=query.knowledge_cutoff,
            refusals=(QueryRefusal.NO_PARTITION_FOR_FAMILY,),
            source_revision_mode=record.descriptor.source_revision_mode,
        )

    rows, corrupt = _load_rows(generations, partitions, query.sensor_family)
    if corrupt:
        return T1QueryResult(
            generation_id=query.generation_id,
            generation_digest=record.content_digest,
            sensor_family=query.sensor_family,
            revision_mode=query.revision_mode,
            knowledge_cutoff=query.knowledge_cutoff,
            refusals=(QueryRefusal.CORRUPT_ROW,),
            partitions_examined=len(partitions),
            source_revision_mode=record.descriptor.source_revision_mode,
        )

    # Each excluded row is recorded with its typed reason AND its record id: an
    # absence that names no row cannot distinguish a withheld revision from a
    # scope that never produced one (W2-F3).
    exclusions: dict[tuple[str, str, str | None], dict[str, list[str]]] = {}
    visible: list[T1BaseEnvelope] = []
    deferred: list[str] = []
    for row in rows:
        reason = _exclusion_reason(row, query)
        if reason is None:
            visible.append(row)
            continue
        if reason == "REVISION_NOT_YET_KNOWN" and row.t1_record_id:
            deferred.append(row.t1_record_id)
        key = (
            row.provider,
            row.venue,
            row.native_instrument,
        )
        exclusions.setdefault(key, {}).setdefault(reason, []).append(
            row.t1_record_id or ""
        )

    selected, selection_refusals, selection_absences = _select_revisions(
        visible, query
    )
    refusals: list[QueryRefusal] = list(selection_refusals)
    absences: list[QueryAbsence] = list(selection_absences)

    doubles = [
        row
        for row in selected
        if row.supersedes_t1_record_id is not None
        and row.supersedes_t1_record_id
        in {other.t1_record_id for other in selected}
    ]
    if doubles:
        refusals.append(QueryRefusal.SUPERSESSION_DOUBLE_COUNT)
        selected = [
            row for row in selected if row not in doubles
        ]

    integration_state: str | None = None
    if query.require_replay_eligibility and not policy.REPLAY_RECORD_BINDING_ESTABLISHED:
        refusals.append(QueryRefusal.REPLAY_BINDING_UNRESOLVED)
        integration_state = "INTEGRATION_REQUIRED"
        for row in selected:
            key = (row.provider, row.venue, row.native_instrument)
            exclusions.setdefault(key, {}).setdefault(
                "REPLAY_BINDING_UNRESOLVED", []
            ).append(row.t1_record_id or "")
        selected = []

    absences.extend(
        _scope_absences(partitions, query, selected, exclusions, rows, deferred)
    )

    query_rows = tuple(
        _query_row(row, query)
        for row in sorted(selected, key=lambda item: item.t1_record_id or "")
    )
    return T1QueryResult(
        generation_id=query.generation_id,
        generation_digest=record.content_digest,
        sensor_family=query.sensor_family,
        revision_mode=query.revision_mode,
        knowledge_cutoff=query.knowledge_cutoff,
        rows=query_rows,
        absences=tuple(absences),
        refusals=_refusal_order(refusals),
        partitions_examined=len(partitions),
        rows_examined=len(rows),
        deferred_record_ids=tuple(sorted(deferred)),
        integration_state=integration_state,
        source_revision_mode=record.descriptor.source_revision_mode,
    )


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------


def _load_rows(
    generations: T1GenerationWriter,
    partitions: list,
    family: SensorFamily,
) -> tuple[list[T1BaseEnvelope], bool]:
    # Rows are parsed with the FAMILY's record model, not the base envelope: a
    # canonical row legitimately carries family fields, and a base-only parse
    # would call every real row corrupt while a lax parse would drop them.
    model = _FAMILY_RECORDS[family]
    rows: list[T1BaseEnvelope] = []
    for partition in partitions:
        with generations.store.open_blob(
            partition.checksum, StorageEncoding.NONE
        ) as handle:
            payload = handle.read()
        for line in payload.splitlines():
            if not line.strip():
                continue
            try:
                parsed = model.model_validate_json(line)
            except ValueError:
                return [], True
            if parsed.sensor_family is not family:
                # A partition may never smuggle another family's row into scope.
                return [], True
            rows.append(parsed)
    return rows, False


# ---------------------------------------------------------------------------
# Per-row laws
# ---------------------------------------------------------------------------


def _exclusion_reason(row: T1BaseEnvelope, query: T1Query) -> str | None:
    if query.providers and row.provider not in query.providers:
        return "SCOPE_NOT_OBSERVED"
    if query.venues and row.venue not in query.venues:
        return "SCOPE_NOT_OBSERVED"
    if query.instruments and row.native_instrument not in query.instruments:
        return "SCOPE_NOT_OBSERVED"
    if (
        query.contract_instance_id is not None
        and row.contract_instance_id != query.contract_instance_id
    ):
        return "SCOPE_NOT_OBSERVED"
    if query.require_lineage_verified and row.lineage_state is not (
        LineageState.LINEAGE_COMPLETE
    ):
        return "LINEAGE_NOT_VERIFIED"
    if set(row.quality_flags) & _STRICT_RESEARCH_BLOCKING_FLAGS:
        if query.minimum_quality is not QualityMinimum.ANY_RECORDED:
            return "QUALITY_BELOW_MINIMUM"
    if query.minimum_quality is QualityMinimum.VERIFIED_CORE:
        quality = row.quality
        if not (
            quality.lineage_quality is QualityDimensionState.VERIFIED
            and quality.source_integrity_quality is QualityDimensionState.VERIFIED
            and quality.coverage_quality is QualityDimensionState.VERIFIED
        ):
            return "QUALITY_BELOW_MINIMUM"
    if query.coverage_requirement is CoverageRequirement.COMPLETE_SOURCE_BOUNDARY:
        if row.source_coverage_state is not CoverageState.COMPLETE_SOURCE_BOUNDARY:
            return "COVERAGE_BELOW_MINIMUM"
    if query.coverage_requirement is CoverageRequirement.COMPLETE_OR_EMPTY_CONFIRMED:
        if row.source_coverage_state not in (
            CoverageState.COMPLETE_SOURCE_BOUNDARY,
            CoverageState.EMPTY_CONFIRMED,
        ):
            return "COVERAGE_BELOW_MINIMUM"
    # The status check comes AFTER the quality minimums: a native-only row that
    # also carries a blocking flag is reported for the flag, which is the more
    # specific fact, and never for the status alone.
    if not query.include_native_only and row.normalization_status is (
        NormalizationStatus.NATIVE_ONLY
    ):
        return "NATIVE_ONLY_EXCLUDED"

    available = row.time.market_available_at
    cutoff = query.knowledge_cutoff
    if cutoff is not None:
        if available is None:
            return "TIME_BLOCKED"
        if available > cutoff:
            return "REVISION_NOT_YET_KNOWN"
        if query.freshness_bound_seconds is not None and available < cutoff - (
            timedelta(seconds=query.freshness_bound_seconds)
        ):
            return "STALE_OBSERVATION"
    elif query.freshness_bound_seconds is not None:
        return "TIME_BLOCKED"
    return None


# ---------------------------------------------------------------------------
# Revision policy
# ---------------------------------------------------------------------------


def _select_revisions(
    rows: list[T1BaseEnvelope], query: T1Query
) -> tuple[list[T1BaseEnvelope], list[QueryRefusal], list[QueryAbsence]]:
    buckets: dict[tuple[str, ...], list[T1BaseEnvelope]] = {}
    for row in rows:
        buckets.setdefault(_identity_key(row), []).append(row)

    selected: list[T1BaseEnvelope] = []
    refusals: list[QueryRefusal] = []
    absences: list[QueryAbsence] = []
    for key in sorted(buckets):
        members = sorted(
            buckets[key], key=lambda item: (item.source_revision_id or "", item.t1_record_id or "")
        )
        revisions = {member.source_revision_id for member in members}
        if len(revisions) == 1:
            if len(members) == 1:
                selected.append(members[0])
                continue
            # Two rows claim ONE revision.  Nothing available to a query can
            # tell which is the observation, so nothing is chosen.
            refusals.append(QueryRefusal.AMBIGUOUS_REVISION)
            absences.append(
                QueryAbsence(
                    provider=members[0].provider,
                    venue=members[0].venue,
                    native_instrument=members[0].native_instrument,
                    reason="REVISION_NOT_YET_KNOWN",
                    record_ids=tuple(
                        member.t1_record_id or "" for member in members
                    ),
                )
            )
            continue
        if query.revision_mode is QueryRevisionMode.ERROR_ON_AMBIGUITY:
            refusals.append(QueryRefusal.AMBIGUOUS_REVISION)
            absences.append(
                QueryAbsence(
                    provider=members[0].provider,
                    venue=members[0].venue,
                    native_instrument=members[0].native_instrument,
                    reason="REVISION_NOT_YET_KNOWN",
                    record_ids=tuple(
                        member.t1_record_id or "" for member in members
                    ),
                )
            )
            continue
        if any(member.time.market_available_at is None for member in members):
            refusals.append(QueryRefusal.KNOWLEDGE_TIME_MISSING)
            absences.append(
                QueryAbsence(
                    provider=members[0].provider,
                    venue=members[0].venue,
                    native_instrument=members[0].native_instrument,
                    reason="TIME_BLOCKED",
                    record_ids=tuple(
                        member.t1_record_id or "" for member in members
                    ),
                )
            )
            continue
        chosen = max(
            members,
            key=lambda member: (
                member.time.market_available_at,
                member.source_revision_id or "",
            ),
        )
        selected.append(chosen)
        older = [
            member
            for member in members
            if member is not chosen and member.time.market_available_at
            and chosen.time.market_available_at
            and member.time.market_available_at <= chosen.time.market_available_at
        ]
        if older:
            absences.append(
                QueryAbsence(
                    provider=chosen.provider,
                    venue=chosen.venue,
                    native_instrument=chosen.native_instrument,
                    reason="REVISION_NOT_YET_KNOWN",
                    record_ids=tuple(
                        member.t1_record_id or "" for member in older
                    ),
                )
            )
    return selected, refusals, absences


# ---------------------------------------------------------------------------
# Scope absences
# ---------------------------------------------------------------------------


def _published_scope_pairs(partitions: list) -> set[tuple[str, str]]:
    """The (provider, venue) pairs the record's own partitions describe.

    A partition names ONE venue and the provider set its rows actually carried,
    so each such pair is published evidence.  The Cartesian product of every
    provider with every venue is NOT published evidence: it invents combinations
    no partition ever had (W2-F4), and a consumer building a completeness matrix
    would read those inventions as genuine missing data.
    """
    return {
        (provider, partition.venue)
        for partition in partitions
        for provider in partition.source_provider_set
    }


def _scope_absences(
    partitions: list,
    query: T1Query,
    selected: list,
    exclusions: dict,
    rows: list,
    deferred: list,
) -> list[QueryAbsence]:
    published = _published_scope_pairs(partitions)
    requested_providers = set(query.providers)
    requested_venues = set(query.venues)
    explicitly_requested = bool(requested_providers or requested_venues)

    if explicitly_requested:
        # A requested dimension is combined with the OTHER published values:
        # that combination is what the caller asked for, so an unobserved one is
        # a typed absence rather than an invention.
        providers = query.providers or tuple(
            sorted({provider for provider, _ in published})
        )
        venues = query.venues or tuple(sorted({venue for _, venue in published}))
        pairs = [(provider, venue) for provider in providers for venue in venues]
    else:
        pairs = sorted(published)

    produced_scopes = {(row.provider, row.venue) for row in selected}

    if query.instruments:
        instrument_axes: dict[tuple[str, str], tuple[str, ...]] = {
            pair: tuple(query.instruments) for pair in pairs
        }
    else:
        seen: dict[tuple[str, str], set[str]] = {}
        for row in rows:
            seen.setdefault((row.provider, row.venue), set()).add(
                row.native_instrument
            )
        instrument_axes = {
            pair: tuple(sorted(seen.get(pair, ()))) or (None,) for pair in pairs
        }

    absent: list[QueryAbsence] = []
    for pair in pairs:
        provider, venue = pair
        for instrument in instrument_axes[pair]:
            reasons = exclusions.get((provider, venue, instrument), {})
            # SCOPE_NOT_OBSERVED says the scope itself produced nothing, so it is
            # never used to describe a scope that DID produce a row.
            typed = {
                reason: ids
                for reason, ids in reasons.items()
                if reason != "SCOPE_NOT_OBSERVED"
            }
            if typed:
                reason, ids = max(
                    typed.items(), key=lambda item: (len(item[1]), item[0])
                )
                named = tuple(sorted(set(ids)))
                if reason == "REVISION_NOT_YET_KNOWN" and not named:
                    named = tuple(sorted(set(deferred)))
                absent.append(
                    QueryAbsence(
                        provider=provider,
                        venue=venue,
                        native_instrument=instrument,
                        reason=reason,
                        record_ids=named,
                    )
                )
                continue
            if pair in produced_scopes:
                continue
            if pair not in published and not explicitly_requested:
                continue
            absent.append(
                QueryAbsence(
                    provider=provider,
                    venue=venue,
                    native_instrument=instrument,
                    reason="SCOPE_NOT_OBSERVED",
                )
            )
    return absent


# ---------------------------------------------------------------------------
# Projection
# ---------------------------------------------------------------------------


def _query_row(row: T1BaseEnvelope, query: T1Query) -> T1QueryRow:
    dump = row.model_dump(mode="json")
    projection = {name: dump.get(name) for name in query.requested_fields}
    return T1QueryRow(
        record=row,
        revision_id=row.source_revision_id,
        market_available_at=row.time.market_available_at,
        superseded_record_ids=(
            (row.supersedes_t1_record_id,) if row.supersedes_t1_record_id else ()
        ),
        projection=projection,
    )
