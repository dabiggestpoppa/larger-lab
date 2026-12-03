"""SENSOR-B6-I11 — twelve-dimension quality scoring with non-compensatory gates.

``bloc_06/04`` §2–§5 and G9 freeze the ordering this module implements: **hard
gates first, score second**.  ``evaluate_quality`` therefore decides the six gates
from the accepted T1 dimensions, and only then computes the vector.  A perfect
average beside a failed semantic gate is ``UNUSABLE`` because the model refuses any
other status when a gate fails — the compensation is unrepresentable, not merely
discouraged.

Scores are derived from declared states.  An undetermined state maps to ``None``,
never to zero and never to one: "not measured" is neither a failure nor a pass.
"""

from __future__ import annotations

from ..contracts.enums import SemanticEquivalence
from ..normalization.enums import QualityDimensionState
from ..normalization.models import T1Quality
from ..storage.enums import CoverageState, RevisionState
from .enums import (
    DisagreementClass,
    FreeOnlyState,
    FreshnessState,
    HardGate,
    HardGateState,
    OperatingMode,
    QualityDimension,
    QualityStatus,
    RedundancyClass,
)
from .models import (
    CoverageSummary,
    DecisionScope,
    DecisionVersions,
    FrozenQualityModel,
    HardGateResult,
    QualityAssessment,
    QualityVector,
)
from pydantic import Field

__all__ = [
    "QualityInputs",
    "QualityScoringPolicy",
    "evaluate_quality",
    "hard_gate_outcome",
    "state_score",
]

_ACCEPTED = {
    QualityDimensionState.VERIFIED,
    QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
}
_UNMEASURED = {
    QualityDimensionState.UNKNOWN,
    QualityDimensionState.PARTIAL,
}

#: Declared state → coordinate.  ``PARTIAL`` scores 0.5 and ``UNKNOWN`` scores
#: ``None``: a partially measured thing is not the same as an unmeasured one.
STATE_SCORES: dict[QualityDimensionState, float | None] = {
    QualityDimensionState.VERIFIED: 1.0,
    QualityDimensionState.ACCEPTABLE_WITH_FLAGS: 0.75,
    QualityDimensionState.PARTIAL: 0.5,
    QualityDimensionState.UNKNOWN: None,
    QualityDimensionState.BLOCKED: 0.0,
    QualityDimensionState.QUARANTINED: 0.0,
}

_FRESHNESS_SCORES: dict[FreshnessState, float | None] = {
    FreshnessState.FRESH: 1.0,
    FreshnessState.LATE_WITHIN_TOLERANCE: 0.75,
    FreshnessState.STALE: 0.25,
    FreshnessState.UNKNOWN_CADENCE: None,
    FreshnessState.NOT_EXPECTED: None,
}

_REDUNDANCY_SCORES: dict[RedundancyClass, float | None] = {
    RedundancyClass.R0_NONE: 0.0,
    RedundancyClass.R1_SINGLE_INDEPENDENT: 1.0 / 3.0,
    RedundancyClass.R2_TWO_INDEPENDENT: 2.0 / 3.0,
    RedundancyClass.R3_THREE_PLUS_INDEPENDENT: 1.0,
    RedundancyClass.RX_DEPENDENCY_AMBIGUOUS: None,
}

_AGREEMENT_SCORES: dict[DisagreementClass, float | None] = {
    DisagreementClass.LOW_EXPECTED: 1.0,
    DisagreementClass.MODERATE_EXPECTED: 0.75,
    DisagreementClass.HIGH_ECONOMIC_HETEROGENEITY: 0.5,
    DisagreementClass.SUSPECT_DATA_DIVERGENCE: 0.0,
    DisagreementClass.SEMANTIC_MISMATCH: None,
    DisagreementClass.INSUFFICIENT_COMPARABLE_SOURCES: None,
}

_ACCESS_SCORES: dict[FreeOnlyState, float | None] = {
    FreeOnlyState.PASS: 1.0,
    FreeOnlyState.FAIL: 0.0,
    # Unverified fails closed for any runtime claim while staying distinguishable
    # from a measured failure, so its coordinate is "not measured", not zero.
    FreeOnlyState.UNVERIFIED: None,
}


def state_score(state: QualityDimensionState) -> float | None:
    """The coordinate for a declared dimension state."""
    return STATE_SCORES[state]


class QualityScoringPolicy(FrozenQualityModel):
    """Versioned status thresholds (policy data, not code constants)."""

    policy_version: str = Field(min_length=1)
    high_threshold: float = Field(default=0.90, ge=0.0, le=1.0)
    good_threshold: float = Field(default=0.75, ge=0.0, le=1.0)
    fair_threshold: float = Field(default=0.50, ge=0.0, le=1.0)


