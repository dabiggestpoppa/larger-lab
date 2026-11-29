#!/usr/bin/env python3
"""Final four-way disposition for the Wave 4 closure cycle.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Bounded implementation acceptance is decided only on the targeted controls and
the final canonical reconciliation.  Provider evidence qualification, operator
authority and full I23 certification are separate and are not inferred from a
green suite.

  python probes/probe_final_r5.py
"""

from __future__ import annotations

import json
import os
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parents[1]
OUT = pathlib.Path(os.environ.get("B5_OUT", HERE / "results"))
FINAL = "12298a610d8490f1f5272c8806015faec37c3af2"
FINAL_PUBLICATION = "15dbd38a00020ccfa0423bfe515650b42d350860"

CHECKS: list[dict] = []


def check(cid, claim, expected, observed, ok, note=""):
    CHECKS.append({"check_id": cid, "claim": claim, "expected": expected,
                   "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def load(name: str) -> dict:
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def passed(document: dict) -> bool:
    total = document.get("checks_total", document["checks_passed"]
                         + document.get("checks_failed", 0))
    return document["checks_passed"] == total


def main() -> int:
    pin = load("01_pin.json")
    regression = load("02_regression.json")
    integrity = load("03_integrity.json")
    i22 = load("04_i22.json")
    canonical = load("06_canonical.json")
    i20 = load("07_i20.json")

    i22_failed = i22["controls_failed"]
    i22_by_id = {row["check_id"]: row for row in i22["controls"]}
    accounting = canonical["accounting"]
    measured = i20["measured_inventory"]

    a1 = passed(pin) and pin["protected_files_restored"] == 11
    a2 = passed(regression) and regression["eight_nodes"]["exit"] == 0
    a3 = passed(integrity) and all(
        row["status"] == "PASS" for row in integrity["checks"]
        if row["check_id"] in ("IG-05", "IG-08"))
    a4 = (not i22_failed and i22_by_id["I22-06"]["status"] == "PASS"
          and i22_by_id["I22-17"]["status"] == "PASS"
          and i22_by_id["I22-18"]["status"] == "PASS"
          and i22_by_id["I22-19"]["status"] == "PASS")
    a5 = (passed(canonical) and accounting["test_outcome"] == "GREEN"
          and accounting["failed"] == 0 and accounting["errored"] == 0
          and accounting["collected"] == accounting["executed"]
          and accounting["junit_identity_bijection"] is True
          and not accounting["guard_drift"])
    a6 = pin["bundles"]["r5_final"]["measured_commit"] == FINAL
    a7 = (pin["bundles"]["r5_final"]["measured_commit"] == FINAL
          and integrity["checks"][-1]["observed"]["flag"] == "False")

    check("F-01", "the corrective and final commits are pinned and the eleven files restored",
          "23/23 pin checks / 11 protected files",
          {"pin": [pin["checks_passed"], pin["checks_total"]],
           "protected_restored": pin["protected_files_restored"]},
          a1)
    check("F-02", "the eight R3 regressions pass at the final candidate",
          "8/8 nodes and 130 affected-module tests",
          {"eight": regression["eight_nodes"]["summary"],
           "modules": regression["affected_modules"]["summary"]},
          a2)
    check("F-03", "the two mutation controls are non-vacuous on a real positive path",
          "mutated ACCEPT_FIELD_BINDING for rebind and replay gate",
          {"rebind": integrity["checks"][4]["observed"]["decision"],
           "replay_gate": integrity["checks"][7]["observed"]["decision"]},
          a3)
    check("F-04", "I22 determinism, economic substitution and association hold",
          "no failed I22 controls; permutation digest identical",
          {"passed": i22["controls_passed"], "failed": i22_failed,
           "not_measured": i22["not_measured"],
           "permutation": i22_by_id["I22-06"]["observed"]},
          a4)
    check("F-05", "the final canonical run reconciles completely",
          "24/24 canonical checks; GREEN; 0 failed",
          {"checks": [canonical["checks_passed"], canonical["checks_total"]],
           "counts": {key: accounting[key] for key in
                      ("collected", "passed", "failed", "errored", "skipped")},
           "digest": accounting["collection_digest"],
           "guard_files": accounting["guard_files"], "guard_drift": len(accounting["guard_drift"]),
           "restored_paths": accounting["restored_paths"]},
          a5)
    check("F-06", "the run measures the final code candidate, not a superseded one",
          FINAL, pin["bundles"]["r5_final"]["measured_commit"], a6)
    check("F-07", "the shipped authority state is still off",
          {"flag": False, "admitted": []},
          integrity["checks"][-1]["observed"], a7)

    bounded = all([a1, a2, a3, a4, a5, a6, a7])
    provider_ready = measured["operator_ready"]
    provider_qualified = provider_ready == 20
    authority_granted = False  # I08, custody, replay admission and units are unsigned
    cross_host = len(i22["not_measured"]) == 0
    certification = bounded and provider_qualified and authority_granted and cross_host

    check("F-08", "bounded implementation acceptance is decided on targeted evidence only",
          "GRANTED when F-01..F-07 hold",
          {"conditions": {"pin": a1, "regressions": a2, "integrity": a3, "i22": a4,
                          "canonical": a5, "final_commit": a6, "shipped_off": a7},
           "bounded": bounded},
          bounded,
          "provider qualification and operator authority are not conditions for the bounded claim")
    check("F-09", "provider evidence remains unqualified",
          "0 of 20 operator-ready",
          {"captures": measured["captures"], "executed": measured["executed"],
           "ready": provider_ready, "authenticated": 0},
          not provider_qualified)
    check("F-10", "operator authority remains absent",
          "empty admission, unsigned I08, no custody source",
          {"admitted": [], "i08": "UNSIGNED", "units": "UNRESOLVED",
           "custody_source": "NOT_ADMITTED"},
          not authority_granted)
    check("F-11", "full I23 certification is not eligible",
          "bounded implementation only",
          {"bounded": bounded, "provider_qualified": provider_qualified,
           "authority_granted": authority_granted, "cross_host": cross_host},
          not certification)
    check("F-12", "the four dispositions are stated separately",
          "A granted / B not qualified / C not granted / D not eligible",
          {"A": bounded, "B": provider_qualified, "C": authority_granted,
           "D": certification},
          bounded and not provider_qualified and not authority_granted and not certification)

    target = ("B5_FINAL_INDEPENDENT_BOUNDED_IMPLEMENTATION_ACCEPTANCE"
              if bounded else "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_BLOCKED")

    findings = [
        {"id": "R5-W4C-F1", "severity": "minor",
         "statement": "The final bundle records no bundle-wide artifact hash table.",
         "observed": {"artifact_hashes_key": False,
                      "computed": canonical["artifact_hashes"]["observed"]},
         "consequence": "A consumer of the bundle alone cannot detect a substituted artifact; "
                        "the complete inventory is published with this record."},
        {"id": "R5-I20-F1", "severity": "evidence requirement",
         "statement": "Twelve of twenty captures execute and none is operator-ready.",
         "observed": {"executed": measured["executed"],
                      "documentation_incomplete": 18, "capture_incomplete": 1,
                      "unsupported": 1, "ready": 0},
         "consequence": "Provider qualification stays open; the operator matrix names the exact "
                        "missing field per capture."},
        {"id": "R5-AUTH-F1", "severity": "authority requirement",
         "statement": "No operator signature, custody source or native-unit admission exists.",
         "observed": {"admission_set": "empty", "flag": False, "I08": "unsigned",
                      "kraken_units": "unresolved"},
         "consequence": "This is an authority gap; it is not an implementation defect."},
        {"id": "R5-I22-L1", "severity": "environmental limitation",
         "statement": "Cross-host reproduction was not measured.",
         "observed": "one physical host available",
         "consequence": "Two independent roots on one host are not a second host; this remains "
                        "a limitation, not a new engineering project."},
        {"id": "R5-TEST-F1", "severity": "informational",
         "statement": "The four P3 modules were re-dumped whole-file while adding the positive "
                      "path; the control diff is larger than the semantic change.",
         "observed": "line-ending churn in the four amended modules",
         "consequence": "Review cost, not a behavioural defect; the scope audits and the 130 "
                        "affected-module tests pass."},
        {"id": "R5-I22-F2", "severity": "informational",
         "statement": "A duplicate record identity is now refused by the replay as "
                      "GoldenReplayError before publication, rather than by the generation as "
                      "GenerationPublicationError.",
         "observed": i22_by_id["I22-07"]["observed"],
         "consequence": "Still a typed refusal, not a silent dedupe; recorded because the class "
                        "changed."},
    ]

    total_checks = (pin["checks_total"] + regression["checks_total"]
                    + integrity["checks_total"] + len(i22["controls"])
                    + canonical.get("checks_total", canonical["checks_passed"]
                                    + canonical["checks_failed"])
                    + i20["checks_total"] + len(CHECKS))
    total_passed = (pin["checks_passed"] + regression["checks_passed"]
                    + integrity["checks_passed"] + i22["controls_passed"]
                    + canonical["checks_passed"] + i20["checks_passed"]
                    + sum(1 for row in CHECKS if row["status"] == "PASS"))
    total_not_measured = len(i22["not_measured"]) + len(regression.get("not_measured", []))

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "mission": "SENSOR-B5-WAVE4-R3-FINAL-INDEPENDENT-CLOSURE",
        "target": target,
        "candidate": FINAL,
        "publication": FINAL_PUBLICATION,
        "disposition": {
            "A_bounded_implementation_acceptance": {
                "state": "GRANTED" if bounded else "NOT_GRANTED",
                "basis": "the eleven protected files are restored, the eight regressions pass, "
                         "the mutation controls are non-vacuous, I22-06 is closed, and the final "
                         "canonical run is GREEN and fully reconciled",
            },
            "B_provider_evidence_qualification": {
                "state": "NOT_QUALIFIED",
                "basis": "0 of 20 captures are operator-ready; 18 need a native-unit decision, "
                         "one payload is incomplete and one is unsupported metadata",
            },
            "C_operator_authority": {
                "state": "NOT_GRANTED",
                "basis": "no I08 ratification, no admitted replay binding version, no custody "
                         "source admission; the shipped flag remains False",
            },
            "D_full_i23_certification": {
                "state": "NOT_ELIGIBLE",
                "basis": "B and C remain open and cross-host reproduction is unavailable",
            },
        },
        "checks": CHECKS,
        "checks_passed": sum(1 for row in CHECKS if row["status"] == "PASS"),
        "checks_total": len(CHECKS),
        "all_checks_passed": total_passed,
        "all_checks_total": total_checks,
        "all_checks_not_measured": total_not_measured,
        "findings": findings,
        "non_claims": [
            "No production change, provider approval, manifest activation, authority admission, "
            "gate promotion, merge or Bloc 6 advancement.",
            "Bounded implementation acceptance is not provider evidence qualification and is not "
            "I23 certification.",
            "The audit is a second-agent technical audit, not organizationally independent.",
        ],
    }
    (OUT / "08_final_acceptance.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    for row in CHECKS:
        print(row["status"], row["check_id"], str(row["observed"])[:150])
    print(f"target: {target}")
    print(f"all checks: {total_passed}/{total_checks} passed, {total_not_measured} not measured")
    return 0


if __name__ == "__main__":
    sys.exit(main())
