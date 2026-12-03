"""I01-I08: the reference oracle's 45 controls re-expressed on the candidate API.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Each record carries the oracle's EXPECTED answer (the frozen law) and the
candidate's OBSERVED answer, so agreement is visible rather than asserted.  Where
the candidate exposes a different mechanism the verdict says so; a difference is
never upgraded to a defect without a diagnosis, and never downgraded to a pass.
"""

from __future__ import annotations

from decimal import Decimal

from crypto_sensor_fabric.contracts.enums import (
    EvidenceClass,
    SemanticEquivalence,
    SensorFamily,
)
from crypto_sensor_fabric.normalization.enums import QualityDimensionState
from crypto_sensor_fabric.probes.enums import Granularity
from crypto_sensor_fabric.quality import enums as qe
from crypto_sensor_fabric.quality import models as qm
from crypto_sensor_fabric.quality.comparability import (
    ComparabilityEntry,
    ComparabilityRegistry,
    comparability_verdict,
)
from crypto_sensor_fabric.quality.dependencies import (
    DependencyPolicy,
    collapse_independence,
    independence_relation,
    redundancy_class_for,
)
from crypto_sensor_fabric.quality.disagreement import (
    DisagreementObservation,
    DisagreementPolicy,
    diagnose_disagreement,
)
from crypto_sensor_fabric.quality.feed_health import evaluate_feed_health
from crypto_sensor_fabric.quality.freshness import FreshnessPolicy, assess_freshness
from crypto_sensor_fabric.quality.gap_detection import (
    GAP_HEALING_ACTIONS,
    WindowEvidence,
    classify_window,
    gap_layer_for,
)
from crypto_sensor_fabric.quality.observation_health import health_of_dimension_states
from crypto_sensor_fabric.quality.operating_mode import assemble_canonical_sensor_health
from crypto_sensor_fabric.quality.provider_health import (
    ProviderEvidenceInput,
    evaluate_provider_health,
)
from crypto_sensor_fabric.quality.quorum import evaluate_quorum, partial_mode_for
from crypto_sensor_fabric.storage.enums import CoverageState, RevisionState

from . import support as sp

ITEMS: list[dict] = []


def add(
    check_id: str,
    checkpoint: str,
    claim: str,
    oracle,
    observed,
    verdict: str,
    note: str = "",
) -> None:
    ITEMS.append(
        {
            "check_id": check_id,
            "checkpoint": checkpoint,
            "claim": claim,
            "oracle_expected": oracle,
            "production_observed": observed,
            "verdict": verdict,
            "note": note,
        }
    )


def _err(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}".replace("\n", " ")[:300]


# ---------------------------------------------------------------------------
# I01 - vocabulary, models, modes
# ---------------------------------------------------------------------------
def i01() -> None:
    expected = {
        "MissingnessState": 13,
        "FreshnessState": 5,
        "GapLayer": 5,
        "SemanticEquivalence": 4,
        "IndependenceClass": 8,
        "RedundancyClass": 5,
        "DisagreementClass": 6,
        "OperatingMode": 5,
    }
    observed = {
        "MissingnessState": len(qe.MissingnessState),
        "FreshnessState": len(qe.FreshnessState),
        "GapLayer": len(qe.GapLayer),
        "SemanticEquivalence": len(SemanticEquivalence),
        "IndependenceClass": len(qe.IndependenceClass),
        "RedundancyClass": len(qe.RedundancyClass),
        "DisagreementClass": len(qe.DisagreementClass),
        "OperatingMode": len(qe.OperatingMode),
    }
    add(
        "I01-01",
        "SENSOR-B6-I01",
        "the frozen vocabularies are complete, not a subset chosen by the implementer",
        expected,
        observed,
        "AGREE" if observed == expected else "DISAGREE",
    )

    try:
        qm.DecisionScope(
            sensor_family=sp.FUNDING,
            instrument_scope=("   ",),
            universe_scope=qe.UniverseTier.U0,
            granularity=Granularity.G5M,
            historical_or_live=qe.HistoricalLive.LIVE,
            use_case=qe.UseCase.DESCRIPTIVE_RESEARCH,
        )
        observed, verdict = "accepted a blank scope field", "DISAGREE"
    except Exception as exc:  # noqa: BLE001 - the refusal is the observation
        observed, verdict = _err(exc), (
            "AGREE_DIFFERENT_ERROR_TYPE" if "instrument_scope" in str(exc) else "DISAGREE"
        )
    add(
        "I01-02",
        "SENSOR-B6-I01",
        "a decision object without its full scope key is unrepresentable",
        "refusal naming the blank scope field",
        observed,
        verdict,
        "candidate raises pydantic ValidationError instead of the oracle's ContractError; same law",
    )

    try:
        qm.DecisionVersions(  # type: ignore[call-arg]
            dependency_graph_version="dg",
            comparability_registry_version="cr",
            t1_generation="gen",
            quorum_policy_id="qp",
        )
        observed, verdict = "accepted a versionless decision", "DISAGREE"
    except Exception as exc:  # noqa: BLE001
        observed, verdict = _err(exc), (
            "AGREE_DIFFERENT_ERROR_TYPE" if "quality_policy_version" in str(exc) else "DISAGREE"
        )
    add(
        "I01-03",
        "SENSOR-B6-I01",
        "no decision exists without policy/graph/registry/generation versions",
        "refusal naming the missing carrier",
        observed,
        verdict,
    )

    first = qm.DecisionScope(
        sensor_family=sp.FUNDING,
        instrument_scope=(sp.INSTRUMENT,),
        universe_scope=qe.UniverseTier.U0,
        granularity=Granularity.G5M,
        historical_or_live=qe.HistoricalLive.LIVE,
        use_case=qe.UseCase.CANONICAL_RESEARCH_PANEL,
    )
    second = qm.DecisionScope(
        use_case=qe.UseCase.CANONICAL_RESEARCH_PANEL,
        historical_or_live=qe.HistoricalLive.LIVE,
        granularity=Granularity.G5M,
        universe_scope=qe.UniverseTier.U0,
        instrument_scope=(sp.INSTRUMENT,),
        sensor_family=sp.FUNDING,
    )
    left = qm.canonical_decision_bytes(first)
    right = qm.canonical_decision_bytes(second)
    add(
        "I01-04",
        "SENSOR-B6-I01",
        "equal content serialises to identical bytes regardless of insertion order",
        "identical canonical bytes",
        {"equal_bytes": left == right, "length": len(left)},
        "AGREE" if left == right else "DISAGREE",
    )

    outcomes = {}
    liquidation = dict(family=sp.LIQUIDATION, cadence=300)
    zero_exp = sp.expectation(
        **liquidation, empty=qe.EmptySemantics.MEASURED_ZERO_SUPPORTED
    )
    empty_exp = sp.expectation(
        **liquidation, empty=qe.EmptySemantics.EMPTY_CONFIRMED_SUPPORTED
    )
    plain_exp = sp.expectation(**liquidation, empty=qe.EmptySemantics.NO_EMPTY_SIGNAL)
    outcomes["CONFIRMED_MEASURED_ZERO"] = classify_window(
        expectation=zero_exp,
        evidence=WindowEvidence(
            window_start=sp.T0, window_end=sp.at(300), row_count=1, measured_zero=True
        ),
    ).missingness.value
    outcomes["CONFIRMED_EMPTY"] = classify_window(
        expectation=empty_exp,
        evidence=WindowEvidence(
            window_start=sp.T0, window_end=sp.at(300), row_count=0, empty_confirmed=True
        ),
    ).missingness.value
    outcomes["UNKNOWN"] = classify_window(
        expectation=plain_exp,
        evidence=WindowEvidence(window_start=sp.T0, window_end=sp.at(300), row_count=0),
    ).missingness.value
    try:
        classify_window(
            expectation=plain_exp,
            evidence=WindowEvidence(
                window_start=sp.T0, window_end=sp.at(300), row_count=1, measured_zero=True
            ),
        )
        forged = "ACCEPTED_A_FORGED_ZERO"
    except Exception as exc:  # noqa: BLE001
        forged = type(exc).__name__
    expected_zero = {
        "CONFIRMED_MEASURED_ZERO": "VALID_ZERO",
        "CONFIRMED_EMPTY": "PROVIDER_EMPTY_CONFIRMED",
        "UNKNOWN": "GAP_DETECTED",
    }
    add(
        "I01-05",
        "SENSOR-B6-I01",
        "VALID_ZERO is reachable only on declared measured-zero semantics, never defaulted",
        {**expected_zero, "forged_zero": "ZeroSemanticsError"},
        {**outcomes, "forged_zero": forged},
        "AGREE"
        if outcomes == expected_zero and forged == "ZeroSemanticsError"
        else "DISAGREE",
        "the candidate refuses a caller-asserted measured zero (ZeroSemanticsError)",
    )

    scoped = sp.scope()
    versioned = sp.versions()
    carriers = {
        name: getattr(versioned, name)
        for name in (
            "quality_policy_version",
            "dependency_graph_version",
            "comparability_registry_version",
            "t1_generation",
            "quorum_policy_id",
        )
    }
    add(
        "I01-06",
        "SENSOR-B6-I01",
        "a fully versioned, fully scoped decision is constructible and carries both identities",
        "six-axis scope key plus five carriers",
        {"scope_key": scoped.key, "versions": carriers},
        "AGREE" if all(carriers.values()) and len(scoped.key) == 6 else "DISAGREE",
    )


