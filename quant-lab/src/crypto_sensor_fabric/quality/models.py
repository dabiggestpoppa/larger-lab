"""SENSOR-B6-I01 — immutable Bloc 6 decision models.

Every object the frozen Bloc 6 books name (``bloc_06/07`` §2) is defined here
once, so that each later checkpoint adds BEHAVIOUR rather than shape.

Three laws are structural rather than documentary:

1. **No decision object without its scope and its versions** (F2, F22, G12).
   :class:`ScopedDecision` requires a :class:`DecisionScope` and a
   :class:`DecisionVersions`; a caller that does not know which sensor,
   instrument set, universe tier, granularity, historical/live mode and use case
   it is answering for cannot construct a decision at all.  Provider- and
   feed-level snapshots use :class:`InfrastructureVersions` instead, because
   fabricating a T1 generation for an infrastructure measurement would be a
   false provenance claim — they are explicitly NOT sensor-scope decisions.
2. **Counts cannot lie.**  ``independent <= eligible <= raw`` is a validator on
   :class:`QuorumResult`, not a convention, so no caller can report redundancy it
   does not have.
3. **No economic composite is representable** (F3, F19, G11).  The T2 object is
   :class:`T2Eligibility`: allowed operations and evidence identity, with no
   numeric field that could be mistaken for a cross-venue value.

Every model is frozen pydantic with ``extra="forbid"``: an unknown field is a
schema contradiction, and a constructed decision is a value, never a mutable
record.  ``canonical_decision_bytes`` serialises two equal decisions to identical
bytes, which is what makes the G12 determinism gate checkable.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from decimal import Decimal
from types import MappingProxyType
from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..contracts.base import coerce_utc
from ..contracts.enums import (
    AccessClass,
    ContractType,
    EvidenceClass,
    NativeOIUnit,
    QualityFlag,
    SensorFamily,
    SemanticEquivalence,
)
from ..normalization.enums import (
    NormalizationQualityFlag,
    QualityDimensionState,
)

from ..normalization.models import T1Quality, canonical_json_bytes
from ..probes.enums import Granularity
from ..storage.enums import CoverageState, RevisionState
from .enums import (
    OPERATING_MODE_RANK,
    QUALITY_DIMENSIONS,
    AlignmentState,
    ComparabilityUse,
    DecisionReason,
    EmptySemantics,
    DisagreementClass,
    ExclusionReason,
    ExpectationState,
    FreeOnlyState,
    FreshnessState,
    GapLayer,
    HardGate,
    HardGateState,
    HealthStatus,
    HistoricalLive,
    IndependenceClass,
    IndependenceConfidence,
    MeasurementOrigin,
    MissingnessState,
    OperatingMode,
    OutlierDisposition,
    ProviderType,
    QualityDimension,
    QualityStatus,
    QuarantineCause,
    ReconciliationState,
    RecoveryStatus,
    RedundancyClass,
    RouteRole,
    ScopeClaim,
    T2Operation,
    UniverseTier,
    UseCase,
)

__all__ = [
    "BatchQualityPass",
    "BatchRowAssessment",
    "CanonicalSensorHealthSnapshot",
    "ComparabilityVerdict",
    "ContinuationPermissions",
    "CoverageSummary",
    "CrossProviderReconciliation",
    "DecisionScope",
    "DecisionVersions",
    "DependencyCollapse",
    "DisagreementResult",
    "ExcludedSource",
    "FailoverDecision",
    "FailoverRoute",
    "FeedHealthSnapshot",
    "FreshnessAssessment",
    "GapRecord",
    "HardGateResult",
    "IndependenceGroup",
    "InfrastructureVersions",
    "MetricEntry",
    "ObservationHealthSnapshot",
    "ObservationRef",
    "OperatingModeDecision",
    "OutlierAssessment",
    "PairwiseDifference",
    "ProviderHealthSnapshot",
    "QualityAssessment",
    "QualityModelBase",
    "QualityVector",
    "QuarantineRecord",
    "QuorumPolicy",
    "QuorumResult",
    "RecoveryState",
    "RecoveryTransition",
    "RejectedSource",
    "RouteTable",
    "RoutingDecision",
    "ScopedDecision",
    "SelectedSource",
    "SourceCandidate",
    "SourceDependencyGraph",
    "SourceNode",
    "T2Eligibility",
    "canonical_decision_bytes",
]


class QualityModelBase(BaseModel):
    """Fail-closed base: an unknown field is a schema contradiction."""

    model_config = ConfigDict(extra="forbid")


class FrozenQualityModel(QualityModelBase):
    """A decision input/output is a value, never a mutable record."""

    model_config = ConfigDict(extra="forbid", frozen=True)


def canonical_decision_bytes(model: BaseModel) -> bytes:
    """Deterministic serialisation of a quality decision (G12).

    Reuses the accepted Bloc 5 canonicaliser so a Bloc 6 decision and a Bloc 5
    envelope share one byte contract: sorted keys, enum values as strings, UTC
    ISO-8601 timestamps, no ``repr`` and no wall clock.
    """
    return canonical_json_bytes(model)


# ---------------------------------------------------------------------------
# Scope and version lineage (F2, F22, G12)
# ---------------------------------------------------------------------------


class DecisionScope(FrozenQualityModel):
    """The complete scope key a quality answer is valid for (F2, G10).

    Every field is mandatory.  A defaulted scope field is a claim, so the model
    refuses to guess: ``universe_scope`` is not inferred from the instruments,
    ``granularity`` is not inherited from the data, and ``use_case`` is not
    "whatever the caller meant".
    """

    sensor_family: SensorFamily
    instrument_scope: tuple[str, ...] = Field(min_length=1)
    universe_scope: UniverseTier
    granularity: Granularity
    historical_or_live: HistoricalLive
    use_case: UseCase

    @model_validator(mode="after")
    def _scope_laws(self) -> DecisionScope:
        for name in ("instrument_scope",):
            values = getattr(self, name)
            if any(not str(value).strip() for value in values):
                raise ValueError(f"{name} contains a blank entry")
            if len(set(values)) != len(values):
                raise ValueError(f"{name} contains duplicates")
        return self

    @property
    def key(self) -> tuple[str, ...]:
        """Stable cache/serialisation key for this scope."""
        return (
            self.sensor_family.value,
            "|".join(sorted(self.instrument_scope)),
            self.universe_scope.value,
            self.granularity.value,
            self.historical_or_live.value,
            self.use_case.value,
        )


class DecisionVersions(FrozenQualityModel):
    """Version lineage every sensor-scope quality decision must carry (F22).

    The four frozen axes are mandatory: quality policy, dependency graph,
    comparability registry, T1 generation.  ``quorum_policy_id`` is required by
    ``bloc_06/04`` §17.  A decision that cannot name these cannot be replayed, so
    it cannot be constructed.
    """

    quality_policy_version: str = Field(min_length=1)
    dependency_graph_version: str = Field(min_length=1)
    comparability_registry_version: str = Field(min_length=1)
    t1_generation: str = Field(min_length=1)
    quorum_policy_id: str = Field(min_length=1)
    reconciliation_version: str | None = None

    @property
    def key(self) -> tuple[str, ...]:
        return (
            self.quality_policy_version,
            self.dependency_graph_version,
            self.comparability_registry_version,
            self.t1_generation,
            self.quorum_policy_id,
            self.reconciliation_version or "",
        )


class InfrastructureVersions(FrozenQualityModel):
    """Version lineage for provider/feed infrastructure snapshots.

    Provider reachability is measured from a RECORDED readiness matrix, not from
    a T1 row, so it carries the readiness matrix version instead of a T1
    generation.  Claiming a T1 generation here would be false provenance, and
    F22's four axes are mandatory only where a decision is about T1 evidence.
    """

    quality_policy_version: str = Field(min_length=1)
    readiness_matrix_version: str = Field(min_length=1)


class ScopedDecision(FrozenQualityModel):
    """Base for every decision that asserts something about T1 evidence."""

    scope: DecisionScope
    versions: DecisionVersions
    reason_codes: tuple[DecisionReason, ...] = ()
    quality_flags: tuple[QualityFlag, ...] = ()
    calculated_at: datetime | None = None

    @field_validator("calculated_at")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        return coerce_utc(value) if value is not None else None

    @model_validator(mode="after")
    def _unique_sets(self) -> ScopedDecision:
        if len(set(self.reason_codes)) != len(self.reason_codes):
            raise ValueError("reason_codes contains duplicates")
        if len(set(self.quality_flags)) != len(self.quality_flags):
            raise ValueError("quality_flags contains duplicates")
        return self


class InfrastructureDecision(FrozenQualityModel):
    """Base for provider/feed decisions (F1: not sensor-scope decisions)."""

    versions: InfrastructureVersions
    reason_codes: tuple[DecisionReason, ...] = ()
    quality_flags: tuple[QualityFlag, ...] = ()
    calculated_at: datetime | None = None

    @field_validator("calculated_at")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        return coerce_utc(value) if value is not None else None


# ---------------------------------------------------------------------------
# Health snapshots (F1, G1, G10)
# ---------------------------------------------------------------------------


class ProviderHealthSnapshot(InfrastructureDecision):
    """Provider-level operational status (``bloc_06/01`` §4.1).

    Provider health is a PROVIDER-scope statement and deliberately carries no
    sensor scope: it can never be read as "the liquidation sensor is fine"
    (F1/G1).  Every axis is its own field so a single ``is_ok`` cannot hide which
    one failed.
    """

    provider_id: str = Field(min_length=1)
    as_of: datetime
    reachability_state: HealthStatus
    access_state: HealthStatus
    schema_state: HealthStatus
    rate_limit_state: HealthStatus
    latency_state: HealthStatus
    free_only_gate_state: FreeOnlyState
    recent_error_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    last_success_at: datetime | None = None
    last_failure_at: datetime | None = None
    health_status: HealthStatus
    observed_sensor_families: tuple[SensorFamily, ...] = ()
    evidence_refs: tuple[str, ...] = ()

    @field_validator("as_of", "last_success_at", "last_failure_at")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        return coerce_utc(value) if value is not None else None

    @model_validator(mode="after")
    def _law(self) -> ProviderHealthSnapshot:
        if (
            self.health_status is HealthStatus.HEALTHY
            and self.free_only_gate_state is not FreeOnlyState.PASS
        ):
            raise ValueError(
                "a provider cannot be HEALTHY while the free-only gate did not "
                "pass: access is a precondition, not a warning"
            )
        if len(set(self.observed_sensor_families)) != len(
            self.observed_sensor_families
        ):
            raise ValueError("observed_sensor_families contains duplicates")
        return self


class FeedHealthSnapshot(InfrastructureDecision):
    """Endpoint/feed-family health (``bloc_06/01`` §4.2).

    A feed is ``provider x sensor family``.  Schema drift, pagination and
    coverage are separate fields because a feed can be reachable, fresh and
    still unusable for strict history.
    """

    provider_id: str = Field(min_length=1)
    feed_id: str = Field(min_length=1)
    sensor_families: tuple[SensorFamily, ...] = Field(min_length=1)
    as_of: datetime
    freshness_state: FreshnessState
    schema_state: HealthStatus
    pagination_state: str = Field(min_length=1)
    coverage_state: CoverageState
    latency_ms: float | None = Field(default=None, ge=0.0)
    error_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    health_status: HealthStatus
    evidence_refs: tuple[str, ...] = ()

    @field_validator("as_of")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        return coerce_utc(value)

    @model_validator(mode="after")
    def _law(self) -> FeedHealthSnapshot:
        if len(set(self.sensor_families)) != len(self.sensor_families):
            raise ValueError("sensor_families contains duplicates")
        return self


#: Absence states that assert NO row exists at all.  The blocked states are
#: deliberately absent from this set: a retained-but-blocked row is present
#: evidence, not an absent window.
_ROW_FREE_ABSENCE_STATES: frozenset[MissingnessState] = frozenset(
    {
        MissingnessState.GAP_DETECTED,
        MissingnessState.PROVIDER_EMPTY_CONFIRMED,
        MissingnessState.HISTORY_UNAVAILABLE,
        MissingnessState.UNSUPPORTED,
    }
)


class ObservationHealthSnapshot(ScopedDecision):
    """Provider x venue x instrument x sensor x window health (§4.3).

    ``t1_quality`` is carried VERBATIM.  Bloc 6 derives operational health from
    the eight frozen T1 dimensions; it never overwrites them
    (``bloc_05/07`` §6).
    """

    provider_id: str = Field(min_length=1)
    venue_id: str = Field(min_length=1)
    native_instrument: str = Field(min_length=1)
    t1_record_id: str | None = None
    window_start: datetime
    window_end: datetime
    expected_observation_state: MissingnessState
    observed_row_count: int = Field(ge=0)
    freshness_seconds: float | None = Field(default=None, ge=0.0)
    completeness_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    integrity_state: QualityDimensionState
    semantic_state: QualityDimensionState
    revision_state: RevisionState
    quality_status: HealthStatus
    t1_quality: T1Quality
    normalization_flags: tuple[NormalizationQualityFlag, ...] = ()
    lineage_refs: tuple[str, ...] = ()

    @field_validator("window_start", "window_end")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        return coerce_utc(value)

    @model_validator(mode="after")
    def _law(self) -> ObservationHealthSnapshot:
        if self.window_end <= self.window_start:
            raise ValueError("window_end must be after window_start")
        presence = self.expected_observation_state.value in {
            "OBSERVED",
            "VALID_ZERO",
            "LATE",
        }
        if presence and self.observed_row_count == 0:
            raise ValueError(
                "a presence missingness state with zero rows is a contradiction: "
                "VALID_ZERO needs the provider's zero row, not an empty window"
            )
        # A window with genuinely no evidence cannot report rows.  A BLOCKED state
        # is different: the row exists and is retained (Bloc 5 quarantine/integrity
        # semantics) but is not usable evidence, so ``observed_row_count`` records
        # presence and ``quality_status`` records that it may not be used.
        if self.expected_observation_state in _ROW_FREE_ABSENCE_STATES:
            if self.observed_row_count > 0:
                raise ValueError(
                    f"{self.expected_observation_state.value} cannot carry rows; "
                    "an absent window that has rows is an exclusion, not an absence"
                )
        return self


class CanonicalSensorHealthSnapshot(ScopedDecision):
    """Quality of the economic sensor family after independence collapse (§4.4).

    This is the first object allowed to say "the sensor is usable": it is scoped
    by family, universe and instrument set, and it reports raw, eligible and
    independent counts side by side so fake redundancy is visible (F4, G3).
    """

    as_of: datetime
    eligible_sources: tuple[str, ...] = ()
    independent_source_groups: tuple[str, ...] = ()
    source_count_raw: int = Field(ge=0)
    source_count_eligible: int = Field(ge=0)
    source_count_independent: int = Field(ge=0)
    venue_count: int = Field(ge=0)
    coverage_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    freshness_score: float | None = Field(default=None, ge=0.0, le=1.0)
    completeness_score: float | None = Field(default=None, ge=0.0, le=1.0)
    independence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    agreement_state: DisagreementClass | None = None
    disagreement_score: float | None = None
    semantic_compatibility_state: SemanticEquivalence
    redundancy_class: RedundancyClass
    operating_mode: OperatingMode
    quality_status: QualityStatus
    health_status: HealthStatus
    evidence_refs: tuple[str, ...] = ()

    @field_validator("as_of")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        return coerce_utc(value)

    @model_validator(mode="after")
    def _counting_law(self) -> CanonicalSensorHealthSnapshot:
        if not (
            self.source_count_independent
            <= self.source_count_eligible
            <= self.source_count_raw
        ):
            raise ValueError(
                "counts must satisfy independent <= eligible <= raw "
                f"(got {self.source_count_independent}/"
                f"{self.source_count_eligible}/{self.source_count_raw})"
            )
        if (
            self.health_status is HealthStatus.HEALTHY
            and self.operating_mode is not OperatingMode.FULL
        ):
            raise ValueError(
                "a canonical sensor cannot be HEALTHY below FULL mode: degraded "
                "coverage is a health statement, not a footnote"
            )
        return self


# ---------------------------------------------------------------------------
# Expectations, freshness, gaps (I02, I03)
# ---------------------------------------------------------------------------


class ObservationExpectation(FrozenQualityModel):
    """The expectation model a gap is measured against (``bloc_06/03`` §3).

    No gap can be declared without one, which is why the cadence is required and
    the lifecycle bounds are explicit rather than inferred from data presence.
    """

    provider_id: str = Field(min_length=1)
    feed_id: str = Field(min_length=1)
    sensor_family: SensorFamily
    instrument_id: str = Field(min_length=1)
    expected_cadence_seconds: int = Field(gt=0)
    allowed_lateness_seconds: int = Field(default=0, ge=0)
    empty_semantics: EmptySemantics
    supported: bool = True
    listed_at: datetime | None = None
    delisted_at: datetime | None = None
    universe_tier: UniverseTier = UniverseTier.U0
    policy_version: str = Field(min_length=1)
    synthetic: bool = True
    notes: str | None = None

    @field_validator("listed_at", "delisted_at")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        return coerce_utc(value) if value is not None else None

    @model_validator(mode="after")
    def _law(self) -> ObservationExpectation:
        if (
            self.listed_at is not None
            and self.delisted_at is not None
            and self.delisted_at <= self.listed_at
        ):
            raise ValueError("delisted_at must be after listed_at")
        return self

    def state_at(self, at: datetime) -> ExpectationState:
        """The lifecycle expectation state for one instant."""
        moment = coerce_utc(at)
        if not self.supported:
            return ExpectationState.NOT_EXPECTED_UNSUPPORTED
        if self.listed_at is not None and moment < self.listed_at:
            return ExpectationState.NOT_EXPECTED_PRE_LISTING
        if self.delisted_at is not None and moment >= self.delisted_at:
            return ExpectationState.NOT_EXPECTED_POST_DELISTING
        if self.expected_cadence_seconds <= 0:  # pragma: no cover - validator
            return ExpectationState.UNKNOWN_CADENCE
        return ExpectationState.EXPECTED

    def expected_windows(
        self, start: datetime, end: datetime
    ) -> tuple[tuple[datetime, datetime], ...]:
        """Cadence-aligned expected windows inside ``[start, end)``.

        Windows are anchored at ``start`` so two callers asking the same question
        get the same grid, and a window is emitted only when the expectation says
        the window is expected at all (a pre-listing request returns nothing,
        instead of a fabricated history of gaps).
        """
        cursor = coerce_utc(start)
        stop = coerce_utc(end)
        if stop <= cursor:
            raise ValueError("end must be after start")
        step = self.expected_cadence_seconds
        windows: list[tuple[datetime, datetime]] = []
        while cursor < stop:
            window_end = cursor + timedelta(seconds=step)
            if window_end > stop:
                break
            if self.state_at(cursor) is ExpectationState.EXPECTED:
                windows.append((cursor, window_end))
            cursor = window_end
        return tuple(windows)


class FreshnessAssessment(FrozenQualityModel):
    """One freshness answer, with the policy thresholds that produced it (§4).

    Thresholds travel WITH the answer so a decision can be replayed against the
    policy that judged it; nothing about freshness is a code literal.
    """

    state: FreshnessState
    expectation_state: ExpectationState
    age_seconds: float | None = Field(default=None, ge=0.0)
    allowed_lateness_seconds: int = Field(ge=0)
    stale_boundary_seconds: int = Field(ge=0)
    policy_version: str = Field(min_length=1)
    reason: DecisionReason


class GapRecord(FrozenQualityModel):
    """One layered gap (``bloc_06/03`` §6, F8).

    The layer is mandatory: "transport failed" and "normalization blocked the
    row" require different repairs, and an unlabelled gap hides which one it is.
    """

    layer: GapLayer
    missingness: MissingnessState
    provider_id: str | None = None
    feed_id: str | None = None
    instrument_id: str | None = None
    window_start: datetime
    window_end: datetime
    expectation_policy_version: str = Field(min_length=1)
    detail: str | None = None
    healing_action: str | None = None

    @field_validator("window_start", "window_end")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        return coerce_utc(value)

    @model_validator(mode="after")
    def _law(self) -> GapRecord:
        if self.window_end <= self.window_start:
            raise ValueError("window_end must be after window_start")
        if self.missingness.value in {"OBSERVED", "VALID_ZERO"}:
            raise ValueError(
                f"{self.missingness.value} is not a gap: a measured zero is an "
                "observation, and registering it as a gap would be zero-erasure "
                "in the opposite direction"
            )
        return self


# ---------------------------------------------------------------------------
# Independence and redundancy (I05, I06, I07)
# ---------------------------------------------------------------------------


class SourceNode(FrozenQualityModel):
    """One node of the versioned source dependency graph (§2, F4).

    ``synthetic`` defaults to ``True`` and may only be ``False`` when the node
    carries an operator admission label: this build writes synthetic registry
    entries, and nothing may be silently promoted to a real provider semantic
    claim.
    """

    source_id: str = Field(min_length=1)
    provider_id: str = Field(min_length=1)
    provider_type: ProviderType
    venue_ids: tuple[str, ...] = Field(min_length=1)
    endpoint_or_archive_id: str = Field(min_length=1)
    upstream_origins: tuple[str, ...] = ()
    aggregates_sources: tuple[str, ...] = ()
    mirrors_source: tuple[str, ...] = ()
    derives_from: tuple[str, ...] = ()
    shared_methodology_ids: tuple[str, ...] = ()
    independence_group_id: str = Field(min_length=1)
    confidence: IndependenceConfidence = IndependenceConfidence.UNKNOWN
    review_status: str = "SYNTHETIC"
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    known_from: datetime | None = None
    synthetic: bool = True
    notes: str | None = None

    @field_validator("valid_from", "valid_to", "known_from")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        return coerce_utc(value) if value is not None else None

    @model_validator(mode="after")
    def _law(self) -> SourceNode:
        for name in (
            "venue_ids",
            "upstream_origins",
            "aggregates_sources",
            "mirrors_source",
            "derives_from",
            "shared_methodology_ids",
        ):
            values = getattr(self, name)
            if len(set(values)) != len(values):
                raise ValueError(f"{name} contains duplicates")
            if any(not str(value).strip() for value in values):
                raise ValueError(f"{name} contains a blank entry")
        if not self.synthetic and self.review_status != "OPERATOR_ADMITTED":
            raise ValueError(
                "a non-synthetic source node requires review_status="
                "OPERATOR_ADMITTED; nothing in a bounded offline build may claim "
                "real provider provenance"
            )
        if (
            self.valid_from is not None
            and self.valid_to is not None
            and self.valid_to <= self.valid_from
        ):
            raise ValueError("valid_to must be after valid_from")
        return self

    @property
    def lineage_known(self) -> bool:
        """Whether upstream composition is evidenced well enough to count."""
        return self.confidence is not IndependenceConfidence.UNKNOWN


class SourceDependencyGraph(FrozenQualityModel):
    """Versioned dependency graph (``bloc_06/02`` §2/§15).

    Edges are PIT-versioned through the node's ``valid_from``/``valid_to``/
    ``known_from``; the graph version is what a decision records (F22).
    """

    version: str = Field(min_length=1)
    nodes: tuple[SourceNode, ...] = Field(min_length=1)
    synthetic: bool = True

    @model_validator(mode="after")
    def _law(self) -> SourceDependencyGraph:
        ids = [node.source_id for node in self.nodes]
        if len(set(ids)) != len(ids):
            raise ValueError("graph contains duplicate source_id values")
        return self

    def node(self, source_id: str) -> SourceNode:
        for node in self.nodes:
            if node.source_id == source_id:
                return node
        raise KeyError(f"source_id {source_id!r} is not in graph {self.version!r}")


class IndependenceGroup(FrozenQualityModel):
    """One collapsed dependency group (``bloc_06/03`` "collapse dependency groups").

    ``contributes_independent_unit`` is False for an ambiguous group: unknown
    lineage may corroborate, but it may not manufacture quorum (F5).
    """

    group_id: str = Field(min_length=1)
    source_ids: tuple[str, ...] = Field(min_length=1)
    relation: IndependenceClass
    confidence: IndependenceConfidence
    contributes_independent_unit: bool
    ambiguous: bool = False


class DependencyCollapse(FrozenQualityModel):
    """Result of collapsing raw sources into independent evidence units."""

    graph_version: str = Field(min_length=1)
    raw_source_count: int = Field(ge=0)
    independent_source_count: int = Field(ge=0)
    corroboration_source_count: int = Field(ge=0)
    groups: tuple[IndependenceGroup, ...] = ()
    ambiguous: bool = False
    redundancy_class: RedundancyClass

    @model_validator(mode="after")
    def _counting_law(self) -> DependencyCollapse:
        if self.independent_source_count > self.raw_source_count:
            raise ValueError(
                "independent_source_count cannot exceed raw_source_count: "
                "collapsing sources never creates evidence"
            )
        if self.corroboration_source_count > self.raw_source_count:
            raise ValueError("corroboration_source_count cannot exceed raw sources")
        return self


class ComparabilityVerdict(FrozenQualityModel):
    """Whether one source may support one use (``bloc_06/02`` §5/§16, F6/F20).

    ``allowed`` is the whole answer for the requested use; the required class set
    travels with it so the refusal is auditable rather than a bare ``False``.
    """

    policy_version: str = Field(min_length=1)
    registry_version: str = Field(min_length=1)
    use: ComparabilityUse
    semantic_class: SemanticEquivalence
    unit_comparable: bool
    methodology_aligned: bool
    dependency_group_distinct: bool
    allowed: bool
    required_classes: tuple[SemanticEquivalence, ...] = ()
    reasons: tuple[DecisionReason, ...] = ()

    @model_validator(mode="after")
    def _law(self) -> ComparabilityVerdict:
        if self.allowed and self.semantic_class in self.required_classes:
            return self
        if self.allowed:
            raise ValueError(
                f"use {self.use.value} was allowed for {self.semantic_class.value}, "
                "which is not in its required class set"
            )
        return self


# ---------------------------------------------------------------------------
# Quorum (I07)
# ---------------------------------------------------------------------------


class SourceCandidate(FrozenQualityModel):
    """One source as offered to quorum evaluation.

    The booleans are MEASUREMENTS made by earlier checkpoints (freshness,
    integrity, comparability, quarantine); quorum does not re-derive them, it
    applies the frozen exclusion list (``bloc_06/02`` §11).
    """

    source_id: str = Field(min_length=1)
    provider_id: str = Field(min_length=1)
    venue_id: str = Field(min_length=1)
    evidence_class: EvidenceClass
    semantic_class: SemanticEquivalence
    independence_group_id: str = Field(min_length=1)
    independence_class: IndependenceClass = IndependenceClass.INDEPENDENT_VENUES
    measurement_origin: MeasurementOrigin = MeasurementOrigin.RAW_MEASURE
    access_allowed: bool = True
    fresh: bool = True
    integrity_ok: bool = True
    schema_ok: bool = True
    semantic_ok: bool = True
    pit_ok: bool = True
    instrument_resolved: bool = True
    revision_ambiguous: bool = False
    history_available: bool = True
    quarantined: bool = False
    ambiguous_lineage: bool = False
    upstream_duplicate: bool = False
    evidence_floor_met: bool = True

    @model_validator(mode="after")
    def _identities_are_not_whitespace(self) -> "SourceCandidate":
        """B6 adjacent: a blank identity is not an identity.

        ``min_length=1`` admits a single space, which then compares unequal to
        every real identity while looking like one; the independence group and
        venue are the fields that decide distinctness, so all four are checked.
        """
        for name in ("source_id", "provider_id", "venue_id", "independence_group_id"):
            value = getattr(self, name)
            if isinstance(value, str) and not value.strip():
                raise ValueError(
                    f"{name} is whitespace-only; a blank identity cannot be "
                    "treated as a distinct source"
                )
        return self

    @property
    def first_party(self) -> bool:
        return self.evidence_class in {
            EvidenceClass.FIRST_PARTY_EXCHANGE,
            EvidenceClass.FIRST_PARTY_AGGREGATOR,
        }


class ExcludedSource(FrozenQualityModel):
    """An excluded source and the exact frozen reason (§11)."""

    source_id: str = Field(min_length=1)
    provider_id: str = Field(min_length=1)
    reason: ExclusionReason
    detail: str | None = None


class QuorumPolicy(FrozenQualityModel):
    """A use-case-specific quorum (``bloc_06/02`` §7/§8, F15).

    There is no global quorum: the key is the frozen six-axis tuple, and a
    policy that does not match the request cannot be applied.
    """

    policy_id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    sensor_family: SensorFamily
    universe_tier: UniverseTier
    use_case: UseCase
    historical_or_live: HistoricalLive
    granularity: Granularity
    instrument_family: str = Field(min_length=1)
    minimum_eligible_sources: int = Field(ge=0)
    minimum_independent_sources: int = Field(ge=0)
    minimum_first_party_sources: int = Field(ge=0)
    allow_partial_mode: bool = True
    allow_research_only: bool = False
    allowed_modes: tuple[OperatingMode, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _law(self) -> QuorumPolicy:
        if self.minimum_independent_sources > self.minimum_eligible_sources:
            raise ValueError(
                "minimum_independent_sources cannot exceed "
                "minimum_eligible_sources: independent sources are a subset of "
                "eligible ones"
            )
        if self.minimum_first_party_sources > self.minimum_independent_sources:
            raise ValueError(
                "minimum_first_party_sources cannot exceed "
                "minimum_independent_sources"
            )
        if OperatingMode.FULL not in self.allowed_modes:
            raise ValueError("a quorum policy that can never reach FULL is a block")
        if len(set(self.allowed_modes)) != len(self.allowed_modes):
            raise ValueError("allowed_modes contains duplicates")
        return self

    def matches(self, scope: DecisionScope) -> bool:
        """Whether this policy is the one the request asked for (F15).

        ``instrument_family`` is a policy-key dimension, not a scope field: a
        request names instruments, and the policy names the family those
        instruments belong to, so the family is resolved by the caller's policy
        lookup rather than compared here.
        """
        return (
            self.sensor_family is scope.sensor_family
            and self.universe_tier is scope.universe_scope
            and self.use_case is scope.use_case
            and self.historical_or_live is scope.historical_or_live
            and self.granularity is scope.granularity
        )


class QuorumResult(ScopedDecision):
    """Independence-aware quorum outcome (``bloc_06/02`` §10, G3).

    ``independent <= eligible <= raw`` is enforced, and ``RX`` is a distinct
    answer from an honest low count: unknown lineage is not one source, it is an
    independence claim that cannot be made (F5).
    """

    policy_id: str = Field(min_length=1)
    raw_source_count: int = Field(ge=0)
    eligible_source_count: int = Field(ge=0)
    independent_source_count: int = Field(ge=0)
    first_party_count: int = Field(ge=0)
    third_party_count: int = Field(ge=0)
    community_count: int = Field(ge=0)
    venue_count: int = Field(ge=0)
    excluded_sources: tuple[ExcludedSource, ...] = ()
    redundancy_class: RedundancyClass
    quorum_met: bool
    unmet_dimensions: tuple[str, ...] = ()
    #: B6 I07-04: a single independent source is research-only by LAW, and the
    #: label says so instead of leaving the consumer to infer it from a gate.
    single_source_research_only: bool = False

    @model_validator(mode="after")
    def _counting_law(self) -> QuorumResult:
        if not (
            self.independent_source_count
            <= self.eligible_source_count
            <= self.raw_source_count
        ):
            raise ValueError(
                "counts must satisfy independent <= eligible <= raw "
                f"(got {self.independent_source_count}/"
                f"{self.eligible_source_count}/{self.raw_source_count})"
            )
        if self.first_party_count > self.eligible_source_count:
            raise ValueError("first_party_count cannot exceed eligible sources")
        if self.quorum_met and self.unmet_dimensions:
            raise ValueError("a met quorum cannot name unmet dimensions")
        if not self.quorum_met and not self.unmet_dimensions:
            raise ValueError(
                "an unmet quorum must name which dimension failed; otherwise the "
                "caller cannot tell a coverage gap from a fake-redundancy gap"
            )
        return self


# ---------------------------------------------------------------------------
# Disagreement (I08)
# ---------------------------------------------------------------------------


class PairwiseDifference(FrozenQualityModel):
    """One comparable pair's difference, kept rather than collapsed."""

    source_a: str = Field(min_length=1)
    source_b: str = Field(min_length=1)
    difference: Decimal


