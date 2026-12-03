#!/usr/bin/env python3
"""Task 2 - verify the PARTIAL gate-policy correction at the final candidate.

Reexecutes ONLY the gate controls the correction touches.  No regression runs.

The correction (``51cca518ec92c3afde1fdecbcc5de9057219c07c``) moved PARTIAL out
of the hard-gate pass set:

    PASS          = {VERIFIED, ACCEPTABLE_WITH_FLAGS}
    NOT_EVALUATED = {UNKNOWN, PARTIAL}
    FAIL          = every other declaration, including QUARANTINED and BLOCKED

The controls below measure that from outside the implementation: for each of the
six frozen per-dimension states, and each of the five quality axes, they record
the hard-gate outcome the production classifier returns, the detail it records,
and the resulting quality status and mode ceiling.  They then check the same
question through the batch interface, which is the surface a research claim
actually travels through.

  python probes/probe_gate_correction.py --candidate <tree> --label <commit> \\
      --out results

Writes ``results/04_gate_correction.json``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
#: the retained R2 counterexample package, imported read-only (it is committed
#: on this same audit carrier, so the bytes are the ones the R4 record names)
R2_ROOT = (
    HERE.parent.parent
    / "b6_final_repaired_acceptance_r4"
    / "probes"
    / "r2_counterexamples"
)

#: axis -> the frozen hard gate it drives
AXES = {
    "replay_quality": "PIT_VALIDITY",
    "time_quality": "PIT_VALIDITY",
    "identity_quality": "IDENTITY_CONFIDENCE",
    "semantic_quality": "SEMANTIC_CONFIDENCE",
    "source_integrity_quality": "INTEGRITY",
}

#: states the frozen correction classifies as NOT a pass.  ACCEPTABLE_WITH_FLAGS
#: is deliberately absent: it passes under explicit policy and always has.
NON_PASS_STATES = ("PARTIAL", "UNKNOWN", "BLOCKED", "QUARANTINED")

#: the frozen expectation for every declared state, on every axis
EXPECTED = {
    "VERIFIED": "PASS",
    "ACCEPTABLE_WITH_FLAGS": "PASS",
    "PARTIAL": "NOT_EVALUATED",
    "UNKNOWN": "NOT_EVALUATED",
    "BLOCKED": "FAIL",
    "QUARANTINED": "FAIL",
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    candidate = Path(args.candidate).resolve()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    sys.path.insert(0, str(candidate / "quant-lab/src"))
    sys.path.insert(0, str(R2_ROOT))

    from probe import controls_b as cb  # noqa: PLC0415
    from probe import support as sp  # noqa: PLC0415

    from crypto_sensor_fabric.normalization.enums import (  # noqa: PLC0415
        QualityDimensionState,
    )
    from crypto_sensor_fabric.quality.scoring import mode_ceiling_for  # noqa: PLC0415
    from crypto_sensor_fabric.quality.observation_health import (  # noqa: PLC0415
        BatchGenerationBinding,
        BatchRow,
        run_batch_quality_pass,
    )

    checks: list[dict] = []

    def check(name: str, ok: bool, detail) -> None:
        checks.append(
            {"check": name, "status": "PASS" if ok else "FAIL", "detail": detail}
        )

    # 1. the state x axis matrix, read off the production classifier ---------
    matrix: dict[str, dict] = {}
    deviations: list[str] = []
    details: dict[str, dict] = {}
    for state in QualityDimensionState:
        per_state: dict[str, dict] = {}
        for axis, gate in AXES.items():
            assessment = cb.assess(
                t1_quality=cb.quality_inputs().t1_quality.model_copy(
                    update={axis: state}
                )
            )
            gate_state = cb.gate_states(assessment)[gate]
            result = next(item for item in assessment.hard_gates if item.gate.value == gate)
            per_state[f"{axis}->{gate}"] = gate_state
            details.setdefault(state.value, {})[axis] = result.detail
            if EXPECTED[state.value] != gate_state:
                deviations.append(
                    f"{state.value}/{axis}: expected {EXPECTED[state.value]}, "
                    f"observed {gate_state}"
                )
        matrix[state.value] = per_state

    check(
        "frozen_state_expectations_hold_on_every_axis",
        not deviations,
        {"expected": EXPECTED, "matrix": matrix, "deviations": deviations},
    )

    # the correction's two named requirements, stated explicitly
    check(
        "partial_is_not_evaluated_everywhere",
        all(
            cell == "NOT_EVALUATED"
            for cell in matrix["PARTIAL"].values()
        ),
        matrix["PARTIAL"],
    )
    check(
        "unknown_is_not_evaluated_everywhere",
        all(cell == "NOT_EVALUATED" for cell in matrix["UNKNOWN"].values()),
        matrix["UNKNOWN"],
    )
    check(
        "blocked_and_quarantined_fail_everywhere",
        all(cell == "FAIL" for cell in matrix["BLOCKED"].values())
        and all(cell == "FAIL" for cell in matrix["QUARANTINED"].values()),
        {"BLOCKED": matrix["BLOCKED"], "QUARANTINED": matrix["QUARANTINED"]},
    )
    check(
        "verified_and_acceptable_with_flags_still_pass",
        all(cell == "PASS" for cell in matrix["VERIFIED"].values())
        and all(
            cell == "PASS" for cell in matrix["ACCEPTABLE_WITH_FLAGS"].values()
        ),
        {
            "VERIFIED": matrix["VERIFIED"],
            "ACCEPTABLE_WITH_FLAGS": matrix["ACCEPTABLE_WITH_FLAGS"],
        },
    )

    # 2. the recorded state stays distinguishable ---------------------------
    partial_details = details["PARTIAL"]
    unknown_details = details["UNKNOWN"]
    named = all("PARTIAL" in text for text in partial_details.values())
    distinct = all(
        partial_details[axis] != unknown_details[axis] for axis in partial_details
    )
    check(
        "partial_is_named_in_its_own_record",
        named,
        {"details": partial_details},
    )
    check(
        "partial_and_unknown_are_distinguishable_in_the_record",
        distinct,
        {"partial": partial_details, "unknown": unknown_details},
    )

    # 3. status and mode ceiling, per declared state ------------------------
    ceilings = {}
    for state in QualityDimensionState:
        assessment = cb.assess(
            t1_quality=cb.quality_inputs().t1_quality.model_copy(
                update={"identity_quality": state}
            )
        )
        ceilings[state.value] = {
            "quality_status": assessment.quality_status.value,
            "mode_ceiling": mode_ceiling_for(assessment.quality_status).value,
            "blocking_gates": sorted(gate.value for gate in assessment.blocking_gates),
        }
    check(
        "partial_caps_the_claim_below_full",
        ceilings["PARTIAL"]["quality_status"] == "LOW"
        and ceilings["PARTIAL"]["mode_ceiling"] == "DEGRADED_PARTIAL"
        and not ceilings["PARTIAL"]["blocking_gates"],
        ceilings["PARTIAL"],
    )
    check(
        "blocked_and_quarantined_are_unusable_and_data_blocked",
        all(
            ceilings[state]["quality_status"] == "UNUSABLE"
            and ceilings[state]["mode_ceiling"] == "DATA_BLOCKED"
            for state in ("BLOCKED", "QUARANTINED")
        ),
        {state: ceilings[state] for state in ("BLOCKED", "QUARANTINED")},
    )

    # 4. the same question through the batch interface ----------------------
    scope = sp.scope()
    versions = sp.versions()
    expectation = sp.expectation()
    from crypto_sensor_fabric.quality.freshness import (  # noqa: PLC0415
        FreshnessPolicy,
        assess_freshness,
    )

    freshness = assess_freshness(
        expectation=expectation,
        observed_at=sp.T0,
        as_of=sp.at(300),
        policy=FreshnessPolicy(policy_version="fp-r5-gate"),
    )
    record = cb.t1_row()
    binding = BatchGenerationBinding(
        generation_id=versions.t1_generation,
        content_digest="b" * 64,
        record_ids=(record.t1_record_id,),
        synthetic=True,
        verified_by_writer=True,
    )

    def batch_row(axis: str, state: QualityDimensionState):
        mutated = record.model_copy(
            update={"quality": record.quality.model_copy(update={axis: state})}
        )
        return run_batch_quality_pass(
            (BatchRow(record=mutated, expectation=expectation, freshness=freshness),),
            scope=scope,
            versions=versions,
            binding=binding,
        )

    batch: dict[str, dict] = {}
    healthy_non_pass: list[str] = []
    for axis in AXES:
        batch[axis] = {}
        for state in QualityDimensionState:
            result = batch_row(axis, state)
            observed = {
                "health_status": result.assessments[0].quality_status.value,
                "data_blocked": result.assessments[0].data_blocked,
                "synthetic_generation": result.synthetic_generation,
                "real_observation_authority": result.real_observation_authority,
            }
            batch[axis][state.value] = observed
            if state.value in NON_PASS_STATES and observed["health_status"] == "HEALTHY":
                healthy_non_pass.append(f"{state.value}/{axis}")

    check(
        "non_passing_axes_never_report_healthy",
        not healthy_non_pass,
        {
            "non_passing_states_reported_healthy": healthy_non_pass,
            "matrix": batch,
            "note": "``BatchRowAssessment.quality_status`` is the observation-health "
            "surface (``health_of_dimension_states``), which reads integrity, semantic, "
            "revision, freshness and normalization status and never consults the hard "
            "gate classifier. It maps semantic UNKNOWN to UNVERIFIED and integrity "
            "BLOCKED/QUARANTINED to INTEGRITY_FAILURE, but a PARTIAL, UNKNOWN, BLOCKED "
            "or QUARANTINED replay, time or identity axis is reported HEALTHY — even "
            "though the same row's hard-gate assessment is NOT_EVALUATED or FAIL. This "
            "is the corrected gate policy failing to reach the surface a batch consumer "
            "reads, and it is the same root cause as I16-06b (eligibility and health "
            "read a subset of the axes)",
        },
    )
    check(
        "batch_interface_never_grants_real_observation_authority",
        all(
            cell["real_observation_authority"] is False
            for per_axis in batch.values()
            for cell in per_axis.values()
        ),
        {
            "any_authority": sorted(
                {
                    f"{state}/{axis}"
                    for axis, per_axis in batch.items()
                    for state, cell in per_axis.items()
                    if cell["real_observation_authority"]
                }
            ),
            "note": "independently of the health status, every batch pass over this "
            "build reports real_observation_authority=False, so a partially measured "
            "row can never be consumed as a real historical verification",
        },
    )

    payload = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "Task 2 - PARTIAL gate-policy correction",
        "candidate": args.label,
        "correction_commit": "51cca518ec92c3afde1fdecbcc5de9057219c07c",
        "expected": EXPECTED,
        "matrix": matrix,
        "details": details,
        "ceilings": ceilings,
        "batch_interface": batch,
        "checks": checks,
        "passed": sum(1 for entry in checks if entry["status"] == "PASS"),
        "failed": [entry["check"] for entry in checks if entry["status"] == "FAIL"],
    }
    (out / "04_gate_correction.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "passed": payload["passed"],
                "failed": payload["failed"],
                "partial_row": matrix["PARTIAL"],
                "ceilings": ceilings["PARTIAL"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
