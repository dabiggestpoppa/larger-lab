"""SENSOR-B6-I16 — batch quality pass and the composed offline pipeline.

This is the integration oracle: synthetic T1 rows in, quality/mode/eligibility out.
Nothing here contacts a provider, and nothing claims a real historical pass.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from crypto_sensor_fabric.contracts.enums import (
    EvidenceClass,
    SemanticEquivalence,
    SensorFamily,
)
from crypto_sensor_fabric.normalization.enums import (
    BLOCKED_STATUS_MISSINGNESS_REASON,
    NormalizationStatus,
    QualityDimensionState,
)
from crypto_sensor_fabric.quality.enums import (
    AlignmentState,
    DecisionReason,
    DisagreementClass,
    EmptySemantics,
    FreeOnlyState,
    FreshnessState,
    HealthStatus,
    IndependenceClass,
    OperatingMode,
    QualityStatus,
    RedundancyClass,
    T2Operation,
)
from crypto_sensor_fabric.quality.freshness import FreshnessPolicy, assess_freshness
from crypto_sensor_fabric.quality.models import (
    ContinuationPermissions,
    ObservationExpectation,
    ObservationRef,
    SourceCandidate,
    canonical_decision_bytes,
)
from crypto_sensor_fabric.quality.observation_health import (
    BatchRow,
    run_batch_quality_pass,
)
from crypto_sensor_fabric.quality.operating_mode import decide_operating_mode
from crypto_sensor_fabric.quality.policy import load_policy_bundle
from crypto_sensor_fabric.quality.quorum import evaluate_quorum
from crypto_sensor_fabric.quality.reconciliation import reconcile
from crypto_sensor_fabric.quality.routing import RoutingRequest, select_sources
from crypto_sensor_fabric.quality.scoring import (
    QualityInputs,
    QualityScoringPolicy,
    evaluate_quality,
)
from crypto_sensor_fabric.probes.enums import Granularity
from crypto_sensor_fabric.quality.enums import HistoricalLive, UniverseTier
from crypto_sensor_fabric.storage.enums import RevisionState

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config" / "crypto_sensor_fabric"


def _expectation(build, **overrides: object) -> ObservationExpectation:
    payload: dict[str, object] = {
        "provider_id": "KRAKEN_FUTURES",
        "feed_id": "kraken_liq",
        "sensor_family": SensorFamily.MECHANICAL_LIQUIDATION,
        "instrument_id": "BTCUSDT",
        "expected_cadence_seconds": 300,
        "allowed_lateness_seconds": 30,
        "empty_semantics": EmptySemantics.MEASURED_ZERO_SUPPORTED,
        "policy_version": "qp-1",
    }
    payload.update(overrides)
    return ObservationExpectation(**payload)  # type: ignore[arg-type]


def _fresh(build, expectation, *, as_of_minutes: int = 5):
    return assess_freshness(
        expectation=expectation,
        observed_at=build.ts(5),
        as_of=build.ts(as_of_minutes),
        policy=FreshnessPolicy(policy_version="fp-1"),
    )


GENERATION = "gen-synth-1"


def _record(build, *, record_id: str = "t1r-1", **record_overrides: object):
    """One synthetic T1 row, before publication."""
    return build.t1_envelope(record_id=record_id, **record_overrides)


def _batch_rows(build, records, *, as_of_minutes: int = 5):
    """Batch rows for EXACTLY the records a generation stores (the same objects)."""
    rows = []
    for record in records:
        expectation = _expectation(build, provider_id=record.provider)
        rows.append(
            BatchRow(
                record=record,
                expectation=expectation,
                freshness=_fresh(build, expectation, as_of_minutes=as_of_minutes),
            )
        )
    return tuple(rows)


def _publish(build, root, records, *, generation_id: str = GENERATION):
    """Publish a SYNTHETIC generation with the accepted Bloc 5 writer."""
    return build.publish_generation(root, records, generation_id=generation_id)


def _pass(
    build,
    writer,
    rows,
    *,
    generation_id: str = GENERATION,
    versions=None,
    authority=None,
):
    kwargs = {} if authority is None else {"authority": authority}
    return run_batch_quality_pass(
        rows,
        scope=build.scope(),
        versions=versions or build.versions(),
        generations=writer,
        generation_id=generation_id,
        **kwargs,
    )


def test_a_clean_published_batch_is_not_blocked(build, tmp_path) -> None:
    records = (
        _record(build, record_id="t1r-1"),
        _record(
            build, record_id="t1r-2", provider="GATE_FUTURES", venue="GATE_FUTURES"
        ),
    )
    writer, receipt = _publish(build, tmp_path, records)
    result = _pass(build, writer, _batch_rows(build, records))
    assert receipt.committed_new is True
    assert result.data_blocked is False
    assert result.blocked_row_count == 0
    assert result.replay_eligible_count == 2
    assert result.synthetic_generation is True
    assert result.real_observation_authority is False


def test_an_unpublished_generation_blocks_every_row(build, tmp_path) -> None:
    # B6 I16-04b: there is no caller admission and no binding object any more.
    # A generation the writer cannot measure blocks every row instead of passing.
    record = _record(build)
    writer, _ = _publish(build, tmp_path, (record,))
    result = _pass(
        build, writer, _batch_rows(build, (record,)), generation_id="gen-absent-9"
    )
    assert result.data_blocked is True
    assert result.replay_eligible_count == 0
    assert result.reason_codes[0].value == "T1_GENERATION_UNVERIFIED"
    assessment = result.assessments[0]
    assert any(
        reason.value == "T1_GENERATION_UNVERIFIED" for reason in assessment.reasons
    )
    assert any(
        reason.value == "REPLAY_NOT_ELIGIBLE" for reason in assessment.reasons
    )


def test_a_blocked_row_is_reported_not_dropped(build, tmp_path) -> None:
    blocked_status, blocked_reason = next(iter(BLOCKED_STATUS_MISSINGNESS_REASON.items()))
    records = (
        _record(build, record_id="t1r-1"),
        _record(
            build,
            record_id="t1r-2",
            status=blocked_status,
            missingness=blocked_reason,
        ),
    )
    writer, _ = _publish(build, tmp_path, records)
    result = _pass(build, writer, _batch_rows(build, records))
    assert result.row_count == 2
    assert result.blocked_row_count == 1
    assert result.data_blocked is True
    assert {row.t1_record_id for row in result.assessments} == {"t1r-1", "t1r-2"}


def test_a_stale_row_is_not_replay_eligible(build, tmp_path) -> None:
    record = _record(build, record_id="t1r-stale")
    writer, _ = _publish(build, tmp_path, (record,))
    result = _pass(build, writer, _batch_rows(build, (record,), as_of_minutes=60))
    assessment = result.assessments[0]
    assert assessment.replay_eligible is False
    assert any(reason.value == "REPLAY_NOT_ELIGIBLE" for reason in assessment.reasons)


def test_a_revision_mutation_is_not_replay_eligible(build, tmp_path) -> None:
    record = _record(build, revision_state=RevisionState.SOURCE_MUTATION)
    writer, _ = _publish(build, tmp_path, (record,))
    result = _pass(build, writer, _batch_rows(build, (record,)))
    assert result.assessments[0].replay_eligible is False
    # B6: a strict historical replay-ineligible row is DATA_BLOCKED, not a
    # quietly excluded row.
    assert result.assessments[0].data_blocked is True
    assert any(
        reason.value == "REPLAY_NOT_ELIGIBLE" for reason in result.assessments[0].reasons
    )


def test_the_batch_pass_is_byte_deterministic(build, tmp_path) -> None:
    records = (
        _record(build, record_id="t1r-1"),
        _record(
            build, record_id="t1r-2", provider="GATE_FUTURES", venue="GATE_FUTURES"
        ),
    )
    writer, _ = _publish(build, tmp_path, records)
    rows = _batch_rows(build, records)
    first = _pass(build, writer, rows)
    second = _pass(build, writer, rows)
    assert canonical_decision_bytes(first) == canonical_decision_bytes(second)


def _candidate(source_id: str, provider: str, venue: str, group: str) -> SourceCandidate:
    return SourceCandidate(
        source_id=source_id,
        provider_id=provider,
        venue_id=venue,
        evidence_class=EvidenceClass.FIRST_PARTY_EXCHANGE,
        semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
        independence_group_id=group,
        independence_class=IndependenceClass.INDEPENDENT_VENUES,
    )


def test_the_composed_pipeline_reaches_full_without_a_cross_venue_value(build) -> None:
    bundle = load_policy_bundle(CONFIG_DIR)
    versions = bundle.versions(
        t1_generation="gen-synth-1", quorum_policy_id="q-liq-u0-strict"
    )
    scope = build.scope()
    candidates = (
        _candidate("KRAKEN_LIQ", "KRAKEN_FUTURES", "KRAKEN_FUTURES", "kraken"),
        _candidate("GATE_LIQ", "GATE_FUTURES", "GATE_FUTURES", "gate"),
    )

    quorum = evaluate_quorum(
        bundle.quorum_policy("q-liq-u0-strict"), candidates, scope=scope, versions=versions
    )
    assert quorum.quorum_met is True

    coverage = build.coverage()
    quality = evaluate_quality(
        QualityInputs(
            t1_quality=build.t1_quality(),
            semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
            free_only_state=FreeOnlyState.PASS,
            revision_state=RevisionState.STABLE,
            freshness=FreshnessState.FRESH,
            coverage=coverage,
            independence_units=2,
            redundancy_class=RedundancyClass.R2_TWO_INDEPENDENT,
            agreement=DisagreementClass.LOW_EXPECTED,
        ),
        scope=scope,
        versions=versions,
        policy=QualityScoringPolicy(policy_version=bundle.quality.policy_version),
    )
    assert quality.quality_status is QualityStatus.HIGH

    mode = decide_operating_mode(
        scope=scope,
        versions=versions,
        quality=quality,
        quorum=quorum,
        coverage=coverage,
        permissions=ContinuationPermissions(),
    )
    assert mode.mode is OperatingMode.FULL

    _, eligibility = reconcile(
        (
            ObservationRef(
                observation_id="obs-kraken",
                source_id="KRAKEN_LIQ",
                provider_id="KRAKEN_FUTURES",
                venue_id="KRAKEN_FUTURES",
                semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
                independence_group_id="kraken",
            ),
            ObservationRef(
                observation_id="obs-gate",
                source_id="GATE_LIQ",
                provider_id="GATE_FUTURES",
                venue_id="GATE_FUTURES",
                semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
                independence_group_id="gate",
            ),
        ),
        scope=scope,
        versions=versions,
        window_start=build.ts(0),
        window_end=build.ts(5),
        time_alignment_state=AlignmentState.ALIGNED,
        unit_alignment_state=AlignmentState.ALIGNED,
        methodology_alignment_state=AlignmentState.ALIGNED,
        quality_mode=mode.mode,
        coverage=coverage,
    )
    assert T2Operation.NOTIONAL_SUM in eligibility.allowed_operations

    request = RoutingRequest(
        sensor_family=SensorFamily.MECHANICAL_LIQUIDATION,
        historical_or_live=HistoricalLive.HISTORICAL,
        universe_tier=UniverseTier.U0,
        granularity=Granularity.G5M,
        instrument_family="BTC_LINEAR_PERP",
    )
    routing = select_sources(
        request=request,
        table=bundle.routes,
        candidates=candidates,
        permissions=ContinuationPermissions(),
        scope=scope,
        versions=versions,
    )
    assert routing.mode is OperatingMode.FULL
    assert set(routing.venue_ids) == {"KRAKEN_FUTURES", "GATE_FUTURES"}


def test_no_pipeline_decision_carries_the_t1_generation_forward_untouched(build) -> None:
    versions = build.versions()
    quorum = evaluate_quorum(
        load_policy_bundle(CONFIG_DIR).quorum_policy("q-liq-u0-strict"),
        (
            _candidate("KRAKEN_LIQ", "KRAKEN_FUTURES", "KRAKEN_FUTURES", "kraken"),
            _candidate("GATE_LIQ", "GATE_FUTURES", "GATE_FUTURES", "gate"),
        ),
        scope=build.scope(),
        versions=versions,
    )
    assert quorum.versions.t1_generation == versions.t1_generation


# ---------------------------------------------------------------------------
# I17 — the offline boundary: recorded readiness in, no network at all
# ---------------------------------------------------------------------------


def test_the_whole_quality_plane_runs_with_networking_disabled(
    build, monkeypatch, tmp_path
) -> None:
    """The pipeline is proven offline by making every socket call an error.

    This is the I17 boundary as an executable fact: provider health consumes
    RECORDED readiness, and the rest of the plane consumes decisions.  If any
    module reached for a network the guard would raise instead of silently passing.
    """
    import socket

    def _forbidden(*args: object, **kwargs: object):
        raise AssertionError("the quality plane attempted network access")

    monkeypatch.setattr(socket, "socket", _forbidden)
    monkeypatch.setattr(socket, "create_connection", _forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", _forbidden)

    from crypto_sensor_fabric.quality.models import InfrastructureVersions
    from crypto_sensor_fabric.quality.provider_health import live_provider_health_boundary

    snapshots = live_provider_health_boundary(
        (build.readiness_record(),),
        as_of=build.ts(5),
        versions=InfrastructureVersions(
            quality_policy_version="qp-1", readiness_matrix_version="rm-1"
        ),
    )
    assert len(snapshots) == 1
    assert snapshots[0].provider_id == "KRAKEN_FUTURES"

    record = _record(build, record_id="t1r-1")
    writer, _ = _publish(build, tmp_path, (record,))
    result = run_batch_quality_pass(
        _batch_rows(build, (record,)),
        scope=build.scope(),
        versions=build.versions(),
        generations=writer,
        generation_id=GENERATION,
    )
    assert result.row_count == 1


# ---------------------------------------------------------------------------
# I18 — deterministic evidence summaries
# ---------------------------------------------------------------------------

EVIDENCE_DIR = (
    Path(__file__).resolve().parents[3]
    / "research"
    / "crypto_foundry"
    / "sensor_fabric"
    / "evidence"
    / "bloc_06"
)


def _load_generator():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "b6_generate_evidence", Path(__file__).with_name("generate_evidence.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_committed_evidence_matches_a_fresh_deterministic_run(tmp_path, monkeypatch) -> None:
    """The committed summaries are reproducible from the decisions, byte for byte."""
    from crypto_sensor_fabric.quality.evidence import CSV_SCHEMAS

    generator = _load_generator()
    target = tmp_path / "bloc_06"
    monkeypatch.setattr(generator, "EVIDENCE_DIR", target)
    generator.main()
    for name in CSV_SCHEMAS:
        committed = EVIDENCE_DIR / name
        assert committed.is_file(), name
        assert (target / name).read_bytes() == committed.read_bytes(), name


def test_the_evidence_writer_refuses_a_misshaped_row(tmp_path) -> None:
    from crypto_sensor_fabric.quality.evidence import write_evidence_bundle

    with pytest.raises(ValueError):
        write_evidence_bundle(
            tmp_path, {"quorum_matrix.csv": [("only-one-cell",)]}
        )
    with pytest.raises(KeyError):
        write_evidence_bundle(tmp_path, {"not_a_summary.csv": []})


def test_canonical_sensor_health_is_healthy_only_at_full(build) -> None:
    from crypto_sensor_fabric.quality.models import QuorumPolicy
    from crypto_sensor_fabric.quality.operating_mode import (
        assemble_canonical_sensor_health,
    )

    bundle = load_policy_bundle(CONFIG_DIR)
    scope = build.scope()
    versions = bundle.versions(
        t1_generation="gen-synth-1", quorum_policy_id="q-liq-u0-strict"
    )
    candidates = (
        _candidate("KRAKEN_LIQ", "KRAKEN_FUTURES", "KRAKEN_FUTURES", "kraken"),
        _candidate("GATE_LIQ", "GATE_FUTURES", "GATE_FUTURES", "gate"),
    )
    quorum = evaluate_quorum(
        bundle.quorum_policy("q-liq-u0-strict"), candidates, scope=scope, versions=versions
    )
    coverage = build.coverage()
    quality = evaluate_quality(
        QualityInputs(
            t1_quality=build.t1_quality(),
            semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
            free_only_state=FreeOnlyState.PASS,
            revision_state=RevisionState.STABLE,
            freshness=FreshnessState.FRESH,
            coverage=coverage,
            independence_units=2,
            redundancy_class=RedundancyClass.R2_TWO_INDEPENDENT,
            agreement=DisagreementClass.LOW_EXPECTED,
        ),
        scope=scope,
        versions=versions,
        policy=bundle.quality,
    )
    full = decide_operating_mode(
        scope=scope,
        versions=versions,
        quality=quality,
        quorum=quorum,
        coverage=coverage,
        permissions=ContinuationPermissions(),
    )
    healthy = assemble_canonical_sensor_health(
        scope=scope,
        versions=versions,
        as_of=build.ts(5),
        quorum=quorum,
        quality=quality,
        mode=full,
        coverage=coverage,
        semantic_compatibility=SemanticEquivalence.EXACT_EQUIVALENT,
        eligible_sources=("KRAKEN_LIQ", "GATE_LIQ"),
        independent_groups=("kraken", "gate"),
    )
    assert healthy.health_status is HealthStatus.HEALTHY
    assert healthy.operating_mode is OperatingMode.FULL

    blocked = decide_operating_mode(
        scope=scope,
        versions=versions,
        quality=quality,
        quorum=None,
        coverage=coverage,
        permissions=ContinuationPermissions(),
    )
    degraded = assemble_canonical_sensor_health(
        scope=scope,
        versions=versions,
        as_of=build.ts(5),
        quorum=quorum,
        quality=quality,
        mode=blocked,
        coverage=coverage,
        semantic_compatibility=SemanticEquivalence.EXACT_EQUIVALENT,
    )
    assert degraded.health_status is HealthStatus.DATA_BLOCKED


# ---------------------------------------------------------------------------
# I19 — adversarial, property and determinism controls
# ---------------------------------------------------------------------------

FORBIDDEN_MODULES = frozenset(
    {
        "socket",
        "ssl",
        "http",
        "urllib",
        "urllib3",
        "requests",
        "httpx",
        "aiohttp",
        "ftplib",
        "smtplib",
        "telnetlib",
        "websockets",
    }
)


def test_no_quality_module_imports_a_network_client() -> None:
    """A network import in the quality package would make every fixture a claim."""
    import ast

    package = Path(__file__).resolve().parents[4] / "src" / "crypto_sensor_fabric" / "quality"
    offenders: list[str] = []
    for module in sorted(package.glob("*.py")):
        tree = ast.parse(module.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module.split(".")[0]]
            for name in names:
                if name in FORBIDDEN_MODULES:
                    offenders.append(f"{module.name}: {name}")
    assert offenders == []


def test_independent_count_cannot_exceed_eligible_count(build) -> None:
    from crypto_sensor_fabric.quality.models import QuorumResult

    with pytest.raises(ValueError):
        QuorumResult(
            scope=build.scope(),
            versions=build.versions(),
            policy_id="q-liq-u0-strict",
            raw_source_count=3,
            eligible_source_count=2,
            independent_source_count=3,
            first_party_count=2,
            third_party_count=0,
            community_count=0,
            venue_count=2,
            redundancy_class=RedundancyClass.R3_THREE_PLUS_INDEPENDENT,
            quorum_met=True,
        )


def test_a_sensor_cannot_report_more_independent_sources_than_it_has(build) -> None:
    from crypto_sensor_fabric.quality.models import CanonicalSensorHealthSnapshot

    with pytest.raises(ValueError):
        CanonicalSensorHealthSnapshot(
            scope=build.scope(),
            versions=build.versions(),
            as_of=build.ts(5),
            source_count_raw=2,
            source_count_eligible=2,
            source_count_independent=3,
            venue_count=2,
            semantic_compatibility_state=SemanticEquivalence.EXACT_EQUIVALENT,
            redundancy_class=RedundancyClass.R3_THREE_PLUS_INDEPENDENT,
            operating_mode=OperatingMode.FULL,
            quality_status=QualityStatus.HIGH,
            health_status=HealthStatus.HEALTHY,
        )


def test_a_downgraded_route_cannot_be_called_full(build) -> None:
    from crypto_sensor_fabric.quality.models import RoutingDecision
    from crypto_sensor_fabric.quality.enums import ScopeClaim

    with pytest.raises(ValueError):
        RoutingDecision(
            scope=build.scope(),
            versions=build.versions(),
            route_id="r-liq-u0-hist",
            requested_granularity=Granularity.G1M,
            available_granularity=Granularity.G5M,
            granularity_downgrade_used=True,
            mode=OperatingMode.FULL,
            claim=ScopeClaim.VENUE_LOCAL_VALID,
        )


def test_every_pipeline_stage_is_byte_deterministic(build) -> None:
    bundle = load_policy_bundle(CONFIG_DIR)
    scope = build.scope()
    versions = bundle.versions(
        t1_generation="gen-synth-1", quorum_policy_id="q-liq-u0-strict"
    )
    candidates = (
        _candidate("KRAKEN_LIQ", "KRAKEN_FUTURES", "KRAKEN_FUTURES", "kraken"),
        _candidate("GATE_LIQ", "GATE_FUTURES", "GATE_FUTURES", "gate"),
    )

    def _run():
        quorum = evaluate_quorum(
            bundle.quorum_policy("q-liq-u0-strict"),
            candidates,
            scope=scope,
            versions=versions,
        )
        quality = evaluate_quality(
            QualityInputs(
                t1_quality=build.t1_quality(),
                semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
                free_only_state=FreeOnlyState.PASS,
                revision_state=RevisionState.STABLE,
                freshness=FreshnessState.FRESH,
                coverage=build.coverage(),
                independence_units=2,
                redundancy_class=RedundancyClass.R2_TWO_INDEPENDENT,
                agreement=DisagreementClass.LOW_EXPECTED,
            ),
            scope=scope,
            versions=versions,
            policy=bundle.quality,
        )
        mode = decide_operating_mode(
            scope=scope,
            versions=versions,
            quality=quality,
            quorum=quorum,
            coverage=build.coverage(),
            permissions=ContinuationPermissions(),
        )
        return quorum, quality, mode

    first = _run()
    second = _run()
    for left, right in zip(first, second):
        assert canonical_decision_bytes(left) == canonical_decision_bytes(right)


# ---------------------------------------------------------------------------
# SENSOR-B6-I16-FINAL-ELIGIBILITY-CLOSURE-R5
# I16-06b (strict eligibility boundary) and I16-03e / I16-03f / I16-04b
# ---------------------------------------------------------------------------

#: The five quality dimensions that are hard gates for a strict replay row.
_GATE_AXES = (
    "source_integrity_quality",
    "time_quality",
    "identity_quality",
    "semantic_quality",
    "replay_quality",
)

#: The reason that must name each failed axis.
_GATE_REASON = {
    "source_integrity_quality": DecisionReason.INTEGRITY_FAILED,
    "time_quality": DecisionReason.TIME_ALIGNMENT_FAILED,
    "identity_quality": DecisionReason.IDENTITY_UNRESOLVED,
    "semantic_quality": DecisionReason.SEMANTIC_INCOMPATIBLE,
    "replay_quality": DecisionReason.REPLAY_NOT_ELIGIBLE,
}

_PASS_STATES = (QualityDimensionState.VERIFIED, QualityDimensionState.ACCEPTABLE_WITH_FLAGS)


def _axis_row(build, axis: str, state: QualityDimensionState, *, record_id: str):
    return build.t1_envelope(
        record_id=record_id, quality_overrides={axis: state}
    )


@pytest.mark.parametrize("state", list(QualityDimensionState))
@pytest.mark.parametrize("axis", _GATE_AXES)
def test_a_hard_gate_axis_decides_strict_replay_eligibility(
    build, tmp_path, axis: str, state: QualityDimensionState
) -> None:
    """I16-06b: every applicable axis, every declared state, one execution each.

    POSITIVE: VERIFIED and ACCEPTABLE_WITH_FLAGS keep a strict claim.
    NEGATIVE: QUARANTINED and BLOCKED fail the gate and block the row.
    NEGATIVE: PARTIAL and UNKNOWN are unevaluated and are never read as PASS.
    """
    record_id = f"t1r-{axis.replace('_quality', '')}-{state.value.lower()}"
    record = _axis_row(build, axis, state, record_id=record_id)
    writer, _ = _publish(build, tmp_path, (record,))
    assessment = _pass(build, writer, _batch_rows(build, (record,))).assessments[0]

    expected_eligible = state in _PASS_STATES
    assert assessment.replay_eligible is expected_eligible, (axis, state)
    assert assessment.data_blocked is (not expected_eligible), (axis, state)
    reasons = {reason.value for reason in assessment.reasons}

    if state in (QualityDimensionState.BLOCKED, QualityDimensionState.QUARANTINED):
        assert _GATE_REASON[axis].value in reasons, (axis, state)
        assert "REPLAY_NOT_ELIGIBLE" in reasons
    if state in (QualityDimensionState.PARTIAL, QualityDimensionState.UNKNOWN):
        assert "HARD_GATE_NOT_EVALUATED" in reasons, (axis, state)
        assert "REPLAY_NOT_ELIGIBLE" in reasons
    if expected_eligible:
        assert "HARD_GATE_NOT_EVALUATED" not in reasons
        assert "REPLAY_NOT_ELIGIBLE" not in reasons


def test_eligibility_agrees_with_the_shared_hard_gate_classifier(build, tmp_path) -> None:
    """The pass has no second, permissive reading of the declared states.

    Every axis is classified by ``scoring.hard_gate_outcome``; the eligibility
    boundary consumes that outcome, so a state cannot be a hard-gate PASS and
    still be refused, or fail the gate and still be replay-eligible.
    """
    from crypto_sensor_fabric.quality.scoring import hard_gate_outcome

    records = []
    for axis in _GATE_AXES:
        for state in QualityDimensionState:
            if state in _PASS_STATES:
                continue  # the positive path is controlled below and above
            records.append(
                _axis_row(
                    build,
                    axis,
                    state,
                    record_id=f"t1r-x-{axis.replace('_quality', '')}-{state.value.lower()}",
                )
            )
    writer, _ = _publish(build, tmp_path, records)
    result = _pass(build, writer, _batch_rows(build, records))
    assert result.replay_eligible_count == 0
    for assessment in result.assessments:
        assert assessment.data_blocked is True, assessment.t1_record_id
    for axis in _GATE_AXES:
        for state in _PASS_STATES:
            # The classifier agrees with the pass about what may pass.
            assert hard_gate_outcome(state).value == "PASS"


def test_a_replay_ineligible_row_keeps_its_descriptive_health(build, tmp_path) -> None:
    """Strict use is prohibited; the DESCRIPTIVE record does not disappear."""
    record = _axis_row(
        build,
        "source_integrity_quality",
        QualityDimensionState.QUARANTINED,
        record_id="t1r-descriptive",
    )
    writer, _ = _publish(build, tmp_path, (record,))
    result = _pass(build, writer, _batch_rows(build, (record,)))
    assessment = result.assessments[0]
    assert assessment.replay_eligible is False
    assert assessment.data_blocked is True
    # The observation is still described: identity, window-level state and the
    # descriptive health status all survive the strict refusal.
    assert assessment.t1_record_id == "t1r-descriptive"
    assert assessment.quality_status is HealthStatus.INTEGRITY_FAILURE
    assert assessment.missingness is not None
    assert result.row_count == 1


def test_an_explicit_observation_quarantine_blocks_strict_replay(build, tmp_path) -> None:
    record = _record(build, record_id="t1r-quarantined")
    writer, _ = _publish(build, tmp_path, (record,))
    expectation = _expectation(build)
    row = BatchRow(
        record=record,
        expectation=expectation,
        freshness=_fresh(build, expectation),
        quarantined=True,
    )
    result = _pass(build, writer, (row,))
    assessment = result.assessments[0]
    assert assessment.replay_eligible is False
    assert assessment.data_blocked is True
    assert DecisionReason.QUARANTINED in assessment.reasons
    assert assessment.quality_status is HealthStatus.INTEGRITY_FAILURE


def test_stale_evidence_blocks_strict_replay(build, tmp_path) -> None:
    record = _record(build, record_id="t1r-stale-evidence")
    writer, _ = _publish(build, tmp_path, (record,))
    assessment = _pass(
        build, writer, _batch_rows(build, (record,), as_of_minutes=60)
    ).assessments[0]
    assert assessment.replay_eligible is False
    assert assessment.data_blocked is True
    assert any(reason.value == "FRESHNESS_LATE" for reason in assessment.reasons)


def test_a_source_mutation_blocks_strict_replay(build, tmp_path) -> None:
    record = _record(
        build, record_id="t1r-mutated", revision_state=RevisionState.SOURCE_MUTATION
    )
    writer, _ = _publish(build, tmp_path, (record,))
    assessment = _pass(build, writer, _batch_rows(build, (record,))).assessments[0]
    assert assessment.replay_eligible is False
    assert assessment.data_blocked is True
    assert assessment.quality_status is HealthStatus.REVISION_CONFLICT


# ---------------------------------------------------------------------------
# I16-03e -- content-bound membership (a record id is not economic integrity)
# ---------------------------------------------------------------------------


def _content_mutations(record):
    """Five same-ID mutations: quantity, economic field, quality, revision, lineage."""
    quantity = record.native_values[0]
    return {
        "altered_quantity": record.model_copy(
            update={
                "native_values": (
                    quantity.model_copy(update={"native_value": quantity.native_value + 1}),
                )
            }
        ),
        "altered_economic_value": record.model_copy(
            update={
                "native_values": (
                    quantity.model_copy(update={"native_field_name": "native_notional"}),
                )
            }
        ),
        "altered_quality": record.model_copy(
            update={
                "quality": record.quality.model_copy(
                    update={"semantic_quality": QualityDimensionState.ACCEPTABLE_WITH_FLAGS}
                )
            }
        ),
        "altered_revision": record.model_copy(
            update={"source_revision_id": f"{record.t1_record_id}-rev-2"}
        ),
        "altered_lineage": record.model_copy(
            update={
                "lineage": record.lineage.model_copy(
                    update={"acquisition_refs": ("acq-altered",)}
                )
            }
        ),
    }


@pytest.mark.parametrize(
    "mutation",
    [
        "altered_quantity",
        "altered_economic_value",
        "altered_quality",
        "altered_revision",
        "altered_lineage",
    ],
)
def test_a_member_with_altered_content_cannot_inherit_verification(
    build, tmp_path, mutation: str
) -> None:
    record = _record(build, record_id="t1r-member")
    writer, _ = _publish(build, tmp_path, (record,))
    tampered = _content_mutations(record)[mutation]
    expectation = _expectation(build)
    row = BatchRow(
        record=tampered,
        expectation=expectation,
        freshness=_fresh(build, expectation),
    )
    with pytest.raises(ValueError, match="verified content"):
        _pass(build, writer, (row,))


def test_the_original_verified_member_still_passes(build, tmp_path) -> None:
    """POSITIVE control beside the five mutation refusals."""
    record = _record(build, record_id="t1r-member")
    writer, _ = _publish(build, tmp_path, (record,))
    result = _pass(build, writer, _batch_rows(build, (record,)))
    assert result.assessments[0].replay_eligible is True
    assert result.assessments[0].data_blocked is False


def test_a_row_outside_the_published_generation_is_refused(build, tmp_path) -> None:
    record = _record(build, record_id="t1r-member")
    writer, _ = _publish(build, tmp_path, (record,))
    foreign = _record(build, record_id="t1r-foreign")
    with pytest.raises(ValueError, match="not members of generation"):
        _pass(build, writer, _batch_rows(build, (foreign,)))


def test_a_mixed_generation_batch_is_refused(build, tmp_path) -> None:
    record = _record(build, record_id="t1r-member")
    writer, _ = _publish(build, tmp_path, (record,))
    foreign = _record(build, record_id="t1r-foreign")
    with pytest.raises(ValueError, match="not members of generation"):
        _pass(build, writer, _batch_rows(build, (record, foreign)))


def test_a_decision_context_naming_another_generation_is_refused(
    build, tmp_path
) -> None:
    record = _record(build, record_id="t1r-member")
    writer, _ = _publish(build, tmp_path, (record,))
    with pytest.raises(ValueError, match="bound to generation"):
        _pass(
            build,
            writer,
            _batch_rows(build, (record,)),
            versions=build.versions().model_copy(
                update={"t1_generation": "gen-foreign-9"}
            ),
        )


# ---------------------------------------------------------------------------
# I16-03f / I16-04b -- no caller-supplied verification state of any kind
# ---------------------------------------------------------------------------


def test_the_pass_accepts_no_caller_supplied_verification_state() -> None:
    """The forged-binding surface is gone, not replaced by another boolean."""
    import inspect

    from crypto_sensor_fabric.quality import observation_health as module

    parameters = set(inspect.signature(module.run_batch_quality_pass).parameters)
    assert "binding" not in parameters
    assert not {
        "verified_by_writer",
        "admitted",
        "verified",
        "generation_digest_verified",
        "verification_state",
    } & parameters
    assert not hasattr(module, "BatchGenerationBinding")
    assert not hasattr(module, "bind_verified_generation")


@pytest.mark.parametrize("state", ["UNVERIFIED", "NOT_VERIFIED", "verified"])
def test_a_bare_verification_string_is_not_a_verified_generation(
    build, tmp_path, state: str
) -> None:
    """I16-03f: 'UNVERIFIED' contains 'VERIFIED' and is still not VERIFIED."""
    from types import SimpleNamespace

    record = _record(build, record_id="t1r-string-state")
    writer, _ = _publish(build, tmp_path, (record,))

    class _StringStateReader:
        store = writer.store

        def verify(self, generation_id: str):
            return SimpleNamespace(state=state, content_digest="a" * 64)

        def read(self, generation_id: str):  # pragma: no cover - never reached
            raise AssertionError("an unverified generation must not be read")

    result = _pass(build, _StringStateReader(), _batch_rows(build, (record,)))
    assert result.replay_eligible_count == 0
    assert result.assessments[0].data_blocked is True
    assert result.reason_codes[0].value == "T1_GENERATION_UNVERIFIED"


def test_a_generation_whose_record_no_longer_rederives_is_not_verified(
    build, tmp_path
) -> None:
    """The measurement is over stored bytes, so a tampered record is caught."""
    import json as json_module

    record = _record(build, record_id="t1r-tampered-generation")
    writer, _ = _publish(build, tmp_path, (record,))
    path = writer.record_path(GENERATION)
    payload = json_module.loads(path.read_text(encoding="utf-8"))
    payload["row_count"] = payload["row_count"] + 1
    path.write_text(
        json_module.dumps(payload, sort_keys=True, separators=(",", ":")),
        encoding="utf-8",
    )
    result = _pass(build, writer, _batch_rows(build, (record,)))
    assert result.replay_eligible_count == 0
    assert result.assessments[0].data_blocked is True
    assert result.reason_codes[0].value == "T1_GENERATION_UNVERIFIED"


def test_a_synthetic_generation_cannot_authorize_real_observations(
    build, tmp_path
) -> None:
    from crypto_sensor_fabric.quality.observation_health import (
        ADMITTED_GENERATION_DIGESTS,
        BatchAuthority,
    )

    assert ADMITTED_GENERATION_DIGESTS == frozenset()
    record = _record(build, record_id="t1r-authority")
    writer, _ = _publish(build, tmp_path, (record,))
    result = _pass(build, writer, _batch_rows(build, (record,)))
    assert result.real_observation_authority is False
    assert result.synthetic_generation is True
    with pytest.raises(ValueError, match="operator-admitted"):
        _pass(
            build,
            writer,
            _batch_rows(build, (record,)),
            authority=BatchAuthority.OPERATOR_ADMITTED,
        )

# ---------------------------------------------------------------------------
# SENSOR-B6-FINAL-HEALTH-CLOSURE-B7-PREPARATION-R1 -- I16-06b/health
# ---------------------------------------------------------------------------

#: The status a failed hard gate must reach on the batch surface, per axis.
_BATCH_HEALTH_FAILURE = {
    "source_integrity_quality": HealthStatus.INTEGRITY_FAILURE,
    "semantic_quality": HealthStatus.SEMANTIC_REVIEW_REQUIRED,
    "time_quality": HealthStatus.DATA_BLOCKED,
    "identity_quality": HealthStatus.DATA_BLOCKED,
    "replay_quality": HealthStatus.DATA_BLOCKED,
}


@pytest.mark.parametrize("state", list(QualityDimensionState))
@pytest.mark.parametrize("axis", _GATE_AXES)
def test_the_batch_health_surface_carries_every_hard_axis(
    build, tmp_path, axis: str, state: QualityDimensionState
) -> None:
    """I16-06b/health: the row a consumer reads does not contradict the gates.

    One published generation member per axis and declared state.  A non-passing
    axis must change ``quality_status``; the three failure diagnoses stay
    distinct, and the two passing states keep their descriptive answers.
    """
    record = _axis_row(
        build,
        axis,
        state,
        record_id=f"t1r-health-{axis.replace('_quality', '')}-{state.value.lower()}",
    )
    writer, _ = _publish(build, tmp_path, (record,))
    assessment = _pass(build, writer, _batch_rows(build, (record,))).assessments[0]

    if state in (QualityDimensionState.BLOCKED, QualityDimensionState.QUARANTINED):
        expected = _BATCH_HEALTH_FAILURE[axis]
    elif state is QualityDimensionState.PARTIAL:
        expected = HealthStatus.PARTIAL
    elif state is QualityDimensionState.UNKNOWN:
        expected = HealthStatus.UNVERIFIED
    elif state is QualityDimensionState.ACCEPTABLE_WITH_FLAGS:
        expected = HealthStatus.DEGRADED
    else:
        expected = HealthStatus.HEALTHY
    assert assessment.quality_status is expected, (axis, state)

    # The descriptive status never grants strict use: eligibility is its own
    # field, and the two agree about what passed.
    if state not in _PASS_STATES:
        assert assessment.replay_eligible is False
        assert assessment.data_blocked is True
        assert assessment.quality_status is not HealthStatus.HEALTHY
