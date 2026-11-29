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

from datetime import datetime, timedelta
from typing import Iterable

from ...contracts.enums import SensorFamily
from ...storage import CoverageState, StorageEncoding
from ..consumer.replay_binding import (
    ReplayBindingRefusal,
    ReplayEvidenceRecordBinding,
    VerifiedArtifactEvidence,
    bind_replay_evidence,
    replay_binding_state,
    unbound_evidence_verdict,
)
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
    QueryRecordExclusion,
    QueryRefusal,
    ReplayBindingSummary,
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


def query_t1(
    query: T1Query,
    *,
    generations: T1GenerationWriter,
    replay_bindings: Iterable[ReplayEvidenceRecordBinding] = (),
    replay_artifacts: VerifiedArtifactEvidence | None = None,
    replay_cutoff: datetime | None = None,
) -> T1QueryResult:
    """Resolve one canonical T1 query.  Every refusal is named, none is silent.

    ``replay_bindings`` are the per-record bindings a consumer already holds;
    when any are supplied, each selected row's OWN binding decides, and the
    global ``REPLAY_RECORD_BINDING_ESTABLISHED`` boolean is not consulted.  With
    no bindings the documented unresolved-contract path is unchanged.
    """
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

    # A scope filter and a record exclusion are different facts.  A row outside
    # the requested scope was never observed IN that scope, so it may not
    # describe the scope's records (W2-F3).
    scope_rows = [row for row in rows if _scope_matches(row, query)]

    # Each excluded RECORD is recorded with its typed reason AND its own
    # identifier, inside the scope it was observed in.  An absence that names no
    # row cannot distinguish a withheld revision from a scope that never
    # produced one, and a scope that produced rows is never absent.
    exclusions: dict[tuple[str, str, str | None], dict[str, list[str]]] = {}
    visible: list[T1BaseEnvelope] = []
    deferred: list[str] = []
    for row in scope_rows:
        reason = _exclusion_reason(row, query)
        if reason is None:
            visible.append(row)
            continue
        if reason == "REVISION_NOT_YET_KNOWN" and row.t1_record_id:
            deferred.append(row.t1_record_id)
        _record_exclusion(
            exclusions,
            row,
            reason,
            row.t1_record_id,
        )

    selected, selection_refusals, selection_exclusions = _select_revisions(
        visible, query
    )
    refusals: list[QueryRefusal] = list(selection_refusals)
    _merge_exclusions(exclusions, selection_exclusions)

    doubles = [
        row
        for row in selected
        if row.supersedes_t1_record_id is not None
        and row.supersedes_t1_record_id
        in {other.t1_record_id for other in selected}
    ]
    if doubles:
        refusals.append(QueryRefusal.SUPERSESSION_DOUBLE_COUNT)
        for row in doubles:
            _record_exclusion(
                exclusions, row, "SUPERSEDED_BY_SELECTED_REVISION", row.t1_record_id
            )
        selected = [
            row for row in selected if row not in doubles
        ]

    integration_state: str | None = None
    binding_summaries: list[ReplayBindingSummary] = []
    if query.require_replay_eligibility:
        # The requirement is ABSOLUTE: every admitted record needs its own
        # verdict.  The integration boolean describes a capability and can never
        # stand in for a record's evidence, so a ``True`` flag with no bindings
        # is still a refusal -- otherwise the flag itself would be an
        # authorization, which is exactly what it may not be (Wave 4 R2).
        by_record: dict[str, list[ReplayEvidenceRecordBinding]] = {}
        for binding in replay_bindings:
            by_record.setdefault(binding.record_id, []).append(binding)
        cutoff = replay_cutoff or query.knowledge_cutoff
        kept: list[T1BaseEnvelope] = []
        for row in selected:
            candidates = by_record.get(row.t1_record_id or "", [])
            if len(candidates) > 1:
                # Two bindings for one record are a contradiction: whichever is
                # read first would become the answer.
                summary_state = replay_binding_state().value
                failures: tuple[str, ...] = (
                    ReplayBindingRefusal.DUPLICATE_BINDINGS.value,
                )
                bound = False
            else:
                binding = candidates[0] if candidates else None
                if binding is None or replay_artifacts is None or cutoff is None:
                    verdict = unbound_evidence_verdict()
                else:
                    verdict = bind_replay_evidence(
                        binding,
                        record=row,
                        artifacts=replay_artifacts,
                        expected_cutoff=cutoff,
                        expected_revision_id=row.source_revision_id,
                    )
                summary_state = verdict.state.value
                failures = tuple(
                    failure.value for failure in verdict.failures
                )
                bound = verdict.bound
            binding_summaries.append(
                ReplayBindingSummary(
                    record_id=row.t1_record_id or "",
                    state=summary_state,
                    bound=bound,
                    failures=failures,
                )
            )
            if bound:
                kept.append(row)
            else:
                _record_exclusion(
                    exclusions, row, "REPLAY_BINDING_UNRESOLVED", row.t1_record_id
                )
        if len(kept) != len(selected):
            refusals.append(QueryRefusal.REPLAY_BINDING_UNRESOLVED)
            integration_state = "INTEGRATION_REQUIRED"
        selected = kept

    absences = _scope_absences(partitions, query, scope_rows)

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
        record_exclusions=_exclusion_models(exclusions),
        replay_binding_verdicts=tuple(binding_summaries),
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


def _scope_matches(row: T1BaseEnvelope, query: T1Query) -> bool:
    """Whether the row was observed in the scope the caller asked about."""
    if query.providers and row.provider not in query.providers:
        return False
    if query.venues and row.venue not in query.venues:
        return False
    if query.instruments and row.native_instrument not in query.instruments:
        return False
    if (
        query.contract_instance_id is not None
        and row.contract_instance_id != query.contract_instance_id
    ):
        return False
    return True


