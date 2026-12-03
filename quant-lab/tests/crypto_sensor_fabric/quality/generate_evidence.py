"""Regenerate the committed Bloc 6 evidence summaries (I18).

Not a test module: pytest does not collect ``generate_evidence.py``.  It exists so
the committed CSV rows can be reproduced from decisions instead of being typed,
and so ``test_end_to_end_quality`` can prove the committed files match a fresh run.

Usage (from ``quant-lab/``):

    PYTHONPATH=src python tests/crypto_sensor_fabric/quality/generate_evidence.py
"""

from __future__ import annotations

import sys
from decimal import Decimal
import tempfile
from pathlib import Path

QUANT_LAB = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(QUANT_LAB / "src"))
# The test tree has no package markers, so the shared builders are imported as a
# top-level module from their own directory.
sys.path.insert(0, str(QUANT_LAB / "tests" / "crypto_sensor_fabric" / "quality"))

from crypto_sensor_fabric.contracts.enums import (  # noqa: E402
    EvidenceClass,
    SemanticEquivalence,
    SensorFamily,
)
from crypto_sensor_fabric.probes.enums import Granularity  # noqa: E402
from crypto_sensor_fabric.quality.enums import (  # noqa: E402
    AlignmentState,
    DecisionReason,
    DisagreementClass,
    EmptySemantics,
    FreeOnlyState,
    FreshnessState,
    HistoricalLive,
    IndependenceClass,
    MissingnessState,
    OperatingMode,
    RedundancyClass,
    UniverseTier,
)
from crypto_sensor_fabric.quality.disagreement import (  # noqa: E402
    DisagreementObservation,
    DisagreementPolicy,
    diagnose_disagreement,
)
from crypto_sensor_fabric.quality.evidence import (  # noqa: E402
    blocked_window_row,
    degraded_window_row,
    dependency_row,
    disagreement_row,
    failover_row,
    provider_health_row,
    quorum_row,
    sensor_health_row,
    t2_eligibility_row,
    write_evidence_bundle,
)
from crypto_sensor_fabric.quality.failover import plan_failover  # noqa: E402
from crypto_sensor_fabric.quality.freshness import (  # noqa: E402
    FreshnessPolicy,
    assess_freshness,
)
from crypto_sensor_fabric.quality.models import (  # noqa: E402
    ContinuationPermissions,
    InfrastructureVersions,
    ObservationExpectation,
    ObservationRef,
    QuorumPolicy,
    SourceCandidate,
)
from crypto_sensor_fabric.quality.observation_health import (  # noqa: E402
    BatchRow,
    run_batch_quality_pass,
)
from crypto_sensor_fabric.quality.operating_mode import (  # noqa: E402
    assemble_canonical_sensor_health,
    decide_operating_mode,
)
from crypto_sensor_fabric.quality.policy import load_policy_bundle  # noqa: E402
from crypto_sensor_fabric.quality.provider_health import (  # noqa: E402
    live_provider_health_boundary,
)
from crypto_sensor_fabric.quality.quorum import evaluate_quorum  # noqa: E402
from crypto_sensor_fabric.quality.reconciliation import reconcile  # noqa: E402
from crypto_sensor_fabric.quality.scoring import (  # noqa: E402
    QualityInputs,
    evaluate_quality,
)
from crypto_sensor_fabric.storage.enums import RevisionState  # noqa: E402

from conftest import Builders  # noqa: E402

EVIDENCE_DIR = (
    QUANT_LAB
    / "research"
    / "crypto_foundry"
    / "sensor_fabric"
    / "evidence"
    / "bloc_06"
)


