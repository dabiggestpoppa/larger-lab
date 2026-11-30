#!/usr/bin/env python3
"""Replay-binding and custody challenges at the final candidate.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Every control builds its own synthetic record; no operator admission is used or
simulated.  The mission's axes are measured one at a time: foreign artifact with
a digest the caller's inventory holds, self-declared producer provenance,
matching identity with the wrong source revision, wrong cutoff, future
availability, and the global-Boolean override at the query entry point.

  B5_WAVE2_LAB=<export at 12298a610>/quant-lab B5_PRIOR=<probe_wave2.py.txt>
  python probes/probe_binding_final.py
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import types
from datetime import datetime, timedelta, timezone
from decimal import Decimal

LAB = pathlib.Path(os.environ["B5_WAVE2_LAB"]).resolve()
sys.path.insert(0, str(LAB / "src"))
PRIOR = pathlib.Path(os.environ["B5_PRIOR"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))

_loader = importlib.machinery.SourceFileLoader("prior_bf", str(PRIOR))
prior = importlib.util.module_from_spec(importlib.util.spec_from_loader("prior_bf", _loader))
sys.modules["prior_bf"] = prior
_loader.exec_module(prior)

from crypto_sensor_fabric.contracts.enums import SensorFamily  # noqa: E402
from crypto_sensor_fabric.normalization.consumer import policy, replay_binding as rb  # noqa: E402
from crypto_sensor_fabric.normalization.generation import (  # noqa: E402
    T1GenerationWriter, stage_generation,
)
from crypto_sensor_fabric.normalization.query import (  # noqa: E402
    QueryRevisionMode, T1Query, query_t1,
)

CUTOFF = prior._dt(5)
DIGEST = "a" * 64
RESULTS: list[dict] = []


def check(cid, title, expected, observed, ok, note="", status=None):
    RESULTS.append({"check_id": cid, "title": title, "expected": expected,
                    "observed": observed, "status": status or ("PASS" if ok else "FAIL"),
                    "note": note})


def build(tmp, gid, specs):
    rows = [prior.mint(prior.make_record(generation=gid, **spec)) for spec in specs]
    writer = T1GenerationWriter(tmp, clock=lambda: prior.T0)
    writer.publish(stage_generation(descriptor=prior.descriptor(generation_id=gid),
                                    records=rows),
                   input_manifests=[prior._Manifest(prior.MANIFEST_REF)])
    return writer, rows


def artifacts(row, *, artifact_id="artifact-1", digest=DIGEST, producer_id="audit-producer"):
    return rb.VerifiedArtifactEvidence(
        record_id=row.t1_record_id, source_revision_id=row.source_revision_id,
        producer_id=producer_id, producer_version="1",
        evidence_chain_digest="c" * 64, artifact_digests={artifact_id: digest})


def binding(row, *, artifact_id="artifact-1", digest=DIGEST, cutoff=None,
            available=None, producer_id="audit-producer", record_id=None,
            revision=None):
    return rb.ReplayEvidenceRecordBinding(
        record_id=record_id or row.t1_record_id, provider=row.provider, record_kind="TRADE",
        artifact_id=artifact_id, artifact_evidence_digest=digest,
        source_revision_id=revision or row.source_revision_id,
        knowledge_cutoff=cutoff or CUTOFF,
        evidence_available_at=available or (CUTOFF - timedelta(hours=1)),
        producer=rb.ProducerProvenance(producer_id=producer_id, producer_version="1",
                                       evidence_chain_digest="c" * 64))


def failures(verdict) -> list[str]:
    return [f.value for f in verdict.failures]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="b5final-bind-") as tmp:
        gid = "gen-final-binding"
        writer, rows = build(tmp, gid, [
            {"native_event_id": "a", "value": "100", "available_hours": 0},
            {"native_event_id": "b", "value": "200", "available_hours": 0},
        ])
        row = rows[0]
        view = types.SimpleNamespace(
            t1_record_id=row.t1_record_id, provider=row.provider,
            sensor_family=SensorFamily.MECHANICAL_TRADE,
            source_revision_id=row.source_revision_id)

        ok = rb.bind_replay_evidence(binding(row), record=view,
                                     artifacts=artifacts(row), expected_cutoff=CUTOFF,
                                     expected_revision_id=row.source_revision_id)
        check("BF-01", "a fully matching binding reports no failure but is not admitted",
              "[] / bound False / empty admission set",
              {"failures": failures(ok), "bound": ok.bound,
               "admitted": sorted(rb.OPERATOR_ADMITTED_BINDING_VERSIONS)},
              not failures(ok) and ok.bound is False
              and not rb.OPERATOR_ADMITTED_BINDING_VERSIONS)

        foreign = rb.bind_replay_evidence(
            binding(row, artifact_id="artifact-foreign"), record=view,
            artifacts=artifacts(row), expected_cutoff=CUTOFF,
            expected_revision_id=row.source_revision_id)
        check("BF-02", "a foreign artifact whose digest the caller's inventory holds is refused",
              "ARTIFACT_ID_MISMATCH", failures(foreign),
              "ARTIFACT_ID_MISMATCH" in failures(foreign),
              "the artifact set is the record's derived evidence, not a caller map")

        wrong_digest = rb.bind_replay_evidence(
            binding(row, digest="b" * 64), record=view,
            artifacts=artifacts(row), expected_cutoff=CUTOFF,
            expected_revision_id=row.source_revision_id)
        check("BF-03", "a matching artifact id with another digest is refused",
              "ARTIFACT_DIGEST_MISMATCH", failures(wrong_digest),
              "ARTIFACT_DIGEST_MISMATCH" in failures(wrong_digest))

        wrong_id = rb.bind_replay_evidence(
            binding(row, record_id="t1:" + "0" * 40), record=view,
            artifacts=artifacts(row), expected_cutoff=CUTOFF)
        check("BF-04", "a different record identity is refused",
              "RECORD_ID_MISMATCH", failures(wrong_id),
              "RECORD_ID_MISMATCH" in failures(wrong_id))

        wrong_rev = rb.bind_replay_evidence(
            binding(row, revision="r9"), record=view, artifacts=artifacts(row),
            expected_cutoff=CUTOFF, expected_revision_id=row.source_revision_id)
        check("BF-05", "the same identity with the wrong source revision is refused",
              "SOURCE_REVISION_MISMATCH", failures(wrong_rev),
              "SOURCE_REVISION_MISMATCH" in failures(wrong_rev))

        wrong_cutoff = rb.bind_replay_evidence(
            binding(row, cutoff=CUTOFF + timedelta(hours=6)), record=view,
            artifacts=artifacts(row), expected_cutoff=CUTOFF,
            expected_revision_id=row.source_revision_id)
        check("BF-06", "a binding minted for another cutoff is refused",
              "CUTOFF_MISMATCH", failures(wrong_cutoff),
              "CUTOFF_MISMATCH" in failures(wrong_cutoff))

        future = rb.bind_replay_evidence(
            binding(row, available=CUTOFF + timedelta(minutes=1)), record=view,
            artifacts=artifacts(row), expected_cutoff=CUTOFF,
            expected_revision_id=row.source_revision_id)
        check("BF-07", "evidence available after the knowledge cutoff is refused",
              "FUTURE_AVAILABILITY", failures(future),
              "FUTURE_AVAILABILITY" in failures(future),
              "no future observation may authorize a historical answer")

        bad_producer = rb.bind_replay_evidence(
            binding(row, producer_id="another-producer"), record=view,
            artifacts=artifacts(row), expected_cutoff=CUTOFF,
            expected_revision_id=row.source_revision_id)
        check("BF-08", "a producer that disagrees with the verified evidence is refused",
              "PRODUCER_PROVENANCE_MISMATCH", failures(bad_producer),
              "PRODUCER_PROVENANCE_MISMATCH" in failures(bad_producer))

        self_declared = rb.bind_replay_evidence(
            binding(row, producer_id="self-declared"), record=view,
            artifacts=artifacts(row, producer_id="self-declared"),
            expected_cutoff=CUTOFF, expected_revision_id=row.source_revision_id)
        check("BF-09", "the mechanism establishes provenance of its own",
              "an independently verified producer roster would be needed to refute a "
              "self-declared producer",
              {"failures": failures(self_declared), "bound": self_declared.bound},
              bool(failures(self_declared)),
              "a caller can declare any producer on BOTH objects and the check agrees with "
              "itself; this is a guarantee boundary, not an operator grant",
              status="LIMITATION")

        original = policy.REPLAY_RECORD_BINDING_ESTABLISHED
        policy.REPLAY_RECORD_BINDING_ESTABLISHED = True
        try:
            granted = query_t1(
                T1Query(generation_id=gid, sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                        revision_mode=QueryRevisionMode.AS_KNOWN_THEN,
                        knowledge_cutoff=CUTOFF, require_replay_eligibility=True),
                generations=writer)
        finally:
            policy.REPLAY_RECORD_BINDING_ESTABLISHED = original
        check("BF-10", "the global Boolean at the query entry point cannot grant replay eligibility",
              "0 rows / REPLAY_BINDING_UNRESOLVED",
              {"rows": len(granted.rows),
               "refusals": [r.value for r in granted.refusals],
               "verdicts": len(granted.replay_binding_verdicts or ())},
              not granted.rows and "REPLAY_BINDING_UNRESOLVED" in
              [r.value for r in granted.refusals])

        early = rb.bind_replay_evidence(
            binding(row, available=CUTOFF + timedelta(hours=1)), record=view,
            artifacts=artifacts(row), expected_cutoff=CUTOFF + timedelta(hours=1),
            expected_revision_id=row.source_revision_id)
        check("BF-11", "advancing both the cutoff and availability is not a replay at the earlier cutoff",
              "CUTOFF_MISMATCH against the earlier expectation",
              failures(early),
              "CUTOFF_MISMATCH" in failures(early),
              "a later-cutoff binding cannot be presented as evidence for an earlier query")

    passed = sum(1 for r in RESULTS if r["status"] == "PASS")
    failed = sum(1 for r in RESULTS if r["status"] == "FAIL")
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "5 candidate replay binding",
        "candidate": "12298a610d8490f1f5272c8806015faec37c3af2",
        "controls": RESULTS,
        "checks_passed": passed,
        "checks_total": len(RESULTS),
        "acceptance": "ACCEPTED_WITH_GUARANTEE_BOUNDARY" if failed == 0
                      else "NOT_ACCEPTED",
        "findings": [
            {
                "id": "BF-G1",
                "category": "Missing evidence",
                "statement": "Producer provenance is checked for internal agreement, not against an "
                             "operator-ratified producer roster; a caller that declares the same "
                             "producer on both objects is accepted.",
                "consequence": "The binding proves the record's own consistency; independent producer "
                               "authority remains an operator decision and is absent.",
            },
            {
                "id": "BF-G2",
                "category": "Frozen scope limitation",
                "statement": "Only TRADE and LIQUIDATION records carry a binding record kind, so OI, "
                             "funding, positioning, basis and book families cannot be bound.",
                "consequence": "Replay eligibility is fail-closed for those families (no binding can be "
                               "minted), but their golden replay cannot be authorized either.",
            },
        ],
        "non_claims": [
            "No operator admission, manifest activation or source authorization is exercised.",
            "Synthetic mechanism tests are not source authorization.",
        ],
    }
    (OUT / "04_replay_binding_final.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"binding: {passed}/{len(RESULTS)} passed ({failed} failed, "
          f"{sum(1 for r in RESULTS if r['status'] == 'LIMITATION')} limitation)")
    for row in RESULTS:
        if row["status"] == "FAIL":
            print(f"  FAIL {row['check_id']}: {row['title']} -- {row['observed']}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())