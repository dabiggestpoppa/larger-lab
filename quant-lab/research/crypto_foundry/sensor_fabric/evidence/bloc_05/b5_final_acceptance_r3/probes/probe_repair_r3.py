#!/usr/bin/env python3
"""Targeted reattack of Agent 1's residual repair.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

The two residuals the mission names are reattacked at the repair SHA, together
with the repair's own new branches (empty collection, partial coverage,
duplicate bindings, binding order, the consumer hook) and mutations of the
economic content while identity and lineage are held fixed.

  B5_WAVE2_LAB=<repair worktree>/quant-lab B5_PRIOR=<probe_wave2.py.txt>
  python probes/probe_repair_r3.py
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
from datetime import timedelta
from decimal import Decimal

LAB = pathlib.Path(os.environ["B5_WAVE2_LAB"]).resolve()
sys.path.insert(0, str(LAB / "src"))
PRIOR = pathlib.Path(os.environ["B5_PRIOR"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))

_loader = importlib.machinery.SourceFileLoader("prior_r3t", str(PRIOR))
prior = importlib.util.module_from_spec(importlib.util.spec_from_loader("prior_r3t", _loader))
sys.modules["prior_r3t"] = prior
_loader.exec_module(prior)

from crypto_sensor_fabric.contracts.enums import SensorFamily  # noqa: E402
from crypto_sensor_fabric.normalization.consumer import policy, replay_binding as rb  # noqa: E402
from crypto_sensor_fabric.normalization.generation import (  # noqa: E402
    T1GenerationWriter,
    stage_generation,
)
from crypto_sensor_fabric.normalization.models import NativeQuantity  # noqa: E402
from crypto_sensor_fabric.normalization.query import (  # noqa: E402
    QueryRevisionMode,
    T1Query,
    query_t1,
)
from crypto_sensor_fabric.normalization.query.golden_replay import (  # noqa: E402
    GoldenReplayError,
    run_golden_replay,
)
from crypto_sensor_fabric.normalization.sensors import T1OpenInterestRecord  # noqa: E402

RESULTS: list[dict] = []
CUTOFF = prior._dt(5)
GID = "gen-r3-repair"


def check(cid, title, expected, observed, ok, note=""):
    RESULTS.append({"check_id": cid, "title": title, "expected": expected,
                    "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def outcome(fn):
    try:
        fn()
        return "no refusal"
    except Exception as exc:  # noqa: BLE001 - the refusal is the measurement
        return type(exc).__name__ + ":" + str(exc)[:160]


def build(tmp, specs):
    rows = [prior.mint(prior.make_record(generation=GID, **spec)) for spec in specs]
    writer = T1GenerationWriter(tmp, clock=lambda: prior.T0)
    writer.publish(stage_generation(descriptor=prior.descriptor(generation_id=GID),
                                    records=rows),
                   input_manifests=[prior._Manifest(prior.MANIFEST_REF)])
    return writer, rows


def q(**kw):
    return T1Query(generation_id=GID, sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                   revision_mode=kw.pop("revision_mode", QueryRevisionMode.AS_KNOWN_THEN),
                   knowledge_cutoff=kw.pop("cutoff", CUTOFF), **kw)


def binding_for(record, *, kind="OPEN_INTEREST", cutoff=None, revision=None):
    lineage = record.lineage
    refs = tuple(lineage.raw_projection_refs) + tuple(lineage.acquisition_refs)
    artifacts = rb.verified_artifacts_for(
        record, approved_artifacts={ref: lineage.evidence_blob_hashes[0] for ref in refs})
    artifact_id = next(iter(artifacts.artifact_digests))
    return (
        rb.ReplayEvidenceRecordBinding(
            record_id=record.t1_record_id,
            provider=record.provider,
            record_kind=kind,
            artifact_id=artifact_id,
            artifact_evidence_digest=artifacts.artifact_digests[artifact_id],
            source_revision_id=revision or record.source_revision_id,
            knowledge_cutoff=cutoff or CUTOFF,
            evidence_available_at=record.time.market_available_at,
            producer=rb.ProducerProvenance(
                producer_id=artifacts.producer_id,
                producer_version=artifacts.producer_version,
                evidence_chain_digest=artifacts.evidence_chain_digest,
            ),
        ),
        artifacts,
    )


def _set_flag(value):
    policy.REPLAY_RECORD_BINDING_ESTABLISHED = value


def section_replay():
    original_flag = policy.REPLAY_RECORD_BINDING_ESTABLISHED
    original_kinds = dict(rb._RECORD_KINDS)
    original_admitted = rb.OPERATOR_ADMITTED_BINDING_VERSIONS
    try:
        # The binding model validates its kind against the live map, so the family
        # has to be mapped before any binding for it can even be constructed.
        rb._RECORD_KINDS["MECHANICAL_OPEN_INTEREST"] = "OPEN_INTEREST"
        rb.OPERATOR_ADMITTED_BINDING_VERSIONS = frozenset({rb.REPLAY_BINDING_SCHEMA_VERSION})
        with tempfile.TemporaryDirectory(prefix="b5r3-rb-") as tmp:
            writer, rows = build(tmp, [
                {"native_event_id": "a", "value": "100", "available_hours": 0},
                {"native_event_id": "b", "value": "200", "available_hours": 0},
            ])

            _set_flag(False)
            plain = query_t1(q(require_replay_eligibility=True), generations=writer)
            check("R-01", "without bindings and with the flag false the query refuses",
                  "0 rows / REPLAY_BINDING_UNRESOLVED",
                  {"rows": len(plain.rows), "refusals": [r.value for r in plain.refusals],
                   "state": plain.integration_state},
                  not plain.rows
                  and "REPLAY_BINDING_UNRESOLVED" in [r.value for r in plain.refusals]
                  and plain.integration_state == "INTEGRATION_REQUIRED")

            _set_flag(True)
            granted = query_t1(q(require_replay_eligibility=True), generations=writer)
            check("R-02", "a true module Boolean with no bindings grants nothing",
                  "0 rows, no row exists on the capability flag",
                  {"rows": len(granted.rows),
                   "verdicts": len(granted.replay_binding_verdicts),
                   "refusals": [r.value for r in granted.refusals]},
                  not granted.rows
                  and "REPLAY_BINDING_UNRESOLVED" in [r.value for r in granted.refusals],
                  "the Wave 4 R2 residual: the flag is a capability, not an authorization")

            empty = query_t1(q(require_replay_eligibility=True), generations=writer,
                             replay_bindings=())
            check("R-03", "an explicitly empty binding collection refuses",
                  "0 rows, one unbound verdict per selected row, INTEGRATION_REQUIRED",
                  {"rows": len(empty.rows), "verdicts": len(empty.replay_binding_verdicts),
                   "bound": [v.bound for v in empty.replay_binding_verdicts],
                   "state": empty.integration_state},
                  not empty.rows and bool(empty.replay_binding_verdicts)
                  and not any(v.bound for v in empty.replay_binding_verdicts)
                  and empty.integration_state == "INTEGRATION_REQUIRED")

            # A binding that names another revision still cannot authorize the row.
            wrong_rev, artifacts = binding_for(rows[0], revision="rev-someone-else")
            mismatch = query_t1(q(require_replay_eligibility=True), generations=writer,
                                replay_bindings=(wrong_rev,), replay_artifacts=artifacts,
                                replay_cutoff=CUTOFF)
            check("R-04", "a binding for another revision leaves the row unbound",
                  "0 rows / SOURCE_REVISION_MISMATCH",
                  {"rows": len(mismatch.rows),
                   "failures": [list(v.failures) for v in mismatch.replay_binding_verdicts]},
                  not mismatch.rows and any(
                      "SOURCE_REVISION_MISMATCH" in v.failures
                      for v in mismatch.replay_binding_verdicts))

            # The positive branch: a per-record binding under a labelled synthetic
            # admission.  The shipped admission set is restored afterwards.
            first_binding, first_artifacts = binding_for(rows[0])
            second_binding, second_artifacts = binding_for(rows[1])

            single = query_t1(q(require_replay_eligibility=True), generations=writer,
                              replay_bindings=(first_binding,),
                              replay_artifacts=first_artifacts, replay_cutoff=CUTOFF)
            check("R-05", "a valid per-record binding is returned and nothing else is",
                  "1 row == record a, bound, no integration state",
                  {"rows": [r[:14] for r in single.record_ids()],
                   "bound": [v.bound for v in single.replay_binding_verdicts],
                   "state": single.integration_state},
                  single.record_ids() == (rows[0].t1_record_id,)
                  and single.replay_binding_verdicts[0].bound is True
                  and single.integration_state == "INTEGRATION_REQUIRED")

            duplicates = query_t1(q(require_replay_eligibility=True), generations=writer,
                                  replay_bindings=(first_binding, first_binding),
                                  replay_artifacts=first_artifacts, replay_cutoff=CUTOFF)
            check("R-06", "two bindings for one record are a contradiction, not first-wins",
                  "0 rows / DUPLICATE_BINDINGS",
                  {"rows": len(duplicates.rows),
                   "failures": [list(v.failures) for v in duplicates.replay_binding_verdicts]},
                  not duplicates.rows and "DUPLICATE_BINDINGS"
                  in duplicates.replay_binding_verdicts[0].failures)

            # Both rows bound, supplied in both orders.
            artifacts_both = rb.VerifiedArtifactEvidence(
                record_id=first_artifacts.record_id,
                source_revision_id=first_artifacts.source_revision_id,
                producer_id=first_artifacts.producer_id,
                producer_version=first_artifacts.producer_version,
                evidence_chain_digest=first_artifacts.evidence_chain_digest,
                artifact_digests={**first_artifacts.artifact_digests,
                                  **second_artifacts.artifact_digests})
            forward = query_t1(q(require_replay_eligibility=True), generations=writer,
                               replay_bindings=(first_binding, second_binding),
                               replay_artifacts=artifacts_both, replay_cutoff=CUTOFF)
            reverse = query_t1(q(require_replay_eligibility=True), generations=writer,
                               replay_bindings=(second_binding, first_binding),
                               replay_artifacts=artifacts_both, replay_cutoff=CUTOFF)
            forward_map = {v.record_id: (v.bound, tuple(v.failures))
                           for v in forward.replay_binding_verdicts}
            reverse_map = {v.record_id: (v.bound, tuple(v.failures))
                           for v in reverse.replay_binding_verdicts}
            check("R-07", "the verdict is independent of the order bindings arrive in",
                  "same rows and same per-record verdicts in both orders",
                  {"forward": sorted(forward.record_ids()),
                   "reverse": sorted(reverse.record_ids())},
                  forward.record_ids() == reverse.record_ids() and forward_map == reverse_map)

            # The consumer entry applies the same law.
            consumer = object.__new__(policy.TrustConsumerPolicy)
            evidence = types.SimpleNamespace(
                record_binding=None,
                revision=types.SimpleNamespace(
                    selected=[types.SimpleNamespace(source_revision_id="rev-1", known_from=prior.T0)],
                    excluded=[]),
                market_available_at=prior.T0,
            )
            record = types.SimpleNamespace(
                source_revision_id="rev-1", provider="BINANCE_USDM",
                sensor_family=SensorFamily.MECHANICAL_TRADE,
                time=types.SimpleNamespace(market_available_at=prior.T0))
            _set_flag(True)
            refusal = consumer._bind_replay(evidence, record, CUTOFF)
            check("R-08", "the consumer hook refuses acknowledged-but-unbound evidence",
                  "REPLAY_BLOCKED",
                  getattr(refusal[0], "value", refusal[0]) if refusal else None,
                  bool(refusal) and refusal[0] is policy.ConsumerRefusalReason.REPLAY_BLOCKED)
    finally:
        policy.REPLAY_RECORD_BINDING_ESTABLISHED = original_flag
        rb._RECORD_KINDS.clear()
        rb._RECORD_KINDS.update(original_kinds)
        rb.OPERATOR_ADMITTED_BINDING_VERSIONS = original_admitted


def section_economic():
    def pair(name, value="100"):
        record = prior.make_record(generation=GID, native_event_id=name, revision="r1",
                                   value=value)
        return record, prior.wired_source(record)

    def run(root, *, factory=None, pairs=None):
        return run_golden_replay(
            descriptor=prior.descriptor(generation_id=GID),
            pairs=pairs or [pair("e1"), pair("e2", "200")],
            query=T1Query(generation_id=GID,
                          sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                          revision_mode=QueryRevisionMode.LATEST_VERIFIED,
                          knowledge_cutoff=prior.T0),
            generations=T1GenerationWriter(root, clock=lambda: prior.T0),
            record_factory=factory,
            input_manifests=[prior._Manifest(prior.MANIFEST_REF)])

    with tempfile.TemporaryDirectory(prefix="b5r3-e0-") as a, \
            tempfile.TemporaryDirectory(prefix="b5r3-e1-") as b, \
            tempfile.TemporaryDirectory(prefix="b5r3-e2-") as c, \
            tempfile.TemporaryDirectory(prefix="b5r3-e3-") as d, \
            tempfile.TemporaryDirectory(prefix="b5r3-e4-") as e:
        baseline = run(pathlib.Path(a))

        def keep_identity_change_value(stamped):
            return stamped.model_copy(update={"oi_native_value": Decimal("999")})

        def keep_identity_change_quantity(stamped):
            return stamped.model_copy(update={
                "native_values": (NativeQuantity(native_field_name="oi",
                                                 native_value=Decimal("999")),)})

        def keep_identity_drop_field(stamped):
            payload = stamped.model_dump(mode="json")
            payload.pop("source_revision_id")
            return types.SimpleNamespace(**payload)

        value = outcome(lambda: run(pathlib.Path(b), factory=keep_identity_change_value))
        check("R-09", "the same record id with an altered economic value is refused",
              "GoldenReplayError, never a published golden result",
              value, value.startswith("GoldenReplayError"),
              "identity and lineage are unchanged by construction: model_copy only rewrites "
              "oi_native_value, which deterministic identity deliberately excludes")

        quantity = outcome(lambda: run(pathlib.Path(c), factory=keep_identity_change_quantity))
        check("R-10", "the same record id with an altered native quantity is refused",
              "GoldenReplayError",
              quantity, quantity.startswith("GoldenReplayError"),
              "native_values is the price/quantity carrier; only its value changes")

        dropped = outcome(lambda: run(pathlib.Path(d), factory=keep_identity_drop_field))
        check("R-11", "a reshaped record that drops a validated field is refused",
              "GoldenReplayError with a named field",
              dropped, dropped.startswith("GoldenReplayError") and "source_revision_id" in dropped)

        positive = run(pathlib.Path(e))
        check("R-12", "the unchanged positive path is deterministic and queryable",
              "2 assembled == queried, no refusals, generation verified",
              {"assembled": len(positive.assembled_record_ids),
               "queried": len(positive.query_row_ids),
               "refusals": list(positive.refusal_values),
               "verified": positive.generation_verified},
              len(positive.assembled_record_ids) == 2
              and set(positive.assembled_record_ids) == set(positive.query_row_ids)
              and not positive.refusal_values and positive.generation_verified is True)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    section_replay()
    section_economic()
    failed = [row["check_id"] for row in RESULTS if row["status"] != "PASS"]
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "3 targeted reattack of the residual repair",
        "publication": os.environ.get("B5_PUBLICATION",
                                      "14eaa8f5b4a7b46b1ceb0188cada5d1cec408ea9"),
        "lab": str(LAB),
        "synthetic_authority": "the positive binding controls patch the admission set for the "
                               "duration of one probe and restore it; the shipped set stays empty",
        "controls_total": len(RESULTS),
        "controls_passed": len(RESULTS) - len(failed),
        "controls_failed": failed,
        "controls": RESULTS,
        "findings": [],
    }
    (OUT / "03b_repair_reattack.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    print(f"repair reattack: {len(RESULTS) - len(failed)}/{len(RESULTS)} passed; failing {failed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
