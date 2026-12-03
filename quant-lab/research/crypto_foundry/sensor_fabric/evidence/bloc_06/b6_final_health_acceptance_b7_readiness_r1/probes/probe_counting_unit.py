#!/usr/bin/env python3
"""R6 counting-unit control (mission section 6).

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

The accepted I16 implementation records that duplicate input rows are counted
twice.  This probe MEASURES that at the repaired interface rather than quoting the
producer's note: it publishes one real verified generation, then runs the batch
pass over the same member once and twice.

It then derives the consumer-side counting contract for Bloc 7.  Nothing here
reopens Bloc 6's documented row-count semantics: the pass keeps counting the rows
it was handed.  What changes is the rule a historical consumer must obey, because
``row_count`` is a property of the CALL and not of the market.

  python probe_counting_unit.py --candidate C:/tmp/b6-i16-candidate \
      --label 7d75db25... --out results

Writes ``results/04_counting_unit.json``.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

LABEL = "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT"


def _load_conftest(candidate: Path):
    path = candidate / "quant-lab/tests/crypto_sensor_fabric/normalization/conftest.py"
    spec = importlib.util.spec_from_file_location("b5_norm_conftest_r6", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["b5_norm_conftest_r6"] = module
    spec.loader.exec_module(module)
    return module


def _publish(candidate: Path, root: Path):
    from crypto_sensor_fabric.normalization.enums import (
        IntervalTimeConvention,
        QualityDimensionState,
        TimestampPrecision,
    )
    from crypto_sensor_fabric.normalization.generation import (
        T1GenerationWriter,
        stage_generation,
    )
    from crypto_sensor_fabric.normalization.lineage import assemble_lineage
    from crypto_sensor_fabric.normalization.models import ObservationTimeEnvelope

    conf = _load_conftest(candidate)
    surface = conf.wave2.__wrapped__(root)
    descriptor = surface.generation(generation_id="gen-r6-dupes")
    point = surface.chain.add()
    record = surface.envelope(point, generation=descriptor)
    start = record.time.source_event_at
    record = record.model_copy(
        update={
            "time": ObservationTimeEnvelope(
                interval_start_at=start,
                interval_end_at=start + timedelta(seconds=300),
                interval_time_convention=IntervalTimeConvention.LEFT_CLOSED_RIGHT_OPEN,
                interval_closed=True,
                source_event_at=start,
                observed_at=start,
                market_available_at=start,
                availability_basis=record.time.availability_basis,
                source_precision=TimestampPrecision.SECOND,
            ),
            "quality": record.quality.model_copy(
                update={"replay_quality": QualityDimensionState.VERIFIED}
            ),
        }
    )
    stamped, verdict = assemble_lineage(
        record, generation=descriptor, source=surface.chain.source()
    )
    if stamped is None:
        raise RuntimeError(f"assembly refused the row: {verdict}")
    staged = stage_generation(descriptor=descriptor, records=[stamped])
    writer = T1GenerationWriter(root / "t1-dupes")
    receipt = writer.publish(
        staged, input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")]
    )
    report = writer.verify(receipt.generation_id)
    return SimpleNamespace(
        writer=writer, report=report, row=stamped, generation_id=receipt.generation_id
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    candidate = Path(args.candidate).resolve()
    sys.path.insert(0, str(candidate / "quant-lab/src"))

    from crypto_sensor_fabric.contracts.enums import SensorFamily
    from crypto_sensor_fabric.probes.enums import Granularity
    from crypto_sensor_fabric.quality.enums import (
        EmptySemantics,
        HistoricalLive,
        UniverseTier,
        UseCase,
    )
    from crypto_sensor_fabric.quality.freshness import (
        FreshnessPolicy,
        assess_freshness,
    )
    from crypto_sensor_fabric.quality.models import (
        DecisionScope,
        DecisionVersions,
        ObservationExpectation,
    )
    from crypto_sensor_fabric.quality.observation_health import (
        BatchAuthority,
        BatchRow,
        run_batch_quality_pass,
    )

    scratch = Path(tempfile.mkdtemp(prefix="b6-r6-dupes-"))
    measurements = {}
    try:
        ctx = _publish(candidate, scratch)
        expectation = ObservationExpectation(
            provider_id=ctx.row.provider,
            feed_id="r6_positioning",
            sensor_family=SensorFamily.MECHANICAL_POSITIONING,
            instrument_id=ctx.row.native_instrument,
            expected_cadence_seconds=300,
            allowed_lateness_seconds=30,
            empty_semantics=EmptySemantics.MEASURED_ZERO_SUPPORTED,
            policy_version="ep-r6",
            synthetic=True,
        )
        freshness = assess_freshness(
            expectation=expectation,
            observed_at=ctx.row.time.observed_at,
            as_of=ctx.row.time.observed_at + timedelta(seconds=60),
            policy=FreshnessPolicy(policy_version="fp-r6"),
        )
        row = BatchRow(record=ctx.row, expectation=expectation, freshness=freshness)
        scope = DecisionScope(
            sensor_family=SensorFamily.MECHANICAL_POSITIONING,
            instrument_scope=(str(ctx.row.native_instrument),),
            universe_scope=UniverseTier.U1,
            granularity=Granularity.G1H,
            historical_or_live=HistoricalLive.HISTORICAL,
            use_case=UseCase.DESCRIPTIVE_RESEARCH,
        )
        versions = DecisionVersions(
            quality_policy_version="qp-r6",
            dependency_graph_version="dg-r6",
            comparability_registry_version="cp-r6",
            t1_generation=ctx.generation_id,
            quorum_policy_id="quorum-r6",
        )

        def run(rows: list[BatchRow]) -> dict:
            passed = run_batch_quality_pass(
                rows,
                scope=scope,
                versions=versions,
                generations=ctx.writer,
                generation_id=ctx.generation_id,
                authority=BatchAuthority.SYNTHETIC_TEST,
            )
            return {
                "row_count": passed.row_count,
                "assessments": len(passed.assessments),
                "replay_eligible_count": passed.replay_eligible_count,
                "blocked_row_count": passed.blocked_row_count,
                "distinct_t1_record_ids": len(
                    {item.t1_record_id for item in passed.assessments}
                ),
            }

        measurements["one_row"] = run([row])
        measurements["same_row_twice"] = run([row, row])
        measurements["same_row_four_times"] = run([row, row, row, row])
        writer_report_state = getattr(ctx.report, "state", None)
        measurements["generation"] = {
            "generation_id": ctx.generation_id,
            "writer_verification_state": getattr(writer_report_state, "value",
                                                 str(writer_report_state)),
        }
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    once = measurements["one_row"]
    twice = measurements["same_row_twice"]
    quadruple = measurements["same_row_four_times"]
    inflation = {
        "row_count_doubles_with_no_new_evidence": twice["row_count"] == 2
        and once["row_count"] == 1,
        "replay_eligible_count_doubles": twice["replay_eligible_count"]
        == 2 * once["replay_eligible_count"],
        "distinct_t1_record_ids_unchanged": twice["distinct_t1_record_ids"]
        == once["distinct_t1_record_ids"] == 1,
        "four_copies_four_rows_one_observation": quadruple["row_count"] == 4
        and quadruple["distinct_t1_record_ids"] == 1,
    }

    checks = [
        {
            "check_id": "R6-C01",
            "claim": "the batch pass counts the rows it is handed, so duplicated "
            "input rows inflate row_count and replay_eligible_count",
            "status": "CONFIRMED"
            if inflation["row_count_doubles_with_no_new_evidence"]
            else "NOT_CONFIRMED",
            "observed": measurements,
        },
        {
            "check_id": "R6-C02",
            "claim": "the same duplication leaves the count of distinct "
            "observations unchanged, so a consumer CAN count honestly",
            "status": "CONFIRMED"
            if inflation["distinct_t1_record_ids_unchanged"]
            else "NOT_CONFIRMED",
            "observed": {
                "distinct_t1_record_ids_one": once["distinct_t1_record_ids"],
                "distinct_t1_record_ids_twice": twice["distinct_t1_record_ids"],
                "distinct_t1_record_ids_four": quadruple["distinct_t1_record_ids"],
            },
        },
    ]

    contract = {
        "purpose": "the counting unit a Bloc 7 historical consumer must use, so "
        "duplicate batch input can never inflate coverage, completeness or "
        "independent quorum",
        "does_not_change": "Bloc 6 row-count semantics; the pass keeps counting the "
        "rows it is handed and this record does not ask it to change",
        "units": [
            {
                "unit": "acquired_records",
                "definition": "distinct committed T0 evidence blobs and their "
                "acquisition records, keyed by their hard content identity",
                "never": "HTTP responses, pages fetched, retries or request count",
                "frozen_reference": "bloc_04 §2/§3 exact T0 evidence; bloc_07/06 "
                "B7-T17 (hard-ID duplicates are not doubled in T1)",
            },
            {
                "unit": "unique_observations",
                "definition": "distinct t1_record_id after Bloc 5 lineage; the same "
                "record presented twice is one observation",
                "never": "len(pass.assessments), pass.row_count or "
                "pass.replay_eligible_count",
                "frozen_reference": "bloc_05/05 §2 lineage identity; measured here as "
                "R6-C02",
            },
            {
                "unit": "coverage_windows",
                "definition": "distinct (sensor_family, instrument, granularity, "
                "window_start, window_end) cells that hold at least one valid "
                "observation; a cell is covered or not",
                "never": "a sum of rows, or the same window counted once per provider "
                "when the providers are the same source",
                "frozen_reference": "bloc_07/01 §11 raggedness vocabulary; bloc_07/04 "
                "coverage truth",
            },
            {
                "unit": "independent_sources",
                "definition": "distinct provider roots AFTER dependency resolution "
                "(an aggregator that re-publishes a venue is that venue)",
                "never": "distinct provider_id labels, or rows, or venues",
                "frozen_reference": "bloc_06/02 source independence and quorum; "
                "bloc_07/06 B7-T19",
            },
        ],
        "consumer_rules": [
            "coverage and completeness are ratios of covered WINDOW CELLS, never of "
            "rows",
            "independent quorum is a maximum over resolved source roots, never a sum "
            "over rows, providers or venues",
            "a strict replay count must be derived from DISTINCT t1_record_id values, "
            "not from pass.replay_eligible_count",
            "de-duplication happens at the identity boundary (hard ID / t1_record_id), "
            "never by dropping rows silently inside a quality pass",
        ],
        "forbidden_inferences": [
            "row_count as an evidence count",
            "replay_eligible_count as a coverage measure",
            "len(assessments) as a unique-observation count",
            "two provider labels over one underlying source as two independent "
            "sources",
        ],
    }

    payload = {
        "label": LABEL,
        "task": "Section 6 - duplicate counting at the consumer contract level",
        "candidate": args.label,
        "measurements": measurements,
        "inflation": inflation,
        "checks": checks,
        "passed": sum(1 for entry in checks if entry["status"] == "CONFIRMED"),
        "failed": [entry["check_id"] for entry in checks
                   if entry["status"] != "CONFIRMED"],
        "contract": contract,
        "scope": {
            "bloc_6_reopened": False,
            "production_modifications": "none",
            "backfill_implementation": "none",
        },
    }

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "04_counting_unit.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps(
        {
            "one_row": measurements["one_row"],
            "same_row_twice": measurements["same_row_twice"],
            "inflation": inflation,
            "passed": payload["passed"],
            "failed": payload["failed"],
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
