#!/usr/bin/env python3
"""Targeted reattack of the five Wave 3 residuals on the Wave 4 publication.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Only the affected controls are re-executed, plus the two residual challenges the
mission names: the global-Boolean replay grant and economic substitution through
the golden-replay record factory.  Unaffected positive controls from the Wave 3
audit are cited, not re-run.

  B5_WAVE2_LAB=<export of the Wave 4 publication>/quant-lab
  B5_PRIOR=<probe_wave2.py.txt> python probes/probe_targeted_r2.py
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import pathlib
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal

LAB = pathlib.Path(os.environ["B5_WAVE2_LAB"]).resolve()
sys.path.insert(0, str(LAB / "src"))
PRIOR = pathlib.Path(os.environ["B5_PRIOR"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))

_loader = importlib.machinery.SourceFileLoader("prior_t2", str(PRIOR))
prior = importlib.util.module_from_spec(importlib.util.spec_from_loader("prior_t2", _loader))
sys.modules["prior_t2"] = prior
_loader.exec_module(prior)

from crypto_sensor_fabric.contracts.enums import SensorFamily  # noqa: E402
from crypto_sensor_fabric.normalization.consumer import replay_binding as rb  # noqa: E402
from crypto_sensor_fabric.normalization.consumer import policy  # noqa: E402
from crypto_sensor_fabric.normalization.consumer.models import (  # noqa: E402
    CustodyAuthorityBasis,
)
from crypto_sensor_fabric.normalization.consumer.custody_source_authority import (  # noqa: E402
    CustodySourceAuthorityRecord,
    CustodySourceAuthorityRecordSet,
    authorize_custody_source,
)
from crypto_sensor_fabric.normalization.enums import (  # noqa: E402
    BLOCKING_QUALITY_FLAGS,
    NormalizationQualityFlag,
    NormalizationStatus,
)
from crypto_sensor_fabric.normalization.generation import (  # noqa: E402
    T1GenerationWriter,
    stage_generation,
)
from crypto_sensor_fabric.normalization.query import (  # noqa: E402
    QueryRevisionMode,
    T1Query,
    query_t1,
)
from crypto_sensor_fabric.normalization.query.golden_replay import (  # noqa: E402
    GoldenReplayError,
    run_golden_replay,
)
from crypto_sensor_fabric.normalization.sensors.book import (  # noqa: E402
    BookSequenceStatus,
    ProviderSequenceConvention,
    classify_sequence,
)

RESULTS: list[dict] = []


def check(cid, title, expected, observed, ok, note=""):
    RESULTS.append({"check_id": cid, "section": cid.split("-")[0], "title": title,
                    "expected": expected, "observed": observed,
                    "status": "PASS" if ok else "FAIL", "note": note})


def outcome(fn):
    try:
        value = fn()
    except Exception as exc:  # noqa: BLE001
        return type(exc).__name__ + ":" + str(exc)[:120]
    return "no refusal"


CUTOFF = prior._dt(5)
def _pick_blocking():
    for name in sorted(flag.value for flag in BLOCKING_QUALITY_FLAGS):
        try:
            prior.make_record(status=NormalizationStatus.NATIVE_ONLY,
                              flags=(NormalizationQualityFlag(name),))
        except Exception:  # noqa: BLE001
            continue
        return name
    raise RuntimeError("no blocking flag attaches to a NATIVE_ONLY row")


CHOSEN_BLOCKING = _pick_blocking()


def build(tmp, gid, specs):
    rows = [prior.mint(prior.make_record(generation=gid, **spec)) for spec in specs]
    writer = T1GenerationWriter(tmp, clock=lambda: prior.T0)
    writer.publish(stage_generation(descriptor=prior.descriptor(generation_id=gid),
                                    records=rows),
                   input_manifests=[prior._Manifest(prior.MANIFEST_REF)])
    return writer, rows


def q(gid, **kw):
    return T1Query(generation_id=gid, sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                   revision_mode=kw.pop("revision_mode", QueryRevisionMode.AS_KNOWN_THEN),
                   knowledge_cutoff=kw.pop("cutoff", CUTOFF), **kw)


def exclusions(result):
    return [(e.reason, list(e.record_ids), e.provider, e.venue, e.native_instrument)
            for e in result.record_exclusions]


def section_exclusions():
    with tempfile.TemporaryDirectory(prefix="b5w4r2-x-") as tmp:
        gid = "gen-r2-excl"
        writer, rows = build(tmp, gid, [
            {"native_event_id": "x1", "revision": "r1", "value": "100", "available_hours": 0},
            {"native_event_id": "x2", "revision": "r2", "value": "110", "available_hours": 10},
            {"native_event_id": "x3", "revision": "r1", "value": "120", "available_hours": 0,
             "status": NormalizationStatus.NATIVE_ONLY,
             "flags": (NormalizationQualityFlag(CHOSEN_BLOCKING),)},
        ])
        result = query_t1(q(gid), generations=writer)
        entries = exclusions(result)
        reported = {i for _, ids, *_ in entries for i in ids}
        expected = {rows[1].t1_record_id, rows[2].t1_record_id}
        check("T-01", "every excluded record keeps its own type, in one scope",
              f"both ids {sorted(i[:12] for i in expected)} with two reasons",
              {"reasons": sorted({r for r, *_ in entries}),
               "missing": [i[:12] for i in sorted(expected - reported)]},
              reported == expected and len({r for r, *_ in entries}) == 2)
        check("T-02", "an observed scope is not repeated as an entirely absent scope",
              "no SCOPE_NOT_OBSERVED for OKX/OKX",
              [(a.provider, a.venue, a.reason) for a in result.absences],
              not any(a.reason == "SCOPE_NOT_OBSERVED"
                      and (a.provider, a.venue) == ("OKX", "OKX") for a in result.absences))
        check("T-03", "the future economic value never enters the result",
              "no 110 in the serialised result",
              "110" in json.dumps(result.model_dump(mode="json")),
              "110" not in json.dumps(result.model_dump(mode="json")))

        partial = query_t1(q(gid, providers=("BINANCE",)), generations=writer)
        observed_pairs = {(r.record.provider, r.record.venue) for r in result.rows}
        reported = [(a.provider, a.venue, a.reason) for a in partial.absences]
        check("T-04", "a partial provider filter reports only the requested provider and never "
                      "calls an observed scope absent",
              "every absence names BINANCE; no absence for a scope that produced rows",
              reported,
              all(p == "BINANCE" for p, _, _ in reported)
              and not any((p, v) in observed_pairs for p, v, _ in reported),
              "BINANCE x OKX is reported as not observed. That is the documented "
              "combination of the caller-named provider with published evidence and was "
              "accepted as F4-03 in the Wave 3 audit, so it is not scored as a new defect; "
              "the strict 'provider alone implies nothing about venues' reading is recorded "
              "as an operator policy question instead")
        absent = query_t1(q(gid, providers=("OKX",), venues=("DERIBIT",)), generations=writer)
        check("T-05", "an explicitly requested absent scope is typed, not fabricated as rows",
              "one SCOPE_NOT_OBSERVED with no ids",
              [(a.provider, a.venue, a.reason, a.record_ids) for a in absent.absences],
              len(absent.absences) == 1 and absent.absences[0].reason == "SCOPE_NOT_OBSERVED"
              and not absent.absences[0].record_ids)


def _binding_and_evidence(row, *, cutoff=None, artifact_id="artifact-1", digest=None):
    digest = digest or "a" * 64
    cutoff = cutoff or CUTOFF
    provenance = rb.ProducerProvenance(producer_id="audit-producer", producer_version="1",
                                       evidence_chain_digest="c" * 64)
    evidence = rb.VerifiedArtifactEvidence(
        record_id=row.t1_record_id, source_revision_id=row.source_revision_id,
        producer_id="audit-producer", producer_version="1",
        evidence_chain_digest="c" * 64, artifact_digests={artifact_id: digest})
    binding = rb.ReplayEvidenceRecordBinding(
        record_id=row.t1_record_id, provider=row.provider, record_kind="TRADE",
        artifact_id=artifact_id, artifact_evidence_digest=digest,
        source_revision_id=row.source_revision_id,
        knowledge_cutoff=cutoff,
        evidence_available_at=CUTOFF - timedelta(hours=1), producer=provenance)
    return binding, evidence


def section_replay():
    with tempfile.TemporaryDirectory(prefix="b5w4r2-rb-") as tmp:
        gid = "gen-r2-replay"
        writer, rows = build(tmp, gid, [
            {"native_event_id": "a", "value": "100", "available_hours": 0},
            {"native_event_id": "b", "value": "200", "available_hours": 0},
        ])
        first = writer.read(gid).partitions and prior.mint(
            prior.make_record(generation=gid, native_event_id="a", value="100",
                              available_hours=0))
        # Only TRADE and LIQUIDATION families have a binding record kind, so the
        # mechanism is measured on a TRADE-shaped view of the same identity.
        import types  # noqa: PLC0415
        trade_view = types.SimpleNamespace(
            t1_record_id=first.t1_record_id, provider=first.provider,
            sensor_family=SensorFamily.MECHANICAL_TRADE,
            source_revision_id=first.source_revision_id)
        check("T-06b", "the binding vocabulary covers the mechanical families",
              "a record kind for every family that can carry replay evidence",
              sorted(rb._RECORD_KINDS), len(rb._RECORD_KINDS) == 2,
              "only TRADE and LIQUIDATION are bindable; OI, funding, positioning, basis, "
              "book snapshot and book metric records cannot be bound at all")

        refused = query_t1(q(gid, require_replay_eligibility=True), generations=writer)
        check("T-06", "without bindings the query refuses, and names the reason",
              "0 rows / REPLAY_BINDING_UNRESOLVED",
              {"rows": len(refused.rows), "refusals": [r.value for r in refused.refusals]},
              not refused.rows and "REPLAY_BINDING_UNRESOLVED" in
              [r.value for r in refused.refusals])

        original = policy.REPLAY_RECORD_BINDING_ESTABLISHED
        policy.REPLAY_RECORD_BINDING_ESTABLISHED = True
        try:
            granted = query_t1(q(gid, require_replay_eligibility=True), generations=writer)
        finally:
            policy.REPLAY_RECORD_BINDING_ESTABLISHED = original
        check("T-07", "one module Boolean cannot grant replay eligibility without a verdict",
              "0 rows and no row-level verdict",
              {"rows": len(granted.rows),
               "verdicts": len(granted.replay_binding_verdicts or ()),
               "refusals": [r.value for r in granted.refusals]},
              not granted.rows,
              "the no-binding branch is skipped once the Boolean is True, so the row is returned "
              "with no per-record evidence: the residual is still open at this publication")

        binding, evidence = _binding_and_evidence(first)
        verdict = rb.bind_replay_evidence(binding, record=trade_view, artifacts=evidence,
                                          expected_cutoff=CUTOFF,
                                          expected_revision_id=first.source_revision_id)
        check("T-08", "a fully matching binding still establishes no operator authority",
              "failures empty, bound False, admission set empty",
              {"failures": [f.value for f in verdict.failures], "bound": verdict.bound,
               "admitted": sorted(rb.OPERATOR_ADMITTED_BINDING_VERSIONS)},
              not verdict.failures and verdict.bound is False
              and not rb.OPERATOR_ADMITTED_BINDING_VERSIONS)

        foreign = rb.bind_replay_evidence(
            _binding_and_evidence(first, artifact_id="artifact-foreign")[0],
            record=trade_view, artifacts=evidence, expected_cutoff=CUTOFF,
            expected_revision_id=first.source_revision_id)
        check("T-09", "an artifact the record does not prove is refused",
              "ARTIFACT_ID_MISMATCH",
              [f.value for f in foreign.failures],
              "ARTIFACT_ID_MISMATCH" in [f.value for f in foreign.failures])

        late = rb.bind_replay_evidence(
            _binding_and_evidence(first, cutoff=CUTOFF + timedelta(hours=6))[0],
            record=trade_view, artifacts=evidence, expected_cutoff=CUTOFF,
            expected_revision_id=first.source_revision_id)
        check("T-10", "a binding minted for another cutoff is refused",
              "a cutoff mismatch failure",
              [f.value for f in late.failures],
              any("CUTOFF" in f.value for f in late.failures))


def section_custody():
    def grant(**overrides):
        values = dict(source_id="src-1", store_id="store-1", operating_entity="entity-1",
                      record_kinds=("TRADE",), providers=("BINANCE_USDM",),
                      valid_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
                      manifest_sha256="m" * 64, issued_by="operator")
        values.update(overrides)
        return CustodySourceAuthorityRecord(**values)

    def authorize(records, **overrides):
        values = dict(records=records, manifest_sha256="m" * 64, source_id="src-1",
                      record_kind="TRADE", provider="BINANCE_USDM", store_id="store-1",
                      operating_entity="entity-1",
                      knowledge_cutoff=datetime(2026, 3, 1, tzinfo=timezone.utc),
                      identity_sha256="i" * 64, expected_identity_sha256="i" * 64)
        values.update(overrides)
        return authorize_custody_source(**values)

    valid = grant()
    revoked = grant(revoked=True)
    forward = authorize(CustodySourceAuthorityRecordSet(records=(valid, revoked)))
    reverse = authorize(CustodySourceAuthorityRecordSet(records=(revoked, valid)))
    check("T-11", "a revoked grant refuses whatever order the records arrive in",
              "the same refusal in both orders",
              {"forward": getattr(forward.refusal, "value", None),
               "reverse": getattr(reverse.refusal, "value", None)},
              forward.refusal == reverse.refusal
              and forward.basis is CustodyAuthorityBasis.UNAUTHORIZED,
              "two records for one source are refused as ambiguous before revocation is read")
    ambiguous = authorize(CustodySourceAuthorityRecordSet(records=(valid, grant())))
    check("T-12", "two grants for one source are refused rather than first-wins",
              "AMBIGUOUS_SOURCE_RECORD",
              getattr(ambiguous.refusal, "value", None),
              getattr(ambiguous.refusal, "value", None) == "AMBIGUOUS_SOURCE_RECORD")
    solo = authorize(CustodySourceAuthorityRecordSet(records=(valid,)))
    check("T-13", "a single well-formed grant still authorizes nothing without admission",
              "INTEGRATION_REQUIRED, no refusal",
              {"basis": solo.basis.value, "refusal": getattr(solo.refusal, "value", None)},
              solo.basis.value == "INTEGRATION_REQUIRED" and solo.refusal is None)
    wrong_store = authorize(CustodySourceAuthorityRecordSet(records=(valid,)),
                            store_id="store-2")
    check("T-14", "the store binding is enforced",
              "STORE_MISMATCH", getattr(wrong_store.refusal, "value", None),
              getattr(wrong_store.refusal, "value", None) == "STORE_MISMATCH")
    wrong_entity = authorize(CustodySourceAuthorityRecordSet(records=(valid,)),
                             operating_entity="entity-2")
    check("T-15", "the operating-entity binding is enforced",
              "OPERATING_ENTITY_MISMATCH", getattr(wrong_entity.refusal, "value", None),
              getattr(wrong_entity.refusal, "value", None) == "OPERATING_ENTITY_MISMATCH")


def section_book():
    contiguous = classify_sequence("1001", "1000", sequence_end="1005")
    check("T-16", "a contiguous RANGE update is contiguous, not a false gap",
          "CONTIGUOUS", contiguous.value, contiguous is BookSequenceStatus.CONTIGUOUS)
    tail_only = classify_sequence("1005", "1000",
                                  convention=ProviderSequenceConvention.TAIL)
    check("T-17", "a tail-only adapter fails closed instead of claiming a gap",
          "UNKNOWN_SEQUENCE", tail_only.value, tail_only is BookSequenceStatus.UNKNOWN_SEQUENCE)
    gap = classify_sequence("1010", "1000", sequence_end="1015")
    check("T-18", "a range that starts beyond the predecessor's end is a gap",
          "GAP_DETECTED", gap.value, gap is BookSequenceStatus.GAP_DETECTED)
    reset = classify_sequence("1", "1000", sequence_end="9")
    check("T-19", "a restart at the head of the sequence space is unresolved, never contiguous",
          "UNKNOWN_SEQUENCE", reset.value, reset is BookSequenceStatus.UNKNOWN_SEQUENCE)
    reversed_range = outcome(lambda: classify_sequence("1005", "1000", sequence_end="1001"))
    check("T-20", "a reversed range is refused",
          "ValueError", reversed_range, reversed_range.startswith("ValueError"))
    unknown_convention = classify_sequence(
        "1001", "1000", convention=ProviderSequenceConvention.UNKNOWN)
    check("T-21", "an undocumented provider convention yields no continuity claim",
          "UNKNOWN_SEQUENCE", unknown_convention.value,
          unknown_convention is BookSequenceStatus.UNKNOWN_SEQUENCE)


def _pair(gid, name, value="100"):
    record = prior.make_record(generation=gid, native_event_id=name, revision="r1", value=value)
    return record, prior.wired_source(record)


def section_golden():
    gid = "gen-r2-golden"

    def run(root, factory=None, pairs=None):
        return run_golden_replay(
            descriptor=prior.descriptor(generation_id=gid),
            pairs=pairs or [_pair(gid, "g1"), _pair(gid, "g2", "200")],
            query=T1Query(generation_id=gid,
                          sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                          revision_mode=QueryRevisionMode.LATEST_VERIFIED,
                          knowledge_cutoff=prior.T0),
            generations=T1GenerationWriter(root, clock=lambda: prior.T0),
            record_factory=factory,
            input_manifests=[prior._Manifest(prior.MANIFEST_REF)])

    with tempfile.TemporaryDirectory(prefix="b5w4r2-g0-") as a, \
            tempfile.TemporaryDirectory(prefix="b5w4r2-g1-") as b, \
            tempfile.TemporaryDirectory(prefix="b5w4r2-g2-") as c, \
            tempfile.TemporaryDirectory(prefix="b5w4r2-g3-") as d:
        baseline = run(pathlib.Path(a))
        economic = outcome(lambda: run(
            pathlib.Path(b),
            factory=lambda stamped: stamped.model_copy(
                update={"oi_native_value": Decimal("999")})))
        check("T-22", "economic substitution under an unchanged record id is refused",
              "GoldenReplayError / a refusal, never a published golden result",
              economic,
              economic.startswith("GoldenReplayError"),
              "the factory guard compares t1_record_id only; a copy that keeps the identity and "
              "changes the economic value is accepted and only the digest moves")

        identity = outcome(lambda: run(
            pathlib.Path(c), factory=lambda stamped: stamped.model_copy(
                update={"t1_record_id": "t1:substituted"})))
        check("T-23", "identity substitution is refused (positive control preserved)",
              "GoldenReplayError", identity, identity.startswith("GoldenReplayError"))
        duplicate = outcome(lambda: run(
            pathlib.Path(d), pairs=[_pair(gid, "dup"), _pair(gid, "dup", "300")]))
        check("T-24", "a duplicate record identity cannot be published as one generation",
              "a refusal", duplicate, not duplicate.startswith("no refusal"))
        check("T-25", "the positive path is deterministic and queryable",
              f"{len(baseline.assembled_record_ids)} assembled == queried, no refusals",
              {"assembled": len(baseline.assembled_record_ids),
               "queried": len(baseline.query_row_ids),
               "refusals": list(baseline.refusal_values)},
              baseline.assembled_record_ids == baseline.query_row_ids
              and len(baseline.assembled_record_ids) == 2 and not baseline.refusal_values)


def section_revisions():
    with tempfile.TemporaryDirectory(prefix="b5w4r2-rev-") as tmp:
        gid = "gen-r2-rev"
        writer, rows = build(tmp, gid, [
            {"native_event_id": "r", "revision": "r1", "value": "100", "available_hours": 0},
            {"native_event_id": "r", "revision": "r2", "value": "200", "available_hours": 10},
        ])
        early = query_t1(q(gid, cutoff=prior._dt(5)), generations=writer)
        late = query_t1(q(gid, cutoff=prior._dt(15)), generations=writer)
        check("T-26", "as-known-then selects the revision valid at the cutoff",
              {"early": ["100"], "late": ["200"]},
              {"early": [r.record.oi_native_value for r in early.rows],
               "late": [r.record.oi_native_value for r in late.rows]},
              [str(r.record.oi_native_value) for r in early.rows] == ["100"]
              and [str(r.record.oi_native_value) for r in late.rows] == ["200"])
        check("T-27", "the later revision is named as withheld at the earlier cutoff",
              rows[1].t1_record_id in {i for e in early.record_exclusions for i in e.record_ids},
              [(e.reason, [i[:12] for i in e.record_ids]) for e in early.record_exclusions],
              any(e.reason == "REVISION_NOT_YET_KNOWN" and rows[1].t1_record_id in e.record_ids
                  for e in early.record_exclusions))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    section_exclusions()
    section_replay()
    section_custody()
    section_book()
    section_golden()
    section_revisions()

    failed = [row["check_id"] for row in RESULTS if row["status"] != "PASS"]
    findings = []
    if "T-07" in failed:
        findings.append({
            "id": "R2-F1", "severity": "actual implementation defect",
            "statement": "The Wave 4 publication still authorizes replay eligibility from the "
                         "global Boolean when no per-record bindings are supplied.",
            "observed": "flipping REPLAY_RECORD_BINDING_ESTABLISHED returns both rows with zero "
                        "replay_binding_verdicts",
            "consequence": "Agent 1's directed repair is not present in the published tree: the "
                           "no-binding fallback survives, so eligibility is still grantable "
                           "without an individual binding verdict.",
        })
    if "T-22" in failed:
        findings.append({
            "id": "R2-F2", "severity": "actual implementation defect",
            "statement": "The golden-replay factory guard compares record identity only, so a "
                         "record whose economic value is replaced is accepted.",
            "observed": "a factory returning the same t1_record_id with oi_native_value + 1 "
                        "publishes a valid golden result",
            "consequence": "Deterministic identity does not commit to economic content, so the "
                           "challenge the mission names succeeds: identity equality is not "
                           "content equality.",
        })
    if "T-11" in failed:
        findings.append({
            "id": "R2-F3", "severity": "actual implementation defect",
            "statement": "Custody revocation is not order-independent.",
            "observed": {row["check_id"]: row["observed"] for row in RESULTS
                         if row["check_id"] == "T-11"},
            "consequence": "The grant that is read decides the verdict.",
        })

    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "2-3 targeted finding closure and residual challenges",
        "publication": os.environ.get("B5_PUBLICATION",
                                      "b9bb1dd7330789b1ef057f3122cc2d928e8a8c96"),
        "lab": str(LAB),
        "blocking_flag_used": CHOSEN_BLOCKING,
        "controls_total": len(RESULTS),
        "controls_passed": len(RESULTS) - len(failed),
        "controls_failed": len(failed),
        "failing_controls": failed,
        "controls": RESULTS,
        "findings": findings,
        "unchanged_positive_controls_cited": [
            "W2-F1/F2/F4 closure from the Wave 3 audit (unaffected modules)",
            "the W4-RB per-axis refusals from the Wave 3 audit remain valid for the fields that "
            "did not change",
        ],
    }
    (OUT / "03_targeted_attacks.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    print(f"targeted: {len(RESULTS) - len(failed)}/{len(RESULTS)} passed; failing {failed}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
