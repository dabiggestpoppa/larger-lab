#!/usr/bin/env python3
"""R7 Bloc 7 transition readiness reconfirmation.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Reconfirms, from the artifacts themselves rather than from memory, the three things
this record is allowed to claim about Bloc 7:

* the 25-checkpoint dependency matrix and its 11 / 8 / 4 / 2 classification;
* the 14 pilot oracles and their structural audit;
* the four distinct counting units.

It also enforces the distinction the operator demanded: tier A is
``OFFLINE_IMPLEMENTATION_ELIGIBLE`` — engineering eligibility — and the document may
not describe it as granted implementation authority.

  python check_transition_readiness.py --package . --out results

Writes ``results/09_transition_readiness.json``.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

LABEL = "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT"

EXPECTED = {
    "directly_offline_mechanisms": 11,
    "offline_provider_policy_mechanisms": 8,
    "quality_dependent_mechanisms": 4,
    "pilot_final_acceptance_checkpoints": 2,
    "total": 25,
}

EXPECTED_COMMITS = {
    "directly_offline_mechanisms": {"I01", "I02", "I03", "I04", "I05", "I06",
                                    "I15", "I16", "I17", "I22", "I23"},
    "offline_provider_policy_mechanisms": {"I07", "I08", "I09", "I10", "I11", "I12",
                                           "I13", "I14"},
    "quality_dependent_mechanisms": {"I18", "I19", "I20", "I21"},
    "pilot_final_acceptance_checkpoints": {"I24", "I25"},
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", default=".")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    package = Path(args.package)
    matrix_doc = (package / "docs/02_BLOC_07_AUTHORIZATION_TIERS.md").read_text(
        encoding="utf-8"
    )
    oracles = json.loads((package / "results/03_pilot_oracles.json").read_text(
        encoding="utf-8"))
    counting = json.loads((package / "results/04_counting_unit.json").read_text(
        encoding="utf-8"))
    handoff_path = package / "docs/06_OPERATOR_HANDOFF.md"
    handoff = handoff_path.read_text(encoding="utf-8") if handoff_path.is_file() else ""

    checks: list[dict] = []

    def add(name: str, ok: bool, detail) -> None:
        checks.append(
            {"check": name, "status": "PASS" if ok else "FAIL", "detail": detail}
        )

    # 1. checkpoint accounting, read from the table itself
    #: exact label anchors, so a fuzzy match cannot confuse the two "offline" rows
    LABEL_ANCHORS = {
        "directly_offline_mechanisms": "directly offline",
        "offline_provider_policy_mechanisms": "offline provider-policy",
        "quality_dependent_mechanisms": "quality-dependent",
        "pilot_final_acceptance_checkpoints": "pilot / final",
    }
    def _codes(text: str) -> set[str]:
        """Expand ``I01`–`I06`` style ranges and collect single codes.

        The document writes contiguous blocks as ranges, which is readable and
        legitimate; a checker that read only the two endpoints would silently
        under-count the class.
        """
        codes: set[str] = set()
        for start, end in re.findall(r"`I(\d\d)`\s*[–-]\s*`I(\d\d)`", text):
            codes.update(f"I{n:02d}" for n in range(int(start), int(end) + 1))
        codes.update(re.findall(r"`(I\d\d)`", text))
        return codes

    accounting_rows = re.findall(r"^\| ([^|]+?) \| \*\*(\d+)\*\* \| (.+?) \|$",
                                 matrix_doc, re.MULTILINE)
    parsed: dict[str, tuple[int, set[str]]] = {}
    for label, count, commits in accounting_rows:
        parsed[label.strip().lower()] = (int(count), _codes(commits))
    counts: dict[str, int] = {}
    for key, anchor in LABEL_ANCHORS.items():
        match = next(
            (value for label, value in parsed.items() if label.startswith(anchor)),
            None,
        )
        counts[key] = match[0] if match else 0
    total_rows = re.findall(r"\| \*\*Total\*\* \| \*\*(\d+)\*\* \|", matrix_doc)
    counts["total"] = int(total_rows[0]) if total_rows else 0

    add(
        "checkpoint_accounting_matches_frozen_classification",
        counts == EXPECTED,
        {"observed": counts, "expected": EXPECTED},
    )

    observed_classes = {
        key: next(
            (value[1] for label, value in parsed.items() if label.startswith(anchor)),
            set(),
        )
        for key, anchor in LABEL_ANCHORS.items()
    }
    add(
        "checkpoint_classes_cover_the_25_staged_commits_exactly",
        all(
            observed_classes[key] == expected
            for key, expected in EXPECTED_COMMITS.items()
        )
        and sum(len(value) for value in EXPECTED_COMMITS.values()) == 25,
        {
            "observed_classes": {
                key: sorted(value) for key, value in observed_classes.items()
            },
            "expected_classes": {
                key: sorted(value) for key, value in EXPECTED_COMMITS.items()
            },
            "distinct_commits": sum(len(v) for v in EXPECTED_COMMITS.values()),
        },
    )

    # 2. oracles
    add(
        "fourteen_pilot_oracles_with_clean_audit",
        oracles["counts"]["oracles"] == 14 and not oracles["failed"],
        {
            "oracles": oracles["counts"]["oracles"],
            "audit_passed": oracles["passed"],
            "audit_failed": oracles["failed"],
        },
    )

    # 3. counting units
    units = [unit["unit"] for unit in counting["contract"]["units"]]
    add(
        "four_distinct_counting_units",
        len(units) == 4 and len(set(units)) == 4,
        {"units": units, "inflation_measured": counting["inflation"]},
    )

    # 4. terminology: eligibility, not authority
    tier_a_row = next(
        (line for line in matrix_doc.splitlines() if line.startswith("| **A**")),
        "",
    )
    # line breaks inside a wrapped sentence must not hide a disclaimer
    flat_doc = " ".join(matrix_doc.split())
    add(
        "tier_a_is_eligibility_not_authority",
        "OFFLINE_IMPLEMENTATION_ELIGIBLE" in tier_a_row
        and "GRANTED" not in tier_a_row
        and "operator-granted" in flat_doc
        and "implementation authority" in flat_doc,
        {
            "tier_a_row": tier_a_row,
            "uses_offline_implementation_eligible": "OFFLINE_IMPLEMENTATION_ELIGIBLE"
            in tier_a_row,
            "tier_a_labeled_granted": "GRANTED" in tier_a_row,
            "disclaims_operator_authority": "operator-granted" in flat_doc
            and "implementation authority" in flat_doc,
        },
    )

    # 5. the seven-item handoff exists and has seven items
    items = re.findall(r"^\d+\. \*\*", handoff, re.MULTILINE)
    add(
        "seven_item_operator_handoff_present",
        len(items) == 7,
        {"file": str(handoff_path), "numbered_items": len(items)},
    )

    # 6. no provider acquisition or implementation is claimed
    scope = counting["scope"]
    add(
        "no_acquisition_or_implementation_claimed",
        scope.get("backfill_implementation") == "none"
        and scope.get("production_modifications") == "none"
        and scope.get("bloc_6_reopened") is False,
        {"counting_scope": scope},
    )

    failed = [entry["check"] for entry in checks if entry["status"] == "FAIL"]
    payload = {
        "label": LABEL,
        "task": "Task 4 - Bloc 7 independent readiness reconfirmed",
        "checkpoint_matrix": counts,
        "checkpoint_classes": {
            label: sorted(value[1]) for label, value in parsed.items()
        },
        "oracles": oracles["counts"]["oracles"],
        "counting_units": units,
        "tier_a_status": "OFFLINE_IMPLEMENTATION_ELIGIBLE",
        "checks": checks,
        "passed": len(checks) - len(failed),
        "failed": failed,
        "ready": not failed,
    }

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "09_transition_readiness.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(
        {
            "ready": payload["ready"],
            "passed": payload["passed"],
            "failed": payload["failed"],
            "checkpoint_matrix": counts,
            "checks": {entry["check"]: entry["status"] for entry in checks},
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