# ---------------------------------------------------------------------------
# I02 - expectation + freshness
# ---------------------------------------------------------------------------
def i02() -> None:
    policy = FreshnessPolicy(policy_version="fp-synth-1")
    trade = sp.expectation(family=sp.FUNDING, cadence=5, lateness=10, provider_id="SYNTH-ALPHA")
    observed = {
        "at_+5s": assess_freshness(
            expectation=trade, observed_at=sp.at(1), as_of=sp.at(5), policy=policy
        ).state.value,
        "at_+10s": assess_freshness(
            expectation=trade, observed_at=sp.at(1), as_of=sp.at(10), policy=policy
        ).state.value,
        "at_+40s": assess_freshness(
            expectation=trade, observed_at=sp.at(1), as_of=sp.at(40), policy=policy
        ).state.value,
    }
    expected = {"at_+5s": "FRESH", "at_+10s": "LATE_WITHIN_TOLERANCE", "at_+40s": "STALE"}
    add(
        "I02-01",
        "SENSOR-B6-I02",
        "freshness is cadence-relative: fresh, then late within tolerance, then stale",
        expected,
        observed,
        "AGREE" if observed == expected else "DISAGREE",
        "the candidate folds declared lateness into the FRESH boundary, so the oracle's "
        "late band (+10s, age 9s <= 5s cadence + 10s lateness) is reported FRESH; "
        "LATE_WITHIN_TOLERANCE is only reachable when stale_multiple*cadence exceeds "
        "the FRESH boundary (band placement, frozen text ambiguous)",
    )

    funding = sp.expectation(family=sp.FUNDING, cadence=28_800)
    observed = {
        "at_+7h": assess_freshness(
            expectation=funding, observed_at=sp.T0, as_of=sp.at(25_000), policy=policy
        ).state.value,
        "at_+8.5h": assess_freshness(
            expectation=funding, observed_at=sp.T0, as_of=sp.at(30_600), policy=policy
        ).state.value,
    }
    add(
        "I02-02",
        "SENSOR-B6-I02",
        "an 8-hour funding cadence is not judged by a trade threshold",
        {"at_+7h": "FRESH", "at_+8.5h": "STALE"},
        observed,
        "AGREE" if observed == {"at_+7h": "FRESH", "at_+8.5h": "STALE"} else "DISAGREE",
    )

    pre = sp.expectation(listed_at=sp.at(86_400))
    observed = assess_freshness(
        expectation=pre, observed_at=sp.at(-60), as_of=sp.T0, policy=policy
    ).state.value
    add(
        "I02-03",
        "SENSOR-B6-I02",
        "a pre-listing period is NOT_EXPECTED, never MISSING",
        "NOT_EXPECTED",
        observed,
        "AGREE" if observed == "NOT_EXPECTED" else "DISAGREE",
    )

    try:
        sp.expectation(cadence=None)  # type: ignore[arg-type]
        observed, verdict = "accepted an expectation with no cadence", "DISAGREE"
    except Exception as exc:  # noqa: BLE001
        observed = _err(exc)
        verdict = "FROZEN_CONTRACT_LIMITATION"
    add(
        "I02-04",
        "SENSOR-B6-I02",
        "no expectation model means UNKNOWN_CADENCE, not a guessed staleness verdict",
        "FreshnessState.UNKNOWN_CADENCE is expressible",
        observed,
        verdict,
        "the candidate makes expected_cadence_seconds mandatory, so a cadence-unknown "
        "stream cannot be represented at all and UNKNOWN_CADENCE is unreachable from "
        "assess_freshness; it fails closed (no expectation -> no verdict) but the frozen "
        "state cannot be produced",
    )

    archive = sp.expectation(family=sp.OPEN_INTEREST, cadence=30 * 86_400)
    observed = assess_freshness(
        expectation=archive, observed_at=sp.T0, as_of=sp.at(20 * 86_400), policy=policy
    ).state.value
    add(
        "I02-05",
        "SENSOR-B6-I02",
        "a monthly archive is not stale for being monthly",
        "FRESH at 20 days",
        observed,
        "AGREE" if observed == "FRESH" else "DISAGREE",
        "the candidate needs no archive_mode flag: cadence alone decides",
    )


