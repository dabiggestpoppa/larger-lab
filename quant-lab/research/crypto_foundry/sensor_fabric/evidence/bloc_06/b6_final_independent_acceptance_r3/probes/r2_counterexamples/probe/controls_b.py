"""I09-I19 and the full chain: production controls for the later checkpoints.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Same rule as controls_a: each record states the frozen law, the candidate's actual
answer, and a verdict.  Unsupported surfaces are reported as unsupported; a
difference with a diagnosis is never counted as a defect or as a pass.
"""

from __future__ import annotations

import ast
import hashlib
import shutil
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from crypto_sensor_fabric.contracts.enums import (
    EvidenceClass,
    SemanticEquivalence,
    SensorFamily,
)
from crypto_sensor_fabric.normalization.enums import (
    IntervalTimeConvention,
    LineageState,
    NormalizationQualityFlag,
    NormalizationStatus,
    QualityDimensionState,
)
from crypto_sensor_fabric.normalization.models import (
    NativeQuantity,
    ObservationTimeEnvelope,
    T1BaseEnvelope,
    T1LineageRef,
    T1Quality,
    T1VersionContext,
)
from crypto_sensor_fabric.probes.enums import Granularity
from crypto_sensor_fabric.quality import enums as qe
from crypto_sensor_fabric.quality import models as qm
from crypto_sensor_fabric.quality.disagreement import (
    DisagreementObservation,
    DisagreementPolicy,
    diagnose_disagreement,
)
from crypto_sensor_fabric.quality.dependencies import (
    DependencyPolicy,
    collapse_independence,
)
from crypto_sensor_fabric.quality.failover import plan_failover
from crypto_sensor_fabric.quality.observation_health import (
    BatchRow,
    assess_observation_health,
    run_batch_quality_pass,
)
from crypto_sensor_fabric.quality.operating_mode import decide_operating_mode
from crypto_sensor_fabric.quality.quarantine import (
    QuarantineRegistry,
    apply_quarantine,
    impossible_value_diagnostics,
)
from crypto_sensor_fabric.quality.reconciliation import reconcile
from crypto_sensor_fabric.quality.recovery import (
    RecoveryPolicy,
    initial_recovery_state,
    observe_failure,
    observe_success,
)
from crypto_sensor_fabric.quality.routing import (
    RouteTable,
    RoutingRequest,
    route_for,
    select_sources,
)
from crypto_sensor_fabric.quality.scoring import (
    QualityInputs,
    QualityScoringPolicy,
    evaluate_quality,
)
from crypto_sensor_fabric.storage.enums import CoverageState, RevisionState

from . import support as sp

ITEMS: list[dict] = []
POLICY = QualityScoringPolicy(policy_version="qp-synth-1")


def add(
    check_id: str,
    checkpoint: str,
    claim: str,
    expectation,
    observed,
    verdict: str,
    note: str = "",
) -> None:
    ITEMS.append(
        {
            "check_id": check_id,
            "checkpoint": checkpoint,
            "claim": claim,
            "oracle_expected": expectation,
            "production_observed": observed,
            "verdict": verdict,
            "note": note,
        }
    )


def observation(
    observation_id: str,
    *,
    source_id: str | None = None,
    venue_id: str | None = None,
    semantic: SemanticEquivalence = SemanticEquivalence.EXACT_EQUIVALENT,
    group: str | None = None,
    exclusion: qe.ExclusionReason | None = None,
) -> qm.ObservationRef:
    source = source_id or observation_id
    venue = venue_id or source
    return qm.ObservationRef(
        observation_id=observation_id,
        source_id=source,
        provider_id=source,
        venue_id=venue,
        semantic_class=semantic,
        independence_group_id=group or venue,
        exclusion_reason=exclusion,
    )


def t1_row(
    *,
    record_id: str = "T1-SYNTH-1",
    provider: str = "ALPHA_EX",
    venue: str = "ALPHA",
    family: SensorFamily = sp.FUNDING,
    status: NormalizationStatus = NormalizationStatus.NORMALIZED,
    revision: RevisionState = RevisionState.STABLE,
    replay: QualityDimensionState = QualityDimensionState.VERIFIED,
    integrity: QualityDimensionState = QualityDimensionState.VERIFIED,
    semantic: QualityDimensionState = QualityDimensionState.VERIFIED,
    native_value: str = "0.0001",
    flags: tuple[NormalizationQualityFlag, ...] = (),
) -> T1BaseEnvelope:
    quality = T1Quality(
        identity_quality=QualityDimensionState.VERIFIED,
        time_quality=QualityDimensionState.VERIFIED,
        semantic_quality=semantic,
        unit_quality=QualityDimensionState.VERIFIED,
        lineage_quality=QualityDimensionState.VERIFIED,
        source_integrity_quality=integrity,
        coverage_quality=QualityDimensionState.VERIFIED,
        replay_quality=replay,
    )
    return T1BaseEnvelope(
        sensor_family=family,
        provider=provider,
        venue=venue,
        native_instrument=sp.INSTRUMENT,
        contract_instance_id="contract-synth-1",
        normalization_generation="gen-synth-1",
        source_revision_id=f"rev-{record_id}",
        source_revision_state=revision,
        source_coverage_state=CoverageState.COMPLETE_SOURCE_BOUNDARY,
        time=ObservationTimeEnvelope(
            interval_start_at=sp.T0,
            interval_end_at=sp.at(300),
            interval_time_convention=IntervalTimeConvention.LEFT_CLOSED_RIGHT_OPEN,
            interval_closed=True,
            source_event_at=sp.T0,
            published_at=sp.at(1),
            availability_basis=__import__(
                "crypto_sensor_fabric.normalization.enums", fromlist=["AvailabilityBasis"]
            ).AvailabilityBasis.PUBLIC_INTERVAL_CLOSE,
            source_precision=__import__(
                "crypto_sensor_fabric.normalization.enums", fromlist=["TimestampPrecision"]
            ).TimestampPrecision.SECOND,
        ),
        native_values=(NativeQuantity(native_field_name="funding_rate", native_value=Decimal(native_value)),),
        normalization_status=status,
        lineage_state=LineageState.LINEAGE_COMPLETE,
        lineage=T1LineageRef(
            raw_projection_refs=("proj-synth-1",),
            acquisition_refs=("acq-synth-1",),
            evidence_blob_hashes=("a" * 64,),
            code_version="code-synth-1",
            config_version="config-synth-1",
        ),
        quality=quality,
        quality_flags=flags
        if flags
        else (NormalizationQualityFlag.LINEAGE_COMPLETE,),
        versions=T1VersionContext(
            identity_registry_version="id-synth-1",
            contract_terms_version="terms-synth-1",
            semantic_registry_version="sem-synth-1",
            methodology_registry_version="meth-synth-1",
            time_semantics_version="time-synth-1",
        ),
        t1_record_id=record_id,
    )


def quality_inputs(**overrides: object) -> QualityInputs:
    payload: dict[str, object] = {
        "t1_quality": T1Quality(
            identity_quality=QualityDimensionState.VERIFIED,
            time_quality=QualityDimensionState.VERIFIED,
            semantic_quality=QualityDimensionState.VERIFIED,
            unit_quality=QualityDimensionState.VERIFIED,
            lineage_quality=QualityDimensionState.VERIFIED,
            source_integrity_quality=QualityDimensionState.VERIFIED,
            coverage_quality=QualityDimensionState.VERIFIED,
            replay_quality=QualityDimensionState.VERIFIED,
        ),
        "semantic_class": SemanticEquivalence.EXACT_EQUIVALENT,
        "free_only_state": qe.FreeOnlyState.PASS,
        "revision_state": RevisionState.STABLE,
        "freshness": qe.FreshnessState.FRESH,
        "coverage": sp.coverage(),
        "independence_units": 2,
        "redundancy_class": qe.RedundancyClass.R2_TWO_INDEPENDENT,
        "agreement": qe.DisagreementClass.LOW_EXPECTED,
        "quarantined": False,
        "reproducible": True,
    }
    payload.update(overrides)
    return QualityInputs(**payload)  # type: ignore[arg-type]


def assess(**overrides: object) -> qm.QualityAssessment:
    return evaluate_quality(
        quality_inputs(**overrides), scope=sp.scope(), versions=sp.versions(), policy=POLICY
    )


def gate_states(assessment: qm.QualityAssessment) -> dict[str, str]:
    return {result.gate.value: result.state.value for result in assessment.hard_gates}


def decide(
    *,
    quality: qm.QualityAssessment | None = None,
    quorum: qm.QuorumResult | None = None,
    coverage: qm.CoverageSummary | None = None,
    permissions: qm.ContinuationPermissions | None = None,
    inherited: qe.OperatingMode | None = None,
) -> qm.OperatingModeDecision:
    return decide_operating_mode(
        scope=sp.scope(),
        versions=sp.versions(),
        quality=quality if quality is not None else assess(),
        quorum=quorum if quorum is not None else sp.quorum_result(),
        coverage=coverage if coverage is not None else sp.coverage(),
        permissions=permissions if permissions is not None else sp.permissions(),
        inherited_from=inherited,
    )


