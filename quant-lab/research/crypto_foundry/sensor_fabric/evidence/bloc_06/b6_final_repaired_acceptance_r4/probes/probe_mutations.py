#!/usr/bin/env python3
"""Task 2b - mutation detection for the principal repaired protections.

A control that passes against the repaired tree proves nothing about the
protection unless the protection is load-bearing: if removing the mechanism
leaves the control passing, the control is measuring an unrelated refusal
condition rather than the mechanism it claims.

For each mutation this probe:

1. records the exact bytes of the file that carries the mechanism,
2. applies ONE textual mutation, in place, inside a DISPOSABLE candidate
   checkout (a copied tree cannot be used: modules under
   ``providers/deribit`` resolve evidence paths from their own location, so a
   copy fails at import and would mask the mutation),
3. re-executes the single control that names that mechanism in a fresh
   interpreter against the mutated file,
4. restores the original bytes and re-verifies them,
5. requires the control to flip from AGREE (baseline) to DISAGREE.

An ``ERROR`` after mutation is reported as MASKED, not as detection.

  python probes/probe_mutations.py --candidate <tree> --r2 <r2 dir> --label <commit> \
      --out results

Writes ``results/05_mutations.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

MUTATIONS = [
    {
        "id": "M1-generation-membership",
        "mechanism": "I16 generation membership (B6 R1)",
        "file": "quant-lab/src/crypto_sensor_fabric/quality/observation_health.py",
        "old": "        if foreign:\n            raise ValueError(",
        "new": "        if False and foreign:\n            raise ValueError(",
        "control": "I16-03b",
        "expect": "a row outside the bound generation is refused",
    },
    {
        "id": "M2-hard-gate-classifier",
        "mechanism": "I11 exhaustive hard-gate classification (B6 R3)",
        "file": "quant-lab/src/crypto_sensor_fabric/quality/scoring.py",
        "old": (
            "_GATE_PASS_STATES = frozenset(\n"
            "    {\n"
            "        QualityDimensionState.VERIFIED,\n"
            "        QualityDimensionState.ACCEPTABLE_WITH_FLAGS,\n"
            "        QualityDimensionState.PARTIAL,\n"
            "    }\n"
            ")"
        ),
        "new": (
            "_GATE_PASS_STATES = frozenset(\n"
            "    {\n"
            "        QualityDimensionState.VERIFIED,\n"
            "        QualityDimensionState.ACCEPTABLE_WITH_FLAGS,\n"
            "        QualityDimensionState.PARTIAL,\n"
            "        QualityDimensionState.QUARANTINED,\n"
            "    }\n"
            ")"
        ),
        "control": "I11-02",
        "expect": "a QUARANTINED axis cannot reach PASS",
    },
    {
        "id": "M3-semantic-eligibility",
        "mechanism": "I09 semantic eligibility of the reconciled set (B6 R4)",
        "file": "quant-lab/src/crypto_sensor_fabric/quality/reconciliation.py",
        "old": (
            "        if observation.exclusion_reason is None\n"
            "        and observation.semantic_class is not SemanticEquivalence.NOT_COMPARABLE\n"
            "    )"
        ),
        "new": "        if observation.exclusion_reason is None\n    )",
        "control": "I09-03",
        "expect": "a NOT_COMPARABLE observation leaves the eligible set",
    },
    {
        "id": "M4-single-source-cap",
        "mechanism": "I07 single-source research-only cap (adjacent debt)",
        "file": "quant-lab/src/crypto_sensor_fabric/quality/quorum.py",
        "old": "    single_source_research_only = bool(eligible) and independent <= 1",
        "new": "    single_source_research_only = False",
        "control": "I07-04",
        "expect": "a single independent source is labelled research-only",
    },
]


def _child(candidate: Path, r2: Path, control: str) -> dict:
    script = (
        "import json, sys\n"
        "import r4_controls\n"
        "rows = r4_controls.run(None, None, __import__('pathlib').Path(%r))\n"
        "print(json.dumps({row['check_id']: row['verdict'] for row in rows}))\n"
        % (str(r2),)
    )
    env = {
        "PYTHONPATH": f"{candidate / 'quant-lab/src'}{'' }",
        "PYTHONIOENCODING": "utf-8",
        "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", ""),
        "PATH": __import__("os").environ.get("PATH", ""),
        "TEMP": __import__("os").environ.get("TEMP", ""),
        "TMP": __import__("os").environ.get("TMP", ""),
        "USERPROFILE": __import__("os").environ.get("USERPROFILE", ""),
        "LOCALAPPDATA": __import__("os").environ.get("LOCALAPPDATA", ""),
        "APPDATA": __import__("os").environ.get("APPDATA", ""),
    }
    completed = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(HERE),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    if completed.returncode != 0:
        return {"verdict": "CHILD_ERROR", "stderr": (completed.stderr or "")[-1200:]}
    try:
        verdicts = json.loads(completed.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        return {"verdict": "CHILD_UNPARSED", "stdout": completed.stdout[-1200:]}
    return {"verdict": verdicts.get(control, "ABSENT")}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--r2", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    candidate = Path(args.candidate).resolve()
    r2 = Path(args.r2).resolve()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    baseline: dict[str, dict] = {}
    results = []
    for mutation in MUTATIONS:
        control = mutation["control"]
        if control not in baseline:
            baseline[control] = _child(candidate, r2, control)

        target = candidate / mutation["file"]
        original = target.read_bytes()
        original_sha = hashlib.sha256(original).hexdigest()
        text = original.decode("utf-8")
        # newline-agnostic match: the same source may be checked out with LF or
        # CRLF, and a mutation that silently fails to apply would be reported as
        # "not detectable" when in fact it was never applied
        variants = [(mutation["old"], mutation["new"])]
        if "\r\n" in text:
            variants.append(
                (
                    mutation["old"].replace("\n", "\r\n"),
                    mutation["new"].replace("\n", "\r\n"),
                )
            )
        chosen = next(
            ((old, new) for old, new in variants if text.count(old) == 1), None
        )
        if chosen is None:
            results.append(
                {
                    "id": mutation["id"],
                    "mechanism": mutation["mechanism"],
                    "control": control,
                    "applied": False,
                    "occurrences": [text.count(old) for old, _ in variants],
                    "target": str(target),
                    "exists": target.is_file(),
                    "size": len(original),
                    "has_crlf": "\r\n" in text,
                    "disposition": "NOT_APPLIED",
                }
            )
            continue
        old, new = chosen
        try:
            # bytes, not text: ``write_text`` would translate newlines and could
            # produce a file whose mutation is not the one recorded here
            target.write_bytes(text.replace(old, new).encode("utf-8"))
            after = _child(candidate, r2, control)
        finally:
            target.write_bytes(original)
        restored_sha = hashlib.sha256(target.read_bytes()).hexdigest()
        before = baseline[control]
        detected = before["verdict"] == "AGREE" and after["verdict"] == "DISAGREE"
        results.append(
            {
                "id": mutation["id"],
                "mechanism": mutation["mechanism"],
                "control": control,
                "expects": mutation["expect"],
                "applied": True,
                "file": mutation["file"],
                "original_sha256": original_sha,
                "restored_sha256": restored_sha,
                "restored_byte_identical": restored_sha == original_sha,
                "baseline_verdict": before["verdict"],
                "mutated_verdict": after["verdict"],
                "disposition": "DETECTED"
                if detected
                else "MASKED"
                if after["verdict"] in ("ERROR", "CHILD_ERROR", "CHILD_UNPARSED")
                else "NOT_DETECTED",
                "child_stderr": after.get("stderr", "")[-600:]
                if after["verdict"] != "DISAGREE"
                else "",
            }
        )

    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=str(candidate),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    payload = {
        "label": "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT",
        "task": "Task 2b - mutation detection (in place, restored)",
        "candidate": args.label,
        "method": "mutate one mechanism in a disposable checkout, re-execute the naming "
        "control, restore the exact bytes, verify restoration",
        "mutations": results,
        "detected": [row["id"] for row in results if row["disposition"] == "DETECTED"],
        "not_detected": [
            row["id"] for row in results if row["disposition"] != "DETECTED"
        ],
        "all_restored": all(
            row.get("restored_byte_identical", True) for row in results
        ),
        "worktree_clean_after": status.stdout.strip() == "",
        "worktree_status": status.stdout.strip()[:400],
    }
    (out / "05_mutations.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