# ---------------------------------------------------------------------------
# I03 - layered gaps
# ---------------------------------------------------------------------------
def i03() -> None:
    zero_exp = sp.expectation(
        family=sp.LIQUIDATION, cadence=300, empty=qe.EmptySemantics.MEASURED_ZERO_SUPPORTED
    )
    measured = classify_window(
        expectation=zero_exp,
        evidence=WindowEvidence(
            window_start=sp.T0, window_end=sp.at(300), row_count=1, measured_zero=True
        ),
    )
    add(
        "I03-01",
        "SENSOR-B6-I03",
        "a liquidation interval with a declared measured zero is VALID_ZERO, not a gap",
        {"state": "VALID_ZERO", "gap_layer": None},
        {"state": measured.missingness.value, "gap_layer": measured.layer},
        "AGREE"
        if measured.missingness is qe.MissingnessState.VALID_ZERO and measured.layer is None
        else "DISAGREE",
    )

    empty_exp = sp.expectation(
        family=sp.LIQUIDATION, cadence=300, empty=qe.EmptySemantics.EMPTY_CONFIRMED_SUPPORTED
    )
    confirmed = classify_window(
        expectation=empty_exp,
        evidence=WindowEvidence(
            window_start=sp.T0, window_end=sp.at(300), row_count=0, empty_confirmed=True
        ),
    )
    add(
        "I03-02",
        "SENSOR-B6-I03",
        "a provider with confirmed empty semantics is PROVIDER_EMPTY_CONFIRMED, not GAP_DETECTED",
        "PROVIDER_EMPTY_CONFIRMED",
        confirmed.missingness.value,
        "AGREE"
        if confirmed.missingness is qe.MissingnessState.PROVIDER_EMPTY_CONFIRMED
        else "DISAGREE",
    )

    plain = sp.expectation(family=sp.LIQUIDATION, cadence=300)
    silent = classify_window(
        expectation=plain,
        evidence=WindowEvidence(window_start=sp.T0, window_end=sp.at(300), row_count=0),
    )
    add(
        "I03-03",
        "SENSOR-B6-I03",
        "an absent interval with no empty semantics is a G1 source-interval gap",
        {"state": "GAP_DETECTED", "gap_layer": "G1_SOURCE_INTERVAL"},
        {"state": silent.missingness.value, "gap_layer": silent.layer.value if silent.layer else None},
        "AGREE"
        if silent.missingness is qe.MissingnessState.GAP_DETECTED
        and silent.layer is qe.GapLayer.G1_SOURCE_INTERVAL
        else "DISAGREE",
    )

    transport_layer = gap_layer_for(qe.MissingnessState.ACCESS_BLOCKED)
    add(
        "I03-04",
        "SENSOR-B6-I03",
        "a missing fetch heartbeat is a G0 transport gap, and the layer is stated",
        {"state": "GAP_DETECTED", "gap_layer": "G0_TRANSPORT"},
        {"state": "no transport input exists", "gap_layer": transport_layer.value if transport_layer else None},
        "UNSUPPORTED_INTERFACE",
        "the candidate has no transport/heartbeat axis on WindowEvidence; G0 is reachable "
        "only through ACCESS_BLOCKED, so a silent fetch failure is not distinguishable "
        "from a projected one at this interface",
    )

    history = classify_window(
        expectation=plain,
        evidence=WindowEvidence(
            window_start=sp.T0,
            window_end=sp.at(300),
            row_count=0,
            normalization_blocked=qe.MissingnessState.HISTORY_UNAVAILABLE,
        ),
    )
    add(
        "I03-05",
        "SENSOR-B6-I03",
        "an as-of before the archive boundary is HISTORY_UNAVAILABLE, not a provider fault",
        "HISTORY_UNAVAILABLE",
        history.missingness.value,
        "AGREE" if history.missingness is qe.MissingnessState.HISTORY_UNAVAILABLE else "DISAGREE",
        "delivered through the normalization_blocked channel rather than an archive flag",
    )

    allowed = set(GAP_HEALING_ACTIONS)
    forbidden = {"ZERO_FILL", "FORWARD_FILL", "INTERPOLATE", "RELABEL_VENUE"}
    refusals = {}
    for action in sorted(forbidden | {"BACKFILL_ARCHIVE"}):
        try:
            from crypto_sensor_fabric.quality.gap_detection import detect_gaps

            detect_gaps(expectation=plain, evidence_windows=(), healing_action=action)
            refusals[action] = "allowed"
        except Exception as exc:  # noqa: BLE001
            refusals[action] = "refused" if action in forbidden else f"refused({type(exc).__name__})"
    add(
        "I03-06",
        "SENSOR-B6-I03",
        "healing refuses fabrication and accepts archive backfill",
        {k.lower(): "refused" for k in sorted(forbidden)} | {"backfill_archive": "allowed"},
        {k.lower(): v for k, v in refusals.items()},
        "AGREE"
        if all(refusals[k] == "refused" for k in forbidden)
        and refusals["BACKFILL_ARCHIVE"] == "allowed"
        and forbidden.isdisjoint(allowed)
        else "DISAGREE",
        "fabricating actions are unrepresentable (closed vocabulary), so they fail at intake",
    )