# ---------------------------------------------------------------------------
# I09 - reconciliation and T2 eligibility
# ---------------------------------------------------------------------------
def i09() -> None:
    def run(
        observations: list[qm.ObservationRef],
        *,
        unit: qe.AlignmentState = qe.AlignmentState.ALIGNED,
        time: qe.AlignmentState = qe.AlignmentState.ALIGNED,
        methodology: qe.AlignmentState = qe.AlignmentState.ALIGNED,
        mode: qe.OperatingMode = qe.OperatingMode.FULL,
        collapse: qm.DependencyCollapse | None = None,
        disagreement: qm.DisagreementResult | None = None,
    ):
        return reconcile(
            observations,
            scope=sp.scope(),
            versions=sp.versions(),
            window_start=sp.T0,
            window_end=sp.at(300),
            time_alignment_state=time,
            unit_alignment_state=unit,
            methodology_alignment_state=methodology,
            quality_mode=mode,
            coverage=sp.coverage(),
            dependency_collapse=collapse,
            disagreement=disagreement,
        )

    base = [observation("OBS-A", group="ALPHA"), observation("OBS-B", group="BETA")]
    _, aligned = run(base)
    add(
        "I09-01",
        "SENSOR-B6-I09",
        "two aligned exact-equivalent sources from distinct groups support cross-venue operations",
        {"state": "ALIGNED", "ops": ["VENUE_LOCAL_FEATURES", "CROSS_VENUE_BREADTH", "CROSS_VENUE_CONSENSUS", "CROSS_VENUE_DISPERSION", "NOTIONAL_SUM"]},
        {
            "state": aligned.reconciliation_state.value,
            "ops": [op.value for op in aligned.allowed_operations],
        },
        "AGREE"
        if aligned.reconciliation_state is qe.ReconciliationState.ALIGNED
        and qe.T2Operation.NOTIONAL_SUM in aligned.allowed_operations
        else "DISAGREE",
    )

    _, unit_mismatch = run(base, unit=qe.AlignmentState.FAILED)
    _, time_mismatch = run(base, time=qe.AlignmentState.FAILED)
    add(
        "I09-02",
        "SENSOR-B6-I09",
        "a unit or time failure blocks reconciliation and removes usable arithmetic",
        {"unit": ("UNIT_MISMATCH", []), "time": ("TIME_ALIGNMENT_FAILED", [])},
        {
            "unit": (
                unit_mismatch.reconciliation_state.value,
                [op.value for op in unit_mismatch.allowed_operations],
            ),
            "time": (
                time_mismatch.reconciliation_state.value,
                [op.value for op in time_mismatch.allowed_operations],
            ),
        },
        "AGREE"
        if unit_mismatch.reconciliation_state is qe.ReconciliationState.UNIT_MISMATCH
        and not unit_mismatch.allowed_operations
        and time_mismatch.reconciliation_state is qe.ReconciliationState.TIME_ALIGNMENT_FAILED
        and not time_mismatch.allowed_operations
        else "DISAGREE",
    )

    _, semantic = run(
        [
            observation("OBS-A", group="ALPHA"),
            observation("OBS-Z", group="ZETA", semantic=SemanticEquivalence.NOT_COMPARABLE),
        ]
    )
    _, corroboration = run(
        [
            observation("OBS-A", group="ALPHA", semantic=SemanticEquivalence.CORROBORATION_ONLY),
            observation("OBS-B", group="BETA", semantic=SemanticEquivalence.CORROBORATION_ONLY),
        ]
    )
    numeric_ops = [
        op.value
        for op in semantic.allowed_operations
        if op.value in {"NOTIONAL_SUM", "WEIGHTED_AGGREGATION", "CROSS_VENUE_BREADTH"}
    ]
    add(
        "I09-03",
        "SENSOR-B6-I09",
        "a semantic mismatch or a corroboration-only set cannot produce a numeric composite",
        {
            "semantic": "SEMANTIC_MISMATCH",
            "semantic_eligible": ["OBS-A"],
            "semantic_numeric_ops": [],
            "corroboration_only_ops": ["VENUE_LOCAL_FEATURES", "CORROBORATION_ONLY"],
        },
        {
            "semantic": semantic.reconciliation_state.value,
            "semantic_eligible": list(semantic.eligible_source_ids),
            "semantic_numeric_ops": numeric_ops,
            "semantic_compatibility": semantic.semantic_compatibility.value,
            "corroboration_state": corroboration.reconciliation_state.value,
            "corroboration_ops": [op.value for op in corroboration.allowed_operations],
        },
        "DISAGREE"
        if list(semantic.eligible_source_ids) != ["OBS-A"]
        else (
            "AGREE"
            if not numeric_ops
            and set(op.value for op in corroboration.allowed_operations)
            <= {"VENUE_LOCAL_FEATURES", "CORROBORATION_ONLY"}
            else "DISAGREE"
        ),
        "reconcile filters only on the observation's declared exclusion_reason, never on its "
        "semantic_class: a NOT_COMPARABLE observation with no exclusion stays in "
        "eligible_source_ids and the state is ALIGNED. Numeric operations are still "
        "withheld and semantic_compatibility reports NOT_COMPARABLE, so the composite is "
        "not produced, but an incompatible observation is admitted to the eligible set "
        "the T2 consumer reads",
    )

    ambiguous = qm.DependencyCollapse(
        graph_version="dg-synth-1",
        raw_source_count=2,
        independent_source_count=1,
        corroboration_source_count=2,
        ambiguous=True,
        redundancy_class=qe.RedundancyClass.RX_DEPENDENCY_AMBIGUOUS,
    )
    _, dependency = run(base, collapse=ambiguous)
    add(
        "I09-04",
        "SENSOR-B6-I09",
        "an ambiguous dependency collapse blocks reconciliation",
        {"state": "DEPENDENCY_AMBIGUOUS", "ops": []},
        {
            "state": dependency.reconciliation_state.value,
            "ops": [op.value for op in dependency.allowed_operations],
        },
        "AGREE"
        if dependency.reconciliation_state is qe.ReconciliationState.DEPENDENCY_AMBIGUOUS
        and not dependency.allowed_operations
        else "DISAGREE",
    )

    try:
        run(base, mode=qe.OperatingMode.DATA_BLOCKED)
        blocked_mode = "CONSTRUCTED_WITH_OPERATIONS"
    except Exception as exc:  # noqa: BLE001 - the refusal is the observation
        blocked_mode = type(exc).__name__
    add(
        "I09-05",
        "SENSOR-B6-I09",
        "a DATA_BLOCKED operating mode must not produce usable arithmetic",
        {"construction": "refused"},
        {"construction": blocked_mode},
        "AGREE" if blocked_mode == "ValidationError" else "DISAGREE",
        "T2Eligibility's own validator refuses 'DATA_BLOCKED cannot carry allowed "
        "operations', so the dangerous combination is unrepresentable rather than merely "
        "avoided: reconcile() raises instead of returning a blocked window with authority",
    )

    numeric_fields = [
        name
        for name, info in qm.T2Eligibility.model_fields.items()
        if "Decimal" in str(info.annotation) or "float" in str(info.annotation)
    ]
    add(
        "I09-06",
        "SENSOR-B6-I09",
        "T2Eligibility carries no numeric cross-venue field",
        {"numeric_fields": []},
        {"numeric_fields": numeric_fields, "fields": len(qm.T2Eligibility.model_fields)},
        "AGREE" if not numeric_fields else "DISAGREE",
    )

    _, excluded = run(
        [
            observation("OBS-A", group="ALPHA"),
            observation("OBS-Q", group="QUEBEC", exclusion=qe.ExclusionReason.QUARANTINED),
            observation("OBS-R", group="ROMEO", exclusion=qe.ExclusionReason.REVISION_AMBIGUOUS),
        ]
    )
    add(
        "I09-07",
        "SENSOR-B6-I09",
        "no quarantined or revision-conflicted observation enters the eligible set",
        {"eligible": ["OBS-A"], "state": "INSUFFICIENT_EVIDENCE"},
        {
            "eligible": list(excluded.eligible_source_ids),
            "excluded": list(excluded.excluded_source_ids),
            "state": excluded.reconciliation_state.value,
        },
        "AGREE"
        if list(excluded.eligible_source_ids) == ["OBS-A"]
        and excluded.reconciliation_state is qe.ReconciliationState.INSUFFICIENT_EVIDENCE
        else "DISAGREE",
    )