class OutlierAssessment(FrozenQualityModel):
    """One outlier's disposition and the diagnostics that justified it (§11).

    A disposition other than ``ECONOMIC_OUTLIER_KEEP`` requires at least one
    diagnostic: peer disagreement alone is not evidence of bad data (G7).
    """

    source_id: str = Field(min_length=1)
    departure: Decimal
    disposition: OutlierDisposition
    diagnostics: tuple[DecisionReason, ...] = ()

    @model_validator(mode="after")
    def _law(self) -> OutlierAssessment:
        if self.disposition is not OutlierDisposition.ECONOMIC_OUTLIER_KEEP:
            if not self.diagnostics:
                raise ValueError(
                    f"{self.disposition.value} requires an explicit diagnostic: "
                    "a source is never quarantined for disagreeing with peers"
                )
        return self


class DisagreementResult(ScopedDecision):
    """Cross-source disagreement, with its eligible set made explicit (§8/§9).

    Only observations that passed alignment, scope, semantics, units and the
    quality floor enter ``eligible_sources``; a non-comparable observation can
    appear in the result as a visible exclusion but never in the numeric set
    (F12, G4).
    """

    window_start: datetime
    window_end: datetime
    eligible_sources: tuple[str, ...] = ()
    excluded_sources: tuple[ExcludedSource, ...] = ()
    comparison_method: str = Field(min_length=1)
    center: Decimal | None = None
    spread: Decimal | None = None
    normalized_dispersion: float | None = None
    pairwise_differences: tuple[PairwiseDifference, ...] = ()
    sign_agreement: bool | None = None
    rank_agreement: float | None = Field(default=None, ge=0.0, le=1.0)
    outliers: tuple[OutlierAssessment, ...] = ()
    disagreement_class: DisagreementClass
    disagreement_interpretation: str = Field(min_length=1)

    @field_validator("window_start", "window_end")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        return coerce_utc(value)

    @model_validator(mode="after")
    def _law(self) -> DisagreementResult:
        if self.window_end <= self.window_start:
            raise ValueError("window_end must be after window_start")
        excluded = {entry.source_id for entry in self.excluded_sources}
        if excluded & set(self.eligible_sources):
            raise ValueError(
                "a source cannot be both eligible for comparison and excluded"
            )
        if (
            self.disagreement_class is DisagreementClass.INSUFFICIENT_COMPARABLE_SOURCES
            and len(self.eligible_sources) >= 2
        ):
            raise ValueError(
                "INSUFFICIENT_COMPARABLE_SOURCES requires fewer than two "
                "comparable sources"
            )
        return self