class QualityInputs(FrozenQualityModel):
    """Everything a quality verdict needs, as explicit named evidence.

    The T1 quality vector is the accepted Bloc 5 object; this module READS it and
    never rewrites it (``bloc_05/07`` §6).
    """

    t1_quality: T1Quality
    semantic_class: SemanticEquivalence
    free_only_state: FreeOnlyState
    revision_state: RevisionState
    freshness: FreshnessState
    coverage: CoverageSummary
    independence_units: int = Field(ge=0)
    redundancy_class: RedundancyClass
    agreement: DisagreementClass | None = None
    quarantined: bool = False
    reproducible: bool = True


def _gate(gate: HardGate, state: HardGateState, detail: str) -> HardGateResult:
    return HardGateResult(gate=gate, state=state, detail=detail)


#: B6 R3: a hard gate classifies a declared state EXHAUSTIVELY.  Only the
#: accepted states pass, a partially measured or undetermined axis is
#: NOT_EVALUATED, and every other declaration -- including QUARANTINED and any
#: member added later -- FAILS.  A predicate that lists only BLOCKED lets a
#: quarantined axis be averaged away by its peers.
#:
#: PARTIAL is deliberately NOT a passing state.  The frozen Bloc 6 blocker law
#: (bloc_06/04 section 4, F13) names only hard failures -- PIT_VALIDITY failed,
#: IDENTITY_CONFIDENCE unresolved, SEMANTIC_CONFIDENCE incompatible, INTEGRITY
#: failed -- and grants no provision that admits a partially measured axis.  The
#: accepted pre-repair implementation carried PARTIAL as not-evaluated; letting
#: it pass would promote "partially measured" to "verified" with no frozen
#: provision authorising it.
_GATE_PASS_STATES = frozenset(
    {
        QualityDimensionState.VERIFIED,
        QualityDimensionState.ACCEPTABLE_WITH_FLAGS,
    }
)

#: Partially measured and undetermined are both non-passes, and they stay
#: distinguishable: the gate detail names the declared state.
_GATE_NOT_EVALUATED_STATES = frozenset(
    {
        QualityDimensionState.UNKNOWN,
        QualityDimensionState.PARTIAL,
    }
)

_GATE_SEVERITY = {
    HardGateState.PASS: 0,
    HardGateState.NOT_EVALUATED: 1,
    HardGateState.FAIL: 2,
}


def hard_gate_outcome(state: QualityDimensionState) -> HardGateState:
    """PASS / NOT_EVALUATED / FAIL, with FAIL as the open-ended default.

    This is the ONE exhaustive reading of a declared dimension state.  The
    quality status uses it (``evaluate_quality``) and the strict-replay
    eligibility boundary uses it too (``observation_health``), so a state can
    never pass one boundary while failing the other (B6 I16-06b).
    """
    if state in _GATE_PASS_STATES:
        return HardGateState.PASS
    if state in _GATE_NOT_EVALUATED_STATES:
        return HardGateState.NOT_EVALUATED
    return HardGateState.FAIL


def _worst(*states: HardGateState) -> HardGateState:
    return max(states, key=_GATE_SEVERITY.__getitem__)


def _access_gate(state: FreeOnlyState) -> HardGateResult:
    if state is FreeOnlyState.PASS:
        return _gate(HardGate.ACCESS, HardGateState.PASS, "free automated access verified")
    if state is FreeOnlyState.UNVERIFIED:
        return _gate(
            HardGate.ACCESS,
            HardGateState.NOT_EVALUATED,
            "access class never verified; an unverified access does not pass",
        )
    return _gate(
        HardGate.ACCESS,
        HardGateState.FAIL,
        "access gate failed: paid or non-automated access is excluded by policy",
    )


def _integrity_gate(inputs: QualityInputs) -> HardGateResult:
    state = inputs.t1_quality.source_integrity_quality
    if inputs.quarantined or state is QualityDimensionState.QUARANTINED:
        return _gate(HardGate.INTEGRITY, HardGateState.FAIL, "quarantined evidence")
    if state is QualityDimensionState.BLOCKED:
        return _gate(HardGate.INTEGRITY, HardGateState.FAIL, "integrity checks blocked")
    if state in _ACCEPTED:
        return _gate(HardGate.INTEGRITY, HardGateState.PASS, f"integrity {state.value}")
    return _gate(
        HardGate.INTEGRITY,
        HardGateState.NOT_EVALUATED,
        f"integrity {state.value}: not a pass",
    )