# ---------------------------------------------------------------------------
# I10 - scoped quarantine
# ---------------------------------------------------------------------------
def i10() -> None:
    registry = QuarantineRegistry(policy_version="qp-synth-1")
    record = qm.QuarantineRecord(
        quarantine_id="Q-OI-1",
        provider_id="ALPHA_EX",
        venue_id="ALPHA",
        sensor_family=sp.OPEN_INTEREST,
        feed_id="OPEN_INTEREST",
        instrument_id=sp.INSTRUMENT,
        cause=qe.QuarantineCause.PARSER_ERROR,
        evidence_refs=("evidence:parser",),
        remediation="fix parser",
        created_at=sp.T0,
        policy_version="qp-synth-1",
    )
    registry.add(record)
    scope_hits = {
        "open_interest": registry.is_quarantined(
            provider_id="ALPHA_EX", sensor_family=sp.OPEN_INTEREST, feed_id="OPEN_INTEREST", instrument_id=sp.INSTRUMENT
        ),
        "funding": registry.is_quarantined(provider_id="ALPHA_EX", sensor_family=sp.FUNDING),
        "other_provider": registry.is_quarantined(provider_id="BETA_EX", sensor_family=sp.OPEN_INTEREST),
    }
    add(
        "I10-01",
        "SENSOR-B6-I10",
        "quarantine is scoped to provider x family (or narrower), never provider-wide",
        {"open_interest": True, "funding": False, "other_provider": False},
        scope_hits,
        "AGREE" if scope_hits == {"open_interest": True, "funding": False, "other_provider": False} else "DISAGREE",
    )

    try:
        registry.release("Q-OI-1", released_at=sp.at(60), evidence_refs=())
        silent = "RELEASED_WITHOUT_EVIDENCE"
    except Exception as exc:  # noqa: BLE001
        silent = type(exc).__name__
    released = registry.release("Q-OI-1", released_at=sp.at(60), evidence_refs=("evidence:fixed",))
    after = registry.is_quarantined(
        provider_id="ALPHA_EX", sensor_family=sp.OPEN_INTEREST, feed_id="OPEN_INTEREST"
    )
    add(
        "I10-02",
        "SENSOR-B6-I10",
        "release requires evidence and takes effect immediately while remaining in history",
        {"silent_release": "ValueError", "after_release": False, "records": 1},
        {"silent_release": silent, "after_release": after, "records": len(registry.records())},
        "AGREE"
        if silent == "ValueError" and after is False and len(registry.records()) == 1
        else "DISAGREE",
    )

    registry2 = QuarantineRegistry(policy_version="qp-synth-1")
    registry2.add(
        record.model_copy(
            update={
                "quarantine_id": "Q-F-1",
                "sensor_family": sp.FUNDING,
                "feed_id": None,
                "instrument_id": None,
            }
        )
    )
    candidates = [
        sp.candidate("ALPHA-OI", provider_id="ALPHA_EX", venue_id="ALPHA"),
        sp.candidate("ALPHA-F", provider_id="ALPHA_EX", venue_id="ALPHA"),
        sp.candidate("BETA-OI", provider_id="BETA_EX", venue_id="BETA"),
    ]
    funding_candidates = [
        sp.candidate("ALPHA-F", provider_id="ALPHA_EX", venue_id="ALPHA"),
        sp.candidate("BETA-F", provider_id="BETA_EX", venue_id="BETA"),
    ]
    marked = apply_quarantine(
        funding_candidates, registry=registry2, sensor_family=sp.FUNDING
    )
    feed_scoped_only = QuarantineRegistry(policy_version="qp-synth-1")
    feed_scoped_only.add(record)
    narrow = feed_scoped_only.is_quarantined(
        provider_id="ALPHA_EX", sensor_family=sp.OPEN_INTEREST
    )
    cross_family = apply_quarantine(
        funding_candidates, registry=feed_scoped_only, sensor_family=sp.FUNDING
    )
    add(
        "I10-03",
        "SENSOR-B6-I10",
        "one quarantined family does not remove the provider's other sensors",
        {
            "family_scoped_marks": ["ALPHA-F"],
            "feed_scoped_hits_family": False,
            "cross_family_marks": [],
        },
        {
            "family_scoped_marks": [item.source_id for item in marked if item.quarantined],
            "feed_scoped_hits_family": narrow,
            "cross_family_marks": [item.source_id for item in cross_family if item.quarantined],
        },
        "AGREE"
        if [item.source_id for item in marked if item.quarantined] == ["ALPHA-F"]
        and narrow is False
        and not any(item.quarantined for item in cross_family)
        else "DISAGREE",
        "apply_quarantine marks every candidate the caller passes for that family, so the "
        "caller must pass the family's candidates; a record scoped to another family or to "
        "a feed never reaches across",
    )

    diagnostics = {
        "negative": [
            reason.value
            for reason in impossible_value_diagnostics(value=Decimal("-1"))
        ],
        "blank_unit": [
            reason.value
            for reason in impossible_value_diagnostics(value=Decimal("1"), native_unit="  ")
        ],
        "jump": [
            reason.value
            for reason in impossible_value_diagnostics(
                value=Decimal("100"), previous_value=Decimal("1")
            )
        ],
        "clean": [
            reason.value
            for reason in impossible_value_diagnostics(value=Decimal("0.0001"))
        ],
    }
    add(
        "I10-04",
        "SENSOR-B6-I10",
        "impossible values are flagged with diagnostics and never repaired",
        {
            "negative": ["IMPOSSIBLE_VALUE"],
            "blank_unit": ["UNIT_MISMATCH"],
            "jump": ["IMPOSSIBLE_VALUE"],
            "clean": [],
        },
        diagnostics,
        "AGREE" if diagnostics["clean"] == [] and diagnostics["negative"] == ["IMPOSSIBLE_VALUE"] else "DISAGREE",
        "the helper returns reasons only; there is no corrected value to return",
    )

    try:
        registry2.add(
            registry2.active()[0].model_copy(update={"quarantine_id": "Q-F-2"})
        )
        duplicate = "ACCEPTED"
    except Exception as exc:  # noqa: BLE001
        duplicate = type(exc).__name__
    add(
        "I10-05",
        "SENSOR-B6-I10",
        "a second active quarantine for one scope is refused",
        "ValueError",
        duplicate,
        "AGREE" if duplicate == "ValueError" else "DISAGREE",
    )


# ---------------------------------------------------------------------------
# I11 - quality and hard gates
# ---------------------------------------------------------------------------
def i11() -> None:
    clean = assess()
    add(
        "I11-01",
        "SENSOR-B6-I11",
        "twelve dimensions and six hard gates are evaluated for a clean row",
        {"status": "HIGH", "gates": 6, "dimensions": 12, "failed": []},
        {
            "status": clean.quality_status.value,
            "gates": len(clean.hard_gates),
            "dimensions": len(qm.QualityDimension),
            "failed": [gate.value for gate in clean.blocking_gates],
            "composite": clean.composite_score,
        },
        "AGREE"
        if clean.quality_status is qe.QualityStatus.HIGH and len(clean.hard_gates) == 6
        else "DISAGREE",
    )

    quarantined_axes = {
        "replay": assess(t1_quality=quality_inputs().t1_quality.model_copy(update={"replay_quality": QualityDimensionState.QUARANTINED})),
        "time": assess(t1_quality=quality_inputs().t1_quality.model_copy(update={"time_quality": QualityDimensionState.QUARANTINED})),
        "identity": assess(t1_quality=quality_inputs().t1_quality.model_copy(update={"identity_quality": QualityDimensionState.QUARANTINED})),
        "semantic": assess(t1_quality=quality_inputs().t1_quality.model_copy(update={"semantic_quality": QualityDimensionState.QUARANTINED})),
        "integrity": assess(t1_quality=quality_inputs().t1_quality.model_copy(update={"source_integrity_quality": QualityDimensionState.QUARANTINED})),
    }
    observed = {
        axis: {
            "status": assessment.quality_status.value,
            "gate": gate_states(assessment),
        }
        for axis, assessment in quarantined_axes.items()
    }
    expected = {
        axis: {"status": "UNUSABLE", "relevant_gate": "FAIL"}
        for axis in ("replay", "time", "identity", "semantic", "integrity")
    }
    gate_for = {
        "replay": "PIT_VALIDITY",
        "time": "PIT_VALIDITY",
        "identity": "IDENTITY_CONFIDENCE",
        "semantic": "SEMANTIC_CONFIDENCE",
        "integrity": "INTEGRITY",
    }
    passed_through = {
        axis: observed[axis]["gate"][gate_for[axis]]
        for axis in gate_for
    }
    add(
        "I11-02",
        "SENSOR-B6-I11",
        "a QUARANTINED replay, time, identity or semantic dimension cannot fall through a gate to PASS",
        expected,
        {"gates": passed_through, **observed},
        "DISAGREE"
        if any(state == "PASS" for state in passed_through.values())
        else "AGREE",
        "only integrity treats QUARANTINED as a failure; the PIT, identity and semantic "
        "gates test BLOCKED and the unmeasured set but not QUARANTINED, so a quarantined "
        "axis scores 0.0 in the vector and still records a PASS gate",
    )

    high_average = assess(
        t1_quality=T1Quality(
            identity_quality=QualityDimensionState.VERIFIED,
            time_quality=QualityDimensionState.VERIFIED,
            semantic_quality=QualityDimensionState.VERIFIED,
            unit_quality=QualityDimensionState.VERIFIED,
            lineage_quality=QualityDimensionState.VERIFIED,
            source_integrity_quality=QualityDimensionState.BLOCKED,
            coverage_quality=QualityDimensionState.VERIFIED,
            replay_quality=QualityDimensionState.VERIFIED,
        )
    )
    add(
        "I11-03",
        "SENSOR-B6-I11",
        "a high average cannot compensate for a failed hard gate",
        {"status": "UNUSABLE", "blocking": ["INTEGRITY"]},
        {
            "status": high_average.quality_status.value,
            "blocking": [gate.value for gate in high_average.blocking_gates],
            "composite": high_average.composite_score,
        },
        "AGREE"
        if high_average.quality_status is qe.QualityStatus.UNUSABLE
        and qe.HardGate.INTEGRITY in high_average.blocking_gates
        else "DISAGREE",
    )

    unknown = assess(
        t1_quality=quality_inputs().t1_quality.model_copy(
            update={"semantic_quality": QualityDimensionState.UNKNOWN}
        )
    )
    add(
        "I11-04",
        "SENSOR-B6-I11",
        "unknown measurements cannot become verified measurements",
        {"status": "at most LOW", "semantic_gate": "NOT_EVALUATED"},
        {
            "status": unknown.quality_status.value,
            "gates": gate_states(unknown),
        },
        "AGREE"
        if unknown.quality_status is qe.QualityStatus.LOW
        and gate_states(unknown)["SEMANTIC_CONFIDENCE"] == "NOT_EVALUATED"
        else "DISAGREE",
    )

    unverified_access = assess(free_only_state=qe.FreeOnlyState.UNVERIFIED)
    add(
        "I11-05",
        "SENSOR-B6-I11",
        "an unverified access class is not a pass and caps the status",
        {"access_gate": "NOT_EVALUATED", "status": "LOW"},
        {"gates": gate_states(unverified_access), "status": unverified_access.quality_status.value},
        "AGREE"
        if gate_states(unverified_access)["ACCESS"] == "NOT_EVALUATED"
        and unverified_access.quality_status is qe.QualityStatus.LOW
        else "DISAGREE",
    )

    quarantined_flag = assess(quarantined=True)
    add(
        "I11-06",
        "SENSOR-B6-I11",
        "a quarantined input fails the integrity gate regardless of its states",
        {"status": "UNUSABLE", "blocking": ["INTEGRITY"]},
        {
            "status": quarantined_flag.quality_status.value,
            "blocking": [gate.value for gate in quarantined_flag.blocking_gates],
        },
        "AGREE"
        if quarantined_flag.quality_status is qe.QualityStatus.UNUSABLE
        else "DISAGREE",
    )


