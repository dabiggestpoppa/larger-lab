#!/usr/bin/env python3
"""R7 record consistency: the human-readable acceptance record against the machine.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

``docs/00_ACCEPTANCE_RECORD.md`` §4 was written before the health correction landed
and still reads OPEN, while §1, §2, §9 and ``results/05_disposition.json`` say
CLOSED.  The correction is append-only (§11), so the stale cell remains visible by
design.  This probe is what keeps that honest: it asserts the disagreement exists,
that §11 names it, that the machine-readable disposition agrees with the
superseding value, and that no OTHER health-related "OPEN" claim survives.

  python check_record_consistency.py --record docs/00_ACCEPTANCE_RECORD.md \
      --disposition results/05_disposition.json --out results

Writes ``results/08_record_consistency.json``.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

LABEL = "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT"

STALE_S4 = "observation-health surface (`I16-06b/health`) | **OPEN**"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", default="docs/00_ACCEPTANCE_RECORD.md")
    parser.add_argument("--disposition", default="results/05_disposition.json")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    record = Path(args.record).read_text(encoding="utf-8")
    disposition = json.loads(Path(args.disposition).read_text(encoding="utf-8"))

    checks: list[dict] = []

    def add(name: str, ok: bool, detail) -> None:
        checks.append(
            {"check": name, "status": "PASS" if ok else "FAIL", "detail": detail}
        )

    machine_status = disposition["A_health_condition"]["status"]
    machine_controls = disposition["A_health_condition"]["controls_passed"]

    add(
        "machine_disposition_says_closed",
        machine_status == "CLOSED" and machine_controls == 9,
        {"status": machine_status, "controls_passed": machine_controls},
    )

    # §1, §2, §9 must agree with the machine
    sections = {}
    for heading in ("## 1.", "## 2. A.", "## 9."):
        start = record.find(heading)
        sections[heading] = record[start:start + 2500] if start >= 0 else ""
    closed_mentions = {
        heading: ("CLOSED" in body and "abddc569" in body)
        for heading, body in sections.items()
    }
    add(
        "human_sections_agree_with_machine",
        all(closed_mentions.values()),
        closed_mentions,
    )

    # the stale §4 cell must still be present (history preserved)
    stale_present = STALE_S4 in record
    add(
        "stale_section_4_cell_preserved",
        stale_present,
        {
            "expected_text": STALE_S4,
            "present": stale_present,
            "note": "append-only: the stale cell is kept so the sequence of claims "
            "stays auditable",
        },
    )

    # §11 must name it
    correction_start = record.find("## 11. Append-only correction")
    correction = record[correction_start:] if correction_start >= 0 else ""
    names_stale = (
        "observation-health surface" in correction
        and "OPEN" in correction
        and "§4" in correction
        and "CLOSED" in correction
    )
    add(
        "correction_section_names_the_stale_cell",
        bool(correction) and names_stale,
        {
            "section_present": bool(correction),
            "names_surface": "observation-health surface" in correction,
            "names_section_4": "§4" in correction,
            "superseding_value_present": "CLOSED" in correction,
        },
    )

    # no OTHER unaddressed OPEN claim about health anywhere
    stray = []
    for match in re.finditer(r"^.*I16-06b/health.*$", record, re.MULTILINE):
        line = match.group(0)
        if "OPEN" not in line:
            continue
        if STALE_S4 in line or "State (as written)" in record[max(0, match.start() - 400):
                                                            match.start()]:
            continue
        if "## 11." in record[: match.start()]:
            continue  # inside the correction section, where OPEN is quoted history
        stray.append(line.strip())
    add(
        "no_unaddressed_open_claims",
        not stray,
        {"stray_lines": stray},
    )

    # the correction must state the authoritative value the machine reports
    add(
        "correction_matches_machine",
        machine_status == "CLOSED"
        and "**CLOSED** at `abddc569" in correction,
        {
            "machine": machine_status,
            "correction_states_closed_at_candidate": "**CLOSED** at `abddc569"
            in correction,
        },
    )

    failed = [entry["check"] for entry in checks if entry["status"] == "FAIL"]
    payload = {
        "label": LABEL,
        "task": "Task 3 - human-readable and machine-readable dispositions agree",
        "record": args.record,
        "disposition": args.disposition,
        "checks": checks,
        "passed": len(checks) - len(failed),
        "failed": failed,
        "consistent": not failed,
        "note": "a failure here withholds the final target; the stale §4 cell is "
        "expected to be present and expected to be superseded by §11",
    }

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "08_record_consistency.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(
        {
            "consistent": payload["consistent"],
            "passed": payload["passed"],
            "failed": payload["failed"],
            "checks": {entry["check"]: entry["status"] for entry in checks},
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
