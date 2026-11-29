#!/usr/bin/env python3
"""Wave 4 final I21 properties and the aggregated acceptance record.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

I21 is measured here; every other section is aggregated from the JSON this
package already produced, so the final record cannot say more than the probes
measured.

  B5_WAVE2_LAB=<pinned candidate export> B5_PRIOR=<probe_wave2.py.txt> \
  python probes/probe_final_package.py
"""

from __future__ import annotations

import hashlib
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import sys
import tempfile

LAB = pathlib.Path(os.environ["B5_WAVE2_LAB"]).resolve()
PRIOR = pathlib.Path(os.environ["B5_PRIOR"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
sys.path.insert(0, str(LAB / "src"))

from crypto_sensor_fabric.contracts.enums import SensorFamily  # noqa: E402
from crypto_sensor_fabric.normalization.generation import (  # noqa: E402
    GenerationPublicationError,
    GenerationRefusal,
    T1GenerationWriter,
    stage_generation,
)
from crypto_sensor_fabric.normalization.query import (  # noqa: E402
    QueryRevisionMode,
    T1Query,
    query_t1,
)

_loader = importlib.machinery.SourceFileLoader("prior_fin", str(PRIOR))
prior = importlib.util.module_from_spec(importlib.util.spec_from_loader("prior_fin", _loader))
sys.modules["prior_fin"] = prior
_loader.exec_module(prior)

RESULTS: list[dict] = []

#: How each finding from the sections above is classified for the operator.
CATEGORY = {
    "RL-F1": "Frozen scope limitation",
    "W3C-F2": "Frozen scope limitation",
    "W4-F3-F1": "Actual implementation defect",
    "W4-I14-F1": "Frozen scope limitation",
    "W4-RB-F1": "Actual implementation defect",
    "W4-RB-F3": "Actual implementation defect",
    "W4-RB-F2": "Missing evidence",
    "W4-RB-F3": "Actual implementation defect",
    "W4-CU-F1": "Actual implementation defect",
    "W4-CU-F2": "Missing evidence",
    "W4-I20-F1": "Missing evidence",
    "W4-I20-F2": "Missing evidence",
    "W4-I22-F1": "Frozen scope limitation",
    "W4-I22-F2": "Actual implementation defect",
    "W4-I08-F1": "Missing operator authority",
    "W4-W1-F1": "Environmental assurance limitation",
    "W4-I18-F1": "Environmental assurance limitation",
}


def check(cid, title, expected, observed, ok, note=""):
    RESULTS.append({"check_id": cid, "title": title, "expected": expected,
                    "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def i21() -> dict:
    gid1, gid2 = "gen-w4-i21-a", "gen-w4-i21-b"
    with tempfile.TemporaryDirectory(prefix="b5w4-i21-") as tmp:
        writer = T1GenerationWriter(tmp, clock=lambda: prior.T0)
        first_row = prior.mint(prior.make_record(generation=gid1, native_event_id="i21-a"))
        writer.publish(stage_generation(descriptor=prior.descriptor(generation_id=gid1),
                                        records=[first_row]),
                       input_manifests=[prior._Manifest(prior.MANIFEST_REF)])
        second_row = prior.mint(prior.make_record(generation=gid2, native_event_id="i21-b"))
        receipt = writer.publish(
            stage_generation(descriptor=prior.descriptor(generation_id=gid2),
                             records=[second_row], corrections_of=gid1),
            input_manifests=[prior._Manifest(prior.MANIFEST_REF)])

        check("W4-I21-01", "a correction is additive and names the generation it corrects",
              gid1, receipt.corrections_of, receipt.corrections_of == gid1)
        check("W4-I21-02", "both the original and the correction still verify",
              "both VERIFIED",
              {"original": writer.verify(gid1).verified,
               "correction": writer.verify(gid2).verified},
              writer.verify(gid1).verified and writer.verify(gid2).verified)

        def q(gid):
            return query_t1(T1Query(generation_id=gid,
                                    sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                    revision_mode=QueryRevisionMode.LATEST_VERIFIED,
                                    knowledge_cutoff=prior.T0), generations=writer)

        original_ids = q(gid1).record_ids()
        corrected_ids = q(gid2).record_ids()
        check("W4-I21-03", "each generation answers under its own id and borrows nothing",
              "each query returns only its own row",
              {"original": len(original_ids), "correction": len(corrected_ids),
               "cross_contamination": bool(set(original_ids) & set(corrected_ids))},
              original_ids == (first_row.t1_record_id,)
              and corrected_ids == (second_row.t1_record_id,))

        foreign = prior.mint(prior.make_record(generation=gid1, native_event_id="i21-f"))
        try:
            stage_generation(descriptor=prior.descriptor(generation_id=gid2), records=[foreign])
            refusal = None
        except GenerationPublicationError as exc:
            refusal = exc.refusal
        check("W4-I21-04", "a row of another generation cannot enter a generation",
              "RECORD_GENERATION_MISMATCH", getattr(refusal, "value", None),
              refusal is GenerationRefusal.RECORD_GENERATION_MISMATCH)

        removed = query_t1(T1Query(generation_id=gid2,
                                   sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                   providers=("OKX",), venues=("DERIBIT",),
                                   knowledge_cutoff=prior.T0), generations=writer)
        check("W4-I21-05", "a removed scope is a typed absence, never a zero",
              "SCOPE_NOT_OBSERVED with no row",
              [(a.reason, len(a.record_ids)) for a in removed.absences],
              not removed.rows
              and any(a.reason == "SCOPE_NOT_OBSERVED" for a in removed.absences))
    return {"correction_chain": [gid1, gid2],
            "properties": ["additive correction", "dual verification", "no borrowing",
                           "foreign row refused", "typed absence"]}


def load(name: str) -> dict:
    path = OUT / name
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def digest_of(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    i21_properties = i21()

    reference = load("01_reference_lock.json")
    wave3 = load("02_wave3_canonical_reconciliation.json")
    f3 = load("03_f3_f4_closure.json")
    i14 = load("04_i14_range.json")
    binding = load("05_replay_binding.json")
    custody = load("06_custody_authority.json")
    i22 = load("07_i22_and_i08.json")
    i20 = load("08_i20_matrix.json")

    findings = []
    for section, payload in (("reference", reference), ("wave3", wave3), ("f3_f4", f3),
                             ("i14", i14), ("binding", binding), ("custody", custody),
                             ("i22_i08", i22), ("i20", i20)):
        for finding in payload.get("findings") or []:
            informational = str(finding.get("severity", "")).startswith("informational")
            findings.append({**finding,
                             "section": section,
                             "category": (
                                 "INFORMATIONAL (not a blocker)" if informational else
                                 CATEGORY.get(finding.get("id"),
                                              "Missing operator authority"))})
    findings.append({
        "id": "W4-W1-F1", "section": "wave1", "severity": "material",
        "category": "Environmental assurance limitation",
        "statement": "The Wave 1 JUnit, partition and guard-baseline artifacts were never "
                     "supplied, so those three Wave 1 checks remain unverifiable.",
        "observed": wave3.get("wave1_residual"),
        "consequence": "Wave 1 stays reconciled at 22/25 with three documented package "
                       "limitations; none of them is repaired by Wave 3's equivalent bundle.",
    })
    categories: dict[str, list[str]] = {}
    for finding in findings:
        if finding["category"].startswith("INFORMATIONAL"):
            continue
        categories.setdefault(finding["category"], []).append(finding["id"])

    wave1_checks = wave3.get("wave1_residual", {})
    summary = {
        "wave1_canonical": {
            "status": "RECONCILED_WITH_THREE_PACKAGE_LIMITATIONS",
            "checks": "22/25 from R3, unchanged",
            "residual": wave1_checks.get("status"),
            "one_node_difference": "retired parametrization case; reconciliation accepted and "
                                   "not repeated",
        },
        "wave3_canonical": {
            "status": "ANCHORED_COMPLETE_GREEN_REPRODUCED",
            "checks": f"{wave3.get('checks_passed')}/{wave3.get('checks_total')}",
            "accounting": wave3.get("accounting"),
            "tested_candidate": "ba714debd6bfb454fdb6461232fcb9e2c5980235",
            "publication": "8744ae6fd48a2a027ad8401191659c36c8794bd7",
            "equivalence": "identical production and test bytes",
        },
        "w2_f3_f4": {
            "original_counterexample": f3.get("original_counterexample"),
            "controls": f"{f3.get('controls_passed')}/{f3.get('controls_total')}",
            "f3": "CLOSED for one excluded record per scope; OPEN for several exclusion reasons "
                  "in one scope",
            "f4": "CLOSED at this candidate",
        },
        "i14": {
            "pinned": i14.get("pinned_candidate"),
            "status": "UNSUPPORTED_AT_PINNED_CANDIDATE",
            "preview": i14.get("preview_uncommitted", {}).get("status"),
        },
        "replay_binding": {
            "acceptance": binding.get("acceptance"),
            "failing_controls": binding.get("pinned_candidate", {}).get("failing_controls"),
        },
        "custody_authority": {
            "acceptance": custody.get("acceptance", {}).get("status"),
            "controls": f"{custody.get('controls_total', 0) - custody.get('controls_failed', 0)}"
                        f"/{custody.get('controls_total')}",
        },
        "i20": {
            "fixtures": i20.get("preservation", {}).get("total"),
            "families": i20.get("mechanical_families_represented"),
            "classifications": i20.get("classification_counts"),
        },
        "i22": {
            "controls_failed": i22.get("controls_failed"),
            "status": i22.get("i22", {}).get("status"),
        },
        "i08": i22.get("i08", {}).get("status"),
        "i21": i21_properties,
    }

    blockers = [
        {"blocker": "Replay eligibility is authorized by a global Boolean",
         "finding": "W4-RB-F1", "category": "Actual implementation defect",
         "closure": "wire the query boundary to per-record binding verdicts and remove the "
                    "global-Boolean grant path"},
        {"blocker": "A foreign artifact whose digest is in the inventory binds without failure",
         "finding": "W4-RB-F3", "category": "Actual implementation defect",
         "closure": "derive the artifact set from the record's own lineage and refuse any "
                    "artifact the record did not cite"},
        {"blocker": "Several exclusion reasons in one scope collapse to one reported record",
         "finding": "W4-F3-F1", "category": "Actual implementation defect",
         "closure": "report every excluded record with its own reason instead of the largest "
                    "reason group"},
        {"blocker": "A revoked custody grant is ignored when a valid grant precedes it",
         "finding": "W4-CU-F1", "category": "Actual implementation defect",
         "closure": "evaluate every record for the source and let revocation dominate"},
        {"blocker": "record_factory may replace verified economic content after lineage "
                    "verification",
         "finding": "W4-I22-F2", "category": "Actual implementation defect",
         "closure": "re-verify the assembled content against the lineage verdict, or restrict "
                    "the factory to a family projection that cannot change values"},
        {"blocker": "I14 range continuity has no contract at the pinned candidate",
         "finding": "W4-I14-F1", "category": "Frozen scope limitation",
         "closure": "the producer's uncommitted range classifier must be published and re-audited"},
        {"blocker": "I20 fixtures have no production execution",
         "finding": "W4-I20-F2", "category": "Missing evidence",
         "closure": "run each approved fixture through its production normalizer and record the "
                    "result beside the capture"},
        {"blocker": "I08 has no operator decision",
         "finding": "W4-I08-F1", "category": "Missing operator authority",
         "closure": "the operator signs the decision record; no engineering artefact substitutes"},
    ]

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "mission": "SENSOR-B5-WAVE4-FINAL-INDEPENDENT-ACCEPTANCE-R1",
        "target_requested": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23",
        "target_reported": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_NOT_READY_FOR_I23",
        "summary": summary,
        "findings": findings,
        "categories": categories,
        "blockers": blockers,
        "i23": {
            "recommendation": "NOT_READY",
            "actual_defects_open": len(categories.get("Actual implementation defect", [])),
            "missing_evidence": len(categories.get("Missing evidence", [])),
            "missing_operator_authority": len(categories.get("Missing operator authority", [])),
            "frozen_scope_limitations": len(categories.get("Frozen scope limitation", [])),
            "environmental_limitations": len(categories.get(
                "Environmental assurance limitation", [])),
            "would_be_ready_when": [row["closure"] for row in blockers],
        },
        "gate_dispositions": {
            "LINEAGE_GATE": "NOT_CLOSED",
            "REPLAY_RECORD_BINDING_ESTABLISHED": False,
            "DUPLICATE_REVISION_GATE": "NOT_EARNED",
            "REPLAY_SAFETY_GATE": "NOT_EARNED",
            "GOLDEN_T0_T1_GATE": "NOT_EARNED",
            "UNIT_GATE": "OPEN",
            "note": "no gate is moved by this audit; the canonical green run is a regression "
                    "result",
        },
        "artifact_digests": {
            name: digest_of(OUT / name) for name in sorted(p.name for p in OUT.glob("*.json"))
            if (OUT / name).is_file()
        },
        "non_claims": [
            "No production change, no manifest activation, no source authorization.",
            "No methodology admission, no provider self-ratification, no merge.",
            "No Bloc 6 advancement and no P3 reopening.",
        ],
    }
    (OUT / "09_final_acceptance.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    failed = [row["check_id"] for row in RESULTS if row["status"] != "PASS"]
    print(f"I21/final: {len(RESULTS) - len(failed)}/{len(RESULTS)} controls passed")
    print(f"categories: { {k: len(v) for k, v in categories.items()} }")
    print(f"target reported: {payload['target_reported']}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
