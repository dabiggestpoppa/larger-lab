#!/usr/bin/env python3
"""Render the two results tables from the probe's JSON.

Tables are generated, never typed, so a row cannot drift from the control that
produced it.  Run after `probe/run_r2.py`.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
RESULTS = HERE / "results"
DOCS = HERE / "docs"

LABEL = "SECOND-AGENT TECHNICAL VERIFICATION — NOT ORGANIZATIONALLY INDEPENDENT"


def cell(value: object, limit: int = 150) -> str:
    text = str(value).replace("|", "\\|").replace("\n", " ")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def matrix() -> None:
    payload = json.loads((RESULTS / "oracle_production_matrix.json").read_text(encoding="utf-8"))
    summary = payload["summary"]
    rows = payload["rows"]
    verdicts = summary["verdicts"]
    lines = [
        "# 01 — Oracle-versus-production matrix (I01–I08)",
        "",
        LABEL,
        "",
        "The reference oracle is the frozen R1 lane imported in place; its expected outputs",
        "were not rewritten. Each row is one oracle control re-executed against the pinned",
        "candidate export `6acccb765`, with the oracle's expectation and the production",
        "observation recorded separately.",
        "",
        f"- Controls: **{summary['controls']}** (oracle controls: {summary['oracle_controls']}, one-to-one: {summary['one_to_one']})",
        f"- Agreement: **{summary['agreement']}**",
        f"- Disagreement: **{len(summary['disagreement'])}** — {', '.join(summary['disagreement']) or 'none'}",
        f"- Unsupported interface: **{len(summary['unsupported'])}** — {', '.join(summary['unsupported']) or 'none'}",
        f"- Genuine frozen-contract limitation: **{len(summary['limitation'])}** — {', '.join(summary['limitation']) or 'none'}",
        "",
        "| check | checkpoint | verdict | oracle expectation | production observation |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            f"| `{row['check_id']}` | {row['checkpoint'].replace('SENSOR-B6-', '')} | "
            f"{row['verdict']} | {cell(row['oracle_expected'])} | {cell(row['production_observed'])} |"
        )
    lines += ["", "## Verdict vocabulary", ""]
    lines += [
        "| verdict | meaning |",
        "| --- | --- |",
        "| `AGREE` | production reproduces the oracle's expected outcome |",
        "| `AGREE_DIFFERENT_ERROR_TYPE` | same refusal, different exception class |",
        "| `AGREE_DIAGNOSED_INTERFACE` | same substantive outcome through a different interface |",
        "| `DISAGREE` | production outcome differs from the oracle expectation |",
        "| `DISAGREE_DIAGNOSED_INTERFACE` | differs, and the cause is diagnosed in `03_MATERIAL_FINDINGS.md` |",
        "| `UNSUPPORTED_INTERFACE` | the candidate has no interface on which the law can be exercised |",
        "| `FROZEN_CONTRACT_LIMITATION` | the frozen text itself cannot express the oracle's state |",
        "| `ERROR` | the control did not execute (never counted as a pass) |",
        "",
        "Counts: " + ", ".join(f"`{key}` {value}" for key, value in sorted(verdicts.items())),
        "",
    ]
    (DOCS / "01_ORACLE_PRODUCTION_MATRIX.md").write_text("\n".join(lines), encoding="utf-8")


def later() -> None:
    payload = json.loads((RESULTS / "production_i09_i19.json").read_text(encoding="utf-8"))
    controls = payload["controls"]
    summary = payload["summary"]
    by_checkpoint = Counter(item["checkpoint"].replace("SENSOR-B6-", "") for item in controls)
    lines = [
        "# 02 — Independent I09–I19 and full-chain results",
        "",
        LABEL,
        "",
        "These controls were written in this lane against the published interfaces; the R1",
        "oracle covers I01–I08 only, so there is no oracle expectation to reproduce here.",
        "Every row states its own expectation, the production observation and the verdict.",
        "",
        f"- Controls: **{summary['controls']}**",
        f"- By checkpoint: " + ", ".join(f"{key} {value}" for key, value in sorted(by_checkpoint.items())),
        f"- Verdicts: " + ", ".join(f"`{key}` {value}" for key, value in sorted(summary["verdicts"].items())),
        f"- Disagreement: **{len(summary['disagreement'])}** — {', '.join(summary['disagreement']) or 'none'}",
        f"- Unsupported interface: **{len(summary['unsupported'])}**",
        f"- Errored: **{len(summary['errored'])}**",
        "",
        "| check | checkpoint | verdict | claim | production observation |",
        "| --- | --- | --- | --- | --- |",
    ]
    for item in controls:
        lines.append(
            f"| `{item['check_id']}` | {item['checkpoint'].replace('SENSOR-B6-', '')} | "
            f"{item['verdict']} | {cell(item['claim'], 120)} | {cell(item['production_observed'], 170)} |"
        )
    lines.append("")
    (DOCS / "02_I09_I19_INDEPENDENT_RESULTS.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    DOCS.mkdir(exist_ok=True)
    matrix()
    later()
    print("rendered 01 and 02")