# ---------------------------------------------------------------------------
# Reconciliation and the T2 boundary (I09)
# ---------------------------------------------------------------------------


class ObservationRef(FrozenQualityModel):
    """One input observation and its semantic/dependency identity."""

    observation_id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    provider_id: str = Field(min_length=1)
    venue_id: str = Field(min_length=1)
    semantic_class: SemanticEquivalence
    independence_group_id: str = Field(min_length=1)
    measurement_origin: MeasurementOrigin = MeasurementOrigin.RAW_MEASURE
    unit_methodology_id: str | None = None
    contract_type: ContractType | None = None
    native_oi_unit: NativeOIUnit | None = None
    exclusion_reason: ExclusionReason | None = None


class MetricEntry(FrozenQualityModel):
    """One named recon diagnostic value (deterministic order, explicit name)."""

    name: str = Field(min_length=1)
    value: Decimal


class CrossProviderReconciliation(ScopedDecision):
    """Cross-provider reconciliation RESULT, never a composite (§3, F3/F19).

    Every frozen state is reachable; ``time_alignment_state``,
    ``unit_alignment_state`` and ``methodology_alignment_state`` stay separate so
    a ``UNIT_MISMATCH`` cannot be reported as a ``TIME_ALIGNMENT_FAILED``.
    """

    window_start: datetime
    window_end: datetime
    input_observations: tuple[ObservationRef, ...] = ()
    eligible_observation_ids: tuple[str, ...] = ()
    excluded_observations: tuple[ExcludedSource, ...] = ()
    time_alignment_state: AlignmentState
    unit_alignment_state: AlignmentState
    methodology_alignment_state: AlignmentState
    dependency_groups: tuple[str, ...] = ()
    comparison_metrics: tuple[MetricEntry, ...] = ()
    reconciliation_state: ReconciliationState

    @field_validator("window_start", "window_end")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        return coerce_utc(value)

    @model_validator(mode="after")
    def _law(self) -> CrossProviderReconciliation:
        if self.window_end <= self.window_start:
            raise ValueError("window_end must be after window_start")
        if (
            self.reconciliation_state is ReconciliationState.UNIT_MISMATCH
            and self.unit_alignment_state is AlignmentState.ALIGNED
        ):
            raise ValueError(
                "UNIT_MISMATCH requires a non-aligned unit_alignment_state: the "
                "state and the measurement must agree"
            )
        if (
            self.reconciliation_state is ReconciliationState.TIME_ALIGNMENT_FAILED
            and self.time_alignment_state is AlignmentState.ALIGNED
        ):
            raise ValueError(
                "TIME_ALIGNMENT_FAILED requires a non-aligned time_alignment_state"
            )
        return self