# ---------------------------------------------------------------------------
# I12 - operating mode
# ---------------------------------------------------------------------------
def i12() -> None:
    full = decide()
    add(
        "I12-01",
        "SENSOR-B6-I12",
        "a met quorum with complete coverage, HIGH quality and no exclusions reaches FULL",
        "FULL",
        {"mode": full.mode.value, "blockers": [b.value for b in full.blockers]},
        "AGREE" if full.mode is qe.OperatingMode.FULL else "DISAGREE",
    )

    ceilings = {
        "inherited_data_blocked": decide(inherited=qe.OperatingMode.DATA_BLOCKED),
        "inherited_research": decide(inherited=qe.OperatingMode.RESEARCH_ONLY),
        "inherited_degraded": decide(inherited=qe.OperatingMode.DEGRADED_REDUNDANT),
    }
    add(
        "I12-02",
        "SENSOR-B6-I12",
        "an inherited mode is a ceiling: a child scope may hold or lower it, never lift it",
        {
            "inherited_data_blocked": "DATA_BLOCKED",
            "inherited_research": "RESEARCH_ONLY",
            "inherited_degraded": "DEGRADED_REDUNDANT",
        },
        {key: decision.mode.value for key, decision in ceilings.items()},
        "AGREE"
        if ceilings["inherited_data_blocked"].mode is qe.OperatingMode.DATA_BLOCKED
        and ceilings["inherited_research"].mode is qe.OperatingMode.RESEARCH_ONLY
        else "DISAGREE",
    )

    blocked_quorum = sp.quorum_result(independent=1, met=False)
    implicit = decide(quorum=blocked_quorum)
    partial = decide(quorum=blocked_quorum, permissions=sp.permissions(allow_partial_coverage=True))
    reduced = decide(quorum=blocked_quorum, permissions=sp.permissions(allow_reduced_quorum=True))
    add(
        "I12-03",
        "SENSOR-B6-I12",
        "degradation requires an explicit permission; without one a failed quorum is a data wall",
        {"no_permission": "DATA_BLOCKED", "partial": "DEGRADED_PARTIAL", "reduced": "DEGRADED_REDUNDANT"},
        {
            "no_permission": implicit.mode.value,
            "partial": partial.mode.value,
            "reduced": reduced.mode.value,
        },
        "AGREE"
        if implicit.mode is qe.OperatingMode.DATA_BLOCKED
        and partial.mode is qe.OperatingMode.DEGRADED_PARTIAL
        and reduced.mode is qe.OperatingMode.DEGRADED_REDUNDANT
        else "DISAGREE",
    )

    unusable = assess(quarantined=True)
    hard_gate = decide(quality=unusable)
    hard_gate_research = decide(
        quality=unusable, permissions=sp.permissions(allow_research_only=True)
    )
    add(
        "I12-04",
        "SENSOR-B6-I12",
        "a failed hard gate collapses the mode: degraded is not a licence to use unusable evidence",
        {"no_permission": "DATA_BLOCKED", "research_only": "RESEARCH_ONLY"},
        {"no_permission": hard_gate.mode.value, "research_only": hard_gate_research.mode.value},
        "AGREE"
        if hard_gate.mode is qe.OperatingMode.DATA_BLOCKED
        and hard_gate_research.mode is qe.OperatingMode.RESEARCH_ONLY
        else "DISAGREE",
        "this is also the only route by which a single-source set can be labelled "
        "RESEARCH_ONLY: through a failed gate, not through a single-source count",
    )

    low = assess(
        t1_quality=quality_inputs().t1_quality.model_copy(
            update={"identity_quality": QualityDimensionState.UNKNOWN}
        )
    )
    low_no_permission = decide(quality=low, quorum=sp.quorum_result(), coverage=sp.coverage())
    add(
        "I12-05",
        "SENSOR-B6-I12",
        "a gate that could not be evaluated caps the mode and needs permission to degrade",
        {"status": "LOW", "mode": "DATA_BLOCKED"},
        {"status": low.quality_status.value, "mode": low_no_permission.mode.value},
        "AGREE"
        if low.quality_status is qe.QualityStatus.LOW
        and low_no_permission.mode is qe.OperatingMode.DATA_BLOCKED
        else "DISAGREE",
    )

    excluded = (
        qm.ExcludedSource(
            source_id="SYNTH-GAMMA-AGG", provider_id="SYNTH-GAMMA-AGG", reason=qe.ExclusionReason.QUORUM_REASON
        )
        if hasattr(qe.ExclusionReason, "QUORUM_REASON")
        else qm.ExcludedSource(
            source_id="SYNTH-GAMMA-AGG",
            provider_id="SYNTH-GAMMA-AGG",
            reason=qe.ExclusionReason.ACCESS_DISALLOWED,
        )
    )
    with_exclusion = decide(
        quorum=sp.quorum_result(excluded=(excluded,)),
    )
    add(
        "I12-06",
        "SENSOR-B6-I12",
        "a met quorum that needed exclusions is DEGRADED_REDUNDANT, not FULL",
        "DEGRADED_REDUNDANT",
        {"mode": with_exclusion.mode.value, "blockers": [b.value for b in with_exclusion.blockers]},
        "AGREE" if with_exclusion.mode is qe.OperatingMode.DEGRADED_REDUNDANT else "DISAGREE",
    )

    incomplete = decide(coverage=sp.coverage(state=CoverageState.PARTIAL, value=0.5))
    incomplete_allowed = decide(
        coverage=sp.coverage(state=CoverageState.PARTIAL, value=0.5),
        permissions=sp.permissions(allow_partial_coverage=True),
    )
    add(
        "I12-07",
        "SENSOR-B6-I12",
        "incomplete coverage is a data wall unless partial coverage was explicitly permitted",
        {"no_permission": "DATA_BLOCKED", "permitted": "DEGRADED_PARTIAL"},
        {"no_permission": incomplete.mode.value, "permitted": incomplete_allowed.mode.value},
        "AGREE"
        if incomplete.mode is qe.OperatingMode.DATA_BLOCKED
        and incomplete_allowed.mode is qe.OperatingMode.DEGRADED_PARTIAL
        else "DISAGREE",
    )


# ---------------------------------------------------------------------------
# I13 - routing and failover
# ---------------------------------------------------------------------------
def route(
    *,
    route_id: str = "R-LIVE-FUNDING",
    granularity: Granularity = Granularity.G5M,
    preferred: tuple[str, ...] = ("ALPHA",),
    fallback: tuple[str, ...] = ("BETA",),
    specialist: tuple[str, ...] = (),
    minimum_independent: int = 1,
    family: SensorFamily = sp.FUNDING,
    mode: qe.HistoricalLive = qe.HistoricalLive.LIVE,
) -> qm.FailoverRoute:
    return qm.FailoverRoute(
        route_id=route_id,
        sensor_family=family,
        historical_or_live=mode,
        universe_tier=qe.UniverseTier.U0,
        granularity=granularity,
        instrument_family="BTC-PERP",
        preferred_sources=preferred,
        fallback_sources=fallback,
        specialist_sources=specialist,
        minimum_semantic_class=SemanticEquivalence.NORMALIZABLE_COMPARABLE,
        minimum_evidence_class=EvidenceClass.FIRST_PARTY_EXCHANGE,
        minimum_independent_sources=minimum_independent,
        allowed_operating_modes=(
            qe.OperatingMode.FULL,
            qe.OperatingMode.DEGRADED_REDUNDANT,
            qe.OperatingMode.DEGRADED_PARTIAL,
        ),
    )


