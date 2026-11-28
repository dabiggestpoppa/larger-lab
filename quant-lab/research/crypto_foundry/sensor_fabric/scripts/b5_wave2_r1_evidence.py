"""SENSOR-B5-WAVE2-R1 evidence producer (mechanical, deterministic, offline).

Run from ``quant-lab``::

    PYTHONIOENCODING=utf-8 python \
        research/crypto_foundry/sensor_fabric/scripts/b5_wave2_r1_evidence.py

Writes into ``evidence/bloc_05/b5_wave2_r1/``:

* ``B5_WAVE2_R1_SCOPE_ADMISSION.json`` -- the EXACT-FILE admission inventory:
  every Wave 2 production and test path with its SHA-256, and the set of
  governance files this wave amended, each with its current digest;
* ``B5_WAVE2_R1_TEST_ACCOUNTING.json`` -- the focused test accounting: the
  suites this wave authored, each measured by running it (counts parsed from
  pytest's own summary, never asserted by hand).

Laws honoured here (mirroring the I03/I04/I05/I06/I08/I09 producers):

* deterministic serialization (``json.dumps(..., sort_keys=True)``) and LF-only
  bytes, so two runs are byte-identical;
* a pinned ``RUN_DATE`` literal, never a system-date call;
* no network: the only subprocesses are ``pytest`` for the accounting rows;
* no gate is claimed: the artifact records dispositions, never approvals.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

_QUANT_LAB = Path(__file__).resolve().parents[4]
_ROOT = _QUANT_LAB.parent
_EVIDENCE = (
    _ROOT
    / "quant-lab"
    / "research"
    / "crypto_foundry"
    / "sensor_fabric"
    / "evidence"
    / "bloc_05"
    / "b5_wave2_r1"
)

#: Frozen literal: this producer reads no clock.
RUN_DATE = "2026-11-28"
MISSION = "SENSOR-B5-WAVE2-LINEAGE-GENERATION-QUERY-R1"
DIRECTIVE = "AUTHORIZE_B5_WAVE2_BOUNDED_IMPLEMENTATION"

#: The EXACT-FILE admission of this wave, package by package.  A module absent
#: from this map is an unapproved Wave 2 surface.
WAVE2_SOURCES = {
    "lineage": ["__init__.py", "evidence.py"],
    "duplicates": ["__init__.py", "engine.py", "enums.py", "models.py"],
    "generation": ["__init__.py", "models.py", "writer.py"],
    "query": ["__init__.py", "boundary.py", "models.py"],
}

#: The checkpoint suites this wave authored or extended.
WAVE2_TESTS = (
    "tests/crypto_sensor_fabric/normalization/conftest.py",
    "tests/crypto_sensor_fabric/normalization/test_b5_i16_lineage_resolution.py",
    "tests/crypto_sensor_fabric/normalization/test_b5_i17_duplicates_revisions.py",
    "tests/crypto_sensor_fabric/normalization/test_b5_i18_generation_publication.py",
    "tests/crypto_sensor_fabric/normalization/test_b5_i19_canonical_query.py",
    "tests/crypto_sensor_fabric/normalization/test_b5_i21_wave1_controls.py",
    "tests/crypto_sensor_fabric/normalization/test_b5_wave2_scope_audit.py",
)

#: Suites measured by the accounting rows, in checkpoint order.
ACCOUNTING_SUITES = (
    "test_b5_i16_lineage_resolution.py",
    "test_b5_i17_duplicates_revisions.py",
    "test_b5_i18_generation_publication.py",
    "test_b5_i19_canonical_query.py",
    "test_b5_i21_wave1_controls.py",
    "test_b5_wave2_scope_audit.py",
)

#: The governance files this wave amends prospectively (scope admission), with
#: the role each plays.  Digests are measured, never transcribed.
GOVERNANCE_AMENDMENTS = {
    "tests/crypto_sensor_fabric/normalization/test_b5_i01_scope_audit.py": (
        "subpackage allowlist gains duplicates/generation/query by name"
    ),
    "tests/crypto_sensor_fabric/normalization/test_b5_i05_scope_audit.py": (
        "prospective exact-file admission: Wave 2 prefixes + WAVE2_EXACT_PATHS"
    ),
    "tests/crypto_sensor_fabric/normalization/test_b5_i08_scope_audit.py": (
        "deferred-subpackage list and sealed-tree delta gain the Wave 2 packages"
    ),
    "tests/crypto_sensor_fabric/normalization/test_b5_i09_scope_audit.py": (
        "deliberately-absent list loses duplicates/query"
    ),
    "tests/crypto_sensor_fabric/normalization/test_b5_i10_scope_audit.py": (
        "tracked-change admission gains WAVE2_SRC_PREFIXES + WAVE2_EXACT_PATHS"
    ),
    "tests/crypto_sensor_fabric/normalization/test_b5_wave1_scope_audit.py": (
        "lineage package pinned at its two admitted modules; later-surface tuple"
        " loses the three now-authorized Wave 2 packages"
    ),
    "tests/crypto_sensor_fabric/normalization/"
    "test_b5_i05_i06_replay_safety/test_b5_i06_replay_safety.py": (
        "src-delta authority gains the Wave 2 packages; prior-evidence pin"
        " re-measured to the post-Wave-2 artifact"
    ),
    "research/crypto_foundry/sensor_fabric/scripts/b5_i06_replay_safety.py": (
        "DISCLOSED_SRC_PREFIXES + WAVE2_DISCLOSED_SHA256/_EVIDENCE_SHA256 pins"
    ),
}

#: Evidence this wave republishes mechanically (inventory/digest bindings).
REPUBLISHED_EVIDENCE = (
    "research/crypto_foundry/sensor_fabric/evidence/bloc_05/"
    "bloc_05_time_validation.json",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_05/"
    "bloc_05_semantic_validation.json",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_05/"
    "bloc_05_replay_safety_validation.json",
    "research/crypto_foundry/sensor_fabric/evidence/bloc_05/"
    "BLOC_05_I06_SCOPE_AUDIT.json",
)


def _sha256(relative: str) -> str:
    return hashlib.sha256((_QUANT_LAB / relative).read_bytes()).hexdigest()


def _inventory() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for package, names in WAVE2_SOURCES.items():
        for name in names:
            relative = f"src/crypto_sensor_fabric/normalization/{package}/{name}"
            rows.append({"path": relative, "checkpoint": package, "sha256": _sha256(relative)})
    for relative in WAVE2_TESTS:
        rows.append(
            {
                "path": relative,
                "checkpoint": "tests",
                "sha256": _sha256(relative),
            }
        )
    return sorted(rows, key=lambda row: row["path"])


def _governance() -> list[dict[str, str]]:
    rows = [
        {
            "path": relative,
            "role": role,
            "sha256": _sha256(relative),
        }
        for relative, role in GOVERNANCE_AMENDMENTS.items()
    ]
    rows.extend(
        {
            "path": relative,
            "role": "mechanically republished evidence",
            "sha256": _sha256(relative),
        }
        for relative in REPUBLISHED_EVIDENCE
    )
    return sorted(rows, key=lambda row: row["path"])


_SUMMARY = re.compile(r"(\d+) passed")
#: pytest's summary ends with a wall-clock duration, which would make this
#: artifact differ between runs.  The duration is not evidence: it is stripped so
#: two runs are byte-identical.
_DURATION = re.compile(r"\s+in\s+[\d.]+s(\s+\(.*\))?$")


def _account(name: str) -> dict[str, object]:
    relative = f"tests/crypto_sensor_fabric/normalization/{name}"
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", relative, "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=str(_QUANT_LAB),
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        env={**os.environ, "PYTHONPATH": str(_QUANT_LAB / "src"), "PYTHONIOENCODING": "utf-8"},
    )
    tail = [
        line for line in (completed.stdout + completed.stderr).splitlines() if line.strip()
    ]
    summary = _DURATION.sub("", tail[-1]) if tail else ""
    match = _SUMMARY.search(summary)
    return {
        "suite": name,
        "path": relative,
        "pytest_exit_code": completed.returncode,
        "passed": int(match.group(1)) if match else 0,
        "summary": summary,
        "disposition": "PASS" if completed.returncode == 0 else "FAIL",
    }


def build_scope_payload() -> dict:
    return {
        "mission": MISSION,
        "directive": DIRECTIVE,
        "run_date": RUN_DATE,
        "wave1_base": "bc53ada805b8309e6aaf4d31684afb27a2b0e370",
        "p3_ratified": "e8abe280f3b64f497756dcad8f5824899112afd4",
        "admission_law": (
            "prospective exact-file admission: every Wave 2 module and test is"
            " named individually; a fourth module in any package is refused"
        ),
        "source_inventory": _inventory(),
        "governance": _governance(),
        "gates": {
            "LINEAGE_GATE": "NOT_CLOSED",
            "DUPLICATE_REVISION_GATE": "NOT_EARNED",
            "REPLAY_SAFETY_GATE": "NOT_EARNED",
            "GOLDEN_T0_T1_GATE": "NOT_EARNED",
            "note": (
                "an implementation checkpoint earns no gate; LINEAGE_GATE stays"
                " open until approved provider evidence covers every family"
            ),
        },
        "deferred_contracts": [
            "REPLAY_EVIDENCE_RECORD_BINDING_V1",
            "OPERATOR_CUSTODY_SOURCE_AUTHORITY_RECORD_V1",
            "B5_I08_UNITS_V1",
        ],
        "replay_record_binding_established": False,
        "provider_approved": False,
        "manifest_activated": False,
        "all_results_pass": None,
    }


def build_accounting_payload() -> dict:
    rows = [_account(name) for name in ACCOUNTING_SUITES]
    failures = [row["suite"] for row in rows if row["disposition"] != "PASS"]
    return {
        "mission": MISSION,
        "run_date": RUN_DATE,
        "configuration": {
            "command": "python -m pytest <suite> -q",
            "cwd": "quant-lab",
            "pythonpath": "src",
            "note": "focused per-checkpoint accounting, not a consolidated run",
        },
        "suites": rows,
        "summary": {
            "suites": len(rows),
            "passed": sum(int(row["passed"]) for row in rows),
            "failed_suites": failures,
            "rows": len(rows),
        },
        "all_results_pass": not failures,
    }


def _dump(payload: dict) -> bytes:
    return (json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode(
        "utf-8"
    )


def main() -> int:
    _EVIDENCE.mkdir(parents=True, exist_ok=True)
    scope = build_scope_payload()
    accounting = build_accounting_payload()
    scope["all_results_pass"] = accounting["all_results_pass"]
    (_EVIDENCE / "B5_WAVE2_R1_SCOPE_ADMISSION.json").write_bytes(_dump(scope))
    (_EVIDENCE / "B5_WAVE2_R1_TEST_ACCOUNTING.json").write_bytes(_dump(accounting))
    print(
        f"scope: {len(scope['source_inventory'])} wave-2 paths, "
        f"{len(scope['governance'])} governance paths"
    )
    print(
        f"accounting: {accounting['summary']['passed']} passed across "
        f"{accounting['summary']['suites']} suites, "
        f"{len(accounting['summary']['failed_suites'])} failing"
    )
    return 0 if accounting["all_results_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
