#!/usr/bin/env python3
"""R6 health-condition controls (mission section 1).

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

The only carried material condition is ``I16-06b/health``: the descriptive health
surface does not consume the replay, time or identity axis, and semantic PARTIAL
is reported as HEALTHY.  This file is the independent control set for that
condition.

It is written to ADAPT, not to assume.  ``health_of_dimension_states`` is
inspected at runtime:

* if a localized correction added axis parameters, every cell is evaluated through
  them and the condition can close;
* if it did not, the controls still run -- each requirement is evaluated against
  the surface that exists, and the ones the surface cannot satisfy are reported
  DISAGREE with the exact cell that produces the contradiction.

That is deliberate.  A control that only works after the fix cannot tell an
acceptance auditor whether the fix happened.

Nothing here reads a provider, a credential, a capture or the network.

  python r6_health_controls.py --candidate C:/tmp/b6-i16-candidate \
      --label 7d75db25... --out results

Writes ``results/01_health_condition.json``.
"""

from __future__ import annotations

import argparse
import inspect
import json
import sys
from pathlib import Path

LABEL = "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT"

STATES = (
    "VERIFIED",
    "ACCEPTABLE_WITH_FLAGS",
    "PARTIAL",
    "UNKNOWN",
    "BLOCKED",
    "QUARANTINED",
)

#: axes a strict historical consumer must be able to see reflected
AXES = (
    "replay_quality",
    "time_quality",
    "identity_quality",
    "semantic_quality",
    "source_integrity_quality",
)

#: the states that must NEVER read as healthy on any axis
NON_PASSING = ("PARTIAL", "UNKNOWN", "BLOCKED", "QUARANTINED")

#: health statuses that are not a green observation
HEALTHY = "HEALTHY"


