"""SENSOR-B6-I18 — deterministic evidence summaries.

The nine frozen CSV summaries are written from DECISION OBJECTS, never from
hand-typed numbers, and every row is sorted before writing.  Two runs over the same
inputs therefore produce byte-identical files, which is the property that makes the
evidence auditable at all.

Nothing here invents a value: a field the decision did not determine is written as
an empty cell.  An empty cell means "not determined", exactly as ``None`` does in
the models.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from enum import Enum
from pathlib import Path
from types import MappingProxyType
from typing import Any

from .models import (
    CanonicalSensorHealthSnapshot,
    DecisionScope,
    DisagreementResult,
    FailoverDecision,
    OperatingModeDecision,
    ProviderHealthSnapshot,
    QuorumResult,
    T2Eligibility,
)

__all__ = [
    "CSV_SCHEMAS",
    "blocked_window_row",
    "degraded_window_row",
    "dependency_row",
    "disagreement_row",
    "failover_row",
    "provider_health_row",
    "quorum_row",
    "sensor_health_row",
    "t2_eligibility_row",
    "write_evidence_bundle",
]

CSV_SCHEMAS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        "provider_health_summary.csv": (
            "provider_id",
            "as_of",
            "health_status",
            "reachability_state",
            "access_state",
            "schema_state",
            "rate_limit_state",
            "latency_state",
            "free_only_gate_state",
            "observed_sensor_families",
            "evidence_refs",
        ),
        "sensor_health_summary.csv": (
            "sensor_family",
            "instrument_scope",
            "universe_scope",
            "granularity",
            "historical_or_live",
            "use_case",
            "as_of",
            "source_count_raw",
            "source_count_eligible",
            "source_count_independent",
            "venue_count",
            "redundancy_class",
            "operating_mode",
            "quality_status",
            "health_status",
        ),
        "dependency_graph_summary.csv": (
            "source_id",
            "provider_id",
            "venue_id",
            "independence_group_id",
            "depends_on",
            "relation",
            "ambiguous",
        ),
        "quorum_matrix.csv": (
            "policy_id",
            "sensor_family",
            "universe_scope",
            "granularity",
            "historical_or_live",
            "raw_sources",
            "eligible_sources",
            "independent_sources",
            "first_party_sources",
            "third_party_sources",
            "venue_count",
            "quorum_met",
            "redundancy_class",
            "unmet_dimensions",
        ),
        "disagreement_summary.csv": (
            "window_start",
            "window_end",
            "eligible_sources",
            "excluded_sources",
            "disagreement_class",
            "center",
            "spread",
            "normalized_dispersion",
            "interpretation",
        ),
        "failover_scenarios.csv": (
            "requested_scope",
            "failed_source",
            "candidate_replacements",
            "selected_sources",
            "mode_before",
            "mode_after",
            "continuation_allowed",
            "human_review_required",
        ),
        "blocked_windows.csv": (
            "sensor_family",
            "instrument_scope",
            "window_start",
            "window_end",
            "missingness",
            "reasons",
        ),
        "degraded_windows.csv": (
            "sensor_family",
            "instrument_scope",
            "window_start",
            "window_end",
            "mode",
            "blockers",
        ),
        "T2_eligibility_summary.csv": (
            "sensor_family",
            "instrument_scope",
            "window_start",
            "window_end",
            "reconciliation_state",
            "eligible_sources",
            "eligible_independent_groups",
            "allowed_operations",
            "quality_mode",
        ),
    }
)


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, Enum):
        return str(value.value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (tuple, list)):
        return "|".join(_cell(item) for item in value)
    if isinstance(value, float):
        return f"{value:.6f}"
    return str(value)


def _scope_cells(scope: DecisionScope) -> tuple[str, ...]:
    return (
        scope.sensor_family.value,
        "|".join(scope.instrument_scope),
        scope.universe_scope.value,
        scope.granularity.value,
        scope.historical_or_live.value,
        scope.use_case.value,
    )


def provider_health_row(snapshot: ProviderHealthSnapshot) -> tuple[object, ...]:
    return (
        snapshot.provider_id,
        snapshot.as_of,
        snapshot.health_status,
        snapshot.reachability_state,
        snapshot.access_state,
        snapshot.schema_state,
        snapshot.rate_limit_state,
        snapshot.latency_state,
        snapshot.free_only_gate_state,
        snapshot.observed_sensor_families,
        snapshot.evidence_refs,
    )


def sensor_health_row(snapshot: CanonicalSensorHealthSnapshot) -> tuple[object, ...]:
    return (
        *_scope_cells(snapshot.scope),
        snapshot.as_of,
        snapshot.source_count_raw,
        snapshot.source_count_eligible,
        snapshot.source_count_independent,
        snapshot.venue_count,
        snapshot.redundancy_class,
        snapshot.operating_mode,
        snapshot.quality_status,
        snapshot.health_status,
    )


def dependency_row(
    *,
    source_id: str,
    provider_id: str,
    venue_id: str,
    independence_group_id: str,
    depends_on: Iterable[str] = (),
    relation: object = "",
    ambiguous: bool = False,
) -> tuple[object, ...]:
    return (
        source_id,
        provider_id,
        venue_id,
        independence_group_id,
        tuple(depends_on),
        relation,
        ambiguous,
    )


def quorum_row(result: QuorumResult) -> tuple[object, ...]:
    scope = result.scope
    return (
        result.policy_id,
        scope.sensor_family.value,
        scope.universe_scope.value,
        scope.granularity.value,
        scope.historical_or_live.value,
        result.raw_source_count,
        result.eligible_source_count,
        result.independent_source_count,
        result.first_party_count,
        result.third_party_count,
        result.venue_count,
        result.quorum_met,
        result.redundancy_class,
        result.unmet_dimensions,
    )


def disagreement_row(result: DisagreementResult) -> tuple[object, ...]:
    return (
        result.window_start,
        result.window_end,
        result.eligible_sources,
        tuple(entry.source_id for entry in result.excluded_sources),
        result.disagreement_class,
        result.center,
        result.spread,
        result.normalized_dispersion,
        result.disagreement_interpretation,
    )


def failover_row(decision: FailoverDecision) -> tuple[object, ...]:
    return (
        decision.requested_scope,
        decision.failed_source,
        decision.candidate_replacements,
        tuple(source.source_id for source in decision.selected_sources),
        decision.mode_before,
        decision.mode_after,
        decision.continuation_allowed,
        decision.human_review_required,
    )


def blocked_window_row(
    *,
    scope: DecisionScope,
    window_start: datetime,
    window_end: datetime,
    missingness: object,
    reasons: Iterable[object] = (),
) -> tuple[object, ...]:
    return (
        scope.sensor_family.value,
        "|".join(scope.instrument_scope),
        window_start,
        window_end,
        missingness,
        tuple(reasons),
    )


def degraded_window_row(
    *,
    decision: OperatingModeDecision,
    window_start: datetime,
    window_end: datetime,
) -> tuple[object, ...]:
    return (
        decision.scope.sensor_family.value,
        "|".join(decision.scope.instrument_scope),
        window_start,
        window_end,
        decision.mode,
        decision.blockers,
    )


def t2_eligibility_row(eligibility: T2Eligibility) -> tuple[object, ...]:
    return (
        eligibility.scope.sensor_family.value,
        "|".join(eligibility.scope.instrument_scope),
        eligibility.window_start,
        eligibility.window_end,
        eligibility.reconciliation_state,
        eligibility.eligible_source_ids,
        eligibility.eligible_independent_groups,
        eligibility.allowed_operations,
        eligibility.quality_mode,
    )


def write_evidence_bundle(
    directory: str | Path,
    tables: Mapping[str, Sequence[Sequence[object]]],
) -> tuple[Path, ...]:
    """Write the nine frozen summaries, sorted and newline-stable.

    Refuses an unknown table name or a row of the wrong width: a summary with a
    silently shifted column would be worse than a missing one.
    """
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    unknown = set(tables) - set(CSV_SCHEMAS)
    if unknown:
        raise KeyError(f"unknown evidence tables: {sorted(unknown)}")

    for name, header in CSV_SCHEMAS.items():
        rows = tables.get(name, ())
        formatted: list[tuple[str, ...]] = []
        for row in rows:
            cells = tuple(_cell(value) for value in row)
            if len(cells) != len(header):
                raise ValueError(
                    f"{name}: row has {len(cells)} cells, header has {len(header)}"
                )
            formatted.append(cells)
        formatted.sort()
        path = target / name
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(header)
            writer.writerows(formatted)
        written.append(path)
    return tuple(written)