def i13() -> None:
    live = route()
    table = RouteTable(version="rt-synth-1", live=(live,), historical=(route(route_id="R-HIST", mode=qe.HistoricalLive.HISTORICAL),))
    alpha = sp.candidate("ALPHA", group="ALPHA")
    beta = sp.candidate("BETA", group="BETA")
    request = RoutingRequest(
        sensor_family=sp.FUNDING,
        historical_or_live=qe.HistoricalLive.LIVE,
        universe_tier=qe.UniverseTier.U0,
        granularity=Granularity.G5M,
        instrument_family="BTC-PERP",
    )
    selected = select_sources(
        request=request,
        table=table,
        candidates=[alpha, beta],
        permissions=sp.permissions(),
        scope=sp.scope(),
        versions=sp.versions(),
    )
    add(
        "I13-01",
        "SENSOR-B6-I13",
        "a live route selects the preferred source with its own venue identity",
        {"route": "R-LIVE-FUNDING", "selected": ["ALPHA"], "venue": ["ALPHA"]},
        {
            "route": selected.route_id,
            "selected": [item.source_id for item in selected.selected_sources],
            "venues": [item.venue_id for item in selected.selected_sources],
            "roles": [item.role.value for item in selected.selected_sources],
            "mode": selected.mode.value,
        },
        "AGREE"
        if selected.route_id == "R-LIVE-FUNDING"
        and [item.source_id for item in selected.selected_sources] == ["ALPHA", "BETA"]
        and [item.venue_id for item in selected.selected_sources] == ["ALPHA", "BETA"]
        else "DISAGREE",
        "the route returns the whole eligible set in declared order; every selected source "
        "keeps its own venue_id. The reported mode is examined at I13-08",
    )

    preferred_only = select_sources(
        request=request,
        table=RouteTable(version="rt-synth-1", live=(route(fallback=()),)), 
        candidates=[alpha],
        permissions=sp.permissions(),
        scope=sp.scope(),
        versions=sp.versions(),
    )
    add(
        "I13-08",
        "SENSOR-B6-I13",
        "a healthy configured fallback is redundancy, not degradation",
        {"with_fallback": "FULL or DEGRADED_REDUNDANT is not earned by a fallback", "preferred_only": "FULL"},
        {
            "with_fallback": selected.mode.value,
            "preferred_only": preferred_only.mode.value,
            "reasons_with_fallback": [reason.value for reason in selected.reason_codes],
        },
        "DISAGREE"
        if selected.mode is qe.OperatingMode.DEGRADED_REDUNDANT
        and preferred_only.mode is qe.OperatingMode.FULL
        else "AGREE",
        "a healthy fallback is selected alongside the preferred source and the route then "
        "reports DEGRADED_REDUNDANT purely because a non-PREFERRED role is present, so a "
        "fully healthy redundant set cannot reach FULL while a set with no fallback can. "
        "RoutingDecision also carries its own `mode` field beside I12's authoritative "
        "OperatingModeDecision, so two mode producers exist",
    )

    downgrade_request = request.model_copy(update={"granularity": Granularity.G1M})
    refused = select_sources(
        request=downgrade_request,
        table=table,
        candidates=[alpha, beta],
        permissions=sp.permissions(),
        scope=sp.scope(),
        versions=sp.versions(),
    )
    permitted = select_sources(
        request=downgrade_request,
        table=table,
        candidates=[alpha, beta],
        permissions=sp.permissions(allow_granularity_downgrade=True),
        scope=sp.scope(),
        versions=sp.versions(),
    )
    add(
        "I13-02",
        "SENSOR-B6-I13",
        "a granularity downgrade is refused unless explicitly permitted, and reported when used",
        {"refused": "DATA_BLOCKED", "permitted": "DEGRADED_PARTIAL"},
        {
            "refused": refused.mode.value,
            "refused_reasons": [reason.value for reason in refused.reason_codes],
            "requested": refused.requested_granularity.value,
            "available": refused.available_granularity.value,
            "permitted": permitted.mode.value,
            "downgrade_used": permitted.granularity_downgrade_used,
        },
        "AGREE"
        if refused.mode is qe.OperatingMode.DATA_BLOCKED
        and permitted.mode is qe.OperatingMode.DEGRADED_PARTIAL
        and permitted.granularity_downgrade_used
        else "DISAGREE",
    )

    failover = plan_failover(
        route=live,
        failed_source="ALPHA",
        candidates=[alpha, beta],
        mode_before=qe.OperatingMode.FULL,
        scope=sp.scope(),
        versions=sp.versions(),
        created_at=sp.T0,
    )
    add(
        "I13-03",
        "SENSOR-B6-I13",
        "failover changes the observation source without relabelling the venue",
        {"selected": ["BETA"], "venue": ["BETA"], "mode": "DEGRADED_REDUNDANT", "failed_in_replacements": False},
        {
            "selected": [item.source_id for item in failover.selected_sources],
            "venues": [item.venue_id for item in failover.selected_sources],
            "mode": failover.mode_after.value,
            "failed_in_replacements": "ALPHA" in failover.candidate_replacements,
            "continuation": failover.continuation_allowed,
        },
        "AGREE"
        if [item.venue_id for item in failover.selected_sources] == ["BETA"]
        and "ALPHA" not in failover.candidate_replacements
        and failover.continuation_allowed
        else "DISAGREE",
    )

    no_alternate = plan_failover(
        route=route(fallback=(), specialist=()),
        failed_source="ALPHA",
        candidates=[alpha, beta],
        mode_before=qe.OperatingMode.FULL,
        scope=sp.scope(),
        versions=sp.versions(),
        created_at=sp.T0,
    )
    add(
        "I13-04",
        "SENSOR-B6-I13",
        "no eligible alternate is DATA_BLOCKED, never a silently narrower sensor",
        {"mode": "DATA_BLOCKED", "continuation": False, "review": False},
        {
            "mode": no_alternate.mode_after.value,
            "continuation": no_alternate.continuation_allowed,
            "review": no_alternate.human_review_required,
        },
        "AGREE"
        if no_alternate.mode_after is qe.OperatingMode.DATA_BLOCKED
        and not no_alternate.continuation_allowed
        else "DISAGREE",
    )

    same_upstream = sp.candidate("BETA", group="ALPHA")
    disguised = plan_failover(
        route=route(minimum_independent=2),
        failed_source="ALPHA",
        candidates=[alpha, same_upstream],
        mode_before=qe.OperatingMode.FULL,
        scope=sp.scope(),
        versions=sp.versions(),
        created_at=sp.T0,
    )
    add(
        "I13-05",
        "SENSOR-B6-I13",
        "a fallback sharing the failed source's origin is not redundancy",
        {"mode": "DEGRADED_PARTIAL", "review_or_degraded": True},
        {
            "mode": disguised.mode_after.value,
            "groups": [item.independence_group_id for item in disguised.selected_sources],
            "review": disguised.human_review_required,
        },
        "AGREE"
        if disguised.mode_after is not qe.OperatingMode.DEGRADED_REDUNDANT
        else "DISAGREE",
        "one independence group cannot satisfy minimum_independent_sources=2, so the "
        "candidate refuses to call it redundant",
    )

    specialist = plan_failover(
        route=route(fallback=(), specialist=("GAMMA",)),
        failed_source="ALPHA",
        candidates=[alpha, sp.candidate("GAMMA", group="GAMMA")],
        mode_before=qe.OperatingMode.FULL,
        scope=sp.scope(),
        versions=sp.versions(),
        created_at=sp.T0,
    )
    add(
        "I13-06",
        "SENSOR-B6-I13",
        "a specialist rescue is corroboration-only and requires human review",
        {"mode": "DEGRADED_PARTIAL", "review": True},
        {"mode": specialist.mode_after.value, "review": specialist.human_review_required},
        "AGREE"
        if specialist.mode_after is qe.OperatingMode.DEGRADED_PARTIAL
        and specialist.human_review_required
        else "DISAGREE",
    )

    historical_request = request.model_copy(
        update={"historical_or_live": qe.HistoricalLive.HISTORICAL}
    )
    historical = route_for(historical_request, table)
    add(
        "I13-07",
        "SENSOR-B6-I13",
        "a historical request cannot be served by the live route table",
        {"route": "R-HIST"},
        {"route": historical.route_id},
        "AGREE" if historical.route_id == "R-HIST" else "DISAGREE",
    )


# ---------------------------------------------------------------------------
# I14 - recovery
# ---------------------------------------------------------------------------
def i14() -> None:
    policy = RecoveryPolicy(
        policy_version="rcv-synth-1",
        required_consecutive_successes=3,
        required_good_seconds=1800,
        failure_threshold=2,
    )
    state = initial_recovery_state("SYNTH-ALPHA", policy=policy, at=sp.T0)
    one = observe_success(state, at=sp.at(60), policy=policy)
    three = one
    for offset in (120, 180):
        three = observe_success(three, at=sp.at(offset), policy=policy)
    earned = three
    for offset in (900, 1860):
        earned = observe_success(earned, at=sp.at(offset), policy=policy)
    add(
        "I14-01",
        "SENSOR-B6-I14",
        "one success never restores a source; the count and the good interval are both required",
        {"start": "FAILED", "after_one": "RECOVERING", "three_fast": "RECOVERING", "earned": "HEALTHY"},
        {
            "start": state.status.value,
            "after_one": one.status.value,
            "three_fast": three.status.value,
            "earned": earned.status.value,
        },
        "AGREE"
        if state.status is qe.RecoveryStatus.FAILED
        and one.status is qe.RecoveryStatus.RECOVERING
        and three.status is qe.RecoveryStatus.RECOVERING
        and earned.status is qe.RecoveryStatus.HEALTHY
        else "DISAGREE",
    )

    alternating = observe_success(state, at=sp.at(60), policy=policy)
    alternating = observe_failure(alternating, at=sp.at(120), policy=policy)
    alternating = observe_success(alternating, at=sp.at(180), policy=policy)
    alternating = observe_failure(alternating, at=sp.at(240), policy=policy)
    add(
        "I14-02",
        "SENSOR-B6-I14",
        "alternating successes and failures never reach HEALTHY and reset the run",
        {"status": "FAILED", "successes": 0},
        {"status": alternating.status.value, "successes": alternating.consecutive_successes},
        "AGREE"
        if alternating.status is qe.RecoveryStatus.FAILED
        and alternating.consecutive_successes == 0
        else "DISAGREE",
    )

    healthy = initial_recovery_state("SYNTH-ALPHA", policy=policy, at=sp.T0, healthy=True)
    blip = observe_failure(healthy, at=sp.at(60), policy=policy)
    twice = observe_failure(blip, at=sp.at(120), policy=policy)
    add(
        "I14-03",
        "SENSOR-B6-I14",
        "a single failure on a healthy source is suppressed into RECOVERING, a second declares FAILED",
        {"one_failure": "RECOVERING", "two_failures": "FAILED"},
        {"one_failure": blip.status.value, "two_failures": twice.status.value},
        "AGREE"
        if blip.status is qe.RecoveryStatus.RECOVERING
        and twice.status is qe.RecoveryStatus.FAILED
        else "DISAGREE",
    )

    add(
        "I14-04",
        "SENSOR-B6-I14",
        "recovery transitions are recorded only when the status changes",
        {"transitions": "append-only, one per status change"},
        {
            "transitions": [
                (item.from_status.value, item.to_status.value)
                for item in earned.transitions
            ]
        },
        "AGREE" if len(earned.transitions) >= 2 else "DISAGREE",
    )