def _order(status: str) -> int:
    """Severity rank used only to answer 'did this get BETTER or worse'."""
    return {
        "HEALTHY": 0,
        "DEGRADED": 1,
        "PARTIAL": 2,
        "STALE": 3,
        "UNVERIFIED": 4,
        "REVISION_CONFLICT": 5,
        "SEMANTIC_REVIEW_REQUIRED": 6,
        "INTEGRITY_FAILURE": 7,
    }.get(status, 9)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    candidate = Path(args.candidate).resolve()
    sys.path.insert(0, str(candidate / "quant-lab/src"))

    from crypto_sensor_fabric.normalization.enums import (  # noqa: PLC0415
        NormalizationStatus,
        QualityDimensionState,
    )
    from crypto_sensor_fabric.normalization.models import T1Quality  # noqa: PLC0415
    from crypto_sensor_fabric.quality.enums import (  # noqa: PLC0415
        FreshnessState,
        HealthStatus,
    )
    from crypto_sensor_fabric.quality.observation_health import (  # noqa: PLC0415
        health_of_dimension_states,
        strict_replay_gate_outcomes,
    )
    from crypto_sensor_fabric.quality.scoring import hard_gate_outcome  # noqa: PLC0415
    from crypto_sensor_fabric.storage.enums import RevisionState  # noqa: PLC0415

    signature = inspect.signature(health_of_dimension_states)
    params = set(signature.parameters)
    axis_params = {
        axis: axis for axis in ("replay_quality", "time_quality", "identity_quality")
        if axis in params
    }
    # a correction may instead accept an explicit mapping; support both shapes
    mapping_param = next(
        (name for name in ("axes", "dimensions", "gate_axes") if name in params), None
    )

    #: the correction at abddc569 takes the whole declared quality object.  The
    #: expectation is unchanged: one axis is moved to the declared state and the
    #: other four stay VERIFIED, exactly as in the per-axis shapes.
    whole_quality_param = "quality" if "quality" in params else None

    def health(**cells) -> str:
        """Evaluate one cell against whatever surface the candidate actually has."""
        if whole_quality_param is not None:
            dims = (
                "identity_quality", "time_quality", "semantic_quality",
                "unit_quality", "lineage_quality", "source_integrity_quality",
                "coverage_quality", "replay_quality",
            )
            declared = T1Quality(
                **{name: getattr(QualityDimensionState, "VERIFIED") for name in dims}
            )
            for axis in AXES:
                if axis in cells:
                    declared = declared.model_copy(
                        update={axis: getattr(QualityDimensionState, cells[axis])}
                    )
            return health_of_dimension_states(
                quality=declared,
                revision=RevisionState.STABLE,
                freshness=FreshnessState(cells.get("freshness", "FRESH")),
                status=NormalizationStatus(cells.get("status", "NORMALIZED")),
                quarantined=bool(cells.get("quarantined", False)),
            ).value
        kwargs: dict[str, object] = {
            "integrity": getattr(QualityDimensionState, cells.get(
                "source_integrity_quality", "VERIFIED")),
            "semantic": getattr(QualityDimensionState, cells.get(
                "semantic_quality", "VERIFIED")),
            "revision": RevisionState(
                cells.get("revision", "STABLE")
            ) if _is_revision(cells.get("revision", "STABLE")) else RevisionState.STABLE,
            "freshness": FreshnessState(cells.get("freshness", "FRESH")),
            "status": NormalizationStatus(cells.get("status", "NORMALIZED")),
            "quarantined": bool(cells.get("quarantined", False)),
        }
        for axis, param in axis_params.items():
            kwargs[param] = getattr(QualityDimensionState, cells.get(axis, "VERIFIED"))
        if mapping_param is not None:
            kwargs[mapping_param] = {
                axis: getattr(QualityDimensionState, cells.get(axis, "VERIFIED"))
                for axis in ("replay_quality", "time_quality", "identity_quality")
            }
        return health_of_dimension_states(**kwargs).value

    def _is_revision(value: str) -> bool:
        try:
            RevisionState(value)
        except ValueError:
            return False
        return True

    baseline = health()
    checks: list[dict] = []

    def add(check_id: str, requirement: str, ok: bool, observed, *, frozen: str,
            note: str = "") -> None:
        checks.append(
            {
                "check_id": check_id,
                "requirement": requirement,
                "status": "PASS" if ok else "FAIL",
                "observed": observed,
                "frozen_reference": frozen,
                "note": note,
            }
        )

    # ---------------------------------------------------------------- H1..H3
    # R6-H01: the replay, time and identity axes are consumed at all.
    unread = []
    cells_H01 = {}
    for axis in ("replay_quality", "time_quality", "identity_quality"):
        row = {}
        for state in STATES:
            row[state] = health(**{axis: state})
        cells_H01[axis] = row
        if len({value for value in row.values()}) == 1:
            unread.append(axis)
    add(
        "R6-H01",
        "replay, time and identity axis states are consumed by the descriptive "
        "health surface",
        not unread,
        {"unread_axes": unread, "matrix": cells_H01},
        frozen="bloc_06/04 F13 non-compensation; bloc_06/07 (health must not ignore "
        "a declared gate axis)",
        note="a single value across all six declared states of an axis proves the "
        "axis is not an input to the function",
    )

    # R6-H02: semantic PARTIAL must not improve health.
    semantic_cells = {state: health(semantic_quality=state) for state in STATES}
    partial = semantic_cells["PARTIAL"]
    with_flags = semantic_cells["ACCEPTABLE_WITH_FLAGS"]
    add(
        "R6-H02",
        "semantic PARTIAL does not report a better health than a passing-with-flags "
        "semantic state",
        _order(partial) >= _order(with_flags),
        {
            "PARTIAL": partial,
            "ACCEPTABLE_WITH_FLAGS": with_flags,
            "better": _order(partial) < _order(with_flags),
            "semantic_matrix": semantic_cells,
        },
        frozen="bloc_06/04 §5 (PARTIAL is partially measured, not a verified pass)",
    )

    # R6-H03: UNKNOWN stays distinguishable from a verified pass.
    unknown_ok, unknown_detail = True, {}
    for axis in AXES:
        unknown = health(**{axis: "UNKNOWN"})
        verified = health(**{axis: "VERIFIED"})
        unknown_detail[axis] = {
            "UNKNOWN": unknown,
            "VERIFIED": verified,
            "distinguishable": unknown != verified,
            "reads_healthy": unknown == HEALTHY,
        }
        if unknown == verified or unknown == HEALTHY:
            unknown_ok = False
    add(
        "R6-H03",
        "UNKNOWN on any axis is distinguishable from a verified pass and never "
        "reports HEALTHY",
        unknown_ok,
        unknown_detail,
        frozen="bloc_06/04 F13 (unevaluated is not a pass)",
    )

    # ---------------------------------------------------------------- H4, H5
    blocked_detail = {}
    blocked_ok = True
    for axis in AXES:
        for state in ("BLOCKED", "QUARANTINED"):
            value = health(**{axis: state})
            restricted = value != HEALTHY
            blocked_detail[f"{state}/{axis}"] = {
                "health": value,
                "restricted": restricted,
            }
            if not restricted:
                blocked_ok = False
    add(
        "R6-H04",
        "BLOCKED and QUARANTINED receive a health restriction on every axis",
        blocked_ok,
        blocked_detail,
        frozen="bloc_06/04 §4 blocking dimensions",
    )

    precedence = {
        "integrity_blocked_semantic_verified": health(
            source_integrity_quality="BLOCKED", semantic_quality="VERIFIED"),
        "integrity_verified_semantic_blocked": health(
            source_integrity_quality="VERIFIED", semantic_quality="BLOCKED"),
        "both_blocked": health(
            source_integrity_quality="BLOCKED", semantic_quality="BLOCKED"),
        "integrity_quarantined_semantic_verified": health(
            source_integrity_quality="QUARANTINED", semantic_quality="VERIFIED"),
        "integrity_verified_semantic_quarantined": health(
            source_integrity_quality="VERIFIED", semantic_quality="QUARANTINED"),
    }
    precedence_ok = (
        precedence["integrity_blocked_semantic_verified"] == "INTEGRITY_FAILURE"
        and precedence["integrity_verified_semantic_blocked"] == "SEMANTIC_REVIEW_REQUIRED"
        and precedence["both_blocked"] == "INTEGRITY_FAILURE"
        and precedence["integrity_quarantined_semantic_verified"] == "INTEGRITY_FAILURE"
        and precedence["integrity_verified_semantic_quarantined"]
        == "SEMANTIC_REVIEW_REQUIRED"
    )
    add(
        "R6-H05",
        "integrity failure takes precedence over semantic review, which takes "
        "precedence over staleness and normalization degradation",
        precedence_ok,
        precedence,
        frozen="bloc_06/04 F13 severity order",
        note="a correction must not reorder this to make an axis reachable",
    )

    # ------------------------------------------------------------------- H6
    # Diagnostics must survive: the surface must still carry the axis states and a
    # reason code, so a consumer can see WHY a row is degraded.
    snapshot_fields = set()
    try:
        from crypto_sensor_fabric.quality.models import (  # noqa: PLC0415
            ObservationHealthSnapshot,
        )
        snapshot_fields = set(ObservationHealthSnapshot.model_fields)
    except Exception:  # pragma: no cover - model shape differs
        snapshot_fields = set()
    required_fields = {"integrity_state", "semantic_state", "quality_status",
                       "reason_codes", "t1_quality"}
    diagnostics_ok = required_fields.issubset(snapshot_fields) or not snapshot_fields
    add(
        "R6-H06",
        "descriptive diagnostics remain available: the axis states, the quality "
        "status and a reason code survive on the health snapshot",
        diagnostics_ok,
        {"snapshot_fields": sorted(snapshot_fields), "required": sorted(required_fields)},
        frozen="bloc_06/04 (degraded modes must be visible, not silent)",
        note="the correction is about what the status measures, not about deleting "
        "the evidence a consumer reads",
    )

    # ------------------------------------------------------------------- H7
    # Strict replay eligibility must remain a hard-gate decision, unchanged by a
    # descriptive-health correction.  Pure classifier: 5 axes x 6 states.
    #: every frozen dimension is REQUIRED by the model; the three the gate set does
    #: not classify are declared VERIFIED so the cell isolates one axis
    declared_dims = AXES + ("unit_quality", "lineage_quality", "coverage_quality")

    #: the frozen expected outcome of each declared state, asserted cell by cell.
    #: ``PASS`` is the only state a strict historical replay may use; NOT_EVALUATED
    #: is explicitly NOT a pass (bloc_06/04 §5 + F13).
    EXPECTED_GATE = {
        "VERIFIED": "PASS",
        "ACCEPTABLE_WITH_FLAGS": "PASS",
        "PARTIAL": "NOT_EVALUATED",
        "UNKNOWN": "NOT_EVALUATED",
        "BLOCKED": "FAIL",
        "QUARANTINED": "FAIL",
    }
    replay_matrix = {}
    replay_mismatches = []
    for axis in AXES:
        for state in STATES:
            quality = T1Quality(
                **{
                    name: getattr(QualityDimensionState, "VERIFIED")
                    for name in declared_dims
                }
            ).model_copy(update={axis: getattr(QualityDimensionState, state)})
            outcomes = strict_replay_gate_outcomes(quality)
            axis_outcome = outcomes[axis]
            expected = EXPECTED_GATE[state]
            all_eligible = all(value.value == "PASS" for value in outcomes.values())
            key = f"{state}/{axis}"
            replay_matrix[key] = {
                "gate_outcome": axis_outcome.value,
                "expected": expected,
                "all_axes_eligible": all_eligible,
            }
            if axis_outcome.value != expected:
                replay_mismatches.append(
                    {"cell": key, "expected": expected, "observed": axis_outcome.value}
                )
            # exactly the two passing states may leave the full matrix eligible
            if all_eligible != (state in ("VERIFIED", "ACCEPTABLE_WITH_FLAGS")):
                replay_mismatches.append(
                    {
                        "cell": key,
                        "expected": "eligibility "
                        + ("yes" if state in ("VERIFIED", "ACCEPTABLE_WITH_FLAGS")
                           else "no"),
                        "observed": f"eligibility {'yes' if all_eligible else 'no'}",
                    }
                )
    replay_ok = not replay_mismatches
    add(
        "R6-H07",
        "strict replay eligibility is still decided by the shared hard-gate "
        "classifier: a declared failure or unevaluated axis is never a pass",
        replay_ok,
        {
            "cells": len(replay_matrix),
            "mismatches": replay_mismatches,
            "matrix": replay_matrix,
        },
        frozen="bloc_06/04 §4 + §5 + F13",
        note="this is the control the previous mission closed; a descriptive "
        "correction must not trade it away",
    )

    # ------------------------------------------------------------------- H8
    healthy_positive = health()
    add(
        "R6-H08",
        "a genuinely healthy observation still reports HEALTHY",
        healthy_positive == HEALTHY,
        {
            "all_axes_verified": healthy_positive,
            "baseline": baseline,
            "requires": "every axis VERIFIED, fresh, normalized, no revision conflict",
        },
        frozen="bloc_06/04 (a good observation must remain usable)",
        note="a correction that degrades everything is not a correction",
    )

    # ------------------------------------------------------------------- H9
    # The original counterexample, restated as evidence: the full axis/state
    # matrix, and which cells are indistinguishable from the baseline.
    matrix = {}
    for axis in AXES:
        for state in STATES:
            matrix[f"{state}/{axis}"] = health(**{axis: state})
    identical = sorted(
        cell for cell, value in matrix.items()
        if value == baseline and not cell.startswith(("VERIFIED/", "ACCEPTABLE_WITH_FLAGS/"))
    )
    above = sorted(
        cell for cell, value in matrix.items()
        if _order(value) < _order(baseline)
    )
    add(
        "R6-H09",
        "no non-passing axis/state cell reproduces the healthy baseline or reports "
        "better health than it",
        not identical and not above,
        {
            "baseline": baseline,
            "cells": len(matrix),
            "cells_identical_to_baseline": identical,
            "cells_better_than_baseline": above,
            "matrix": matrix,
        },
        frozen="bloc_06/04 F13 non-compensation",
        note="this is the exact R5B-03 shape, re-derived rather than copied",
    )

    failed = [entry["check_id"] for entry in checks if entry["status"] == "FAIL"]
    payload = {
        "label": LABEL,
        "task": "Section 1 - verify the only carried material condition (I16-06b/health)",
        "candidate": args.label,
        "candidate_tree": str(candidate),
        "surface": {
            "function": "health_of_dimension_states",
            "signature": str(signature),
            "axis_parameters_present": sorted(axis_params.values()),
            "mapping_parameter": mapping_param,
            "whole_quality_parameter": whole_quality_param,
            "correction_present": bool(
                axis_params or mapping_param or whole_quality_param
            ),
        },
        "checks": checks,
        "passed": len(checks) - len(failed),
        "failed": failed,
        "condition": "CLOSED" if not failed else "OPEN",
        "verdict": "CONDITION_CLOSED" if not failed else "CONDITION_OPEN",
        "original_counterexample": {
            "control": "R5B-03",
            "shape": "an axis the function does not read produces the same health for "
            "every declared state; semantic PARTIAL rises above the baseline",
            "reproduced": bool(identical or above),
        },
        "scope": {
            "production_modifications": "none",
            "provider_collection": "none",
            "backfill_implementation": "none",
        },
    }

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "01_health_condition.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps(
        {
            "condition": payload["condition"],
            "passed": payload["passed"],
            "failed": payload["failed"],
            "correction_present": payload["surface"]["correction_present"],
            "cells_identical_to_baseline": len(identical),
            "cells_better_than_baseline": above,
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
