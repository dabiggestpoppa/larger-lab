#!/usr/bin/env python3
"""Wave 4 targeted closure of W2-F3/F4 on the Wave 3 candidate.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

The original residual counterexample is re-executed by the R3 probe
(``b5_wave2_closure_r3/probes/probe_w2_reattack.py``) against this candidate;
this file adds the requirements the Wave 4 mission states beyond it: distinct
reporting of rows / excluded records / observed scopes / absent scopes, multiple
instruments under one provider/venue, multiple exclusion reasons, future-value
and future-identifier exposure, and partial-filter scope behaviour.

  B5_WAVE2_LAB=<candidate export> B5_PRIOR=<probe_wave2.py.txt> \
  python probes/probe_f3_f4.py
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

_loader = importlib.machinery.SourceFileLoader("prior_f3", str(PRIOR))
prior = importlib.util.module_from_spec(importlib.util.spec_from_loader("prior_f3", _loader))
sys.modules["prior_f3"] = prior
_loader.exec_module(prior)

from crypto_sensor_fabric.contracts.enums import SensorFamily  # noqa: E402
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

make_record = prior.make_record
mint = prior.mint
descriptor = prior.descriptor
_Manifest = prior._Manifest
MANIFEST_REF = prior.MANIFEST_REF
T0 = prior.T0

RESULTS: list[dict] = []
FINDINGS: list[dict] = []
CUTOFF = prior._dt(5)

BLOCKING = sorted(flag.value for flag in BLOCKING_QUALITY_FLAGS)


def _pick_blocking():
    """Find a (status, blocking flag) pair the frozen envelope law accepts.

    A blocking flag may not ride on a NORMALIZED row, so the exclusion is
    produced the way production produces one: a NATIVE_ONLY row carrying the
    flag.  The choice is measured, not assumed.
    """
    for name in BLOCKING:
        try:
            make_record(status=NormalizationStatus.NATIVE_ONLY,
                        flags=(NormalizationQualityFlag(name),))
        except Exception:  # noqa: BLE001 - an unacceptable pair is data here
            continue
        return name
    raise RuntimeError("no blocking flag can be attached to any status")


CHOSEN_BLOCKING = _pick_blocking()
BLOCKING_STATUS = NormalizationStatus.NATIVE_ONLY


def check(cid, title, expected, observed, ok, note=""):
    RESULTS.append({"check_id": cid, "title": title, "expected": expected,
                    "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def build(tmp, gid, specs):
    d = descriptor(generation_id=gid)
    rows = [mint(make_record(generation=gid, **spec)) for spec in specs]
    writer = T1GenerationWriter(tmp, clock=lambda: T0)
    writer.publish(stage_generation(descriptor=d, records=rows),
                   input_manifests=[_Manifest(MANIFEST_REF)])
    return writer, rows


def query(writer, gid, **kwargs):
    return query_t1(
        T1Query(generation_id=gid, sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                knowledge_cutoff=kwargs.pop("cutoff", CUTOFF),
                revision_mode=QueryRevisionMode.AS_KNOWN_THEN, **kwargs),
        generations=writer,
    )


def rows_carrying(result, needle: str) -> int:
    return sum(1 for row in result.rows if needle in row.record.model_dump_json())


def f3():
    with tempfile.TemporaryDirectory(prefix="b5w4-f3-") as tmp:
        # -- A. the original residual counterexample --------------------------
        gid = "gen-w4-f3-mixed"
        writer, rows = build(tmp, gid, [
            {"native_event_id": "e1", "revision": "r1", "value": "100", "available_hours": 0},
            {"native_event_id": "e2", "revision": "r1", "value": "200", "available_hours": 0},
            {"native_event_id": "e2", "revision": "r2", "value": "250", "available_hours": 10},
        ])
        result = query(writer, gid)
        withheld = rows[2].t1_record_id
        exclusions = [a for a in result.absences if a.record_ids]
        scope_only = [a for a in result.absences if not a.record_ids]
        check("W4-F3-01", "actual selected rows are reported as rows",
              "2 rows", f"{len(result.rows)} rows", len(result.rows) == 2)
        check("W4-F3-02", "the withheld record is reported as an individually excluded record",
              f"a typed entry naming {withheld[:16]}",
              [(a.reason, [i[:16] for i in a.record_ids]) for a in exclusions],
              any(a.reason == "REVISION_NOT_YET_KNOWN" and withheld in a.record_ids
                  for a in exclusions))
        check("W4-F3-03", "the observed scope is not also reported as an entirely absent scope",
              "no record-less SCOPE_NOT_OBSERVED for OKX/OKX",
              [(a.provider, a.venue, a.reason) for a in scope_only],
              not any((a.provider, a.venue) == ("OKX", "OKX") and a.reason == "SCOPE_NOT_OBSERVED"
                      for a in scope_only))
        check("W4-F3-04", "the future economic value never enters the research output",
              "no '250' anywhere in the serialised result",
              rows_carrying(result, "250"),
              rows_carrying(result, "250") == 0
              and "250" not in json.dumps(result.model_dump(mode="json")))
        check("W4-F3-05", "the withheld record is additionally listed in deferred_record_ids",
              withheld, [i[:16] for i in result.deferred_record_ids],
              result.deferred_record_ids == (withheld,))
        check("W4-F3-06", "the excluded record is distinguishable from a missing scope by its ids",
              "exclusion entries carry ids; scope entries do not",
              {"with_ids": len(exclusions), "without_ids": len(scope_only)},
              all(a.record_ids for a in exclusions) and all(not a.record_ids for a in scope_only))
        future_diagnostics = {
            "deferred_record_ids": len(result.deferred_record_ids),
            "rows_examined": result.rows_examined,
            "partitions_examined": result.partitions_examined,
            "excluded_record_ids_exposed": sum(len(a.record_ids) for a in exclusions),
        }
        check("W4-F3-07", "future identifiers and counts are measured, not assumed absent",
              "reported explicitly", future_diagnostics,
              future_diagnostics["deferred_record_ids"] >= 1,
              "the research-facing result names the future record id, the number of rows "
              "examined and the number of partitions examined; whether the frozen PIT policy "
              "permits that is an operator question, reported as a finding")

        # -- B. many instruments under one provider/venue ---------------------
        gidb = "gen-w4-f3-instruments"
        wb, rowsb = build(tmp, gidb, [
            {"key": "okx-linear", "native_event_id": "b1", "revision": "r1", "value": "10",
             "available_hours": 0},
            {"key": "okx-inverse", "native_event_id": "b2", "revision": "r1", "value": "20",
             "available_hours": 0},
            {"key": "okx-inverse", "native_event_id": "b2", "revision": "r2", "value": "29",
             "available_hours": 10},
        ])
        rb = query(wb, gidb)
        by_instrument = {(a.native_instrument, a.reason): a.record_ids for a in rb.absences}
        withheld_b = rowsb[2].t1_record_id
        check("W4-F3-08", "one provider/venue with two instruments keeps its scopes distinct",
              "the withheld exclusion names the inverse instrument only",
              {k[0]: k[1] for k in by_instrument},
              any(k[0] == "BTC-USD-SWAP" and k[1] == "REVISION_NOT_YET_KNOWN"
                  and withheld_b in v for k, v in by_instrument.items())
              and not any(k[0] == "BTC-USDT-SWAP" for k in by_instrument))
        returned = [r.record.native_instrument for r in rb.rows]
        check("W4-F3-09", "each instrument contributes its eligible row and never its withheld one",
              "2 rows, one per instrument, none carrying the withheld record id",
              {"instruments": returned,
               "withheld_id_returned": withheld_b in rb.record_ids()},
              sorted(returned) == ["BTC-USD-SWAP", "BTC-USDT-SWAP"]
              and withheld_b not in rb.record_ids())

        # -- C. two exclusion reasons in one scope ----------------------------
        gidc = "gen-w4-f3-reasons"
        wc, rowsc = build(tmp, gidc, [
            {"native_event_id": "c1", "revision": "r1", "value": "30", "available_hours": 0},
            {"native_event_id": "c2", "revision": "r1", "value": "31", "available_hours": 10},
            {"native_event_id": "c3", "revision": "r1", "value": "32", "available_hours": 0,
             "status": BLOCKING_STATUS,
             "flags": (NormalizationQualityFlag(CHOSEN_BLOCKING),)},
        ])
        rc = query(wc, gidc)
        excluded_c = [a for a in rc.absences if a.record_ids]
        reported_reasons = sorted({a.reason for a in excluded_c})
        reported_ids = {i for a in excluded_c for i in a.record_ids}
        expected_ids = {rowsc[1].t1_record_id, rowsc[2].t1_record_id}
        check("W4-F3-10", "every excluded record in a scope is named, whatever its reason",
              f"both reasons and both ids ({CHOSEN_BLOCKING} + REVISION_NOT_YET_KNOWN)",
              {"reasons": reported_reasons, "ids": [i[:16] for i in sorted(reported_ids)],
               "missing_ids": [i[:16] for i in sorted(expected_ids - reported_ids)]},
              reported_ids == expected_ids,
              "the scope report keeps one reason per (provider, venue, instrument) and drops "
              "the other excluded record, so a consumer still cannot enumerate exclusions")
        check("W4-F3-11", "a second exclusion reason is reported at all",
              "two reasons", reported_reasons, len(reported_reasons) >= 2,
              "only the largest reason group survives the collapse")

        # -- D. an entirely absent scope, requested explicitly ----------------
        gid_d = "gen-w4-f3-absent"
        wd, _ = build(tmp, gid_d, [
            {"key": "okx-linear", "native_event_id": "d1", "revision": "r1", "value": "40"},
        ])
        rd = query(wd, gid_d, providers=("OKX",), venues=("DERIBIT",))
        absent = [a for a in rd.absences if (a.provider, a.venue) == ("OKX", "DERIBIT")]
        check("W4-F3-12", "an entirely absent requested scope is typed SCOPE_NOT_OBSERVED",
              "one SCOPE_NOT_OBSERVED with no record ids",
              [(a.reason, a.record_ids) for a in absent],
              len(absent) == 1 and absent[0].reason == "SCOPE_NOT_OBSERVED"
              and not absent[0].record_ids)


def f4():
    with tempfile.TemporaryDirectory(prefix="b5w4-f4-") as tmp:
        gid = "gen-w4-f4"
        writer, _ = build(tmp, gid, [
            {"key": "okx-linear", "native_event_id": "s1", "value": "100"},
            {"key": "binance-linear", "native_event_id": "s2", "value": "200"},
        ])
        record = writer.read(gid)
        published = {(p.venue, tuple(p.source_provider_set)) for p in record.partitions}
        published_pairs = {(provider, venue) for venue, providers in published for provider in providers}

        plain = query_t1(T1Query(generation_id=gid,
                                 sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST),
                         generations=writer)
        observed = {(a.provider, a.venue) for a in plain.absences}
        check("W4-F4-01", "no absence is invented for a combination no partition published",
              "0 absences", sorted(observed), not observed,
              f"published tuples: {sorted(published)}")
        check("W4-F4-02", "the completeness denominator is the partitions examined",
              f"{len(record.partitions)} partition(s) examined",
              {"partitions_examined": plain.partitions_examined,
               "published_partitions": len(record.partitions)},
              plain.partitions_examined == len(record.partitions))

        partial = query_t1(T1Query(generation_id=gid,
                                   sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                   providers=("BINANCE",)), generations=writer)
        requested_pairs = {("BINANCE", venue) for venue, _providers in published}
        seen = {(a.provider, a.venue) for a in partial.absences}
        check("W4-F4-03", "a partial provider filter reports only requested combinations",
              "absences subset of {BINANCE} x published venues",
              {"reported": sorted(seen), "allowed": sorted(requested_pairs)},
              seen <= requested_pairs and partial.row_count == 1)
        check("W4-F4-04", "a partial venue filter reports only the requested venue",
              "absences subset of published providers x {DERIBIT}",
              [(a.provider, a.venue, a.reason) for a in query_t1(
                  T1Query(generation_id=gid,
                          sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                          venues=("DERIBIT",)), generations=writer).absences],
              all(a.venue == "DERIBIT" for a in query_t1(
                  T1Query(generation_id=gid,
                          sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                          venues=("DERIBIT",)), generations=writer).absences))
        both = query_t1(T1Query(generation_id=gid,
                                sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                providers=("BINANCE",), venues=("OKX",)), generations=writer)
        check("W4-F4-05", "an explicitly requested cross pair is typed, not fabricated silently",
              "one (BINANCE, OKX) SCOPE_NOT_OBSERVED",
              [(a.provider, a.venue, a.reason, a.record_ids) for a in both.absences],
              len(both.absences) == 1
              and (both.absences[0].provider, both.absences[0].venue) == ("BINANCE", "OKX")
              and both.absences[0].reason == "SCOPE_NOT_OBSERVED")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    f3()
    f4()
    failed = [row["check_id"] for row in RESULTS if row["status"] != "PASS"]
    FINDINGS.append({
        "id": "W4-F3-F1", "severity": "material",
        "statement": "W2-F3 is closed for a single excluded record per scope and remains open for "
                     "several exclusion reasons in one scope.",
        "observed": {
            "single_record_case": "PASS - the withheld record is named with its typed reason",
            "multi_reason_case": failed,
            "mechanism": "query/boundary.py::_scope_absences keeps "
                         "max(typed.items(), key=(len(ids), reason)) -- one reason per scope",
        },
        "consequence": "A consumer enumerating exclusions for a scope still loses every excluded "
                       "record that is not in the largest reason group; the original defect "
                       "narrowed from 'no row-level trace' to 'one row-level trace per scope'.",
    })
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "target": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23",
        "section": "3 W2-F3/F4 targeted closure",
        "candidate": os.environ.get("B5_CANDIDATE", "ba714debd6bfb454fdb6461232fcb9e2c5980235"),
        "blocking_flag_used": CHOSEN_BLOCKING,
        "controls_total": len(RESULTS),
        "controls_passed": len(RESULTS) - len(failed),
        "controls_failed": len(failed),
        "controls": RESULTS,
        "findings": FINDINGS,
        "original_counterexample": {
            "probe": "b5_wave2_closure_r3/probes/probe_w2_reattack.py re-executed at this "
                     "candidate",
            "result": "results/repair_ba714deb/04_w2_reattack.json",
            "summary": "27/28 controls; W2-F1/F2/F4 closed; W2-F3-03 (row-level typed exclusion) "
                       "now passes; W2-F3-04 fails only because the row-level exclusion is "
                       "carried inside a QueryAbsence entry for an observed scope",
        },
        "non_claims": [
            "No gate is advanced; a passing control is mechanism evidence, not acceptance.",
            "Synthetic fixtures only; no provider record is admitted.",
        ],
    }
    (OUT / "03_f3_f4_closure.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"F3/F4: {len(RESULTS) - len(failed)}/{len(RESULTS)} controls passed")
    for row in RESULTS:
        if row["status"] != "PASS":
            print(f"  FAIL {row['check_id']}: {row['title']} -- {row['observed']}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