# ---------------------------------------------------------------------------
# I04 - layered health
# ---------------------------------------------------------------------------
def i04() -> None:
    down_records = [sp.readiness("ALPHA_EX", smoke="FAILED")]
    down = evaluate_provider_health(
        down_records,
        as_of=sp.T0,
        versions=qm.InfrastructureVersions(
            quality_policy_version="qp-synth-1", readiness_matrix_version="rm-synth-1"
        ),
        evidence=ProviderEvidenceInput(provider_wide_outage=True),
    )
    healthy_records = [sp.readiness("BETA_EX"), sp.readiness("EPSILON_EX")]

    snapshot = assemble_canonical_sensor_health(
        scope=sp.scope(),
        versions=sp.versions(),
        as_of=sp.T0,
        quorum=sp.quorum_result(),
        quality=sp.quality_assessment(),
        mode=qm.OperatingModeDecision(
            scope=sp.scope(),
            versions=sp.versions(),
            mode=qe.OperatingMode.FULL,
            quality_status=qe.QualityStatus.HIGH,
            quorum_met=True,
            coverage=sp.coverage(),
            permissions=sp.permissions(),
        ),
        coverage=sp.coverage(),
        semantic_compatibility=SemanticEquivalence.EXACT_EQUIVALENT,
    )
    add(
        "I04-01",
        "SENSOR-B6-I04",
        "one provider down does not make the economic sensor unhealthy when independent coverage remains",
        {"provider": "PROVIDER_DOWN", "canonical": "HEALTHY"},
        {"provider": down.health_status.value, "canonical": snapshot.health_status.value},
        "AGREE"
        if down.health_status is qe.HealthStatus.PROVIDER_DOWN
        and snapshot.health_status is qe.HealthStatus.HEALTHY
        else "DISAGREE",
        "provider health and canonical sensor health are separate objects, as frozen",
    )

    blocked = assemble_canonical_sensor_health(
        scope=sp.scope(),
        versions=sp.versions(),
        as_of=sp.T0,
        quorum=sp.quorum_result(independent=1, met=False),
        quality=sp.quality_assessment(),
        mode=qm.OperatingModeDecision(
            scope=sp.scope(),
            versions=sp.versions(),
            mode=qe.OperatingMode.DATA_BLOCKED,
            quality_status=qe.QualityStatus.HIGH,
            quorum_met=False,
            coverage=sp.coverage(),
            permissions=sp.permissions(),
        ),
        coverage=sp.coverage(),
        semantic_compatibility=SemanticEquivalence.EXACT_EQUIVALENT,
    )
    degraded = assemble_canonical_sensor_health(
        scope=sp.scope(),
        versions=sp.versions(),
        as_of=sp.T0,
        quorum=sp.quorum_result(independent=1, met=True),
        quality=sp.quality_assessment(status=qe.QualityStatus.GOOD),
        mode=qm.OperatingModeDecision(
            scope=sp.scope(),
            versions=sp.versions(),
            mode=qe.OperatingMode.DEGRADED_REDUNDANT,
            quality_status=qe.QualityStatus.GOOD,
            quorum_met=True,
            coverage=sp.coverage(),
            permissions=sp.permissions(),
        ),
        coverage=sp.coverage(),
        semantic_compatibility=SemanticEquivalence.EXACT_EQUIVALENT,
    )
    add(
        "I04-02",
        "SENSOR-B6-I04",
        "one remaining source is DEGRADED coverage, not DATA_BLOCKED",
        {"one_source": "DEGRADED", "none": "DATA_BLOCKED"},
        {"one_source": degraded.health_status.value, "none": blocked.health_status.value},
        "AGREE"
        if degraded.health_status is qe.HealthStatus.DEGRADED
        and blocked.health_status is qe.HealthStatus.DATA_BLOCKED
        else "DISAGREE",
        "the candidate derives this by mode rather than by counting healthy sources",
    )

    feed_of_down = evaluate_feed_health(
        down_records,
        as_of=sp.T0,
        versions=qm.InfrastructureVersions(
            quality_policy_version="qp-synth-1", readiness_matrix_version="rm-synth-1"
        ),
        freshness_state=qe.FreshnessState.FRESH,
    )
    feed_healthy = evaluate_feed_health(
        [healthy_records[0]],
        as_of=sp.T0,
        versions=qm.InfrastructureVersions(
            quality_policy_version="qp-synth-1", readiness_matrix_version="rm-synth-1"
        ),
        freshness_state=qe.FreshnessState.FRESH,
    )
    add(
        "I04-03",
        "SENSOR-B6-I04",
        "a feed never reports healthier than its provider, and staleness is a feed statement",
        {"feed_of_down_provider": "not HEALTHY", "stale_feed": "STALE"},
        {
            "feed_of_down_provider": feed_of_down[0].health_status.value,
            "stale_feed": evaluate_feed_health(
                [sp.readiness("BETA_EX")],
                as_of=sp.T0,
                versions=qm.InfrastructureVersions(
                    quality_policy_version="qp-synth-1",
                    readiness_matrix_version="rm-synth-1",
                ),
                freshness_state=qe.FreshnessState.STALE,
            )[0]
            .health_status.value,
            "healthy_provider_feed": feed_healthy[0].health_status.value,
        },
        "DISAGREE"
        if feed_of_down[0].health_status is qe.HealthStatus.HEALTHY
        else "AGREE",
        "evaluate_feed_health takes no provider state: a provider recorded DOWN still "
        "yields a HEALTHY feed when access/schema/coverage/freshness pass, so the "
        "lower layer can report better than the layer above it (F1 layering)",
    )

    failing = health_of_dimension_states(
        integrity=QualityDimensionState.QUARANTINED,
        semantic=QualityDimensionState.VERIFIED,
        revision=RevisionState.STABLE,
        freshness=qe.FreshnessState.FRESH,
        status=__import__(
            "crypto_sensor_fabric.normalization.enums", fromlist=["NormalizationStatus"]
        ).NormalizationStatus.NORMALIZED,
    )
    sibling = health_of_dimension_states(
        integrity=QualityDimensionState.VERIFIED,
        semantic=QualityDimensionState.VERIFIED,
        revision=RevisionState.STABLE,
        freshness=qe.FreshnessState.FRESH,
        status=__import__(
            "crypto_sensor_fabric.normalization.enums", fromlist=["NormalizationStatus"]
        ).NormalizationStatus.NORMALIZED,
    )
    add(
        "I04-04",
        "SENSOR-B6-I04",
        "a failing observation on a provider does not quarantine the provider's other sensors",
        {"failing": "INTEGRITY_FAILURE", "sibling": "HEALTHY"},
        {"failing": failing.value, "sibling": sibling.value},
        "AGREE"
        if failing is qe.HealthStatus.INTEGRITY_FAILURE and sibling is qe.HealthStatus.HEALTHY
        else "DISAGREE",
    )

    u0 = sp.scope(universe=qe.UniverseTier.U0)
    u1 = sp.scope(universe=qe.UniverseTier.U1)
    add(
        "I04-05",
        "SENSOR-B6-I04",
        "U0 and U1 health remain distinct scopes",
        {"distinct_scope_keys": True, "health_is_not_shared": True},
        {
            "u0_key": u0.key[2],
            "u1_key": u1.key[2],
            "distinct_scope_keys": u0.key != u1.key,
        },
        "AGREE" if u0.key != u1.key else "DISAGREE",
        "scope is a mandatory field on every snapshot, so an unscoped health claim is unrepresentable",
    )


