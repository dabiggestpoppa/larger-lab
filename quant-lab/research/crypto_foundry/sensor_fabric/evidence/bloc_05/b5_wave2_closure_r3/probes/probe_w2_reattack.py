#!/usr/bin/env python3
"""Targeted W2-F1..F4 reattack against the published Wave 2 candidate.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

No localized repair for W2-F1..F4 is published (the Wave 2 branch head
3cb0c6677 changes documentation only; product bytes equal e72895ae8).  These
controls therefore measure the candidate as published, and correct the two
attack formulations that the prior audit left weak:

* F2 now builds ACTUAL records whose per-row replay/retrospective membership
  overlaps, and tampers the persisted manifest counts after publication;
* F4 now asserts exact published scope tuples and a completeness denominator
  instead of "some absences exist".

Fixtures and expectations are audit-authored; the producer's conftest helpers
are never imported.  Usage:

  B5_WAVE2_LAB=<wave2 worktree>/quant-lab B5_PRIOR=<prior probe.py.txt> \
  python probes/probe_w2_reattack.py
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import pathlib
import sys
import tempfile

LAB = pathlib.Path(os.environ["B5_WAVE2_LAB"]).resolve()
sys.path.insert(0, str(LAB / "src"))
PRIOR = pathlib.Path(os.environ["B5_PRIOR"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))

_loader = importlib.machinery.SourceFileLoader("prior_w2", str(PRIOR))
_spec = importlib.util.spec_from_loader("prior_w2", _loader)
prior = importlib.util.module_from_spec(_spec)
sys.modules["prior_w2"] = prior
_loader.exec_module(prior)

from crypto_sensor_fabric.contracts.enums import SensorFamily  # noqa: E402
from crypto_sensor_fabric.normalization.enums import (  # noqa: E402
    AvailabilityBasis,
    QualityDimensionState,
)
from crypto_sensor_fabric.normalization.generation import (  # noqa: E402
    GenerationIntegrity,
    T1GenerationWriter,
    T1PartitionManifest,
    stage_generation,
)
from crypto_sensor_fabric.normalization.generation.models import T1GenerationRecord  # noqa: E402
from crypto_sensor_fabric.normalization.generation.writer import (  # noqa: E402
    content_digest_of,
    generation_record_bytes,
)
from crypto_sensor_fabric.normalization.query import (  # noqa: E402
    QueryRevisionMode,
    T1Query,
    query_t1,
)

make_record = prior.make_record
mint = prior.mint
descriptor = prior.descriptor
_Manifest = prior._Manifest
MANIFEST_REF = prior.MANIFEST_REF
T0 = prior.T0

RESULTS: list[dict] = []


def check(cid, title, expected, observed, ok, note=""):
    RESULTS.append({"check_id": cid, "title": title, "expected": expected,
                    "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def refusals(result):
    return [r.value for r in result.refusals]


# ---------------------------------------------------------------------------
# W2-F1 -- duplicate provider set
# ---------------------------------------------------------------------------

def f1():
    section = "W2-F1"

    def manifest(providers):
        return T1PartitionManifest(
            generation_id="gen-f1-0001",
            sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
            venue="OKX",
            partition_boundary="2026-03",
            row_count=4,
            first_event_at=T0,
            last_event_at=T0,
            source_provider_set=providers,
            contract_count=2,
            quality_flag_counts={},
            replay_eligible_count=2,
            retrospective_only_count=1,
            checksum="a" * 64,
        )

    # Positive intermediate control: a genuinely distinct pair is accepted.
    valid = manifest(("BINANCE", "OKX"))
    check(f"{section}-00", "positive control: two distinct providers construct",
          "accepted with 2 providers", str(valid.source_provider_set), len(valid.source_provider_set) == 2)

    duplicate = None
    error = ""
    try:
        duplicate = manifest(("OKX", "OKX"))
    except Exception as exc:  # noqa: BLE001 - a refusal is the expected observation
        error = f"{type(exc).__name__}: {exc}"
    check(f"{section}-01", "a duplicate provider tuple is refused by the model",
          "ValidationError / ValueError", error or "ACCEPTED",
          duplicate is None,
          "the published guard compares set(...) with itself, so it can never fire")

    # Determinism of the accepted valid manifest.
    again = manifest(("BINANCE", "OKX"))
    check(f"{section}-02", "valid manifest construction is deterministic",
          "identical model dump", "identical" if again.model_dump() == valid.model_dump() else "differs",
          again.model_dump() == valid.model_dump())

    if duplicate is not None:
        check(f"{section}-03", "a partition consumer reading the provider set as distinct is misled",
              "set size 2", f"declared tuple {duplicate.source_provider_set}, set size "
              f"{len(set(duplicate.source_provider_set))}",
              False,
              "the model accepted a tuple that claims one provider twice")


# ---------------------------------------------------------------------------
# W2-F2 -- overlapping replay / retrospective classification
# ---------------------------------------------------------------------------

def _variant(record, *, replay=None, basis=None):
    quality = record.quality
    time = record.time
    if replay is not None:
        quality = quality.model_copy(update={"replay_quality": replay})
    if basis is not None:
        time = time.model_copy(update={"availability_basis": basis})
    return record.model_copy(update={"quality": quality, "time": time})


def f2():
    section = "W2-F2"
    gid = "gen-f2-overlap"
    descriptor_f2 = descriptor(generation_id=gid)

    # Four real rows: one replay-only, one retrospective-only, one BOTH, one
    # neither.  Replay=2 and retrospective=2 inside row_count=4, so the
    # aggregate-sum bound is satisfied and cannot be what hides the overlap.
    rows = [
        mint(_variant(make_record(generation=gid, native_event_id="f2a", revision="r1", value="100"),
                      replay=QualityDimensionState.VERIFIED,
                      basis=AvailabilityBasis.REALTIME_PUBLIC_SNAPSHOT)),
        mint(_variant(make_record(generation=gid, native_event_id="f2b", revision="r1", value="101"),
                      replay=QualityDimensionState.UNKNOWN,
                      basis=AvailabilityBasis.HISTORICAL_ARCHIVE_RECONSTRUCTION)),
        mint(_variant(make_record(generation=gid, native_event_id="f2c", revision="r1", value="102"),
                      replay=QualityDimensionState.VERIFIED,
                      basis=AvailabilityBasis.HISTORICAL_ARCHIVE_RECONSTRUCTION)),
        mint(_variant(make_record(generation=gid, native_event_id="f2d", revision="r1", value="103"),
                      replay=QualityDimensionState.UNKNOWN,
                      basis=AvailabilityBasis.REALTIME_PUBLIC_SNAPSHOT)),
    ]

    replay_members = [r.native_event_id for r in rows
                      if r.quality.replay_quality is QualityDimensionState.VERIFIED]
    retro_members = [r.native_event_id for r in rows
                     if r.time.availability_basis is AvailabilityBasis.HISTORICAL_ARCHIVE_RECONSTRUCTION]
    overlap = sorted(set(replay_members) & set(retro_members))
    check(f"{section}-00", "the audit fixtures genuinely overlap",
          "[f2c]", str(overlap), overlap == ["f2c"],
          "four real rows: 1 replay-only, 1 retrospective-only, 1 both, 1 neither")
    check(f"{section}-00b", "aggregate counts alone do not prove overlap",
          "membership lists are needed", f"replay={replay_members} retro={retro_members}", True)

    with tempfile.TemporaryDirectory(prefix="b5audit-f2-") as tmp:
        writer = T1GenerationWriter(tmp, clock=lambda: T0)
        refused = None
        try:
            writer.publish(stage_generation(descriptor=descriptor_f2, records=rows),
                           input_manifests=[_Manifest(MANIFEST_REF)])
        except Exception as exc:  # noqa: BLE001 - a refusal is an observation
            refused = exc
        if refused is not None:
            check(f"{section}-01", "an overlapping classification produces no persisted manifest",
                  "refused before publication", f"{type(refused).__name__}: {refused}", True)
            check(f"{section}-02", "the refusal is typed as a contradictory replay classification",
                  "CONTRADICTORY_REPLAY_CLASSIFICATION in the refusal",
                  f"{type(refused).__name__}: {str(refused)[:200]}",
                  "CONTRADICTORY_REPLAY_CLASSIFICATION" in str(refused))
        else:
            record = writer.read(gid)
            part = record.partitions[0]
            check(f"{section}-01", "the persisted manifest counts the same row in both groups",
                  "replay_eligible=2, retrospective_only=2, row_count=4, overlap=1",
                  f"replay_eligible={part.replay_eligible_count}, "
                  f"retrospective_only={part.retrospective_only_count}, row_count={part.row_count}",
                  part.replay_eligible_count == 2 and part.retrospective_only_count == 2,
                  "a representable row is counted as both a replay row and a retrospective row")
            check(f"{section}-02", "the model refuses an overlapping classification",
                  "ValidationError / generation refusal",
                  f"ACCEPTED (sum {part.replay_eligible_count + part.retrospective_only_count} "
                  f"<= row_count {part.row_count}, so the aggregate bound is satisfied)",
                  False,
                  "the model's docstring says a row cannot be both; nothing enforces it")

        # Corrected attack: publish a VALID disjoint 5/2/2 aggregate and then
        # tamper the persisted counts.  A row-derived verifier must refuse.
        gid2 = "gen-f2-disjoint"
        d2 = descriptor(generation_id=gid2)
        disjoint = [
            mint(_variant(make_record(generation=gid2, native_event_id="d1", revision="r1", value="1"),
                          replay=QualityDimensionState.VERIFIED)),
            mint(_variant(make_record(generation=gid2, native_event_id="d2", revision="r1", value="2"),
                          replay=QualityDimensionState.VERIFIED)),
            mint(_variant(make_record(generation=gid2, native_event_id="d3", revision="r1", value="3"),
                          replay=QualityDimensionState.UNKNOWN,
                          basis=AvailabilityBasis.HISTORICAL_ARCHIVE_RECONSTRUCTION)),
            mint(_variant(make_record(generation=gid2, native_event_id="d4", revision="r1", value="4"),
                          replay=QualityDimensionState.UNKNOWN,
                          basis=AvailabilityBasis.HISTORICAL_ARCHIVE_RECONSTRUCTION)),
            mint(_variant(make_record(generation=gid2, native_event_id="d5", revision="r1", value="5"),
                          replay=QualityDimensionState.UNKNOWN,
                          basis=AvailabilityBasis.REALTIME_PUBLIC_SNAPSHOT)),
        ]
        writer.publish(stage_generation(descriptor=d2, records=disjoint),
                       input_manifests=[_Manifest(MANIFEST_REF)])
        valid_record = writer.read(gid2)
        vpart = valid_record.partitions[0]
        check(f"{section}-03", "a valid disjoint 2/2/1 partition is accepted (positive control)",
              "replay=2, retro=2, rows=5",
              f"replay={vpart.replay_eligible_count}, retro={vpart.retrospective_only_count}, "
              f"rows={vpart.row_count}",
              (vpart.replay_eligible_count, vpart.retrospective_only_count, vpart.row_count) == (2, 2, 5))
        check(f"{section}-03b", "the valid 5/2/2 example is NOT required to refuse",
              "accepted", "accepted", True,
              "the prior attack's aggregate-only formulation was wrong; it is corrected here")

        # Tamper: claim 3 replay rows and 2 retrospective rows for the same 5 rows.
        tampered_part = vpart.model_copy(
            update={"replay_eligible_count": 3, "retrospective_only_count": 2}
        )
        draft = valid_record.model_copy(update={"partitions": (tampered_part,)})
        tampered = draft.model_copy(update={"content_digest": content_digest_of(draft)})
        path = pathlib.Path(tmp) / "generations" / f"t1gen_{gid2}.json"
        path.write_bytes(generation_record_bytes(tampered))

        report = writer.verify(gid2)
        check(f"{section}-04", "verify recomputes the accounting from stored rows",
              "refused (manifest counts disagree with row-derived membership)",
              f"state={report.state.value}, failures={list(report.failures)}",
              not report.verified,
              "verify checks the partition digest and row COUNT only; it never re-derives the "
              "replay/retrospective split, so a persisted accounting defect verifies clean")
        check(f"{section}-05", "the tampered record still parses and names a plausible row_count",
              "tamper is internally plausible", f"row_count={tampered.row_count}, "
              f"sum={tampered.partitions[0].replay_eligible_count + tampered.partitions[0].retrospective_only_count}",
              True)

        # Positive control A: the same verifier DOES catch byte-level partition tampering.
        blob_files = [p for p in pathlib.Path(tmp).rglob("*")
                      if p.is_file() and p.name.startswith(vpart.checksum)]
        if blob_files:
            target_blob = blob_files[0]
            original_blob = target_blob.read_bytes()
            target_blob.write_bytes(original_blob + b" ")
            report_blob = writer.verify(gid2)
            target_blob.write_bytes(original_blob)
            check(f"{section}-06", "positive control: a mutated partition payload is refused",
                  "not VERIFIED", f"state={report_blob.state.value}", not report_blob.verified)
        else:
            check(f"{section}-06", "positive control: a mutated partition payload is refused",
                  "blob file located", "blob file not located under the store root", False)

        # Positive control B: corrupt the record's own digest.
        broken = tampered.model_copy(update={"content_digest": "0" * 64})
        path.write_bytes(generation_record_bytes(broken))
        report2 = writer.verify(gid2)
        check(f"{section}-07", "positive control: a record whose own digest does not re-derive is refused",
              "not VERIFIED", f"state={report2.state.value}", not report2.verified)
        path.write_bytes(generation_record_bytes(tampered))


# ---------------------------------------------------------------------------
# W2-F3 -- typed PIT withholding
# ---------------------------------------------------------------------------

def f3():
    section = "W2-F3"

    def build(tmp, gid, specs):
        d = descriptor(generation_id=gid)
        rows = [mint(make_record(generation=gid, **spec)) for spec in specs]
        writer = T1GenerationWriter(tmp, clock=lambda: T0)
        writer.publish(stage_generation(descriptor=d, records=rows),
                       input_manifests=[_Manifest(MANIFEST_REF)])
        return writer, rows

    cutoff = prior._dt(5)

    def query(writer, **kwargs):
        return query_t1(
            T1Query(generation_id=kwargs.pop("gid"), sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                    knowledge_cutoff=cutoff, revision_mode=QueryRevisionMode.AS_KNOWN_THEN, **kwargs),
            generations=writer,
        )

    with tempfile.TemporaryDirectory(prefix="b5audit-f3-") as tmp:
        gid = "gen-f3-mixed"
        writer, rows = build(tmp, gid, [
            {"native_event_id": "e1", "revision": "r1", "value": "100", "available_hours": 0},
            {"native_event_id": "e2", "revision": "r1", "value": "200", "available_hours": 0},
            {"native_event_id": "e2", "revision": "r2", "value": "250", "available_hours": 10},
        ])
        result = query(writer, gid=gid)
        withheld = rows[2].t1_record_id
        observed_absent = [(a.provider, a.venue, a.reason, a.record_ids) for a in result.absences]
        check(f"{section}-00", "positive control: earlier eligible rows are returned",
              "2 rows", f"{len(result.rows)} rows", len(result.rows) == 2)
        check(f"{section}-01", "the later revision does not leak its value backward",
              "no row carries 250", str([r.record.oi_native_value for r in result.rows]),
              all(str(r.record.oi_native_value) != "250" for r in result.rows))
        check(f"{section}-02", "the withheld row is named in deferred_record_ids",
              withheld, str(result.deferred_record_ids), result.deferred_record_ids == (withheld,))
        typed = [a for a in result.absences
                 if withheld in a.record_ids and a.reason == "REVISION_NOT_YET_KNOWN"]
        check(f"{section}-03", "a typed row-level exclusion identifies why the record is unavailable",
              "an absence/exclusion carrying the record id and REVISION_NOT_YET_KNOWN",
              f"absences={observed_absent}", bool(typed),
              "the reason is computed into exclusions, but _scope_absences skips any scope that "
              "produced a selected row, so the withheld record leaves no typed trace")
        scope_absence = [a for a in result.absences if (a.provider, a.venue) == ("OKX", "OKX")]
        check(f"{section}-04", "an observed scope is not turned into a scope-level absence",
              "no scope-level absence for OKX/OKX", f"{len(scope_absence)} scope absence(s)",
              not scope_absence,
              "correct here; the distinction between row-level exclusion and missing scope coverage "
              "must be preserved when F3 is repaired")

        # Entire scope withheld.
        gid2 = "gen-f3-withheld"
        w2, rows2 = build(tmp, gid2, [
            {"native_event_id": "w1", "revision": "r1", "value": "300", "available_hours": 10},
        ])
        r2 = query(w2, gid=gid2)
        reasons = [(a.reason, a.record_ids) for a in r2.absences]
        check(f"{section}-05", "an entirely withheld scope is a typed absence",
              "REVISION_NOT_YET_KNOWN", str(reasons),
              bool(r2.absences) and all(a.reason == "REVISION_NOT_YET_KNOWN" for a in r2.absences))
        check(f"{section}-06", "the entirely withheld scope returns no row",
              "0 rows", f"{len(r2.rows)} rows", not r2.rows)
        check(f"{section}-07", "the entirely withheld record is still named",
              rows2[0].t1_record_id, str(r2.deferred_record_ids),
              r2.deferred_record_ids == (rows2[0].t1_record_id,))

        # Exact cutoff equality is visible.
        gid3 = "gen-f3-equal"
        w3, rows3 = build(tmp, gid3, [
            {"native_event_id": "q1", "revision": "r1", "value": "400", "available_hours": 5},
        ])
        r3 = query(w3, gid=gid3)
        check(f"{section}-08", "a record available exactly at the cutoff is visible",
              "1 row", f"{len(r3.rows)} rows", len(r3.rows) == 1)


# ---------------------------------------------------------------------------
# W2-F4 -- fabricated scope absences
# ---------------------------------------------------------------------------

def f4():
    section = "W2-F4"
    gid = "gen-f4-pairs"
    with tempfile.TemporaryDirectory(prefix="b5audit-f4-") as tmp:
        d = descriptor(generation_id=gid)
        rows = [
            mint(make_record(generation=gid, key="okx-linear", native_event_id="s1", value="100")),
            mint(make_record(generation=gid, key="binance-linear", native_event_id="s2", value="200")),
        ]
        writer = T1GenerationWriter(tmp, clock=lambda: T0)
        writer.publish(stage_generation(descriptor=d, records=rows),
                       input_manifests=[_Manifest(MANIFEST_REF)])

        record = writer.read(gid)
        published = {(p.venue, tuple(p.source_provider_set)) for p in record.partitions}
        check(f"{section}-00", "the generation publishes exactly two provider/venue partitions",
              "{(OKX,(OKX,)), (BINANCE,(BINANCE,))}", str(sorted(published)),
              published == {("OKX", ("OKX",)), ("BINANCE", ("BINANCE",))})

        result = query_t1(T1Query(generation_id=gid,
                                  sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST),
                          generations=writer)
        observed = {(a.provider, a.venue) for a in result.absences}
        fabricated = {("BINANCE", "OKX"), ("OKX", "BINANCE")}
        check(f"{section}-01", "no absence is invented for a combination no partition had",
              "0 absences", str(sorted(observed)), not observed,
              "the boundary crosses providers x venues into the full Cartesian product")
        published_pairs = {(venue, provider) for venue, providers in published for provider in providers}
        check(f"{section}-02", "exact published scope tuples, not products, define the denominator",
              "0 reported absences for 2 published / 2 observed tuples",
              f"2 published, 2 observed, {len(observed)} reported absent",
              len(observed) == 0,
              "each reported pair costs the completeness denominator one fabricated miss")
        published_set = {(p, v) for v, p in published_pairs}
        fabricated_reported = observed - published_set
        check(f"{section}-03", "every reported absence is a published or explicitly requested scope",
              "no fabricated tuple", str(sorted(fabricated_reported)),
              not fabricated_reported,
              f"the cross terms are {sorted(fabricated)}")

        requested = query_t1(T1Query(generation_id=gid,
                                     sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                     providers=("BYBIT",)), generations=writer)
        req_scopes = {(a.provider, a.venue) for a in requested.absences}
        check(f"{section}-04", "an explicitly requested unobserved provider is absent, and only it",
              "all absences have provider BYBIT",
              str(sorted(req_scopes)),
              bool(req_scopes) and all(p == "BYBIT" for p, _ in req_scopes))
        check(f"{section}-05", "requested-but-unobserved coverage is positive evidence, not zero rows",
              "0 rows, typed SCOPE_NOT_OBSERVED absences",
              f"{len(requested.rows)} rows, reasons={sorted({a.reason for a in requested.absences})}",
              not requested.rows
              and {a.reason for a in requested.absences} == {"SCOPE_NOT_OBSERVED"})


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    f1()
    f2()
    f3()
    f4()
    passed = sum(1 for r in RESULTS if r["status"] == "PASS")
    repair_sha = os.environ.get("B5_REPAIR_SHA") or None
    status_open = "OPEN_AT_PINNED_REPAIR" if repair_sha else "OPEN_NO_REPAIR_PUBLISHED"
    status_closed = "CLOSED_AT_PINNED_REPAIR"
    defects = {}
    for defect, cause in (
        ("W2-F1", "T1PartitionManifest._partition_laws: set(x) != set(x)"),
        ("W2-F2", "aggregate sum bound only; T1GenerationWriter.verify never re-derives "
                   "replay/retrospective membership from rows"),
        ("W2-F3", "query/boundary.py::_scope_absences skips scopes that produced a row"),
        ("W2-F4", "query/boundary.py::_scope_absences crosses providers and venues"),
    ):
        mine = [r for r in RESULTS if r["check_id"].startswith(defect)]
        failed = [r["check_id"] for r in mine if r["status"] != "PASS"]
        defects[defect] = {
            "status": status_closed if not failed else status_open,
            "pre_repair_cause": cause,
            "controls": len(mine), "failing_controls": failed,
        }
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "target_candidate": os.environ.get("B5_TARGET_CANDIDATE",
                                           "e72895ae8142e7d91242219dcdda563da2bae738"),
        "wave2_branch_head": os.environ.get(
            "B5_BRANCH_HEAD",
            "3cb0c667740b0d4144cb2c2141565bb6704fed02 (docs/evidence only; product bytes equal e72895ae8)"),
        "repair_published": bool(repair_sha),
        "pinned_repair": repair_sha,
        "controls_total": len(RESULTS),
        "controls_passed": passed,
        "controls_failed": len(RESULTS) - passed,
        "controls": RESULTS,
        "defects": defects,
        "note": ("Controls run against a clean export of the pinned published repair; a passing "
                 "control set is the closure evidence, and any failing control names the residual."
                 if repair_sha else
                 "Because no repair is published, these controls cannot certify closure. They "
                 "re-measure the published candidate with corrected formulations and define the "
                 "acceptance tests a localized repair must satisfy."),
    }
    (OUT / "04_w2_reattack.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"W2 reattack: {passed}/{len(RESULTS)} controls passed")
    for row in RESULTS:
        if row["status"] != "PASS":
            print(f"  FAIL {row['check_id']}: {row['title']} -- {row['observed']}")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
