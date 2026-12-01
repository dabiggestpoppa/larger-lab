"""Synthetic constructors for the R2 production-side controls.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Every identifier here is FICTIONAL (`SYNTH-*`) and every number is invented for
mechanism testing.  Nothing in this module reads a provider, a capture, a
credential or the network.  The reference oracle's own fixtures are NOT imported:
these values are the R2 lane's, so a disagreement between the two lanes is a
disagreement about the contract and not a shared fixture.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from crypto_sensor_fabric.contracts.enums import (
    EvidenceClass,
    SemanticEquivalence,
    SensorFamily,
)
from crypto_sensor_fabric.probes.enums import Granularity
from crypto_sensor_fabric.quality import enums as qe
from crypto_sensor_fabric.quality import models as qm
from crypto_sensor_fabric.storage.enums import CoverageState

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
INSTRUMENT = "SYNTH-BTC-PERP"
FUNDING = SensorFamily.MECHANICAL_FUNDING
OPEN_INTEREST = SensorFamily.MECHANICAL_OPEN_INTEREST
LIQUIDATION = SensorFamily.MECHANICAL_LIQUIDATION


def at(seconds: float) -> datetime:
    return T0 + timedelta(seconds=seconds)


def scope(
    *,
    family: SensorFamily = FUNDING,
    use_case: qe.UseCase = qe.UseCase.CANONICAL_RESEARCH_PANEL,
    universe: qe.UniverseTier = qe.UniverseTier.U0,
    granularity: Granularity = Granularity.G5M,
    mode: qe.HistoricalLive = qe.HistoricalLive.LIVE,
    instruments: tuple[str, ...] = (INSTRUMENT,),
) -> qm.DecisionScope:
    return qm.DecisionScope(
        sensor_family=family,
        instrument_scope=instruments,
        universe_scope=universe,
        granularity=granularity,
        historical_or_live=mode,
        use_case=use_case,
    )


def versions(
    *,
    t1_generation: str = "gen-synth-1",
    quorum_policy_id: str = "qp-synth-u0",
) -> qm.DecisionVersions:
    return qm.DecisionVersions(
        quality_policy_version="qp-synth-1",
        dependency_graph_version="dg-synth-1",
        comparability_registry_version="cr-synth-1",
        t1_generation=t1_generation,
        quorum_policy_id=quorum_policy_id,
    )


def expectation(
    *,
    provider_id: str = "SYNTH-ALPHA",
    feed_id: str = "FUNDING",
    family: SensorFamily = FUNDING,
    cadence: int = 28_800,
    lateness: int = 0,
    empty: qe.EmptySemantics = qe.EmptySemantics.NO_EMPTY_SIGNAL,
    policy_version: str = "ep-synth-1",
    supported: bool = True,
    listed_at: datetime | None = None,
    delisted_at: datetime | None = None,
) -> qm.ObservationExpectation:
    return qm.ObservationExpectation(
        provider_id=provider_id,
        feed_id=feed_id,
        sensor_family=family,
        instrument_id=INSTRUMENT,
        expected_cadence_seconds=cadence,
        allowed_lateness_seconds=lateness,
        empty_semantics=empty,
        supported=supported,
        listed_at=listed_at or datetime(2025, 1, 1, tzinfo=timezone.utc),
        delisted_at=delisted_at,
        universe_tier=qe.UniverseTier.U0,
        policy_version=policy_version,
        synthetic=True,
    )


def candidate(
    source_id: str,
    *,
    provider_id: str | None = None,
    venue_id: str | None = None,
    evidence: EvidenceClass = EvidenceClass.FIRST_PARTY_EXCHANGE,
    semantic: SemanticEquivalence = SemanticEquivalence.EXACT_EQUIVALENT,
    group: str | None = None,
    independence: qe.IndependenceClass = qe.IndependenceClass.INDEPENDENT_VENUES,
    **overrides: object,
) -> qm.SourceCandidate:
    payload: dict[str, object] = {
        "source_id": source_id,
        "provider_id": provider_id or source_id,
        "venue_id": venue_id or (provider_id or source_id),
        "evidence_class": evidence,
        "semantic_class": semantic,
        "independence_group_id": group or (venue_id or provider_id or source_id),
        "independence_class": independence,
    }
    payload.update(overrides)
    return qm.SourceCandidate(**payload)  # type: ignore[arg-type]


def node(
    source_id: str,
    *,
    provider_id: str | None = None,
    provider_type: qe.ProviderType = qe.ProviderType.FIRST_PARTY_EXCHANGE,
    venues: tuple[str, ...] | None = None,
    aggregates: tuple[str, ...] = (),
    mirrors: tuple[str, ...] = (),
    upstreams: tuple[str, ...] = (),
    confidence: qe.IndependenceConfidence = qe.IndependenceConfidence.VERIFIED,
    group: str | None = None,
    derives_from: tuple[str, ...] = (),
) -> qm.SourceNode:
    provider = provider_id or source_id
    return qm.SourceNode(
        source_id=source_id,
        provider_id=provider,
        provider_type=provider_type,
        venue_ids=venues if venues is not None else (provider,),
        endpoint_or_archive_id=f"{provider}-rest",
        upstream_origins=upstreams,
        aggregates_sources=aggregates,
        mirrors_source=mirrors,
        derives_from=derives_from,
        independence_group_id=group or provider,
        confidence=confidence,
    )


def coverage(
    *,
    state: CoverageState = CoverageState.COMPLETE_SOURCE_BOUNDARY,
    value: float | None = 1.0,
) -> qm.CoverageSummary:
    return qm.CoverageSummary(
        time_coverage=value,
        instrument_coverage=value,
        venue_coverage=value,
        sensor_field_coverage=value,
        granularity_coverage=value,
        state=state,
    )


def quorum_result(
    *,
    raw: int = 3,
    eligible: int = 3,
    independent: int = 2,
    first_party: int = 2,
    met: bool = True,
    redundancy: qe.RedundancyClass = qe.RedundancyClass.R2_TWO_INDEPENDENT,
    excluded: tuple[qm.ExcludedSource, ...] = (),
    s: qm.DecisionScope | None = None,
) -> qm.QuorumResult:
    return qm.QuorumResult(
        scope=s or scope(),
        versions=versions(),
        policy_id="qp-synth-u0",
        raw_source_count=raw,
        eligible_source_count=eligible,
        independent_source_count=independent,
        first_party_count=first_party,
        third_party_count=max(eligible - first_party, 0),
        community_count=0,
        venue_count=eligible,
        excluded_sources=excluded,
        redundancy_class=redundancy,
        quorum_met=met,
        unmet_dimensions=() if met else ("INDEPENDENT_SOURCES",),
    )


def quality_vector(**overrides: object) -> qm.QualityVector:
    base: dict[str, object] = {
        "access_score": 1.0,
        "integrity_score": 1.0,
        "freshness_score": 1.0,
        "completeness_score": 1.0,
        "pit_score": 1.0,
        "identity_score": 1.0,
        "semantic_score": 1.0,
        "independence_score": 1.0,
        "redundancy_score": 1.0,
        "agreement_score": 1.0,
        "coverage_score": 1.0,
        "reproducibility_score": 1.0,
    }
    base.update(overrides)
    return qm.QualityVector(**base)  # type: ignore[arg-type]


def quality_assessment(
    *,
    status: qe.QualityStatus = qe.QualityStatus.HIGH,
    gates: tuple[qm.HardGateResult, ...] | None = None,
    s: qm.DecisionScope | None = None,
    vector: qm.QualityVector | None = None,
) -> qm.QualityAssessment:
    gate_results = gates or tuple(
        qm.HardGateResult(gate=gate, state=qe.HardGateState.PASS, detail="synthetic")
        for gate in qe.HardGate
    )
    failed = tuple(
        result.gate for result in gate_results if result.state is qe.HardGateState.FAIL
    )
    return qm.QualityAssessment(
        scope=s or scope(),
        versions=versions(),
        vector=vector or quality_vector(),
        hard_gates=gate_results,
        quality_status=status,
        blocking_gates=failed,
        composite_score=1.0,
    )


def permissions(**overrides: object) -> qm.ContinuationPermissions:
    payload: dict[str, object] = {
        "allow_granularity_downgrade": False,
        "allow_partial_coverage": False,
        "allow_reduced_quorum": False,
        "allow_research_only": False,
        "allow_universe_substitution": False,
    }
    payload.update(overrides)
    return qm.ContinuationPermissions(**payload)  # type: ignore[arg-type]


def readiness(
    provider_id: str = "ALPHA_EX",
    *,
    family: SensorFamily = FUNDING,
    smoke: str = "PASS",
    schema_pass: bool = True,
    free_only_pass: bool = True,
    access_class: str = "FREE_AUTOMATED",
    completed: str = "COMPLETE",
    history: str = "FULL",
):
    """One recorded readiness row: the ONLY input provider health may consume."""
    from crypto_sensor_fabric.providers.readiness import AdapterReadinessRecord

    return AdapterReadinessRecord(
        provider_id=provider_id,
        sensor_family=family,
        role="PRIMARY",
        promoted=True,
        implemented=True,
        adapter_id=f"{provider_id}-{family.value}",
        adapter_version="1",
        framework_status="READY",
        adapter_status="VERIFIED",
        access_path="REST",
        access_class=access_class,
        auth_mode="NO_AUTH",
        free_only_pass=free_only_pass,
        history_scope=history,
        native_historical_mode="PAGINATED",
        pagination_mode="CURSOR",
        resume_status="SUPPORTED",
        completion_status=completed,
        pit_readiness="PIT_VERIFIED",
        methodology_pin="mp-synth-1",
        evidence_refs=[f"readiness:{provider_id}:{family.value}"],
        production_symbol_scope=[INSTRUMENT],
        redundancy_class="R2",
        offline_conformance_pass=True,
        schema_pass=schema_pass,
        network_smoke_status=smoke,
        semantic_class="EXACT_EQUIVALENT",
        limitations="",
    )