class CoverageSummary(FrozenQualityModel):
    """Multidimensional coverage, deliberately not compressed (§8).

    Five coordinates plus the frozen ``CoverageState``; ``None`` means "not
    measured", which is different from a measured zero.
    """

    time_coverage: float | None = Field(default=None, ge=0.0, le=1.0)
    instrument_coverage: float | None = Field(default=None, ge=0.0, le=1.0)
    venue_coverage: float | None = Field(default=None, ge=0.0, le=1.0)
    sensor_field_coverage: float | None = Field(default=None, ge=0.0, le=1.0)
    granularity_coverage: float | None = Field(default=None, ge=0.0, le=1.0)
    state: CoverageState = CoverageState.PARTIAL

    @property
    def worst_measured(self) -> float | None:
        measured = [
            value
            for value in (
                self.time_coverage,
                self.instrument_coverage,
                self.venue_coverage,
                self.sensor_field_coverage,
                self.granularity_coverage,
            )
            if value is not None
        ]
        return min(measured) if measured else None


class T2Eligibility(ScopedDecision):
    """The ONLY object Bloc 6 hands to T2 construction (§15, F19, G11).

    It carries eligible source identity and allowed operations.  It has no
    numeric field for a cross-venue value, so a Bloc 6 module cannot manufacture
    one even by accident.
    """

    window_start: datetime
    window_end: datetime
    eligible_source_ids: tuple[str, ...] = ()
    eligible_independent_groups: tuple[str, ...] = ()
    excluded_source_ids: tuple[str, ...] = ()
    semantic_compatibility: SemanticEquivalence
    quality_mode: OperatingMode
    coverage: CoverageSummary
    reconciliation_state: ReconciliationState
    allowed_operations: tuple[T2Operation, ...] = ()

    @field_validator("window_start", "window_end")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        return coerce_utc(value)

    @model_validator(mode="after")
    def _law(self) -> T2Eligibility:
        if self.window_end <= self.window_start:
            raise ValueError("window_end must be after window_start")
        if len(set(self.allowed_operations)) != len(self.allowed_operations):
            raise ValueError("allowed_operations contains duplicates")
        blocked = {
            ReconciliationState.SEMANTIC_MISMATCH,
            ReconciliationState.UNIT_MISMATCH,
            ReconciliationState.TIME_ALIGNMENT_FAILED,
            ReconciliationState.INSUFFICIENT_EVIDENCE,
            ReconciliationState.DATA_QUALITY_CONFLICT,
        }
        if self.reconciliation_state in blocked and self.allowed_operations:
            raise ValueError(
                f"{self.reconciliation_state.value} cannot carry allowed "
                "operations: a mismatched set is not usable evidence"
            )
        if (
            self.quality_mode is OperatingMode.DATA_BLOCKED
            and self.allowed_operations
        ):
            raise ValueError(
                "DATA_BLOCKED cannot carry allowed operations: a blocked evidence "
                "set must not be silently usable downstream"
            )
        if T2Operation.NOTIONAL_SUM in self.allowed_operations:
            if (
                T2Operation.CROSS_VENUE_BREADTH not in self.allowed_operations
                and T2Operation.CROSS_VENUE_CONSENSUS not in self.allowed_operations
            ):
                raise ValueError(
                    "NOTIONAL_SUM requires comparison eligibility as well: sum "
                    "eligibility is at least as strict (F20)"
                )
        return self