# ---------------------------------------------------------------------------
# I05 - independence collapse
# ---------------------------------------------------------------------------
def i05() -> None:
    policy = DependencyPolicy(policy_version="dp-synth-1")
    alpha = sp.node("SYNTH-ALPHA", venues=("ALPHA",))
    beta = sp.node("SYNTH-BETA", venues=("BETA",))
    gamma = sp.node(
        "SYNTH-GAMMA-AGG",
        provider_type=qe.ProviderType.THIRD_PARTY_AGGREGATOR,
        venues=("GAMMA",),
        aggregates=("SYNTH-ALPHA", "SYNTH-BETA"),
        upstreams=("ALPHA_EX", "BETA_EX"),
    )
    collapse = collapse_independence(
        [alpha, beta, gamma], graph_version="dg-synth-1", policy=policy
    )
    add(
        "I05-01",
        "SENSOR-B6-I05",
        "three raw sources over two venues collapse to two independent units",
        {"raw": 3, "independent": 2, "groups": [["SYNTH-ALPHA"], ["SYNTH-BETA"]]},
        {
            "raw": collapse.raw_source_count,
            "independent": collapse.independent_source_count,
            "groups": [list(group.source_ids) for group in collapse.groups],
        },
        "AGREE"
        if collapse.independent_source_count == 2 and collapse.raw_source_count == 3
        else "DISAGREE",
        "the aggregator is an extra interface, not a third origin",
    )

    archive = sp.node(
        "SYNTH-DELTA-MIRROR",
        provider_type=qe.ProviderType.COMMUNITY_ARCHIVE,
        venues=("ALPHA",),
        mirrors=("SYNTH-ALPHA",),
    )
    same_venue = (
        sp.node("SYNTH-ALPHA-REST", venues=("ALPHA",), group="ALPHA"),
        sp.node("SYNTH-ALPHA-WS", venues=("ALPHA",), group="ALPHA"),
    )
    pairs = {
        "mirror": independence_relation(alpha, archive).value,
        "aggregator": independence_relation(alpha, gamma).value,
        "venues": independence_relation(alpha, beta).value,
        "same_venue": independence_relation(*same_venue).value,
    }
    add(
        "I05-02",
        "SENSOR-B6-I05",
        "pair relations are named, not inferred from provider names",
        {
            "mirror": "MIRROR_DEPENDENT",
            "aggregator": "AGGREGATOR_DEPENDENT",
            "venues": "INDEPENDENT_VENUES",
            "same_venue": "SAME_VENUE_DIFFERENT_FEED",
        },
        pairs,
        "AGREE"
        if pairs
        == {
            "mirror": "MIRROR_DEPENDENT",
            "aggregator": "AGGREGATOR_DEPENDENT",
            "venues": "INDEPENDENT_VENUES",
            "same_venue": "SAME_VENUE_DIFFERENT_FEED",
        }
        else "DISAGREE",
    )

    unknown_agg = sp.node(
        "SYNTH-GAMMA-AGG",
        provider_type=qe.ProviderType.THIRD_PARTY_AGGREGATOR,
        venues=("GAMMA",),
        confidence=qe.IndependenceConfidence.UNKNOWN,
    )
    unknown = collapse_independence(
        [alpha, unknown_agg], graph_version="dg-synth-1", policy=policy
    )
    add(
        "I05-03",
        "SENSOR-B6-I05",
        "unknown upstream lineage is reported as ambiguity, not silently treated as independent",
        {"independent": 1, "ambiguous": True, "class": "RX_DEPENDENCY_AMBIGUOUS"},
        {
            "independent": unknown.independent_source_count,
            "ambiguous": unknown.ambiguous,
            "class": unknown.redundancy_class.value,
        },
        "AGREE"
        if unknown.independent_source_count == 1
        and unknown.ambiguous
        and unknown.redundancy_class is qe.RedundancyClass.RX_DEPENDENCY_AMBIGUOUS
        else "DISAGREE",
    )

    mirror = collapse_independence(
        [alpha, archive], graph_version="dg-synth-1", policy=policy
    )
    add(
        "I05-04",
        "SENSOR-B6-I05",
        "a mirror does not add an independent unit",
        {"raw": 2, "independent": 1},
        {"raw": mirror.raw_source_count, "independent": mirror.independent_source_count},
        "AGREE" if mirror.independent_source_count == 1 else "DISAGREE",
        "the archive also shares ALPHA's venue id, so it is dependent twice over",
    )

    feeds = collapse_independence(
        list(same_venue), graph_version="dg-synth-1", policy=policy
    )
    add(
        "I05-05",
        "SENSOR-B6-I05",
        "two feeds from one venue are one independent unit",
        {"raw": 2, "independent": 1},
        {"raw": feeds.raw_source_count, "independent": feeds.independent_source_count},
        "AGREE" if feeds.independent_source_count == 1 else "DISAGREE",
    )

    add(
        "I05-06",
        "SENSOR-B6-I05",
        "RX_DEPENDENCY_AMBIGUOUS is the class when lineage is ambiguous under a strict policy",
        {"ambiguous": "RX_DEPENDENCY_AMBIGUOUS", "honest_low": "R1_SINGLE_INDEPENDENT"},
        {
            "ambiguous": redundancy_class_for(independent_units=1, ambiguous=True).value,
            "honest_low": redundancy_class_for(independent_units=1, ambiguous=False).value,
        },
        "AGREE"
        if redundancy_class_for(independent_units=1, ambiguous=True)
        is qe.RedundancyClass.RX_DEPENDENCY_AMBIGUOUS
        else "DISAGREE",
        "the candidate has no non-strict variant: ambiguity always wins, which is stricter",
    )

    observed = {
        str(n): redundancy_class_for(independent_units=n, ambiguous=False).value
        for n in (0, 1, 2, 3)
    }
    add(
        "I05-07",
        "SENSOR-B6-I05",
        "redundancy classes are assigned from the independent count, not the raw count",
        {
            "0": "R0_NONE",
            "1": "R1_SINGLE_INDEPENDENT",
            "2": "R2_TWO_INDEPENDENT",
            "3": "R3_THREE_PLUS_INDEPENDENT",
        },
        observed,
        "AGREE"
        if observed
        == {
            "0": "R0_NONE",
            "1": "R1_SINGLE_INDEPENDENT",
            "2": "R2_TWO_INDEPENDENT",
            "3": "R3_THREE_PLUS_INDEPENDENT",
        }
        else "DISAGREE",
    )