def _pit_gate(inputs: QualityInputs) -> HardGateResult:
    replay = inputs.t1_quality.replay_quality
    time = inputs.t1_quality.time_quality
    axes = f"replay {replay.value}; time {time.value}"
    outcome = _worst(hard_gate_outcome(replay), hard_gate_outcome(time))
    if outcome is HardGateState.FAIL:
        return _gate(
            HardGate.PIT_VALIDITY,
            HardGateState.FAIL,
            f"{axes}: hard gate failed",
        )
    if outcome is HardGateState.NOT_EVALUATED:
        return _gate(
            HardGate.PIT_VALIDITY,
            HardGateState.NOT_EVALUATED,
            f"{axes}: not fully determined",
        )
    return _gate(HardGate.PIT_VALIDITY, HardGateState.PASS, axes)


def _identity_gate(inputs: QualityInputs) -> HardGateResult:
    state = inputs.t1_quality.identity_quality
    outcome = hard_gate_outcome(state)
    if outcome is HardGateState.FAIL:
        return _gate(
            HardGate.IDENTITY_CONFIDENCE,
            HardGateState.FAIL,
            f"identity {state.value}: not a pass",
        )
    if outcome is HardGateState.NOT_EVALUATED:
        return _gate(
            HardGate.IDENTITY_CONFIDENCE,
            HardGateState.NOT_EVALUATED,
            f"identity {state.value}: not fully resolved",
        )
    return _gate(
        HardGate.IDENTITY_CONFIDENCE, HardGateState.PASS, f"identity {state.value}"
    )


def _semantic_gate(inputs: QualityInputs) -> HardGateResult:
    if inputs.semantic_class is SemanticEquivalence.NOT_COMPARABLE:
        return _gate(
            HardGate.SEMANTIC_CONFIDENCE,
            HardGateState.FAIL,
            "semantics not comparable for this use",
        )
    state = inputs.t1_quality.semantic_quality
    outcome = hard_gate_outcome(state)
    if outcome is HardGateState.FAIL:
        return _gate(
            HardGate.SEMANTIC_CONFIDENCE,
            HardGateState.FAIL,
            f"semantic {state.value}: not a pass",
        )
    if outcome is HardGateState.NOT_EVALUATED:
        return _gate(
            HardGate.SEMANTIC_CONFIDENCE,
            HardGateState.NOT_EVALUATED,
            f"semantic {state.value}: equivalence not fully determined",
        )
    if inputs.semantic_class is SemanticEquivalence.CORROBORATION_ONLY:
        return _gate(
            HardGate.SEMANTIC_CONFIDENCE,
            HardGateState.PASS,
            "corroboration-only semantics: numeric use excluded downstream",
        )
    return _gate(
        HardGate.SEMANTIC_CONFIDENCE,
        HardGateState.PASS,
        f"semantics {inputs.semantic_class.value}; quality {state.value}",
    )


def _revision_gate(inputs: QualityInputs) -> HardGateResult:
    if inputs.revision_state is RevisionState.SOURCE_MUTATION:
        return _gate(
            HardGate.REVISION_STATE,
            HardGateState.FAIL,
            "the source mutated under a declared revision",
        )
    if inputs.revision_state is RevisionState.UNKNOWN_REVISION:
        return _gate(
            HardGate.REVISION_STATE,
            HardGateState.NOT_EVALUATED,
            "revision state unknown",
        )
    return _gate(
        HardGate.REVISION_STATE,
        HardGateState.PASS,
        f"revision {inputs.revision_state.value}",
    )


def _composite(vector: QualityVector) -> float | None:
    scores = [
        vector.score(dimension)
        for dimension in QualityDimension
        if vector.score(dimension) is not None
    ]
    if not scores:
        return None
    return round(sum(scores) / len(scores), 6)