# ---------------------------------------------------------------------------
# Quality vector, hard gates, modes (I11, I12)
# ---------------------------------------------------------------------------


class QualityVector(FrozenQualityModel):
    """Twelve quality coordinates, never one scalar (§2/§3, F13).

    Unmeasured coordinates are ``None`` — "not determined" is not zero, and a
    zero would read as a measured failure.
    """

    access_score: float | None = Field(default=None, ge=0.0, le=1.0)
    integrity_score: float | None = Field(default=None, ge=0.0, le=1.0)
    freshness_score: float | None = Field(default=None, ge=0.0, le=1.0)
    completeness_score: float | None = Field(default=None, ge=0.0, le=1.0)
    pit_score: float | None = Field(default=None, ge=0.0, le=1.0)
    identity_score: float | None = Field(default=None, ge=0.0, le=1.0)
    semantic_score: float | None = Field(default=None, ge=0.0, le=1.0)
    independence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    redundancy_score: float | None = Field(default=None, ge=0.0, le=1.0)
    agreement_score: float | None = Field(default=None, ge=0.0, le=1.0)
    coverage_score: float | None = Field(default=None, ge=0.0, le=1.0)
    reproducibility_score: float | None = Field(default=None, ge=0.0, le=1.0)
    blocking_dimensions: tuple[QualityDimension, ...] = ()
    warning_dimensions: tuple[QualityDimension, ...] = ()

    #: Dimension → field.  Explicit because two frozen dimension names do not
    #: follow the ``<name>_score`` pattern (``PIT_VALIDITY`` -> ``pit_score``,
    #: ``IDENTITY_CONFIDENCE`` -> ``identity_score``); a mechanical transform would
    #: raise on those and hide a real coordinate.
    _SCORE_FIELDS: ClassVar[Mapping[QualityDimension, str]] = MappingProxyType(
        {
            QualityDimension.ACCESS: "access_score",
            QualityDimension.INTEGRITY: "integrity_score",
            QualityDimension.FRESHNESS: "freshness_score",
            QualityDimension.COMPLETENESS: "completeness_score",
            QualityDimension.PIT_VALIDITY: "pit_score",
            QualityDimension.IDENTITY_CONFIDENCE: "identity_score",
            QualityDimension.SEMANTIC_CONFIDENCE: "semantic_score",
            QualityDimension.INDEPENDENCE: "independence_score",
            QualityDimension.REDUNDANCY: "redundancy_score",
            QualityDimension.AGREEMENT: "agreement_score",
            QualityDimension.COVERAGE: "coverage_score",
            QualityDimension.REPRODUCIBILITY: "reproducibility_score",
        }
    )

    def score(self, dimension: QualityDimension) -> float | None:
        return getattr(self, self._SCORE_FIELDS[dimension])

    @model_validator(mode="after")
    def _law(self) -> QualityVector:
        overlap = set(self.blocking_dimensions) & set(self.warning_dimensions)
        if overlap:
            raise ValueError(
                f"a dimension cannot be both blocking and a warning: "
                f"{sorted(item.value for item in overlap)}"
            )
        return self