def main() -> None:
    build = Builders()
    bundle = load_policy_bundle(QUANT_LAB / "config" / "crypto_sensor_fabric")
    scope = build.scope()
    versions = bundle.versions(
        t1_generation="gen-synth-1", quorum_policy_id="q-liq-u0-strict"
    )

    candidates = (
        SourceCandidate(
            source_id="KRAKEN_LIQ",
            provider_id="KRAKEN_FUTURES",
            venue_id="KRAKEN_FUTURES",
            evidence_class=EvidenceClass.FIRST_PARTY_EXCHANGE,
            semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
            independence_group_id="kraken",
            independence_class=IndependenceClass.INDEPENDENT_VENUES,
        ),
        SourceCandidate(
            source_id="GATE_LIQ",
            provider_id="GATE_FUTURES",
            venue_id="GATE_FUTURES",
            evidence_class=EvidenceClass.FIRST_PARTY_EXCHANGE,
            semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
            independence_group_id="gate",
            independence_class=IndependenceClass.INDEPENDENT_VENUES,
        ),
        SourceCandidate(
            source_id="COINALYZE_LIQ",
            provider_id="COINALYZE",
            venue_id="AGGREGATED_UNKNOWN",
            evidence_class=EvidenceClass.THIRD_PARTY_AGGREGATOR,
            semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
            independence_group_id="coinalyze",
            independence_class=IndependenceClass.AGGREGATOR_DEPENDENT,
        ),
    )

    quorum = evaluate_quorum(
        bundle.quorum_policy("q-liq-u0-strict"),
        candidates,
        scope=scope,
        versions=versions,
    )

    disagreement = diagnose_disagreement(
        (
            DisagreementObservation(
                source_id="KRAKEN_FUNDING",
                provider_id="KRAKEN_FUTURES",
                value=Decimal("0.0001"),
                semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
            ),
            DisagreementObservation(
                source_id="GATE_FUNDING",
                provider_id="GATE_FUTURES",
                value=Decimal("0.000101"),
                semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
            ),
        ),
        policy=DisagreementPolicy(policy_version="dp-1"),
        scope=scope,
        versions=versions,
        window_start=build.ts(0),
        window_end=build.ts(5),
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
    mode = decide_operating_mode(
        scope=scope,
        versions=versions,
        quality=quality,
        quorum=quorum,
        coverage=coverage,
        permissions=ContinuationPermissions(),
    )
    sensor_health = assemble_canonical_sensor_health(
        scope=scope,
        versions=versions,
        as_of=build.ts(5),
        quorum=quorum,
        quality=quality,
        mode=mode,
        coverage=coverage,
        semantic_compatibility=SemanticEquivalence.EXACT_EQUIVALENT,
        eligible_sources=("KRAKEN_LIQ", "GATE_LIQ"),
        independent_groups=("kraken", "gate"),
        agreement=DisagreementClass.LOW_EXPECTED,
        disagreement_score=1.0,
        freshness_score=1.0,
        completeness_score=1.0,
    )
    blocked_mode = decide_operating_mode(
        scope=scope,
        versions=versions,
        quality=quality,
        quorum=None,
        coverage=build.coverage(),
        permissions=ContinuationPermissions(),
    )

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

    provider = live_provider_health_boundary(
        (
            build.readiness_record(),
            build.readiness_record(provider_id="GATE_FUTURES", adapter_id="gate_futures"),
        ),
        as_of=build.ts(5),
        versions=InfrastructureVersions(
            quality_policy_version="qp-1", readiness_matrix_version="rm-1"
        ),
    )

    failover = plan_failover(
        route=bundle.routes.historical[0],
        failed_source="KRAKEN_LIQ",
        candidates=(
            SourceCandidate(
                source_id="GATE_LIQ",
                provider_id="GATE_FUTURES",
                venue_id="GATE_FUTURES",
                evidence_class=EvidenceClass.FIRST_PARTY_EXCHANGE,
                semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
                independence_group_id="gate",
                independence_class=IndependenceClass.INDEPENDENT_VENUES,
            ),
            SourceCandidate(
                source_id="BYBIT_LIQ",
                provider_id="BYBIT_LINEAR",
                venue_id="BYBIT_LINEAR",
                evidence_class=EvidenceClass.FIRST_PARTY_EXCHANGE,
                semantic_class=SemanticEquivalence.EXACT_EQUIVALENT,
                independence_group_id="bybit",
                independence_class=IndependenceClass.INDEPENDENT_VENUES,
            ),
        ),
        mode_before=OperatingMode.FULL,
        scope=scope,
        versions=versions,
        created_at=build.ts(10),
    )

    expectation = ObservationExpectation(
        provider_id="KRAKEN_FUTURES",
        feed_id="kraken_liq",
        sensor_family=SensorFamily.MECHANICAL_LIQUIDATION,
        instrument_id="BTCUSDT",
        expected_cadence_seconds=300,
        allowed_lateness_seconds=30,
        empty_semantics=EmptySemantics.MEASURED_ZERO_SUPPORTED,
        policy_version="qp-1",
    )
    freshness = assess_freshness(
        expectation=expectation,
        observed_at=build.ts(5),
        as_of=build.ts(5),
        policy=FreshnessPolicy(policy_version="fp-1"),
    )
    batch_record = build.t1_envelope(record_id="t1r-1")
    with tempfile.TemporaryDirectory() as generations_root:
        # The pass measures a PUBLISHED generation; this fixture is explicitly
        # synthetic and ``real_observation_authority`` stays False.
        writer, _ = build.publish_generation(generations_root, (batch_record,))
        batch = run_batch_quality_pass(
            (
                BatchRow(
                    record=batch_record,
                    expectation=expectation,
                    freshness=freshness,
                ),
            ),
            scope=scope,
            versions=versions,
            generations=writer,
            generation_id="gen-synth-1",
        )

    tables = {
        "provider_health_summary.csv": [provider_health_row(row) for row in provider],
        "sensor_health_summary.csv": [sensor_health_row(sensor_health)],
        "dependency_graph_summary.csv": [
            dependency_row(
                source_id="KRAKEN_LIQ",
                provider_id="KRAKEN_FUTURES",
                venue_id="KRAKEN_FUTURES",
                independence_group_id="kraken",
            ),
            dependency_row(
                source_id="GATE_LIQ",
                provider_id="GATE_FUTURES",
                venue_id="GATE_FUTURES",
                independence_group_id="gate",
            ),
            dependency_row(
                source_id="COINALYZE_LIQ",
                provider_id="COINALYZE",
                venue_id="AGGREGATED_UNKNOWN",
                independence_group_id="coinalyze",
                depends_on=("KRAKEN_LIQ", "GATE_LIQ"),
                relation=IndependenceClass.AGGREGATOR_DEPENDENT,
            ),
            dependency_row(
                source_id="KRAKEN_LIQ_MIRROR",
                provider_id="ARCHIVE_MIRROR",
                venue_id="KRAKEN_FUTURES",
                independence_group_id="kraken",
                depends_on=("KRAKEN_LIQ",),
                relation=IndependenceClass.MIRROR_DEPENDENT,
            ),
        ],
        "quorum_matrix.csv": [quorum_row(quorum)],
        "disagreement_summary.csv": [disagreement_row(disagreement)],
        "failover_scenarios.csv": [failover_row(failover)],
        "blocked_windows.csv": [
            blocked_window_row(
                scope=scope,
                window_start=build.ts(0),
                window_end=build.ts(5),
                missingness=MissingnessState.OBSERVED,
                reasons=(DecisionReason.EXPECTED_OBSERVATION_PRESENT,),
            ),
        ],
        "degraded_windows.csv": [
            degraded_window_row(
                decision=blocked_mode,
                window_start=build.ts(0),
                window_end=build.ts(5),
            ),
        ],
        "T2_eligibility_summary.csv": [t2_eligibility_row(eligibility)],
    }

    paths = write_evidence_bundle(EVIDENCE_DIR, tables)
    for path in paths:
        print(f"wrote {path}")
    print(f"batch rows assessed: {batch.row_count}")


if __name__ == "__main__":
    main()