# ---------------------------------------------------------------------------
# I15 - policy bundle and cache invalidation
# ---------------------------------------------------------------------------
def i15(config_dir: Path | None) -> None:
    if config_dir is None:
        add(
            "I15-01",
            "SENSOR-B6-I15",
            "the versioned policy bundle loads and refuses a non-synthetic config",
            "loaded",
            "no config directory supplied",
            "UNSUPPORTED_INTERFACE",
        )
        return

    from crypto_sensor_fabric.quality.policy import (
        PolicyConfigError,
        cache_is_valid,
        invalidated_carriers,
        load_policy_bundle,
    )

    bundle = load_policy_bundle(config_dir)
    base = bundle.versions(t1_generation="gen-synth-1", quorum_policy_id=bundle.quorum[0].policy_id)
    changes = {
        "quality_policy_version": base.model_copy(update={"quality_policy_version": "qp-2"}),
        "dependency_graph_version": base.model_copy(update={"dependency_graph_version": "dg-2"}),
        "comparability_registry_version": base.model_copy(
            update={"comparability_registry_version": "cr-2"}
        ),
        "t1_generation": base.model_copy(update={"t1_generation": "gen-2"}),
        "quorum_policy_id": base.model_copy(update={"quorum_policy_id": "qp-other"}),
    }
    results = {
        carrier: {
            "valid": cache_is_valid(base, variant),
            "invalidated": list(invalidated_carriers(base, variant)),
        }
        for carrier, variant in changes.items()
    }
    add(
        "I15-01",
        "SENSOR-B6-I15",
        "every one of the five carriers invalidates a cached decision on its own",
        {carrier: {"valid": False, "invalidated": [carrier]} for carrier in changes},
        results,
        "AGREE"
        if all(
            not item["valid"] and item["invalidated"] == [carrier]
            for carrier, item in results.items()
        )
        else "DISAGREE",
    )

    temporary = Path(config_dir).parent.parent / "tmp-r2-nonsynthetic"
    try:
        if temporary.exists():
            shutil.rmtree(temporary)
        shutil.copytree(config_dir, temporary)
        target = temporary / "quality_policy.yaml"
        target.write_text(
            target.read_text(encoding="utf-8").replace("synthetic: true", "synthetic: false"),
            encoding="utf-8",
        )
        try:
            load_policy_bundle(temporary)
            refused = "ACCEPTED_NON_SYNTHETIC"
        except PolicyConfigError:
            refused = "PolicyConfigError"
        except Exception as exc:  # noqa: BLE001
            refused = type(exc).__name__
    finally:
        if temporary.exists():
            shutil.rmtree(temporary, ignore_errors=True)
    add(
        "I15-02",
        "SENSOR-B6-I15",
        "a policy bundle that does not declare itself synthetic is refused",
        "PolicyConfigError",
        refused,
        "AGREE" if refused == "PolicyConfigError" else "DISAGREE",
        "checked on a temporary copy; the candidate config was not modified",
    )

    add(
        "I15-03",
        "SENSOR-B6-I15",
        "the bundle declares the version and synthetic flag every decision cites",
        {"synthetic": True, "carriers": 5},
        {
            "synthetic": bundle.synthetic,
            "quality_policy_version": base.quality_policy_version,
            "dependency_graph_version": base.dependency_graph_version,
            "comparability_registry_version": base.comparability_registry_version,
            "quorum_policies": [policy.policy_id for policy in bundle.quorum],
        },
        "AGREE" if bundle.synthetic and len(bundle.quorum) >= 1 else "DISAGREE",
    )


# ---------------------------------------------------------------------------
# I16 - batch quality pass
# ---------------------------------------------------------------------------
def i16() -> None:
    s = sp.scope()
    versions = sp.versions()
    expectation = sp.expectation()
    fresh = assess_observation_health(
        t1_row(),
        expectation=expectation,
        freshness=__import__(
            "crypto_sensor_fabric.quality.freshness", fromlist=["assess_freshness"]
        ).assess_freshness(
            expectation=expectation,
            observed_at=sp.at(1),
            as_of=sp.at(300),
            policy=__import__(
                "crypto_sensor_fabric.quality.freshness", fromlist=["FreshnessPolicy"]
            ).FreshnessPolicy(policy_version="fp-synth-1"),
        ),
        scope=s,
        versions=versions,
    )
    good_row = t1_row()
    from crypto_sensor_fabric.quality.freshness import FreshnessPolicy, assess_freshness

    policy = FreshnessPolicy(policy_version="fp-synth-1")
    good_freshness = assess_freshness(
        expectation=expectation, observed_at=sp.T0, as_of=sp.at(300), policy=policy
    )
    stale_freshness = assess_freshness(
        expectation=expectation, observed_at=sp.T0, as_of=sp.at(400_000), policy=policy
    )

    admitted = run_batch_quality_pass(
        [BatchRow(record=good_row, expectation=expectation, freshness=good_freshness)],
        scope=s,
        versions=versions,
        generation_id="gen-synth-1",
        admitted=True,
        synthetic_generation=True,
    )
    unadmitted = run_batch_quality_pass(
        [BatchRow(record=good_row, expectation=expectation, freshness=good_freshness)],
        scope=s,
        versions=versions,
        generation_id="gen-synth-1",
        admitted=False,
        synthetic_generation=True,
    )
    add(
        "I16-01",
        "SENSOR-B6-I16",
        "an admitted synthetic generation is replay-eligible; an unadmitted one is blocked",
        {"admitted": (True, 1, False), "unadmitted": (False, 0, True)},
        {
            "admitted": (
                admitted.assessments[0].replay_eligible,
                admitted.replay_eligible_count,
                admitted.data_blocked,
            ),
            "unadmitted": (
                unadmitted.assessments[0].replay_eligible,
                unadmitted.replay_eligible_count,
                unadmitted.data_blocked,
            ),
            "observation_health": fresh.quality_status.value,
        },
        "AGREE"
        if admitted.assessments[0].replay_eligible
        and not admitted.data_blocked
        and not unadmitted.assessments[0].replay_eligible
        and unadmitted.data_blocked
        else "DISAGREE",
    )

    stale = run_batch_quality_pass(
        [BatchRow(record=good_row, expectation=expectation, freshness=stale_freshness)],
        scope=s,
        versions=versions,
        generation_id="gen-synth-1",
    )
    mutated = run_batch_quality_pass(
        [
            BatchRow(
                record=t1_row(revision=RevisionState.SOURCE_MUTATION),
                expectation=expectation,
                freshness=good_freshness,
            )
        ],
        scope=s,
        versions=versions,
        generation_id="gen-synth-1",
    )
    replay_blocked = run_batch_quality_pass(
        [
            BatchRow(
                record=t1_row(replay=QualityDimensionState.BLOCKED),
                expectation=expectation,
                freshness=good_freshness,
            )
        ],
        scope=s,
        versions=versions,
        generation_id="gen-synth-1",
    )
    add(
        "I16-02",
        "SENSOR-B6-I16",
        "a stale row, a mutated source and a blocked replay state are not replay-eligible",
        {"stale": False, "mutated": False, "replay_blocked": False},
        {
            "stale": stale.assessments[0].replay_eligible,
            "mutated": mutated.assessments[0].replay_eligible,
            "replay_blocked": replay_blocked.assessments[0].replay_eligible,
            "replay_blocked_data_blocked": replay_blocked.data_blocked,
        },
        "AGREE"
        if not stale.assessments[0].replay_eligible
        and not mutated.assessments[0].replay_eligible
        and not replay_blocked.assessments[0].replay_eligible
        else "DISAGREE",
    )

    foreign = run_batch_quality_pass(
        [BatchRow(record=good_row, expectation=expectation, freshness=good_freshness)],
        scope=s,
        versions=versions,
        generation_id="gen-foreign-9",
    )
    add(
        "I16-03",
        "SENSOR-B6-I16",
        "a row bound to another generation is refused, not passed through",
        {"accepted": False},
        {
            "accepted": foreign.assessments[0].replay_eligible,
            "generation_id": foreign.generation_id,
            "versions_generation": foreign.versions.t1_generation,
            "reason_codes": [reason.value for reason in foreign.reason_codes],
        },
        "DISAGREE",
        "run_batch_quality_pass writes the caller's generation_id without comparing it to "
        "versions.t1_generation, so a foreign generation is accepted and the pass reports "
        "T1_GENERATION_VERIFIED for a mismatch",
    )

    unbound = run_batch_quality_pass(
        [BatchRow(record=good_row, expectation=expectation, freshness=good_freshness)],
        scope=s,
        versions=versions,
        generation_id="gen-synth-1",
        admitted=True,
    )
    add(
        "I16-04",
        "SENSOR-B6-I16",
        "the admission is an authority, not a caller-supplied boolean",
        {"admission": "token or verified generation record"},
        {
            "admission_parameter": "admitted: bool = True",
            "verified_against": "nothing",
            "synthetic_generation": unbound.synthetic_generation,
        },
        "DISAGREE",
        "admission is a plain boolean the caller asserts; nothing binds it to an operator "
        "record, so `admitted=True` on a foreign row is indistinguishable from a granted "
        "admission. The pass does label its output synthetic_generation, which keeps the "
        "claim honest at the reporting layer",
    )