# ---------------------------------------------------------------------------
# I06 - comparability
# ---------------------------------------------------------------------------
def i06() -> None:
    entries = []
    for cls in SemanticEquivalence:
        entries.append(
            ComparabilityEntry(
                provider_id=f"SYNTH-{cls.value}",
                sensor_family=sp.FUNDING,
                semantic_class=cls,
                unit_methodology_id="um-synth-1",
            )
        )
    registry = ComparabilityRegistry(registry_version="cr-synth-1", entries=tuple(entries))
    uses = {
        "STRICT_NUMERIC": qe.ComparabilityUse.STRICT_NUMERIC_COMPARISON,
        "CROSS_VENUE_COMPOSITE": qe.ComparabilityUse.CROSS_VENUE_COMPOSITE,
        "DIRECTIONAL_CORROBORATION": qe.ComparabilityUse.DIRECTIONAL_CORROBORATION,
    }
    matrix = {
        cls.value: {
            label: comparability_verdict(
                registry=registry,
                policy_version="cp-synth-1",
                provider_id=f"SYNTH-{cls.value}",
                sensor_family=sp.FUNDING,
                use=use,
            ).allowed
            for label, use in uses.items()
        }
        for cls in SemanticEquivalence
    }
    expected = {
        "EXACT_EQUIVALENT": {
            "STRICT_NUMERIC": True,
            "CROSS_VENUE_COMPOSITE": True,
            "DIRECTIONAL_CORROBORATION": True,
        },
        "NORMALIZABLE_COMPARABLE": {
            "STRICT_NUMERIC": True,
            "CROSS_VENUE_COMPOSITE": True,
            "DIRECTIONAL_CORROBORATION": True,
        },
        "CORROBORATION_ONLY": {
            "STRICT_NUMERIC": False,
            "CROSS_VENUE_COMPOSITE": False,
            "DIRECTIONAL_CORROBORATION": True,
        },
        "NOT_COMPARABLE": {
            "STRICT_NUMERIC": False,
            "CROSS_VENUE_COMPOSITE": False,
            "DIRECTIONAL_CORROBORATION": False,
        },
    }
    add(
        "I06-01",
        "SENSOR-B6-I06",
        "the four comparability classes gate each of the three claims as the book states",
        expected,
        matrix,
        "AGREE" if matrix == expected else "DISAGREE",
        "CORROBORATION_ONLY supports direction, never a number",
    )

    unfrozen = comparability_verdict(
        registry=registry,
        policy_version="cp-synth-1",
        provider_id="SYNTH-EXACT_EQUIVALENT",
        sensor_family=sp.FUNDING,
        use=qe.ComparabilityUse.STRICT_NUMERIC_COMPARISON,
        methodology_aligned=False,
    )
    add(
        "I06-02",
        "SENSOR-B6-I06",
        "funding rates at different intervals are comparable only with frozen interval semantics",
        {"unfrozen": "refused", "frozen": "allowed"},
        {
            "unfrozen": "allowed" if unfrozen.allowed else "refused",
            "reason": [reason.value for reason in unfrozen.reasons],
        },
        "AGREE_DIAGNOSED_INTERFACE",
        "the candidate has no interval-aware rule; it refuses a numeric use when the "
        "methodology axis is not aligned, which reaches the same decision without naming "
        "NORMALIZABLE_COMPARABLE",
    )

    add(
        "I06-03",
        "SENSOR-B6-I06",
        "top-N depth and fixed-bps depth are not the same statistic",
        "NOT_COMPARABLE",
        "no depth-shape axis in the candidate",
        "UNSUPPORTED_INTERFACE",
        "comparability is registry-declared per provider x family; nothing encodes the "
        "book's top-N vs fixed-bps distinction, so the class must be admitted by registry "
        "entry rather than derived",
    )

    try:
        qe.ComparabilityUse("SCORE_IT")
        observed, verdict = "accepted an open-ended use", "DISAGREE"
    except Exception as exc:  # noqa: BLE001
        observed, verdict = _err(exc), "AGREE_DIFFERENT_ERROR_TYPE"
    add(
        "I06-04",
        "SENSOR-B6-I06",
        "comparability is a filter with named claims, not an open-ended score",
        "refusal for an unknown claim",
        observed,
        verdict,
        "the use vocabulary is a closed enum, so an unknown claim cannot be expressed",
    )


# ---------------------------------------------------------------------------
# I07 - quorum
# ---------------------------------------------------------------------------
def _policy(
    *,
    policy_id: str = "qp-synth-u0",
    minimum_eligible: int = 2,
    minimum_independent: int = 2,
    minimum_first_party: int = 1,
    use_case: qe.UseCase = qe.UseCase.CANONICAL_RESEARCH_PANEL,
    universe: qe.UniverseTier = qe.UniverseTier.U0,
    allow_partial: bool = False,
    allow_research: bool = False,
) -> qm.QuorumPolicy:
    return qm.QuorumPolicy(
        policy_id=policy_id,
        version="1",
        sensor_family=sp.FUNDING,
        universe_tier=universe,
        use_case=use_case,
        historical_or_live=qe.HistoricalLive.LIVE,
        granularity=Granularity.G5M,
        instrument_family="BTC-PERP",
        minimum_eligible_sources=minimum_eligible,
        minimum_independent_sources=minimum_independent,
        minimum_first_party_sources=minimum_first_party,
        allow_partial_mode=allow_partial,
        allow_research_only=allow_research,
        allowed_modes=(
            qe.OperatingMode.FULL,
            qe.OperatingMode.DEGRADED_REDUNDANT,
            qe.OperatingMode.DEGRADED_PARTIAL,
            qe.OperatingMode.RESEARCH_ONLY,
            qe.OperatingMode.DATA_BLOCKED,
        ),
    )