def evaluate_quality(
    inputs: QualityInputs,
    *,
    scope: DecisionScope,
    versions: DecisionVersions,
    policy: QualityScoringPolicy,
) -> QualityAssessment:
    """Score one observation set, gates first.

    ``quality_status`` is derived from the gates, then from the average of measured
    coordinates only.  A gate that could not be evaluated caps the result at
    ``LOW``: it is not a failure and it is emphatically not a pass.
    """
    gates = (
        _access_gate(inputs.free_only_state),
        _integrity_gate(inputs),
        _pit_gate(inputs),
        _identity_gate(inputs),
        _semantic_gate(inputs),
        _revision_gate(inputs),
    )
    failed = tuple(result.gate for result in gates if result.state is HardGateState.FAIL)
    unevaluated = tuple(
        result.gate for result in gates if result.state is HardGateState.NOT_EVALUATED
    )

    coverage = inputs.coverage
    vector = QualityVector(
        access_score=_ACCESS_SCORES[inputs.free_only_state],
        integrity_score=state_score(inputs.t1_quality.source_integrity_quality),
        freshness_score=_FRESHNESS_SCORES[inputs.freshness],
        completeness_score=coverage.time_coverage,
        pit_score=state_score(inputs.t1_quality.replay_quality),
        identity_score=state_score(inputs.t1_quality.identity_quality),
        semantic_score=state_score(inputs.t1_quality.semantic_quality),
        independence_score=min(inputs.independence_units / 3.0, 1.0),
        redundancy_score=_REDUNDANCY_SCORES[inputs.redundancy_class],
        agreement_score=(
            _AGREEMENT_SCORES[inputs.agreement] if inputs.agreement is not None else None
        ),
        coverage_score=coverage.worst_measured,
        reproducibility_score=1.0 if inputs.reproducible else 0.0,
        blocking_dimensions=tuple(
            {
                HardGate.ACCESS: QualityDimension.ACCESS,
                HardGate.INTEGRITY: QualityDimension.INTEGRITY,
                HardGate.PIT_VALIDITY: QualityDimension.PIT_VALIDITY,
                HardGate.IDENTITY_CONFIDENCE: QualityDimension.IDENTITY_CONFIDENCE,
                HardGate.SEMANTIC_CONFIDENCE: QualityDimension.SEMANTIC_CONFIDENCE,
                HardGate.REVISION_STATE: QualityDimension.REPRODUCIBILITY,
            }[gate]
            for gate in failed
        ),
        warning_dimensions=tuple(
            dimension
            for dimension in (
                QualityDimension.FRESHNESS,
                QualityDimension.COVERAGE,
                QualityDimension.AGREEMENT,
                QualityDimension.REDUNDANCY,
            )
            if (score := vector_score_lookup(dimension, inputs)) is not None
            and score <= 0.5
            and dimension not in {
                QualityDimension.ACCESS,
                QualityDimension.INTEGRITY,
                QualityDimension.PIT_VALIDITY,
                QualityDimension.IDENTITY_CONFIDENCE,
                QualityDimension.SEMANTIC_CONFIDENCE,
                QualityDimension.REPRODUCIBILITY,
            }
        ),
    )
    composite = _composite(vector)

    if failed:
        status = QualityStatus.UNUSABLE
    elif unevaluated:
        status = QualityStatus.LOW
    elif composite is None:
        status = QualityStatus.LOW
    elif composite >= policy.high_threshold:
        status = QualityStatus.HIGH
    elif composite >= policy.good_threshold:
        status = QualityStatus.GOOD
    elif composite >= policy.fair_threshold:
        status = QualityStatus.FAIR
    else:
        status = QualityStatus.LOW

    return QualityAssessment(
        scope=scope,
        versions=versions,
        vector=vector,
        hard_gates=gates,
        quality_status=status,
        blocking_gates=failed,
        composite_score=composite,
    )


def vector_score_lookup(
    dimension: QualityDimension, inputs: QualityInputs
) -> float | None:
    """A single coordinate for warning selection (kept beside its inputs)."""
    if dimension is QualityDimension.FRESHNESS:
        return _FRESHNESS_SCORES[inputs.freshness]
    if dimension is QualityDimension.COVERAGE:
        return inputs.coverage.worst_measured
    if dimension is QualityDimension.AGREEMENT:
        return (
            _AGREEMENT_SCORES[inputs.agreement] if inputs.agreement is not None else None
        )
    if dimension is QualityDimension.REDUNDANCY:
        return _REDUNDANCY_SCORES[inputs.redundancy_class]
    if dimension is QualityDimension.INDEPENDENCE:
        return min(inputs.independence_units / 3.0, 1.0)
    return None


def mode_ceiling_for(status: QualityStatus) -> OperatingMode:
    """The best mode a quality STATUS may support (used by I12)."""
    if status is QualityStatus.UNUSABLE:
        return OperatingMode.DATA_BLOCKED
    if status is QualityStatus.LOW:
        return OperatingMode.DEGRADED_PARTIAL
    return OperatingMode.FULL


def coverage_is_complete(coverage: CoverageSummary) -> bool:
    """Complete coverage requires the frozen state AND every measured coordinate."""
    return coverage.state is CoverageState.COMPLETE_SOURCE_BOUNDARY and (
        coverage.worst_measured == 1.0
    )
