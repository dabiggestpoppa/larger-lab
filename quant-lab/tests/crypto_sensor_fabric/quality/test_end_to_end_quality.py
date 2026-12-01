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
)
from crypto_sensor_fabric.quality.enums import (
    AlignmentState,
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
    BatchGenerationBinding,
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


def _row(build, *, record_id: str = "t1r-1", **record_overrides: object):
    record = build.t1_envelope(record_id=record_id, **record_overrides)
    expectation = _expectation(build, provider_id=record.provider)
    return BatchRow(record=record, expectation=expectation, freshness=_fresh(build, expectation))


def _binding(*record_ids: str, synthetic: bool = True, verified: bool = True):
    """A batch binding, optionally NOT writer-verified, for the repair controls."""
    return BatchGenerationBinding(
        generation_id="gen-synth-1",
        content_digest="a" * 64,
        record_ids=tuple(record_ids),
        synthetic=synthetic,
        verified_by_writer=verified,
    )


def test_a_clean_admitted_batch_is_not_blocked(build) -> None:
    result = run_batch_quality_pass(
        (_row(build), _row(build, record_id="t1r-2", provider="GATE_FUTURES", venue="GATE_FUTURES")),
        scope=build.scope(),
        versions=build.versions(),
        binding=_binding("t1r-1", "t1r-2"),
    )
    assert result.data_blocked is False
    assert result.blocked_row_count == 0
    assert result.replay_eligible_count == 2
    assert result.synthetic_generation is True


def test_an_unverified_binding_produces_data_blocked(build) -> None:
    # B6 R2: there is no caller admission flag any more.  A binding that did not
    # come from a verified generation blocks every row.
    result = run_batch_quality_pass(
        (_row(build),),
        scope=build.scope(),
        versions=build.versions(),
        binding=_binding("t1r-1", verified=False),
    )
    assert result.data_blocked is True
    assert result.replay_eligible_count == 0
    assert result.reason_codes[0].value == "T1_GENERATION_UNVERIFIED"
    assert any(
        reason.value == "T1_GENERATION_UNVERIFIED" for reason in result.assessments[0].reasons
    )


def test_a_blocked_row_is_reported_not_dropped(build) -> None:
    blocked_status, blocked_reason = next(iter(BLOCKED_STATUS_MISSINGNESS_REASON.items()))
    result = run_batch_quality_pass(
        (
            _row(build),
            _row(
                build,
                record_id="t1r-2",
                status=blocked_status,
                missingness=blocked_reason,
            ),
        ),
        scope=build.scope(),
        versions=build.versions(),
        binding=_binding("t1r-1", "t1r-2"),
    )
    assert result.row_count == 2
    assert result.blocked_row_count == 1
    assert result.data_blocked is True
    assert {row.t1_record_id for row in result.assessments} == {"t1r-1", "t1r-2"}


def test_a_stale_row_is_not_replay_eligible(build) -> None:
    record = build.t1_envelope(record_id="t1r-stale")
    expectation = _expectation(build)
    row = BatchRow(
        record=record,
        expectation=expectation,
        freshness=_fresh(build, expectation, as_of_minutes=60),
    )
    result = run_batch_quality_pass(
        (row,),
        scope=build.scope(),
        versions=build.versions(),
        binding=_binding("t1r-stale"),
    )
    assessment = result.assessments[0]
    assert assessment.replay_eligible is False
    assert any(reason.value == "REPLAY_NOT_ELIGIBLE" for reason in assessment.reasons)


def test_a_revision_mutation_is_not_replay_eligible(build) -> None:
    result = run_batch_quality_pass(
        (_row(build, revision_state=RevisionState.SOURCE_MUTATION),),
        scope=build.scope(),
        versions=build.versions(),
        binding=_binding("t1r-1"),
    )
    assert result.assessments[0].replay_eligible is False
    # B6: a strict historical replay-ineligible row is DATA_BLOCKED, not a
    # quietly excluded row.
    assert result.assessments[0].data_blocked is True
    assert any(
        reason.value == "REPLAY_NOT_ELIGIBLE" for reason in result.assessments[0].reasons
    )


def test_the_batch_pass_is_byte_deterministic(build) -> None:
    rows = (_row(build), _row(build, record_id="t1r-2", provider="GATE_FUTURES", venue="GATE_FUTURES"))
    first = run_batch_quality_pass(
        rows, scope=build.scope(), versions=build.versions(), binding=_binding("t1r-1", "t1r-2")
    )
    second = run_batch_quality_pass(
        rows, scope=build.scope(), versions=build.versions(), binding=_binding("t1r-1", "t1r-2")
    )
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


def test_the_whole_quality_plane_runs_with_networking_disabled(build, monkeypatch) -> None:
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

    result = run_batch_quality_pass(
        (_row(build),),
        scope=build.scope(),
        versions=build.versions(),
        binding=_binding("t1r-1"),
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
# B6 R1/R2 controls -- generation binding replaces caller admission
# ---------------------------------------------------------------------------


def test_a_foreign_generation_id_is_refused(build) -> None:
    with pytest.raises(ValueError, match="bound to generation"):
        run_batch_quality_pass(
            (_row(build),),
            scope=build.scope(),
            versions=build.versions().model_copy(
                update={"t1_generation": "gen-foreign-9"}
            ),
            binding=_binding("t1r-1"),
        )


def test_a_row_outside_the_bound_generation_is_refused(build) -> None:
    with pytest.raises(ValueError, match="not members of generation"):
        run_batch_quality_pass(
            (_row(build, record_id="t1r-x"),),
            scope=build.scope(),
            versions=build.versions(),
            binding=_binding("t1r-1"),
        )


def test_a_synthetic_pass_cannot_authorize_real_observations(build) -> None:
    from crypto_sensor_fabric.quality.observation_health import BatchAuthority

    result = run_batch_quality_pass(
        (_row(build),),
        scope=build.scope(),
        versions=build.versions(),
        binding=_binding("t1r-1"),
    )
    assert result.real_observation_authority is False
    assert result.synthetic_generation is True
    with pytest.raises(ValueError, match="operator-admitted"):
        run_batch_quality_pass(
            (_row(build),),
            scope=build.scope(),
            versions=build.versions(),
            binding=_binding("t1r-1", synthetic=False),
            authority=BatchAuthority.OPERATOR_ADMITTED,
        )