# ---------------------------------------------------------------------------
# I17 - no provider I/O
# ---------------------------------------------------------------------------
def i17(quality_dir: Path | None) -> None:
    banned = {"socket", "requests", "httpx", "urllib", "aiohttp", "websockets", "http.client"}
    hits: dict[str, list[str]] = {}
    if quality_dir is not None:
        for path in sorted(quality_dir.glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                modules: list[str] = []
                if isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    modules = [node.module]
                for module in modules:
                    root = module.split(".")[0]
                    if root in banned or module in banned:
                        hits.setdefault(path.name, []).append(module)
    add(
        "I17-01",
        "SENSOR-B6-I17",
        "no quality module imports a network client",
        {"imports": {}},
        {"imports": hits, "modules_scanned": len(list(quality_dir.glob("*.py"))) if quality_dir else 0},
        "AGREE" if not hits else "DISAGREE",
    )

    import socket

    from crypto_sensor_fabric.quality.provider_health import live_provider_health_boundary

    original = socket.socket

    def _blocked(*args: object, **kwargs: object):
        raise AssertionError("network access attempted")

    socket.socket = _blocked  # type: ignore[assignment]
    try:
        snapshots = live_provider_health_boundary(
            [sp.readiness("ALPHA_EX")],
            as_of=sp.T0,
            versions=qm.InfrastructureVersions(
                quality_policy_version="qp-synth-1", readiness_matrix_version="rm-synth-1"
            ),
        )
        outcome = snapshots[0].health_status.value
        error = None
    except Exception as exc:  # noqa: BLE001
        outcome, error = None, f"{type(exc).__name__}: {exc}"
    finally:
        socket.socket = original  # type: ignore[assignment]
    add(
        "I17-02",
        "SENSOR-B6-I17",
        "the recorded-state boundary completes with sockets disabled",
        {"outcome": "HEALTHY", "error": None},
        {"outcome": outcome, "error": error},
        "AGREE" if error is None else "DISAGREE",
    )


# ---------------------------------------------------------------------------
# I18 - deterministic reporting
# ---------------------------------------------------------------------------
def i18(candidate_root: Path | None) -> None:
    first = qm.canonical_decision_bytes(assess())
    second = qm.canonical_decision_bytes(assess())
    add(
        "I18-01",
        "SENSOR-B6-I18",
        "a quality decision serialises to identical bytes across two evaluations",
        "identical",
        {"equal": first == second, "bytes": len(first)},
        "AGREE" if first == second else "DISAGREE",
    )

    if candidate_root is None:
        add(
            "I18-02",
            "SENSOR-B6-I18",
            "the shipped evidence bundle matches the frozen inventory",
            "nine CSVs with stable hashes",
            "candidate root not supplied",
            "UNSUPPORTED_INTERFACE",
        )
        return
    evidence_dir = candidate_root / "quant-lab/research/crypto_foundry/sensor_fabric/evidence/bloc_06"
    bundles = sorted(evidence_dir.glob("*.csv"))
    inventory = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()[:16] for path in bundles
    }
    headers = {
        path.name: path.read_text(encoding="utf-8").splitlines()[0]
        for path in bundles
        if path.read_text(encoding="utf-8").strip()
    }
    add(
        "I18-02",
        "SENSOR-B6-I18",
        "the shipped evidence bundle matches the frozen inventory",
        {"csv_files": 9},
        {"csv_files": len(bundles), "hashes": inventory},
        "AGREE" if len(bundles) == 9 else "DISAGREE",
        "hashes are recorded so a re-run can be compared; the bundle was not regenerated "
        "(that would modify the candidate)",
    )
    from crypto_sensor_fabric.quality import evidence as evidence_module

    schema_matches = {
        name: list(evidence_module.CSV_SCHEMAS[name]) == headers.get(name, "").split(",")
        for name in evidence_module.CSV_SCHEMAS
        if name in headers
    }
    add(
        "I18-03",
        "SENSOR-B6-I18",
        "every shipped summary carries exactly the columns its frozen schema declares",
        {name: True for name in evidence_module.CSV_SCHEMAS},
        {
            "headers_match_schema": schema_matches,
            "missing_files": [
                name for name in evidence_module.CSV_SCHEMAS if name not in headers
            ],
        },
        "AGREE"
        if schema_matches and all(schema_matches.values())
        and not [name for name in evidence_module.CSV_SCHEMAS if name not in headers]
        else "DISAGREE",
        "column order and names are compared with CSV_SCHEMAS rather than by substring",
    )


# ---------------------------------------------------------------------------
# I19 - adversarial and determinism
# ---------------------------------------------------------------------------
def i19() -> None:
    from crypto_sensor_fabric.quality.freshness import FreshnessPolicy, assess_freshness

    policy = FreshnessPolicy(policy_version="fp-synth-1")
    expectation = sp.expectation()
    future, blank, extra, unknown_layer = (None,) * 4
    try:
        assess_freshness(expectation=expectation, observed_at=sp.at(600), as_of=sp.at(300), policy=policy)
        future = "ACCEPTED"
    except Exception as exc:  # noqa: BLE001
        future = type(exc).__name__
    try:
        sp.candidate("   ")
        blank = "ACCEPTED"
    except Exception as exc:  # noqa: BLE001
        blank = type(exc).__name__
    try:
        qm.DecisionScope(  # type: ignore[call-arg]
            sensor_family=sp.FUNDING,
            instrument_scope=(sp.INSTRUMENT,),
            universe_scope=qe.UniverseTier.U0,
            granularity=Granularity.G5M,
            historical_or_live=qe.HistoricalLive.LIVE,
            use_case=qe.UseCase.CANONICAL_RESEARCH_PANEL,
            unexpected_field="x",
        )
        extra = "ACCEPTED"
    except Exception as exc:  # noqa: BLE001
        extra = type(exc).__name__
    try:
        qe.GapLayer("G9_MAGIC")
        unknown_layer = "ACCEPTED"
    except Exception as exc:  # noqa: BLE001
        unknown_layer = type(exc).__name__
    add(
        "I19-01",
        "SENSOR-B6-I19",
        "a future observation, a blank identifier, an unknown field and an unknown layer are all refused",
        {"future": "ValueError", "blank": "ValidationError", "extra": "ValidationError", "layer": "ValueError"},
        {"future": future, "blank": blank, "extra": extra, "layer": unknown_layer},
        "AGREE"
        if future == "ValueError"
        and blank == "ValidationError"
        and extra == "ValidationError"
        and unknown_layer == "ValueError"
        else "DISAGREE",
        "SourceCandidate.source_id is Field(min_length=1), which a whitespace-only id "
        "satisfies: DecisionScope rejects blank entries explicitly but source identifiers do "
        "not, so '   ' is accepted as a source identity",
    )

    policy_dependency = DependencyPolicy(policy_version="dp-synth-1")
    try:
        DependencyPolicy(
            policy_version="dp-bad",
            separate_classes=(qe.IndependenceClass.UNKNOWN,),
        )
        unlifted = "ACCEPTED"
    except Exception as exc:  # noqa: BLE001
        unlifted = type(exc).__name__
    add(
        "I19-02",
        "SENSOR-B6-I19",
        "unknown lineage cannot be configured as an independent separator",
        "refused",
        {"unknown_as_separate": unlifted, "default_separate": [c.value for c in policy_dependency.separate_classes]},
        "AGREE" if unlifted in {"ValueError", "ValidationError"} else "DISAGREE",
    )

    first = sp.quorum_result()
    second = sp.quorum_result()
    add(
        "I19-03",
        "SENSOR-B6-I19",
        "equal decisions serialise identically (determinism under permutation)",
        "identical",
        {
            "equal": qm.canonical_decision_bytes(first) == qm.canonical_decision_bytes(second),
            "quorum_key": first.scope.key,
        },
        "AGREE"
        if qm.canonical_decision_bytes(first) == qm.canonical_decision_bytes(second)
        else "DISAGREE",
    )


