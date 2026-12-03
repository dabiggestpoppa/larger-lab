"""R5b controls adapted to the repaired candidate interface (7d75db25 and later).

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

The R5 suite (``r5_controls.py``) was written against the interface at
``f96cf6370``, where a caller could build a ``BatchGenerationBinding``.  The repair
at ``7d75db2560e5b2745cd68e0c0dd9cce94b110472`` removes that object entirely: the
pass now takes the Bloc 5 writer and a generation id, and measures the generation
itself.  Every control here is RE-EXPRESSED against that interface while keeping
the original intended expected behaviour, and each row says what moved.

One consequence matters for the controls themselves.  Membership is now
content-bound, so a control can no longer mutate a published member's quality
field and hand the same id back.  Each eligibility/health cell therefore publishes
its OWN real generation containing a row with that declared state.  That is
stricter than the R5 controls, not looser: every cell is a measured generation
member, verified from its stored bytes.

Nothing here reads a provider, a capture, a credential or the network.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

ITEMS: list[dict] = []

AXIS_GATE = {
    "replay_quality": "PIT_VALIDITY",
    "time_quality": "PIT_VALIDITY",
    "identity_quality": "IDENTITY_CONFIDENCE",
    "semantic_quality": "SEMANTIC_CONFIDENCE",
    "source_integrity_quality": "INTEGRITY",
}

STATES = (
    "VERIFIED",
    "ACCEPTABLE_WITH_FLAGS",
    "PARTIAL",
    "UNKNOWN",
    "BLOCKED",
    "QUARANTINED",
)

#: the ONLY states a strict replay may admit
ELIGIBLE_STATES = {"VERIFIED", "ACCEPTABLE_WITH_FLAGS"}

NON_PASS_STATES = ("PARTIAL", "UNKNOWN", "BLOCKED", "QUARANTINED")


def add(check_id, claim, expectation, observed, verdict, note="", *, frozen=None):
    ITEMS.append(
        {
            "check_id": check_id,
            "checkpoint": "SENSOR-B6-R5B",
            "claim": claim,
            "oracle_expected": expectation,
            "production_observed": observed,
            "verdict": verdict,
            "note": note,
            "frozen_reference": frozen,
        }
    )


def _err(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"


def _load_conftest(candidate: Path):
    path = candidate / "quant-lab/tests/crypto_sensor_fabric/normalization/conftest.py"
    spec = importlib.util.spec_from_file_location("b5_norm_conftest_b", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["b5_norm_conftest_b"] = module
    spec.loader.exec_module(module)
    return module


def _publish(candidate: Path, root: Path, quality_update=None, suffix="one"):
    """Publish and verify one REAL generation; return its writer and rows."""
    from crypto_sensor_fabric.contracts.enums import SensorFamily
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
    descriptor = surface.generation(generation_id=f"gen-r5b-{suffix}")
    point = surface.chain.add()
    record = surface.envelope(point, generation=descriptor)
    start = record.time.source_event_at
    base_quality = {"replay_quality": QualityDimensionState.VERIFIED}
    base_quality.update(quality_update or {})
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
            "quality": record.quality.model_copy(update=base_quality),
        }
    )
    stamped, verdict = assemble_lineage(
        record, generation=descriptor, source=surface.chain.source()
    )
    if stamped is None:
        raise RuntimeError(f"assembly refused the row: {verdict}")
    staged = stage_generation(descriptor=descriptor, records=[stamped])
    writer = T1GenerationWriter(root / f"t1-{suffix}")
    receipt = writer.publish(
        staged, input_manifests=[SimpleNamespace(partition_manifest_id="manifest-1")]
    )
    report = writer.verify(receipt.generation_id)
    return SimpleNamespace(
        writer=writer,
        report=report,
        row=stamped,
        generation_id=receipt.generation_id,
        SensorFamily=SensorFamily,
    )


def run(candidate: Path) -> list[dict]:
    candidate = Path(candidate).resolve()
    sys.path.insert(0, str(candidate / "quant-lab/src"))

    from crypto_sensor_fabric.normalization.enums import QualityDimensionState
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
        ADMITTED_GENERATION_DIGESTS,
        BatchAuthority,
        BatchRow,
        run_batch_quality_pass,
    )
    import inspect

    ITEMS.clear()
    scratch = Path(tempfile.mkdtemp(prefix="b6-r5b-"))
    try:
        def row_for(ctx, quarantined=False):
            from crypto_sensor_fabric.contracts.enums import SensorFamily

            expectation = ObservationExpectation(
                provider_id=ctx.row.provider,
                feed_id="r5b_positioning",
                sensor_family=SensorFamily.MECHANICAL_POSITIONING,
                instrument_id=ctx.row.native_instrument,
                expected_cadence_seconds=300,
                allowed_lateness_seconds=30,
                empty_semantics=EmptySemantics.MEASURED_ZERO_SUPPORTED,
                policy_version="ep-r5b",
                synthetic=True,
            )
            freshness = assess_freshness(
                expectation=expectation,
                observed_at=ctx.row.time.observed_at,
                as_of=ctx.row.time.observed_at + timedelta(seconds=60),
                policy=FreshnessPolicy(policy_version="fp-r5b"),
            )
            return BatchRow(
                record=ctx.row,
                expectation=expectation,
                freshness=freshness,
                quarantined=quarantined,
            )

        def scope_for(ctx):
            from crypto_sensor_fabric.contracts.enums import SensorFamily

            return DecisionScope(
                sensor_family=SensorFamily.MECHANICAL_POSITIONING,
                instrument_scope=(ctx.row.native_instrument,),
                universe_scope=UniverseTier.U0,
                granularity=Granularity.G5M,
                historical_or_live=HistoricalLive.LIVE,
                use_case=UseCase.CANONICAL_RESEARCH_PANEL,
            )

        def versions_for(generation_id):
            return DecisionVersions(
                quality_policy_version="qp-r5b",
                dependency_graph_version="dg-r5b",
                comparability_registry_version="cr-r5b",
                t1_generation=generation_id,
                quorum_policy_id="qp-r5b-u0",
            )

        def run_pass(ctx, *, rows=None, generation_id=None, versions=None, authority=None,
                     generations=None):
            call = {
                "scope": scope_for(ctx),
                "versions": versions or versions_for(generation_id or ctx.generation_id),
                "generations": generations or ctx.writer,
                "generation_id": generation_id or ctx.generation_id,
            }
            if authority is not None:
                call["authority"] = authority
            return run_batch_quality_pass(rows or [row_for(ctx)], **call)

        # ------------------------------------------------------- real positive
        ctx = _publish(candidate, scratch, suffix="positive")
        positive = run_pass(ctx)
        add(
            "R5B-01",
            "a generation this process really published and verified passes a member "
            "through the repaired interface",
            {
                "writer_report.state": "VERIFIED",
                "replay_eligible": True,
                "real_observation_authority": False,
            },
            {
                "writer_report.state": ctx.report.state.value,
                "generation_id": ctx.generation_id,
                "content_digest": ctx.report.content_digest,
                "replay_eligible": positive.assessments[0].replay_eligible,
                "data_blocked": positive.data_blocked,
                "synthetic_generation": positive.synthetic_generation,
                "real_observation_authority": positive.real_observation_authority,
            },
            "AGREE"
            if ctx.report.state.value == "VERIFIED"
            and positive.assessments[0].replay_eligible
            and not positive.data_blocked
            and positive.real_observation_authority is False
            else "DISAGREE",
            "The pass measures the generation itself (``generations.verify`` then the "
            "stored partition bytes) instead of trusting a caller-supplied object, so "
            "this positive is evidence the production integration works",
            frozen="bloc_06/04 F13 + I16 batch pass contract",
        )

        # ------------------------------------------------ eligibility matrix
        eligible = {}
        health = {}
        for axis in AXIS_GATE:
            for state in STATES:
                ctx_cell = _publish(
                    candidate,
                    scratch,
                    quality_update={axis: QualityDimensionState[state]},
                    suffix=f"{axis}-{state}".lower().replace("_", ""),
                )
                result = run_pass(ctx_cell).assessments[0]
                eligible[f"{state}/{axis}->{AXIS_GATE[axis]}"] = result.replay_eligible
                health[f"{state}/{axis}"] = result.quality_status.value

        wrong = sorted(
            key
            for key, value in eligible.items()
            if value != (key.split("/")[0] in ELIGIBLE_STATES)
        )
        add(
            "R5B-02",
            "strict replay eligibility agrees with the shared hard-gate classifier on "
            "every applicable axis: a failed or unevaluated gate is never eligible",
            {
                "VERIFIED, ACCEPTABLE_WITH_FLAGS": "eligible",
                "PARTIAL, UNKNOWN, BLOCKED, QUARANTINED": "not eligible",
            },
            {"matrix": eligible, "cells_that_disagree": wrong},
            "AGREE" if not wrong else "DISAGREE",
            "30 published generation members, one per axis and declared state. This is "
            "the R4/R5 residual I16-06b restated against the repaired interface: "
            "eligibility must not read a subset of the axes",
            frozen="bloc_06/04 §4 blocking dimensions + §5 (UNUSABLE) + F13",
        )

        # The published generation's baseline already carries
        # semantic = ACCEPTABLE_WITH_FLAGS, which ``health_of_dimension_states`` maps
        # to DEGRADED.  A cell that merely reproduces that baseline is NOT evidence
        # the axis was read, so every cell is compared against the unmodified row.
        baseline_health = run_pass(ctx).assessments[0].quality_status.value
        unchanged = sorted(
            key
            for key, value in health.items()
            if key.split("/")[0] in NON_PASS_STATES and value == baseline_health
        )
        improved = sorted(
            key
            for key, value in health.items()
            if key.split("/")[0] in NON_PASS_STATES
            and value == "HEALTHY"
            and value != baseline_health
        )
        add(
            "R5B-03",
            "the observation-health surface reflects a non-passing axis, so the "
            "corrected gate policy reaches the surface a batch consumer reads",
            {
                "non-passing axis": "changes the reported health",
                "baseline": baseline_health,
            },
            {
                "baseline_health_of_an_unmodified_member": baseline_health,
                "cells_identical_to_baseline": unchanged,
                "cells_reported_HEALTHY_above_baseline": improved,
                "health": health,
            },
            "AGREE" if not unchanged and not improved else "DISAGREE",
            "``health_of_dimension_states`` is unchanged by the repair: it reads "
            "integrity, semantic, revision, freshness and normalization status only. "
            "Every replay, time and identity cell reproduces the baseline exactly, so "
            "those axes are not read at all — the DEGRADED values there are the "
            "baseline's semantic=ACCEPTABLE_WITH_FLAGS mapping, not axis handling. "
            "The one cell that RISES above the baseline is PARTIAL/semantic, which has "
            "no mapping and so reports HEALTHY. Eligibility is fixed; the descriptive "
            "health surface is not",
            frozen="bloc_06/04 F13 non-compensation",
        )

        # ---------------------------------------- content-bound membership
        altered = ctx.row.model_copy(
            update={
                "native_values": (
                    ctx.row.native_values[0].model_copy(
                        update={"native_value": ctx.row.native_values[0].native_value + 1}
                    ),
                )
            }
        )
        try:
            run_pass(ctx, rows=[
                BatchRow(
                    record=altered,
                    expectation=row_for(ctx).expectation,
                    freshness=row_for(ctx).freshness,
                )
            ])
            altered_result = "ACCEPTED"
        except Exception as exc:  # noqa: BLE001
            altered_result = _err(exc)
        add(
            "R5B-04",
            "a member with altered content cannot inherit the verified member's "
            "verification by reusing its record id",
            {"altered content, same id": "ValueError"},
            {"same_id": altered.t1_record_id == ctx.row.t1_record_id,
             "observed": altered_result},
            "AGREE" if str(altered_result).startswith("ValueError") else "DISAGREE",
            "This is the R5 control R5-08, re-expressed: at f96cf6370 the altered row "
            "was accepted because membership was a set of identifiers. Membership is "
            "now the stored content digest of each member",
            frozen="bloc_06/04 §6 provenance",
        )

        outsider = ctx.row.model_copy(update={"t1_record_id": "T1-R5B-OUTSIDER"})
        foreign = {}
        try:
            run_pass(ctx, rows=[
                BatchRow(
                    record=outsider,
                    expectation=row_for(ctx).expectation,
                    freshness=row_for(ctx).freshness,
                )
            ])
            foreign["member"] = "ACCEPTED"
        except Exception as exc:  # noqa: BLE001
            foreign["member"] = _err(exc)
        try:
            run_pass(ctx, versions=versions_for("gen-not-bound"))
            foreign["generation"] = "ACCEPTED"
        except Exception as exc:  # noqa: BLE001
            foreign["generation"] = _err(exc)
        add(
            "R5B-05",
            "a foreign member and a decision context naming another generation are both "
            "refused",
            {"member": "ValueError", "generation": "ValueError"},
            foreign,
            "AGREE"
            if str(foreign["member"]).startswith("ValueError")
            and str(foreign["generation"]).startswith("ValueError")
            else "DISAGREE",
            "Adapted from R5-09; the interface moved from a binding object to a writer "
            "plus generation id, and the refusal behaviour is unchanged",
        )

        # -------------------------------------------- no caller-built proof
        params = list(
            inspect.signature(run_batch_quality_pass).parameters
        )
        has_binding = any(
            "binding" in name or name in ("verified_by_writer", "admitted")
            for name in params
        )
        forged_possible = False
        for name in ("BatchGenerationBinding", "bind_verified_generation"):
            if hasattr(
                sys.modules[
                    "crypto_sensor_fabric.quality.observation_health"
                ],
                name,
            ):
                forged_possible = True
        add(
            "R5B-06",
            "a caller cannot supply its own verification: no binding object, no "
            "verified-by-writer flag and no verification-state string exists",
            {
                "signature": "no binding/admitted parameter",
                "module": "no BatchGenerationBinding / bind_verified_generation",
            },
            {
                "signature_parameters": params,
                "binding_parameter_present": has_binding,
                "forgeable_api_present": forged_possible,
            },
            "AGREE" if not has_binding and not forged_possible else "DISAGREE",
            "This closes I16-03f and I16-04b by REMOVAL rather than by tightening a "
            "check: there is no string to substring-match and no tuple to construct. "
            "The mutation M2/M4 discriminators from R5 no longer have a target, which "
            "is the strongest possible form of the repair",
            frozen="bloc_06/04 F22 + §6 provenance",
        )

        # ------------------------------------- empty operator admission
        try:
            run_pass(ctx, authority=BatchAuthority.OPERATOR_ADMITTED)
            admitted = "ACCEPTED"
        except Exception as exc:  # noqa: BLE001
            admitted = _err(exc)
        add(
            "R5B-07",
            "with an empty operator admission, no generation of this build carries "
            "real-observation authority",
            {"admitted": [], "OPERATOR_ADMITTED": "ValueError"},
            {"admitted": sorted(ADMITTED_GENERATION_DIGESTS), "observed": admitted},
            "AGREE"
            if not ADMITTED_GENERATION_DIGESTS and str(admitted).startswith("ValueError")
            else "DISAGREE",
            "Unchanged by the repair and still correct: missing operator authority is a "
            "deployment precondition, not an implementation defect",
        )
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return ITEMS


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, default=str))