class HardGateResult(FrozenQualityModel):
    """One gate's outcome and the evidence that decided it (G9)."""

    gate: HardGate
    state: HardGateState
    detail: str = Field(min_length=1)


class QualityAssessment(ScopedDecision):
    """Hard gates plus a vector, with the vector explicitly subordinate (§4).

    ``composite_score`` exists only for sorting and is documented as
    non-authoritative; ``quality_status`` is computed from the gates FIRST, so a
    high average can never lift a failed gate (G9).
    """

    vector: QualityVector
    hard_gates: tuple[HardGateResult, ...] = Field(min_length=1)
    quality_status: QualityStatus
    blocking_gates: tuple[HardGate, ...] = ()
    composite_score: float | None = Field(default=None, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _law(self) -> QualityAssessment:
        gates = {result.gate for result in self.hard_gates}
        if len(gates) != len(self.hard_gates):
            raise ValueError("hard_gates contains a duplicate gate")
        failed = {
            result.gate
            for result in self.hard_gates
            if result.state is HardGateState.FAIL
        }
        if failed != set(self.blocking_gates):
            raise ValueError(
                "blocking_gates must name exactly the gates whose state is FAIL"
            )
        if failed and self.quality_status is not QualityStatus.UNUSABLE:
            raise ValueError(
                "a failed hard gate forces UNUSABLE: quality is not "
                "compensatory (G9)"
            )
        if (
            self.quality_status is QualityStatus.HIGH
            and any(
                result.state is not HardGateState.PASS for result in self.hard_gates
            )
        ):
            raise ValueError(
                "HIGH quality requires every hard gate to PASS; an unevaluated "
                "gate is not a pass"
            )
        return self


class ContinuationPermissions(FrozenQualityModel):
    """What the CALLER explicitly permits (§15/§16, F10/F11).

    All default to ``False``: a silent downgrade is forbidden, so the permission
    must arrive as an explicit request.  ``allow_universe_substitution`` is not a
    permission this fabric offers — it exists only to be refused, which is why
    constructing it ``True`` is an error.
    """

    allow_granularity_downgrade: bool = False
    allow_partial_coverage: bool = False
    allow_reduced_quorum: bool = False
    allow_research_only: bool = False
    allow_universe_substitution: bool = False

    @model_validator(mode="after")
    def _law(self) -> ContinuationPermissions:
        if self.allow_universe_substitution:
            raise ValueError(
                "universe substitution is never permitted: a U1 answer must stay "
                "a U1 answer (F11)"
            )
        return self


class OperatingModeDecision(ScopedDecision):
    """The one authoritative mode object for a scope (§6, F14, G8).

    ``inherited_from`` records the parent mode; a child may hold or lower it and
    the validator refuses any upgrade (``bloc_06/04`` §16).
    """

    mode: OperatingMode
    quality_status: QualityStatus
    quorum_met: bool
    coverage: CoverageSummary
    permissions: ContinuationPermissions
    blockers: tuple[DecisionReason, ...] = ()
    inherited_from: OperatingMode | None = None

    @model_validator(mode="after")
    def _law(self) -> OperatingModeDecision:
        if self.inherited_from is not None:
            if OPERATING_MODE_RANK[self.mode] > OPERATING_MODE_RANK[self.inherited_from]:
                raise ValueError(
                    f"mode {self.mode.value} upgrades inherited "
                    f"{self.inherited_from.value}; quality may degrade downstream, "
                    "never improve (F14)"
                )
        if self.mode is OperatingMode.FULL and not self.quorum_met:
            raise ValueError("FULL requires a met quorum")
        if self.mode is OperatingMode.FULL and self.blockers:
            raise ValueError("FULL cannot carry blockers")
        if self.quality_status is QualityStatus.UNUSABLE and self.mode not in {
            OperatingMode.RESEARCH_ONLY,
            OperatingMode.DATA_BLOCKED,
        }:
            raise ValueError(
                "UNUSABLE quality permits only RESEARCH_ONLY or DATA_BLOCKED"
            )
        return self


# ---------------------------------------------------------------------------
# Routing, failover, recovery (I13, I14)
# ---------------------------------------------------------------------------


class FailoverRoute(FrozenQualityModel):
    """A configuration-driven route (§12, F24).

    Historical and live route tables are separate objects: a source may be
    ``HISTORICAL_PRIMARY`` and ``LIVE_SECONDARY`` for the same sensor.
    """

    route_id: str = Field(min_length=1)
    sensor_family: SensorFamily
    historical_or_live: HistoricalLive
    universe_tier: UniverseTier
    granularity: Granularity
    instrument_family: str = Field(min_length=1)
    preferred_sources: tuple[str, ...] = ()
    fallback_sources: tuple[str, ...] = ()
    specialist_sources: tuple[str, ...] = ()
    minimum_semantic_class: SemanticEquivalence
    minimum_evidence_class: EvidenceClass
    minimum_independent_sources: int = Field(ge=0)
    allowed_operating_modes: tuple[OperatingMode, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _law(self) -> FailoverRoute:
        for name in ("preferred_sources", "fallback_sources", "specialist_sources"):
            values = getattr(self, name)
            if len(set(values)) != len(values):
                raise ValueError(f"{name} contains duplicates")
        overlap = (
            set(self.preferred_sources) & set(self.fallback_sources)
        ) | (set(self.preferred_sources) & set(self.specialist_sources))
        if overlap:
            raise ValueError(
                f"a source cannot be both preferred and fallback/specialist: "
                f"{sorted(overlap)}"
            )
        if OperatingMode.FULL not in self.allowed_operating_modes:
            raise ValueError("a route that can never reach FULL is a block")
        return self


class RouteTable(FrozenQualityModel):
    """The versioned historical/live route tables (§14, F24)."""

    version: str = Field(min_length=1)
    historical: tuple[FailoverRoute, ...] = ()
    live: tuple[FailoverRoute, ...] = ()
    synthetic: bool = True

    def routes_for(self, mode: HistoricalLive) -> tuple[FailoverRoute, ...]:
        return self.historical if mode is HistoricalLive.HISTORICAL else self.live


class SelectedSource(FrozenQualityModel):
    """A source in a selected set, WITH its own venue identity (§9, F9).

    ``venue_id`` is the observation's venue, never the venue that failed: this is
    the field that makes "Gate data relabelled as Kraken data" unrepresentable.
    """

    source_id: str = Field(min_length=1)
    provider_id: str = Field(min_length=1)
    venue_id: str = Field(min_length=1)
    role: RouteRole
    semantic_class: SemanticEquivalence
    independence_group_id: str = Field(min_length=1)


class RejectedSource(FrozenQualityModel):
    """A source considered and refused, with the frozen reason."""

    source_id: str = Field(min_length=1)
    provider_id: str = Field(min_length=1)
    reason: ExclusionReason
    detail: str | None = None


class RoutingDecision(ScopedDecision):
    """Result of route selection (§13, G6).

    ``available_granularity`` is reported even when it is worse than requested,
    and ``granularity_downgrade_used`` says whether the caller permitted it — so
    a resolution downgrade can never be implicit (F10).
    """

    route_id: str = Field(min_length=1)
    requested_granularity: Granularity
    available_granularity: Granularity | None = None
    granularity_downgrade_used: bool = False
    selected_sources: tuple[SelectedSource, ...] = ()
    rejected_sources: tuple[RejectedSource, ...] = ()
    mode: OperatingMode
    claim: ScopeClaim
    venue_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _law(self) -> RoutingDecision:
        if self.granularity_downgrade_used and self.mode is OperatingMode.FULL:
            raise ValueError(
                "a granularity downgrade cannot be FULL: the request was not met "
                "as asked (F10)"
            )
        if (
            self.granularity_downgrade_used
            and self.available_granularity is None
        ):
            raise ValueError("a downgrade must report the granularity it used")
        if self.mode is OperatingMode.DATA_BLOCKED and self.selected_sources:
            raise ValueError(
                "DATA_BLOCKED cannot carry selected sources: blocked means no "
                "eligible route (``bloc_06/01`` §13)"
            )
        if self.claim is ScopeClaim.CROSS_VENUE_VALID:
            venues = {source.venue_id for source in self.selected_sources}
            if len(venues) < 2:
                raise ValueError(
                    "a cross-venue claim needs at least two venue-distinct sources "
                    "(F16)"
                )
        return self


class FailoverDecision(ScopedDecision):
    """One failover decision with before/after modes and full rejection reasons.

    Continuation is allowed only when the replacement set is eligible for the
    requested economic sensor, not because a similarly named field exists
    (``bloc_06/01`` §9).
    """

    requested_scope: str = Field(min_length=1)
    failed_source: str = Field(min_length=1)
    candidate_replacements: tuple[str, ...] = ()
    selected_sources: tuple[SelectedSource, ...] = ()
    rejected_sources: tuple[RejectedSource, ...] = ()
    mode_before: OperatingMode
    mode_after: OperatingMode
    continuation_allowed: bool
    human_review_required: bool = False
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        return coerce_utc(value)

    @model_validator(mode="after")
    def _law(self) -> FailoverDecision:
        if self.continuation_allowed and not self.selected_sources:
            raise ValueError("continuation requires a selected source set")
        if (
            not self.continuation_allowed
            and self.mode_after is not OperatingMode.DATA_BLOCKED
        ):
            raise ValueError(
                "a blocked continuation must end in DATA_BLOCKED: prefer an "
                "explicit data wall over fake continuity"
            )
        if self.failed_source in {source.source_id for source in self.selected_sources}:
            raise ValueError("the failed source cannot be part of its own failover")
        return self


class RecoveryTransition(FrozenQualityModel):
    """One auditable recovery transition (§17/§18)."""

    at: datetime
    from_status: RecoveryStatus
    to_status: RecoveryStatus
    reason: DecisionReason

    @field_validator("at")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        return coerce_utc(value)


class RecoveryState(FrozenQualityModel):
    """Anti-flap recovery state for one source (§17, F23).

    A single good response never restores HEALTHY: the frozen stability
    conditions (consecutive successes AND good duration) must be met, which is
    why both counters and ``good_since`` are carried.
    """

    source_id: str = Field(min_length=1)
    status: RecoveryStatus
    consecutive_successes: int = Field(ge=0)
    consecutive_failures: int = Field(ge=0)
    good_since: datetime | None = None
    last_change_at: datetime
    policy_version: str = Field(min_length=1)
    transitions: tuple[RecoveryTransition, ...] = ()

    @field_validator("good_since", "last_change_at")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        return coerce_utc(value) if value is not None else None

    @model_validator(mode="after")
    def _law(self) -> RecoveryState:
        if self.status is RecoveryStatus.HEALTHY and self.good_since is None:
            raise ValueError("HEALTHY requires the instant its good run began")
        if self.status is RecoveryStatus.HEALTHY and self.consecutive_failures:
            raise ValueError("a HEALTHY source has no consecutive failures")
        return self


# ---------------------------------------------------------------------------
# Quarantine (I10)
# ---------------------------------------------------------------------------


class QuarantineRecord(FrozenQualityModel):
    """A scoped, reversible quarantine (§13, F21).

    Scope is ``provider x sensor_family`` (optionally narrowed to feed and
    instrument): a Kraken OI parser error does not quarantine Kraken funding.
    """

    quarantine_id: str = Field(min_length=1)
    provider_id: str = Field(min_length=1)
    venue_id: str | None = None
    sensor_family: SensorFamily
    feed_id: str | None = None
    instrument_id: str | None = None
    cause: QuarantineCause
    evidence_refs: tuple[str, ...] = Field(min_length=1)
    remediation: str = Field(min_length=1)
    created_at: datetime
    policy_version: str = Field(min_length=1)
    released_at: datetime | None = None
    release_evidence_refs: tuple[str, ...] = ()

    @field_validator("created_at", "released_at")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        return coerce_utc(value) if value is not None else None

    @model_validator(mode="after")
    def _law(self) -> QuarantineRecord:
        if self.released_at is not None and not self.release_evidence_refs:
            raise ValueError(
                "releasing a quarantine requires evidence; a silent release would "
                "readmit unverified evidence"
            )
        if (
            self.released_at is not None
            and self.released_at < self.created_at
        ):
            raise ValueError("released_at cannot precede created_at")
        return self

    @property
    def active(self) -> bool:
        return self.released_at is None


# ---------------------------------------------------------------------------
# Batch quality pass (I16)
# ---------------------------------------------------------------------------


class BatchRowAssessment(FrozenQualityModel):
    """One row's verdict inside a batch quality pass.

    ``data_blocked`` is set wherever replay eligibility could not be established,
    so a batch over an unadmitted generation reports a wall rather than a pass.
    """

    t1_record_id: str = Field(min_length=1)
    provider_id: str = Field(min_length=1)
    venue_id: str = Field(min_length=1)
    native_instrument: str = Field(min_length=1)
    missingness: MissingnessState
    quality_status: HealthStatus
    data_blocked: bool
    replay_eligible: bool
    reasons: tuple[DecisionReason, ...] = ()

    @model_validator(mode="after")
    def _law(self) -> BatchRowAssessment:
        if self.data_blocked and self.replay_eligible:
            raise ValueError(
                "a row cannot be both replay-eligible and data-blocked"
            )
        return self


class BatchQualityPass(ScopedDecision):
    """A batch quality pass over one T1 generation (I16).

    The pass states what it covered and how much it could not use.  It never
    claims a real historical quality pass: the generation is synthetic and
    ``synthetic_generation`` says so.

    ``synthetic_generation`` is not a caller's declaration.  The pass cannot
    learn provenance from stored bytes, so the only generation it may treat as
    real is one whose MEASURED content digest the operator has admitted; every
    other generation is reported as synthetic and carries no real authority (B6
    I16-04b).
    """

    generation_id: str = Field(min_length=1)
    synthetic_generation: bool
    #: B6 R2: whether this pass may speak about REAL observations.  False for
    #: every synthetic or unadmitted generation, so no caller flag can turn a
    #: synthetic pass into a real historical quality claim.
    real_observation_authority: bool = False
    row_count: int = Field(ge=0)
    assessments: tuple[BatchRowAssessment, ...] = ()
    blocked_row_count: int = Field(ge=0)
    replay_eligible_count: int = Field(ge=0)
    data_blocked: bool

    @model_validator(mode="after")
    def _law(self) -> BatchQualityPass:
        if len(self.assessments) != self.row_count:
            raise ValueError(
                f"row_count {self.row_count} != assessments "
                f"{len(self.assessments)}: a batch pass accounts for every row"
            )
        blocked = sum(1 for row in self.assessments if row.data_blocked)
        if blocked != self.blocked_row_count:
            raise ValueError(
                f"blocked_row_count {self.blocked_row_count} != computed {blocked}"
            )
        eligible = sum(1 for row in self.assessments if row.replay_eligible)
        if eligible != self.replay_eligible_count:
            raise ValueError(
                f"replay_eligible_count {self.replay_eligible_count} != computed "
                f"{eligible}"
            )
        if self.data_blocked != (blocked > 0):
            raise ValueError(
                "data_blocked must be true exactly when at least one row is "
                "blocked: a partial pass cannot be reported as clean"
            )
        if self.real_observation_authority and self.synthetic_generation:
            raise ValueError(
                "a synthetic generation cannot carry real-observation authority: "
                "the two labels describe incompatible audiences for one pass"
            )
        return self