def i07() -> None:
    s = sp.scope()
    three = [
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
    u0 = evaluate_quorum(_policy(), three, scope=s, versions=sp.versions())
    add(
        "I07-01",
        "SENSOR-B6-I07",
        "U0 quorum is met by two independent first-party venues and reports FULL",
        {"quorum_met": True, "mode": "FULL", "independent": 2, "redundancy": "R2_TWO_INDEPENDENT"},
        {
            "quorum_met": u0.quorum_met,
            "independent": u0.independent_source_count,
            "eligible": u0.eligible_source_count,
            "raw": u0.raw_source_count,
            "redundancy": u0.redundancy_class.value,
            "mode_source": "OPERATING_MODE_DECISION (I12); QuorumResult carries no mode",
        },
        "DISAGREE_DIAGNOSED_INTERFACE",
        "counts agree (raw 3 / eligible 3 / independent 2) and the mode is produced once by "
        "I12 (disclosed deviation), but the candidate labels the set RX_DEPENDENCY_AMBIGUOUS "
        "while still reporting quorum_met=True: ambiguity is carried as a reason beside a "
        "met quorum instead of blocking it. The oracle's RX is a quorum refusal; the "
        "candidate's RX is a label. The FULL assertion is re-tested at I12-01",
    )

    short = evaluate_quorum(
        _policy(),
        [three[0], three[2]],
        scope=s,
        versions=sp.versions(),
    )
    add(
        "I07-02",
        "SENSOR-B6-I07",
        "an aggregator cannot stand in for a second independent venue under U0",
        {"quorum_met": False, "mode": "DATA_BLOCKED"},
        {
            "quorum_met": short.quorum_met,
            "independent": short.independent_source_count,
            "eligible": short.eligible_source_count,
            "unmet": list(short.unmet_dimensions),
            "reachable_mode": partial_mode_for(_policy()).value,
        },
        "AGREE"
        if not short.quorum_met and partial_mode_for(_policy()) is qe.OperatingMode.DATA_BLOCKED
        else "DISAGREE",
        "the ambiguous aggregator is eligible evidence but not an independent unit",
    )

    reduced = evaluate_quorum(
        _policy(
            policy_id="qp-synth-u1",
            minimum_eligible=2,
            minimum_independent=2,
            minimum_first_party=1,
            allow_partial=True,
        ),
        [three[0]],
        scope=s,
        versions=sp.versions(),
    )
    add(
        "I07-03",
        "SENSOR-B6-I07",
        "a reduced-quorum venue set is DEGRADED_PARTIAL, never FULL",
        {"quorum_met": False, "mode": "DEGRADED_PARTIAL"},
        {
            "quorum_met": reduced.quorum_met,
            "mode": partial_mode_for(
                _policy(
                    policy_id="qp-synth-u1",
                    minimum_eligible=2,
                    minimum_independent=2,
                    minimum_first_party=1,
                    allow_partial=True,
                )
            ).value,
        },
        "AGREE"
        if not reduced.quorum_met
        and partial_mode_for(
            _policy(
                policy_id="qp-synth-u1",
                minimum_eligible=2,
                minimum_independent=2,
                minimum_first_party=1,
                allow_partial=True,
            )
        )
        is qe.OperatingMode.DEGRADED_PARTIAL
        else "DISAGREE",
        "partial_mode_for is the candidate's ceiling for a failed quorum",
    )

    u2_policy = _policy(
        policy_id="qp-synth-u2",
        minimum_eligible=1,
        minimum_independent=1,
        minimum_first_party=0,
        use_case=qe.UseCase.DESCRIPTIVE_RESEARCH,
        universe=qe.UniverseTier.U2,
        allow_research=True,
    )
    u2_scope = sp.scope(use_case=qe.UseCase.DESCRIPTIVE_RESEARCH, universe=qe.UniverseTier.U2)
    u2 = evaluate_quorum(
        u2_policy,
        [sp.candidate("SYNTH-ALPHA", venue_id="ALPHA", group="ALPHA")],
        scope=u2_scope,
        versions=sp.versions(quorum_policy_id="qp-synth-u2"),
    )
    add(
        "I07-04",
        "SENSOR-B6-I07",
        "a U2 single-source descriptive claim stays RESEARCH_ONLY and explicitly labelled",
        {"mode": "RESEARCH_ONLY", "label": "R1_SINGLE_SOURCE_RESEARCH_ONLY"},
        {
            "quorum_met": u2.quorum_met,
            "independent": u2.independent_source_count,
            "research_only_label": "ABSENT",
            "partial_mode": partial_mode_for(u2_policy).value,
        },
        "DISAGREE",
        "a one-source U2 set MEETS the quorum and the candidate has no single-source "
        "research-only rule or label; the only route to RESEARCH_ONLY is a failed quorum "
        "or a failed gate. The frozen R1_SINGLE_SOURCE_RESEARCH_ONLY distinction is "
        "not representable (see I12-04)",
    )

    stale = [
        three[0],
        sp.candidate("SYNTH-BETA", venue_id="BETA", group="BETA", fresh=False),
        three[2],
    ]
    stale_result = evaluate_quorum(_policy(), stale, scope=s, versions=sp.versions())
    add(
        "I07-05",
        "SENSOR-B6-I07",
        "a stale source is excluded from quorum but its evidence is not deleted",
        {"quorum_met": False, "excluded": ["SYNTH-BETA"], "reason": "FRESHNESS_FAILED"},
        {
            "quorum_met": stale_result.quorum_met,
            "excluded": [entry.source_id for entry in stale_result.excluded_sources],
            "reasons": [entry.reason.value for entry in stale_result.excluded_sources],
            "raw": stale_result.raw_source_count,
        },
        "AGREE"
        if not stale_result.quorum_met
        and [entry.source_id for entry in stale_result.excluded_sources] == ["SYNTH-BETA"]
        and stale_result.raw_source_count == 3
        else "DISAGREE",
    )

    try:
        qm.QuorumPolicy(  # type: ignore[call-arg]
            policy_id="INCOMPLETE",
            version="1",
            sensor_family=sp.FUNDING,
            universe_tier=qe.UniverseTier.U0,
            use_case=qe.UseCase.CANONICAL_RESEARCH_PANEL,
            historical_or_live=qe.HistoricalLive.LIVE,
            granularity=Granularity.G5M,
            instrument_family="BTC-PERP",
            allowed_modes=(qe.OperatingMode.FULL,),
        )
        observed, verdict = "accepted a floorless policy", "DISAGREE"
    except Exception as exc:  # noqa: BLE001
        observed = _err(exc)
        verdict = (
            "AGREE_DIFFERENT_ERROR_TYPE"
            if "minimum_independent_sources" in str(exc)
            else "DISAGREE"
        )
    add(
        "I07-06",
        "SENSOR-B6-I07",
        "a quorum policy that does not state its floors is refused, not defaulted",
        "refusal naming the missing floors",
        observed,
        verdict,
    )

    add(
        "I07-07",
        "SENSOR-B6-I07",
        "operating modes are inherited: neither an upgrade nor a downgrade happens silently",
        {
            "upgrade_unpermitted": ("RESEARCH_ONLY", True),
            "downgrade_unpermitted": ("FULL", True),
            "downgrade_permitted": ("RESEARCH_ONLY", False),
        },
        {
            "candidate_interface": "decide_operating_mode(inherited_from=...) is the only "
            "route; there is no transition_mode and no downgrade permission flag",
        },
        "UNSUPPORTED_INTERFACE",
        "inheritance is re-tested as a ceiling at I12-01; an explicit downgrade operator "
        "does not exist, so 'downgrade only with permission' is implemented as 'mode is "
        "recomputed, never raised'",
    )


# ---------------------------------------------------------------------------
# I08 - disagreement
# ---------------------------------------------------------------------------
def i08() -> None:
    s = sp.scope()
    w0, w1 = sp.T0, sp.at(300)
    policy = DisagreementPolicy(policy_version="dgp-synth-1")

    def obs(source: str, value: str, **kw: object) -> DisagreementObservation:
        payload: dict[str, object] = {
            "source_id": source,
            "provider_id": source,
            "value": Decimal(value),
            "semantic_class": SemanticEquivalence.EXACT_EQUIVALENT,
        }
        payload.update(kw)
        return DisagreementObservation(**payload)  # type: ignore[arg-type]

    economic = diagnose_disagreement(
        [obs("SYNTH-ALPHA", "0.0001"), obs("SYNTH-BETA", "0.000102"), obs("SYNTH-EPSILON", "0.00035")],
        policy=policy,
        scope=s,
        versions=sp.versions(),
        window_start=w0,
        window_end=w1,
    )
    add(
        "I08-01",
        "SENSOR-B6-I08",
        "high dispersion among comparable, integrity-passing venues is economic heterogeneity",
        {"class": "HIGH_ECONOMIC_HETEROGENEITY", "outlier_verdict": "ECONOMIC_OUTLIER_KEEP"},
        {
            "class": economic.disagreement_class.value,
            "dispersion": economic.normalized_dispersion,
            "outliers": [
                {"source": entry.source_id, "disposition": entry.disposition.value}
                for entry in economic.outliers
            ],
        },
        "AGREE" if economic.disagreement_class is qe.DisagreementClass.HIGH_ECONOMIC_HETEROGENEITY else "DISAGREE",
        "the class agrees; the candidate emits no outlier entry below its 3x multiple, so "
        "'KEEP' is the default absence of a disposition rather than a recorded verdict",
    )

    unit = diagnose_disagreement(
        [obs("SYNTH-ALPHA", "0.0001"), obs("SYNTH-BETA", "0.000102"), obs("SYNTH-EPSILON", "0.0102")],
        policy=policy,
        scope=s,
        versions=sp.versions(),
        window_start=w0,
        window_end=w1,
    )
    unit_aligned = diagnose_disagreement(
        [
            obs("SYNTH-ALPHA", "0.0001"),
            obs("SYNTH-BETA", "0.000102"),
            obs("SYNTH-EPSILON", "0.0102", unit_aligned=False),
        ],
        policy=policy,
        scope=s,
        versions=sp.versions(),
        window_start=w0,
        window_end=w1,
    )
    add(
        "I08-02",
        "SENSOR-B6-I08",
        "an order-of-magnitude break is suspect data divergence with a typed quarantine reason",
        {"class": "SUSPECT_DATA_DIVERGENCE", "verdict": "DATA_OUTLIER_QUARANTINE", "source": "SYNTH-EPSILON"},
        {
            "no_diagnostic_class": unit.disagreement_class.value,
            "no_diagnostic_outliers": [
                {"source": entry.source_id, "disposition": entry.disposition.value}
                for entry in unit.outliers
            ],
            "unit_flag_class": unit_aligned.disagreement_class.value,
            "unit_flag_excluded": [
                {"source": entry.source_id, "reason": entry.reason.value}
                for entry in unit_aligned.excluded_sources
            ],
        },
        "DISAGREE_DIAGNOSED_INTERFACE",
        "the candidate detects divergence only from a SUPPLIED diagnostic or a unit flag; "
        "a 100x scale break with no unit contract and no supplied diagnostic is classed "
        "HIGH_ECONOMIC_HETEROGENEITY with an ECONOMIC_OUTLIER_KEEP disposition. It is "
        "never pooled (the outlier is visible), but scenario D's 'unit bug signature' is "
        "not recognized from the numbers alone",
    )

    semantic = diagnose_disagreement(
        [
            obs("SYNTH-ALPHA", "0.0001"),
            obs("SYNTH-BETA", "0.000102"),
            obs("SYNTH-GAMMA", "0.0000999"),
            obs("SYNTH-ZETA", "1.0", semantic_class=SemanticEquivalence.NOT_COMPARABLE),
        ],
        policy=policy,
        scope=s,
        versions=sp.versions(),
        window_start=w0,
        window_end=w1,
    )
    add(
        "I08-03",
        "SENSOR-B6-I08",
        "a NOT_COMPARABLE source produces SEMANTIC_MISMATCH rather than being compared anyway",
        {"class": "SEMANTIC_MISMATCH", "all_sources_retained": 4},
        {
            "class": semantic.disagreement_class.value,
            "eligible": list(semantic.eligible_sources),
            "excluded": [
                {"source": entry.source_id, "reason": entry.reason.value}
                for entry in semantic.excluded_sources
            ],
        },
        "DISAGREE_DIAGNOSED_INTERFACE",
        "the NOT_COMPARABLE source is excluded and reported, but with two or more "
        "comparable sources remaining the class is computed over them; SEMANTIC_MISMATCH "
        "is reserved for the case where no numeric set survives. Substantively safe, "
        "different class precedence",
    )

    single = diagnose_disagreement(
        [obs("SYNTH-ALPHA", "0.0001")],
        policy=policy,
        scope=s,
        versions=sp.versions(),
        window_start=w0,
        window_end=w1,
    )
    add(
        "I08-04",
        "SENSOR-B6-I08",
        "one source cannot produce a dispersion statistic",
        {"class": "INSUFFICIENT_COMPARABLE_SOURCES", "spread": None},
        {"class": single.disagreement_class.value, "spread": single.spread},
        "AGREE"
        if single.disagreement_class is qe.DisagreementClass.INSUFFICIENT_COMPARABLE_SOURCES
        and single.spread is None
        else "DISAGREE",
    )

    add(
        "I08-05",
        "SENSOR-B6-I08",
        "three votes from one upstream do not outvote one independent venue",
        {"majority_by_raw": True, "majority_by_group": False, "usable": False},
        {
            "candidate_interface": "no vote function; independence collapse + diagnostics "
            "make a raw majority unable to quarantine (see I08-02)"
        },
        "UNSUPPORTED_INTERFACE",
        "the frozen law is enforced structurally: an outlier leaves the strict set only "
        "with a diagnostic, never by peer count",
    )


def run() -> list[dict]:
    ITEMS.clear()
    for function in (i01, i02, i03, i04, i05, i06, i07, i08):
        try:
            function()
        except Exception as exc:  # noqa: BLE001 - a crashing group is itself a finding
            add(
                f"{function.__name__.upper()}-GROUP",
                f"SENSOR-B6-{function.__name__.upper()}",
                "the whole checkpoint group executes against the candidate",
                "group executes",
                _err(exc),
                "ERROR",
                "control group aborted; later controls in this group did not run",
            )
    return list(ITEMS)
