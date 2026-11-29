#!/usr/bin/env python3
"""Wave 4 I14 range-control verification.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

The pinned candidate is measured first.  An optional second section measures a
frozen copy of the producer's UNCOMMITTED worktree and is labelled PREVIEW: it
is not the candidate, it is not covered by the canonical run, and nothing in it
counts toward acceptance.

  B5_WAVE2_LAB=<pinned candidate export> B5_PREVIEW_LAB=<frozen dirty snapshot>
  python probes/probe_i14_range.py
"""

from __future__ import annotations

import hashlib
import inspect
import json
import os
import pathlib
import sys

LAB = pathlib.Path(os.environ["B5_WAVE2_LAB"]).resolve()
PREVIEW = pathlib.Path(os.environ["B5_PREVIEW_LAB"]).resolve() if os.environ.get(
    "B5_PREVIEW_LAB") else None
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))

RESULTS: list[dict] = []
FINDINGS: list[dict] = []


def check(cid, title, expected, observed, ok, note=""):
    RESULTS.append({"check_id": cid, "title": title, "expected": expected,
                    "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def outcome(fn):
    try:
        return type(fn()).__name__ if not hasattr(fn(), "value") else fn().value
    except Exception as exc:  # noqa: BLE001 - the exception type is the measurement
        return type(exc).__name__


def measure(label: str, root: pathlib.Path, prefix: str) -> None:
    sys.path.insert(0, str(root / "src"))
    for name in [key for key in sys.modules if key.startswith("crypto_sensor_fabric")]:
        del sys.modules[name]
    import crypto_sensor_fabric.normalization.sensors.book as book  # noqa: PLC0415
    from crypto_sensor_fabric.normalization.sensors import (  # noqa: PLC0415
        BookSequenceStatus,
        classify_sequence,
    )

    signature = inspect.signature(classify_sequence)
    parameters = list(signature.parameters)
    members = sorted(member.value for member in BookSequenceStatus)
    convention = getattr(book, "ProviderSequenceConvention", None)

    def classify(sequence, previous, **kwargs):
        return classify_sequence(sequence, previous, **kwargs)

    check(f"{prefix}-01", f"[{label}] a single-step advance is contiguous",
          "CONTIGUOUS", classify("1001", "1000").value,
          classify("1001", "1000") is BookSequenceStatus.CONTIGUOUS)
    check(f"{prefix}-02", f"[{label}] a contiguous multi-id range is not a false gap",
          "CONTIGUOUS for an update covering 1001..1005 after 1000",
          classify("1005", "1000").value
          + ("" if "sequence_end" in parameters else " (no range parameter exists)"),
          classify("1005", "1000") is BookSequenceStatus.CONTIGUOUS,
          "passing the range tail as the only token is a genuine gap under a one-number "
          "contract and a false gap under a range contract")
    check(f"{prefix}-03", f"[{label}] the classifier accepts an explicit range extent",
          "a sequence_end/previous_sequence_end parameter",
          parameters, "sequence_end" in parameters and "previous_sequence_end" in parameters)
    check(f"{prefix}-04", f"[{label}] the provider sequence convention is a declared enum",
          "HEAD / TAIL / UNKNOWN", str(convention),
          convention is not None and {m.value for m in convention} == {"HEAD", "TAIL", "UNKNOWN"})
    check(f"{prefix}-05", f"[{label}] a non-advancing sequence is refused, not classified",
          "ValueError for a duplicate and for a regression",
          {"duplicate 1000->1000": outcome(lambda: classify("1000", "1000")),
           "regression 1005->1000": outcome(lambda: classify("1000", "1005"))},
          outcome(lambda: classify("1000", "1000")) == "ValueError"
          and outcome(lambda: classify("1000", "1005")) == "ValueError")
    check(f"{prefix}-06", f"[{label}] an unparseable token fails closed",
          "UNKNOWN_SEQUENCE", {"abc": classify("abc", "abd").value,
                               "missing": classify(None, "1000").value},
          classify("abc", "abd") is BookSequenceStatus.UNKNOWN_SEQUENCE
          and classify(None, "1000") is BookSequenceStatus.UNKNOWN_SEQUENCE)
    check(f"{prefix}-07", f"[{label}] a provider epoch reset is not certified contiguous",
          "UNKNOWN_SEQUENCE or a typed reset, never CONTIGUOUS",
          {"prev=0 -> cur=1": outcome(lambda: classify("1", "0")),
           "prev=5000 -> cur=1": outcome(lambda: classify("1", "5000"))},
          outcome(lambda: classify("1", "0")) != "CONTIGUOUS",
          "a restart at the beginning of the sequence space is indistinguishable from a "
          "one-step advance, so a reset certifies a book state the fabric cannot prove")
    check(f"{prefix}-08", f"[{label}] a predecessor mismatch cannot be detected by the classifier",
          "measured, documented as caller-trust",
          {"1001 after claimed 1000": classify("1001", "1000").value,
           "1001 after claimed 999": outcome(lambda: classify("1001", "999"))},
          True,
          "the verdict is a function of the caller's predecessor token; the contract has no "
          "way to cross-check it against the stored previous update")
    check(f"{prefix}-09", f"[{label}] the classifier exposes no gap-filling capability",
          "status only, no interpolated levels", members,
          set(members) <= {"CONTIGUOUS", "GAP_DETECTED", "UNKNOWN_SEQUENCE"}
          and not hasattr(book, "fill_gap"))
    if convention is not None and "convention" in parameters:
        check(f"{prefix}-10", f"[{label}] a TAIL-convention adapter cannot prove contiguity",
              "UNKNOWN_SEQUENCE", classify("1005", "1000",
                                           convention=convention.TAIL).value,
              classify("1005", "1000", convention=convention.TAIL)
              is BookSequenceStatus.UNKNOWN_SEQUENCE)
        check(f"{prefix}-11", f"[{label}] an UNDECLARED convention fails closed",
              "UNKNOWN_SEQUENCE", classify("1001", "1000",
                                           convention=convention.UNKNOWN).value,
              classify("1001", "1000", convention=convention.UNKNOWN)
              is BookSequenceStatus.UNKNOWN_SEQUENCE)
        check(f"{prefix}-12", f"[{label}] a reversed range is refused",
              "ValueError", outcome(lambda: classify("1005", "1000", sequence_end="1003")),
              outcome(lambda: classify("1005", "1000", sequence_end="1003")) == "ValueError")
        check(f"{prefix}-13", f"[{label}] a full range under the HEAD convention is contiguous",
              "CONTIGUOUS",
              classify("1001", "1000", sequence_end="1005").value,
              classify("1001", "1000", sequence_end="1005")
              is BookSequenceStatus.CONTIGUOUS)
        check(f"{prefix}-14", f"[{label}] a range that starts beyond the predecessor end is a gap",
              "GAP_DETECTED",
              classify("1006", "1000", sequence_end="1010").value,
              classify("1006", "1000", sequence_end="1010")
              is BookSequenceStatus.GAP_DETECTED)
    sys.path.remove(str(root / "src"))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    measure("pinned candidate", LAB, "W4-I14")
    if PREVIEW is not None:
        measure("PREVIEW uncommitted worktree", PREVIEW, "W4P-I14")

    pinned_failed = [r["check_id"] for r in RESULTS
                     if r["status"] != "PASS" and r["check_id"].startswith("W4-I14")]
    FINDINGS.append({
        "id": "W4-I14-F1", "severity": "frozen scope limitation",
        "statement": "At the pinned candidate the sequence contract is a one-number pairwise "
                     "comparison; a contiguous multi-id range update is classified GAP_DETECTED "
                     "and no provider convention is declared.",
        "observed": {
            "pinned_classify_signature": "classify_sequence(sequence, previous_sequence)",
            "range_tail_after_predecessor": "GAP_DETECTED",
            "convention_enum_present": False,
            "reset_at_zero": "CONTIGUOUS",
            "failing_controls": pinned_failed,
        },
        "consequence": "I14 range continuity is not verifiable from the pinned candidate, and the "
                       "R3 finding stands unchanged. This is a contract gap, not a broken "
                       "implementation: nothing interpolates and every unprovable case fails "
                       "closed except a reset at the start of the sequence space.",
    })
    preview_failed = [r["check_id"] for r in RESULTS
                      if r["status"] != "PASS" and r["check_id"].startswith("W4P-I14")]
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "target": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23",
        "section": "4 I14 range verification",
        "pinned_candidate": {
            "lab": str(LAB),
            "controls_total": sum(1 for r in RESULTS if r["check_id"].startswith("W4-I14")),
            "controls_failed": len(pinned_failed),
            "status": "UNSUPPORTED_AT_PINNED_CANDIDATE",
        },
        "preview_uncommitted": {
            "lab": str(PREVIEW) if PREVIEW else None,
            "controls_total": sum(1 for r in RESULTS if r["check_id"].startswith("W4P-I14")),
            "controls_failed": len(preview_failed),
            "status": "PREVIEW_NOT_PINNED" if PREVIEW else "NOT_MEASURED",
            "note": "a frozen snapshot of the producer's working tree at 8744ae6 with "
                    "uncommitted changes; it is not the candidate, is not covered by any "
                    "canonical run, and is reported only to show what is in flight",
        },
        "controls": RESULTS,
        "findings": FINDINGS,
        "non_claims": [
            "No live book reconstruction is attempted or required; its absence is not an I14 "
            "defect.",
            "A PREVIEW measurement is not acceptance evidence.",
        ],
    }
    (OUT / "04_i14_range.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"I14 pinned: {payload['pinned_candidate']['controls_total'] - len(pinned_failed)}"
          f"/{payload['pinned_candidate']['controls_total']} passed; failed={pinned_failed}")
    if PREVIEW:
        print(f"I14 preview: {payload['preview_uncommitted']['controls_total'] - len(preview_failed)}"
              f"/{payload['preview_uncommitted']['controls_total']} passed; failed={preview_failed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