def _exclusion_reason(row: T1BaseEnvelope, query: T1Query) -> str | None:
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
) -> tuple[
    list[T1BaseEnvelope],
    list[QueryRefusal],
    dict[tuple[str, str, str | None], dict[str, list[str]]],
]:
    buckets: dict[tuple[str, ...], list[T1BaseEnvelope]] = {}
    for row in rows:
        buckets.setdefault(_identity_key(row), []).append(row)

    selected: list[T1BaseEnvelope] = []
    refusals: list[QueryRefusal] = []
    excluded: dict[tuple[str, str, str | None], dict[str, list[str]]] = {}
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
            _exclude_members(excluded, members, "AMBIGUOUS_REVISION")
            continue
        if query.revision_mode is QueryRevisionMode.ERROR_ON_AMBIGUITY:
            refusals.append(QueryRefusal.AMBIGUOUS_REVISION)
            _exclude_members(excluded, members, "AMBIGUOUS_REVISION")
            continue
        if any(member.time.market_available_at is None for member in members):
            refusals.append(QueryRefusal.KNOWLEDGE_TIME_MISSING)
            _exclude_members(excluded, members, "TIME_BLOCKED")
            continue
        chosen = max(
            members,
            key=lambda member: (
                member.time.market_available_at,
                member.source_revision_id or "",
            ),
        )
        selected.append(chosen)
        older = [member for member in members if member is not chosen]
        if older:
            # An older revision of the SAME observation was not withheld: it was
            # superseded.  Withholding describes evidence not yet knowable, and
            # conflating the two would call a visible fact future evidence.
            _exclude_members(excluded, older, "SUPERSEDED_BY_SELECTED_REVISION")
    return selected, refusals, excluded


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
    scope_rows: list,
) -> list[QueryAbsence]:
    """Absences for scopes that produced NO row at all.

    A scope that produced rows is OBSERVED, however many of its records were
    excluded: that story belongs to ``record_exclusions``, never to an absence
    (W2-F3).  Scopes are never invented by crossing two independently observed
    sets (W2-F4): only a dimension the CALLER named is combined with published
    evidence, and an instrument axis is only ever taken from what the caller
    requested or from rows actually present.
    """
    published = _published_scope_pairs(partitions)
    published_providers = {provider for provider, _ in published}
    published_venues = {venue for _, venue in published}

    if query.providers and query.venues:
        pairs = [
            (provider, venue)
            for provider in query.providers
            for venue in query.venues
        ]
    elif query.providers:
        pairs = [
            (provider, venue)
            for provider in query.providers
            for venue in sorted(published_venues)
        ]
    elif query.venues:
        pairs = [
            (provider, venue)
            for provider in sorted(published_providers)
            for venue in query.venues
        ]
    else:
        pairs = sorted(published)

    observed_pairs = {(row.provider, row.venue) for row in scope_rows}
    observed_tuples = {
        (row.provider, row.venue, row.native_instrument) for row in scope_rows
    }
    instruments_by_pair: dict[tuple[str, str], set[str]] = {}
    for row in scope_rows:
        instruments_by_pair.setdefault((row.provider, row.venue), set()).add(
            row.native_instrument
        )

    absent: list[QueryAbsence] = []
    for pair in sorted(set(pairs)):
        provider, venue = pair
        if query.instruments:
            instruments: tuple[str | None, ...] = tuple(query.instruments)
        else:
            instruments = tuple(sorted(instruments_by_pair.get(pair, ()))) or (None,)
        for instrument in instruments:
            if instrument is None:
                if pair in observed_pairs:
                    continue
            elif (provider, venue, instrument) in observed_tuples:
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
# Exclusion accounting
# ---------------------------------------------------------------------------


def _record_exclusion(
    store: dict[tuple[str, str, str | None], dict[str, list[str]]],
    row: T1BaseEnvelope,
    reason: str,
    record_id: str | None,
) -> None:
    store.setdefault(
        (row.provider, row.venue, row.native_instrument), {}
    ).setdefault(reason, []).append(record_id or "")


def _exclude_members(
    store: dict[tuple[str, str, str | None], dict[str, list[str]]],
    members: list[T1BaseEnvelope],
    reason: str,
) -> None:
    for member in members:
        _record_exclusion(store, member, reason, member.t1_record_id)


def _merge_exclusions(
    target: dict[tuple[str, str, str | None], dict[str, list[str]]],
    source: dict[tuple[str, str, str | None], dict[str, list[str]]],
) -> None:
    for scope, reasons in source.items():
        for reason, ids in reasons.items():
            target.setdefault(scope, {}).setdefault(reason, []).extend(ids)


def _exclusion_models(
    store: dict[tuple[str, str, str | None], dict[str, list[str]]],
) -> tuple[QueryRecordExclusion, ...]:
    """Deterministic record exclusions: one entry per scope and reason.

    Distinct reasons are NEVER collapsed into the most frequent one: a scope
    where one row is stale and another withheld has both facts, and picking one
    would silently discard the other.
    """
    entries: list[QueryRecordExclusion] = []
    for scope in sorted(store, key=lambda item: (item[0], item[1], item[2] or "")):
        provider, venue, instrument = scope
        for reason in sorted(store[scope]):
            ids = tuple(sorted({value for value in store[scope][reason] if value}))
            entries.append(
                QueryRecordExclusion(
                    provider=provider,
                    venue=venue,
                    native_instrument=instrument,
                    reason=reason,
                    record_ids=ids,
                    record_count=len(store[scope][reason]),
                )
            )
    return tuple(entries)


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