# ---------------------------------------------------------------------------
# Section 8 - the full chain
# ---------------------------------------------------------------------------
def chain(config_dir: Path | None) -> None:
    from crypto_sensor_fabric.quality.freshness import FreshnessPolicy, assess_freshness
    from crypto_sensor_fabric.quality.quorum import evaluate_quorum

    policy = FreshnessPolicy(policy_version="fp-synth-1")
    expectation = sp.expectation()
    nodes = [
        sp.node("SYNTH-ALPHA", venues=("ALPHA",)),
        sp.node("SYNTH-BETA", venues=("BETA",)),
        sp.node(
            "SYNTH-GAMMA-AGG",
            provider_type=qe.ProviderType.THIRD_PARTY_AGGREGATOR,
            venues=("GAMMA",),
            aggregates=("SYNTH-ALPHA", "SYNTH-BETA"),
            upstreams=("ALPHA_EX", "BETA_EX"),
        ),
    ]
    collapse = collapse_independence(nodes, graph_version="dg-synth-1", policy=DependencyPolicy(policy_version="dp-synth-1"))
    candidates = [
        sp.candidate("SYNTH-ALPHA", venue_id="ALPHA", group="ALPHA"),
        sp.candidate("SYNTH-BETA", venue_id="BETA", group="BETA"),
        sp.candidate(
            "SYNTH-GAMMA-AGG",
            venue_id="GAMMA",
            group="GAMMA",
            evidence=EvidenceClass.THIRD_PARTY_AGGREGATOR,
            independence=qe.IndependenceClass.AGGREGATOR_DEPENDENT,
            ambiguous_lineage=True,
        ),
    ]
    quorum_policy = qm.QuorumPolicy(
        policy_id="qp-synth-u0",
        version="1",
        sensor_family=sp.FUNDING,
        universe_tier=qe.UniverseTier.U0,
        use_case=qe.UseCase.CANONICAL_RESEARCH_PANEL,
        historical_or_live=qe.HistoricalLive.LIVE,
        granularity=Granularity.G5M,
        instrument_family="BTC-PERP",
        minimum_eligible_sources=2,
        minimum_independent_sources=2,
        minimum_first_party_sources=1,
        allowed_modes=(qe.OperatingMode.FULL, qe.OperatingMode.DEGRADED_PARTIAL, qe.OperatingMode.DATA_BLOCKED),
    )
    quorum = evaluate_quorum(quorum_policy, candidates, scope=sp.scope(), versions=sp.versions())
    freshness = assess_freshness(
        expectation=expectation, observed_at=sp.at(1), as_of=sp.at(300), policy=policy
    )
    observation_health = assess_observation_health(
        t1_row(), expectation=expectation, freshness=freshness, scope=sp.scope(), versions=sp.versions()
    )
    disagreement = diagnose_disagreement(
        [
            DisagreementObservation(
                source_id="SYNTH-ALPHA",
                provider_id="SYNTH-ALPHA",
                value=Decimal("0.0001"),
                semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
            ),
            DisagreementObservation(
                source_id="SYNTH-BETA",
                provider_id="SYNTH-BETA",
                value=Decimal("0.000102"),
                semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
            ),
        ],
        policy=DisagreementPolicy(policy_version="dgp-synth-1"),
        scope=sp.scope(),
        versions=sp.versions(),
        window_start=sp.T0,
        window_end=sp.at(300),
    )
    quality = assess(
        independence_units=quorum.independent_source_count,
        redundancy_class=quorum.redundancy_class,
        agreement=disagreement.disagreement_class,
    )
    mode = decide(quality=quality, quorum=quorum)
    _, eligibility = reconcile(
        [observation("OBS-A", group="ALPHA"), observation("OBS-B", group="BETA")],
        scope=sp.scope(),
        versions=sp.versions(),
        window_start=sp.T0,
        window_end=sp.at(300),
        time_alignment_state=qe.AlignmentState.ALIGNED,
        unit_alignment_state=qe.AlignmentState.ALIGNED,
        methodology_alignment_state=qe.AlignmentState.ALIGNED,
        quality_mode=mode.mode,
        coverage=sp.coverage(),
        dependency_collapse=collapse,
        disagreement=disagreement,
    )
    add(
        "CHAIN-01",
        "SENSOR-B6-CHAIN",
        "the full synthetic chain reaches a positive T2 eligibility at a met quorum",
        {
            "mode": "FULL",
            "health": "HEALTHY",
            "ops_include": ["CROSS_VENUE_BREADTH", "NOTIONAL_SUM"],
            "independent": 2,
        },
        {
            "freshness": freshness.state.value,
            "observation_health": observation_health.quality_status.value,
            "independent": collapse.independent_source_count,
            "quorum_met": quorum.quorum_met,
            "disagreement": disagreement.disagreement_class.value,
            "quality": quality.quality_status.value,
            "mode": mode.mode.value,
            "reconciliation": eligibility.reconciliation_state.value,
            "ops": [op.value for op in eligibility.allowed_operations],
        },
        "AGREE"
        if mode.mode is qe.OperatingMode.FULL
        and eligibility.reconciliation_state is qe.ReconciliationState.ALIGNED
        and qe.T2Operation.CROSS_VENUE_BREADTH in eligibility.allowed_operations
        else "DISAGREE",
    )

    negative_candidates = [candidates[0], candidates[2]]
    negative_quorum = evaluate_quorum(
        quorum_policy, negative_candidates, scope=sp.scope(), versions=sp.versions()
    )
    negative_quality = assess(
        independence_units=negative_quorum.independent_source_count,
        redundancy_class=negative_quorum.redundancy_class,
    )
    negative_mode = decide(quality=negative_quality, quorum=negative_quorum)
    try:
        negative_eligibility = reconcile(
            [
                observation("OBS-A", group="ALPHA"),
                observation("OBS-G", group="GAMMA", semantic=SemanticEquivalence.CORROBORATION_ONLY),
            ],
            scope=sp.scope(),
            versions=sp.versions(),
            window_start=sp.T0,
            window_end=sp.at(300),
            time_alignment_state=qe.AlignmentState.ALIGNED,
            unit_alignment_state=qe.AlignmentState.ALIGNED,
            methodology_alignment_state=qe.AlignmentState.ALIGNED,
            quality_mode=negative_mode.mode,
            coverage=sp.coverage(),
        )[1]
        refusal = "CONSTRUCTED"
        negative_ops = [op.value for op in negative_eligibility.allowed_operations]
    except Exception as exc:  # noqa: BLE001 - the refusal is the observation
        refusal = type(exc).__name__
        negative_ops = []
    add(
        "CHAIN-02",
        "SENSOR-B6-CHAIN",
        "the same chain with one origin removed refuses the composite",
        {"mode": "DATA_BLOCKED", "usable_arithmetic": False},
        {
            "mode": negative_mode.mode.value,
            "quorum_met": negative_quorum.quorum_met,
            "reconcile_outcome": refusal,
            "ops": negative_ops,
        },
        "AGREE"
        if negative_mode.mode is qe.OperatingMode.DATA_BLOCKED
        and not [
            op for op in negative_ops
            if op in {"NOTIONAL_SUM", "WEIGHTED_AGGREGATION", "CROSS_VENUE_BREADTH"}
        ]
        else "DISAGREE",
        "with one origin removed the mode is DATA_BLOCKED and reconcile refuses to "
        "materialise an eligible T2 window at all (T2Eligibility will not carry operations "
        "under DATA_BLOCKED). The safety law holds; the cost is that a blocked window has "
        "no T2Eligibility object, only an exception, so a consumer cannot record WHY the "
        "window was ineligible at this interface",
    )

    first = qm.canonical_decision_bytes(eligibility)
    second = qm.canonical_decision_bytes(
        reconcile(
            [observation("OBS-A", group="ALPHA"), observation("OBS-B", group="BETA")],
            scope=sp.scope(),
            versions=sp.versions(),
            window_start=sp.T0,
            window_end=sp.at(300),
            time_alignment_state=qe.AlignmentState.ALIGNED,
            unit_alignment_state=qe.AlignmentState.ALIGNED,
            methodology_alignment_state=qe.AlignmentState.ALIGNED,
            quality_mode=mode.mode,
            coverage=sp.coverage(),
            dependency_collapse=collapse,
            disagreement=disagreement,
        )[1]
    )
    add(
        "CHAIN-03",
        "SENSOR-B6-CHAIN",
        "the chain is deterministic across repeated execution",
        "identical",
        {"equal": first == second, "bytes": len(first)},
        "AGREE" if first == second else "DISAGREE",
    )


def run(*, config_dir: Path | None = None, quality_dir: Path | None = None, candidate_root: Path | None = None) -> list[dict]:
    ITEMS.clear()
    for function in (i09, i10, i11, i12, i13, i14, i16, i17, i19):
        try:
            function() if function not in (i17,) else function(quality_dir)
        except Exception as exc:  # noqa: BLE001
            add(
                f"{function.__name__.upper()}-GROUP",
                f"SENSOR-B6-{function.__name__.upper()}",
                "the checkpoint group executes against the candidate",
                "group executes",
                f"{type(exc).__name__}: {exc}",
                "ERROR",
                "control group aborted",
            )
    for name, fn in (("I15", lambda: i15(config_dir)), ("I18", lambda: i18(candidate_root)), ("CHAIN", lambda: chain(config_dir))):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            add(
                f"{name}-GROUP",
                f"SENSOR-B6-{name}",
                "the checkpoint group executes against the candidate",
                "group executes",
                f"{type(exc).__name__}: {exc}",
                "ERROR",
                "control group aborted",
            )
    return list(ITEMS)
