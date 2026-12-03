#!/usr/bin/env python3
"""Task 4 - targeted mutation verification.

Four deliberate defects, each introduced into the candidate's own source in
place, one at a time, and each measured against the R5 control suite in a FRESH
interpreter (so the mutated module is the one actually imported).  The original
bytes are restored after every mutation and the file digest is re-checked, so the
tree this record describes is the tree it leaves behind.

The mutations:

  M1  omitted hard-gate eligibility predicate
      drops the replay-axis conjunct from ``replay_eligible``
  M2  substring verification-state acceptance
      widens the writer-state test from VERIFIED to VERIF
  M3  record-ID-only membership, removed entirely
      makes the foreign-member check a no-op
  M4  caller-forged verification acceptance
      drops the operator-admission requirement from the OPERATOR_ADMITTED guard

Each mutation names the control that must observe it.  "Detected" means that
control's observed payload changed in the predicted direction.  A control that
raised an unrelated refusal instead is reported as MASKED, not as detected.

  python probes/probe_mutations_r5.py --candidate <tree> --label <commit> \\
      --out results

Writes ``results/06_mutations.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUALITY = "quant-lab/src/crypto_sensor_fabric/quality/observation_health.py"

MUTATIONS = [
    {
        "id": "M1",
        "name": "omitted hard-gate eligibility predicate",
        "file": QUALITY,
        "old": "and row.record.quality.replay_quality in _REPLAY_READY",
        "new": "and _REPLAY_READY",
        "target": "R5-04",
        "predicted": "the replay axis joins the set of FAILING axes that stay eligible",
        "check": lambda baseline, mutated: {
            "QUARANTINED/replay_quality->PIT_VALIDITY",
            "BLOCKED/replay_quality->PIT_VALIDITY",
        }.issubset(
            set(
                mutated["R5-04"]["production_observed"][
                    "failing_axes_that_stay_eligible"
                ]
            )
        )
        and not {
            "QUARANTINED/replay_quality->PIT_VALIDITY",
            "BLOCKED/replay_quality->PIT_VALIDITY",
        }.issubset(
            set(
                baseline["R5-04"]["production_observed"][
                    "failing_axes_that_stay_eligible"
                ]
            )
        ),
    },
    {
        "id": "M2",
        "name": "substring verification-state acceptance",
        "file": QUALITY,
        "old": 'if "VERIFIED" not in state:',
        "new": 'if "VERIF" not in state:',
        "target": "R5-05",
        "predicted": "a generation in state VERIFICATION_PENDING binds",
        "check": lambda baseline, mutated: (
            mutated["R5-05"]["production_observed"]["VERIFICATION_PENDING"] == "ACCEPTED"
            and baseline["R5-05"]["production_observed"]["VERIFICATION_PENDING"]
            != "ACCEPTED"
        ),
    },
    {
        "id": "M3",
        "name": "record-ID-only membership, removed entirely",
        "file": QUALITY,
        "old": "if row.record.t1_record_id not in binding.record_ids",
        "new": "if False",
        "target": "R5-09",
        "predicted": "a foreign member is accepted by the pass",
        "check": lambda baseline, mutated: (
            mutated["R5-09"]["production_observed"]["member"] == "ACCEPTED"
            and baseline["R5-09"]["production_observed"]["member"] != "ACCEPTED"
        ),
    },
    {
        "id": "M4",
        "name": "caller-forged verification acceptance",
        "file": QUALITY,
        "old": "            binding.synthetic\n"
        "            or binding.content_digest not in ADMITTED_GENERATION_DIGESTS",
        "new": "            binding.synthetic",
        "target": "R5-11",
        "predicted": "a caller-created non-synthetic binding is consumed as an "
        "OPERATOR_ADMITTED pass",
        "check": lambda baseline, mutated: (
            mutated["R5-11"]["production_observed"].get("accepted") is True
            and baseline["R5-11"]["production_observed"].get("accepted") is not True
        ),
    },
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_suite(candidate: Path) -> dict:
    """Run the R5 control suite in a fresh interpreter and index it by id."""
    proc = subprocess.run(
        [sys.executable, str(HERE / "r5_controls.py"), str(candidate)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"control suite failed: {proc.stderr.strip()[:800]}")
    rows = json.loads(proc.stdout)
    return {row["check_id"]: row for row in rows}


def apply_mutation(path: Path, old: str, new: str) -> bytes:
    """Replace exactly one occurrence, tolerating the tree's CRLF line endings."""
    original = path.read_bytes()
    text = original.decode("utf-8")
    for needle, replacement in (
        (old, new),
        (old.replace("\n", "\r\n"), new.replace("\n", "\r\n")),
    ):
        if needle in text:
            mutated = text.replace(needle, replacement, 1)
            if mutated == text:
                raise RuntimeError("mutation produced identical bytes")
            path.write_bytes(mutated.encode("utf-8"))
            return original
    raise RuntimeError(f"mutation target not found in {path.name}: {old!r}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    candidate = Path(args.candidate).resolve()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    baseline = run_suite(candidate)
    baseline_verdicts = {cid: row["verdict"] for cid, row in baseline.items()}

    results = []
    for mutation in MUTATIONS:
        path = candidate / mutation["file"]
        before = sha256(path)
        original = apply_mutation(path, mutation["old"], mutation["new"])
        try:
            mutated = run_suite(candidate)
            error = None
        except Exception as exc:  # noqa: BLE001
            mutated = {}
            error = f"{type(exc).__name__}: {exc}"
        finally:
            path.write_bytes(original)
        after = sha256(path)

        target = mutation["target"]
        target_row = mutated.get(target, {})
        if error is not None:
            outcome = "MASKED"
            detail = {"error": error}
        elif target_row.get("verdict") == "ERROR":
            outcome = "MASKED"
            detail = {"target_control_error": target_row.get("production_observed")}
        else:
            try:
                detected = bool(mutation["check"](baseline, mutated))
            except Exception as exc:  # noqa: BLE001
                detected = False
                detail = {"predicate_error": f"{type(exc).__name__}: {exc}"}
            else:
                detail = {
                    "baseline_observed": baseline[target]["production_observed"],
                    "mutated_observed": target_row.get("production_observed"),
                }
            outcome = "DETECTED" if detected else "NOT_DETECTED"

        changed = sorted(
            cid
            for cid in baseline_verdicts
            if mutated.get(cid, {}).get("verdict") != baseline_verdicts[cid]
        )
        observed_changed = sorted(
            cid
            for cid in baseline
            if json.dumps(baseline[cid].get("production_observed"), sort_keys=True, default=str)
            != json.dumps(
                mutated.get(cid, {}).get("production_observed"),
                sort_keys=True,
                default=str,
            )
        )
        results.append(
            {
                "id": mutation["id"],
                "name": mutation["name"],
                "file": mutation["file"],
                "target_control": target,
                "predicted_effect": mutation["predicted"],
                "outcome": outcome,
                "detail": detail,
                "other_controls_with_changed_verdict": changed,
                "other_controls_with_changed_observation": observed_changed,
                "restored_byte_identical": before == after,
                "digest_before": before,
                "digest_after": after,
            }
        )

    final = run_suite(candidate)
    payload = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "Task 4 - targeted mutation verification",
        "candidate": args.label,
        "mutation_count": len(results),
        "detected": [item["id"] for item in results if item["outcome"] == "DETECTED"],
        "not_detected": [item["id"] for item in results if item["outcome"] == "NOT_DETECTED"],
        "masked": [item["id"] for item in results if item["outcome"] == "MASKED"],
        "all_restored": all(item["restored_byte_identical"] for item in results),
        "post_restore_verdicts_match_baseline": {
            cid: final[cid]["verdict"] for cid in final
        }
        == baseline_verdicts,
        "baseline_verdicts": baseline_verdicts,
        "mutations": results,
    }
    (out / "06_mutations.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "detected": payload["detected"],
                "not_detected": payload["not_detected"],
                "masked": payload["masked"],
                "all_restored": payload["all_restored"],
                "post_restore_matches_baseline": payload[
                    "post_restore_verdicts_match_baseline"
                ],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
