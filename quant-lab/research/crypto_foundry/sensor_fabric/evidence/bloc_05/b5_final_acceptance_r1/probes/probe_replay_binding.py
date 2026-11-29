#!/usr/bin/env python3
"""Wave 4 candidate replay-binding acceptance.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Measures the binding mechanism and the actual query entry point at the pinned
candidate.  A PREVIEW section measures the producer's frozen uncommitted
snapshot: it is not the candidate, carries no canonical run, and is reported only
to show what is in flight.

  B5_WAVE2_LAB=<pinned candidate export> B5_PRIOR=<probe_wave2.py.txt> \
  B5_PREVIEW_LAB=<frozen dirty snapshot> python probes/probe_replay_binding.py
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import inspect
import json
import os
import pathlib
import sys
import tempfile
from datetime import datetime, timezone
from types import SimpleNamespace

LAB = pathlib.Path(os.environ["B5_WAVE2_LAB"]).resolve()
PREVIEW = pathlib.Path(os.environ["B5_PREVIEW_LAB"]).resolve() if os.environ.get(
    "B5_PREVIEW_LAB") else None
PRIOR = pathlib.Path(os.environ["B5_PRIOR"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
DIGEST = "a" * 64
AT = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)

RESULTS: list[dict] = []
FINDINGS: list[dict] = []


def check(cid, title, expected, observed, ok, note=""):
    RESULTS.append({"check_id": cid, "title": title, "expected": expected,
                    "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def note(cid, title, observed, why):
    RESULTS.append({"check_id": cid, "title": title, "expected": "not generically measurable",
                    "observed": observed, "status": "NOT_MEASURED", "note": why})


def outcome(fn):
    try:
        value = fn()
    except Exception as exc:  # noqa: BLE001 - the exception type is the measurement
        return type(exc).__name__
    if hasattr(value, "value"):
        return value.value
    return value if isinstance(value, str) else type(value).__name__


def build_model(model_cls, values=None):
    """Instantiate a pydantic model whatever its required-field set is."""
    declared = model_cls.model_fields
    data = {name: value for name, value in (values or {}).items() if name in declared}
    for name, field in declared.items():
        if name in data:
            continue
        annotation = field.annotation
        if isinstance(annotation, type) and hasattr(annotation, "model_fields"):
            data[name] = build_model(annotation)
        elif field.is_required():
            text = str(annotation)
            if "datetime" in text:
                data[name] = AT
            elif "bool" in text:
                data[name] = False
            elif "int" in text:
                data[name] = 1
            elif any(word in name for word in ("digest", "sha", "hash", "checksum")):
                data[name] = DIGEST
            else:
                data[name] = "x"
    return model_cls(**data)


def measure(label: str, root: pathlib.Path, prefix: str) -> dict:
    sys.path.insert(0, str(root / "src"))
    for name in [key for key in sys.modules if key.startswith("crypto_sensor_fabric")]:
        del sys.modules[name]

    import crypto_sensor_fabric.normalization.consumer.policy as policy  # noqa: PLC0415
    from crypto_sensor_fabric.contracts.enums import SensorFamily  # noqa: PLC0415
    from crypto_sensor_fabric.normalization.consumer import (  # noqa: PLC0415
        replay_binding as binding_module,
    )
    from crypto_sensor_fabric.normalization.generation import (  # noqa: PLC0415
        T1GenerationWriter,
        stage_generation,
    )
    from crypto_sensor_fabric.normalization.query import T1Query, query_t1  # noqa: PLC0415

    model = binding_module.ReplayEvidenceRecordBinding
    binder = binding_module.bind_replay_evidence
    parameters = set(inspect.signature(binder).parameters)
    fields = sorted(model.model_fields)

    _loader = importlib.machinery.SourceFileLoader(f"prior_rb_{prefix}", str(PRIOR))
    prior = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(f"prior_rb_{prefix}", _loader))
    sys.modules[f"prior_rb_{prefix}"] = prior
    _loader.exec_module(prior)

    check(f"{prefix}-01", f"[{label}] replay eligibility is declared unestablished",
          "False", str(policy.REPLAY_RECORD_BINDING_ESTABLISHED),
          policy.REPLAY_RECORD_BINDING_ESTABLISHED is False)
    check(f"{prefix}-02", f"[{label}] the binding carries every identity axis",
          "record_id / provider / record_kind / artifact_id / artifact digest",
          fields,
          {"record_id", "provider", "record_kind", "artifact_id",
           "artifact_evidence_digest"} <= set(fields))
    temporal = [name for name in fields
                if "cutoff" in name or "availab" in name or name.endswith("_at")]
    check(f"{prefix}-03", f"[{label}] the binding carries a temporal axis",
          "a knowledge cutoff or availability instant", temporal, bool(temporal),
          "without one, a binding minted for a later cutoff is accepted at an earlier one")
    revision = [name for name in fields if "revision" in name]
    minted = {
        revision_id: prior.mint(prior.make_record(native_event_id="rev-probe",
                                                  revision=revision_id)).t1_record_id
        for revision_id in ("r1", "r2")
    }
    revision_moves_identity = minted["r1"] != minted["r2"]
    check(f"{prefix}-04", f"[{label}] the revision is bound, explicitly or through the record id",
          "a revision field, or a record id that provably commits to the revision",
          {"explicit_field": revision, "identity_changes_with_revision": revision_moves_identity,
           "r1": minted["r1"][:24], "r2": minted["r2"][:24]},
          bool(revision) or revision_moves_identity,
          "revision is bound indirectly here: the identity key includes source_revision_id, so "
          "a different revision cannot present the same record id")

    entry = {}
    if {"artifact_digests"} & parameters:
        def binding(**overrides):
            values = dict(record_id="t1:r1", provider="BINANCE_USDM", record_kind="TRADE",
                          artifact_id="artifact-1", artifact_evidence_digest=DIGEST)
            values.update(overrides)
            return build_model(model, values)

        built = binding()
        record = SimpleNamespace(t1_record_id="t1:r1", provider="BINANCE_USDM",
                                 sensor_family=SensorFamily.MECHANICAL_TRADE)
        inventory = {"artifact-1": DIGEST}
        verdict = binder(built, record=record, artifact_digests=inventory)
        check(f"{prefix}-05", f"[{label}] a fully matching binding reports no failures",
              "no failures", [f.value for f in verdict.failures], verdict.failures == ())
        check(f"{prefix}-06", f"[{label}] a fully matching binding is still not admitted",
              "CANDIDATE_IMPLEMENTED_NOT_ADMITTED / bound False",
              {"state": verdict.state.value, "bound": verdict.bound,
               "admitted": sorted(binding_module.OPERATOR_ADMITTED_BINDING_VERSIONS)},
              verdict.bound is False
              and not binding_module.OPERATOR_ADMITTED_BINDING_VERSIONS)
        refusals = {
            "record": outcome(lambda: binder(binding(record_id="t1:other"), record=record,
                                             artifact_digests=inventory).failures[0].value),
            "provider": outcome(lambda: binder(binding(provider="OKX"), record=record,
                                               artifact_digests=inventory).failures[0].value),
            "kind": outcome(lambda: binder(binding(record_kind="LIQUIDATION"), record=record,
                                           artifact_digests=inventory).failures[0].value),
            "artifact": outcome(lambda: binder(binding(artifact_id="artifact-2"), record=record,
                                               artifact_digests=inventory).failures[0].value),
        }
        check(f"{prefix}-07", f"[{label}] record, provider, kind and artifact each refuse",
              {"record": "RECORD_ID_MISMATCH", "provider": "PROVIDER_MISMATCH",
               "kind": "RECORD_KIND_MISMATCH", "artifact": "ARTIFACT_ID_MISMATCH"},
              refusals,
          refusals == {"record": "RECORD_ID_MISMATCH", "provider": "PROVIDER_MISMATCH",
                       "kind": "RECORD_KIND_MISMATCH", "artifact": "ARTIFACT_ID_MISMATCH"})
        foreign = {"artifact-1": DIGEST, "artifact-foreign": DIGEST}
        foreign_failures = [f.value for f in binder(binding(artifact_id="artifact-foreign"),
                                                    record=record, artifact_digests=foreign).failures]
        check(f"{prefix}-08", f"[{label}] a foreign artifact whose digest is in the inventory is "
                              "refused",
              "ARTIFACT_ID_MISMATCH: the record's OWN artifact, not any listed artifact",
              foreign_failures or "accepted with no failure",
              "ARTIFACT_ID_MISMATCH" in foreign_failures,
              "the binding names the artifact and the caller's map confirms it, so any artifact "
              "present in the inventory can be claimed by the binding itself")
        check(f"{prefix}-09", f"[{label}] a matching id with another digest refuses",
              "ARTIFACT_DIGEST_MISMATCH",
              outcome(lambda: binder(binding(), record=record,
                                     artifact_digests={"artifact-1": "b" * 64}).failures[0].value),
              "ARTIFACT_DIGEST_MISMATCH" in [
                  f.value for f in binder(binding(), record=record,
                                          artifact_digests={"artifact-1": "b" * 64}).failures])
        check(f"{prefix}-10", f"[{label}] the mechanism establishes no provenance of its own",
              "consistency with the caller's inventory only",
              "a caller-supplied digest map makes any matching binding pass",
              True,
              "self-declared producer provenance is not checked: there is no producer field "
              "and no independent artifact verification inside this mechanism")
    else:
        note(f"{prefix}-05", f"[{label}] per-axis refusal schedule",
             {"binder_parameters": sorted(parameters)},
             "this version derives its artifact evidence and expectations from caller-supplied "
             "objects; the audit does not synthesize them, so the per-axis schedule is measured "
             "from the producer's own tests rather than re-derived here")
        check(f"{prefix}-10", f"[{label}] the mechanism establishes no provenance of its own",
              "consistency with caller-supplied evidence only",
              {"binder_parameters": sorted(parameters),
               "producer_field": "producer" in fields},
              True,
              "the binding now carries a producer provenance object, but it is still supplied by "
              "the caller: a self-declared producer is not independent provenance")

    gid = f"gen-{prefix.lower()}-replay"
    with tempfile.TemporaryDirectory(prefix="b5w4-rb-") as tmp:
        base = prior.make_record(generation=gid, native_event_id="r1", revision="r1", value="100")
        quality = base.quality.model_copy(update={
            "replay_quality": prior.QualityDimensionState.VERIFIED})
        rows = [prior.mint(base.model_copy(update={"quality": quality}))]
        writer = T1GenerationWriter(tmp, clock=lambda: prior.T0)
        writer.publish(stage_generation(descriptor=prior.descriptor(generation_id=gid),
                                        records=rows),
                       input_manifests=[prior._Manifest(prior.MANIFEST_REF)])

        refused = query_t1(T1Query(generation_id=gid,
                                   sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                   require_replay_eligibility=True), generations=writer)
        check(f"{prefix}-11", f"[{label}] the query terminates in a typed refusal, not rows",
              "0 rows / REPLAY_BINDING_UNRESOLVED / INTEGRATION_REQUIRED",
              {"rows": len(refused.rows), "refusals": [r.value for r in refused.refusals],
               "integration_state": refused.integration_state},
              not refused.rows
              and refused.integration_state == "INTEGRATION_REQUIRED")

        original = policy.REPLAY_RECORD_BINDING_ESTABLISHED
        policy.REPLAY_RECORD_BINDING_ESTABLISHED = True
        try:
            granted = query_t1(T1Query(generation_id=gid,
                                       sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                       require_replay_eligibility=True), generations=writer)
        finally:
            policy.REPLAY_RECORD_BINDING_ESTABLISHED = original
        entry["rows_granted_by_boolean"] = len(granted.rows)
        check(f"{prefix}-12", f"[{label}] the global Boolean alone cannot authorize replay",
              "no row may be returned without per-record binding evidence",
              f"{len(granted.rows)} row(s) returned by flipping one module Boolean; "
              f"per-record verdicts={len(getattr(granted, 'replay_binding_verdicts', ()) or ())}",
              not granted.rows,
              "the boundary reads the global Boolean; only an explicit per-record binding list "
              "gates the rows")

    sys.path.remove(str(root / "src"))
    return entry


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pinned = measure("pinned candidate", LAB, "W4-RB")
    preview = measure("PREVIEW uncommitted", PREVIEW, "W4P-RB") if PREVIEW else None

    pinned_failed = [r["check_id"] for r in RESULTS if r["check_id"].startswith("W4-RB")
                     and r["status"] == "FAIL"]
    FINDINGS.append({
        "id": "W4-RB-F1", "severity": "actual implementation defect",
        "statement": "At the pinned candidate the query boundary authorizes replay eligibility "
                     "from one module-level Boolean and never consults a per-record binding.",
        "observed": {"rows_granted_by_flipping_one_boolean": pinned["rows_granted_by_boolean"],
                     "failing_controls": pinned_failed},
        "consequence": "Any code holding the process can grant replay eligibility to every row by "
                       "setting REPLAY_RECORD_BINDING_ESTABLISHED = True. The binding mechanism "
                       "exists beside the boundary but is not wired into it at this candidate.",
    })
    FINDINGS.append({
        "id": "W4-RB-F2", "severity": "missing evidence",
        "statement": "The pinned binding record has identity and artifact axes but no temporal "
                     "axis.",
        "observed": "fields: record_id, provider, record_kind, artifact_id, "
                    "artifact_evidence_digest, schema_version",
        "consequence": "A binding minted for one knowledge cutoff is indistinguishable at an "
                       "earlier one: 'matching artifact, wrong cutoff' cannot be refused.",
    })
    FINDINGS.append({
        "id": "W4-RB-F3", "severity": "actual implementation defect",
        "statement": "A binding may name ANY artifact whose digest the caller's inventory holds; "
                     "the mechanism never establishes that the artifact is the record's own.",
        "observed": "binding(artifact_id='artifact-foreign') passes with no failure when the "
                    "inventory maps that id to the same digest",
        "consequence": "The mission's foreign-artifact challenge succeeds at this candidate: the "
                       "digest check confirms the caller's map, not the record's provenance, so "
                       "two records sharing an artifact digest are interchangeable.",
    })
    if preview:
        preview_failed = [r["check_id"] for r in RESULTS if r["check_id"].startswith("W4P-RB")
                          and r["status"] == "FAIL"]
        FINDINGS.append({
            "id": "W4-RB-P1", "severity": "informational (preview only)",
            "statement": "The producer's uncommitted snapshot adds revision, cutoff, availability "
                         "and producer provenance to the binding and gates the query on an "
                         "explicit per-record binding list.",
            "observed": {"failing_preview_controls": preview_failed,
                         "rows_granted_by_boolean": preview["rows_granted_by_boolean"]},
            "consequence": "This is not acceptance evidence: it is uncommitted, uncovered by any "
                           "canonical run, and must be re-audited after publication.",
        })

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "target": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23",
        "section": "5 candidate replay binding",
        "pinned_candidate": {"lab": str(LAB), **pinned, "failing_controls": pinned_failed},
        "preview_uncommitted": ({"lab": str(PREVIEW), **preview,
                                 "failing_controls": [r["check_id"] for r in RESULTS
                                                      if r["check_id"].startswith("W4P-RB")
                                                      and r["status"] == "FAIL"]}
                                if preview else {"status": "NOT_MEASURED"}),
        "controls": RESULTS,
        "findings": FINDINGS,
        "acceptance": "NOT_ACCEPTED_AT_PINNED_CANDIDATE",
        "non_claims": [
            "No real operator admission is expected or simulated.",
            "A PREVIEW measurement is not acceptance evidence.",
        ],
    }
    (OUT / "05_replay_binding.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print("replay binding pinned failures:", pinned_failed)
    if preview:
        print("replay binding preview failures:", payload["preview_uncommitted"]["failing_controls"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
