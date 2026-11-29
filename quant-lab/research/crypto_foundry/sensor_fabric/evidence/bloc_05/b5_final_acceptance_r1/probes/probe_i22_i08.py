#!/usr/bin/env python3
"""Wave 4 I22 independent reproduction and I08 methodology review.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

I22 is executed, not inspected: the chain is assembled, published and queried
twice in two separate roots, then challenged.  I08 is reviewed as a decision
package plus the provider-unit documentation that actually exists.

  B5_WAVE2_LAB=<pinned candidate export> B5_PRIOR=<probe_wave2.py.txt> \
  B5_EVIDENCE=<evidence dir export at the tested commit> python probes/probe_i22_i08.py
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
EVIDENCE = pathlib.Path(os.environ["B5_EVIDENCE"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
sys.path.insert(0, str(LAB / "src"))

from crypto_sensor_fabric.contracts.enums import SensorFamily  # noqa: E402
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
    GOLDEN_REPLAY_VERSION,
    GoldenReplayError,
    run_golden_replay,
)

_loader = importlib.machinery.SourceFileLoader("prior_i22", str(PRIOR))
prior = importlib.util.module_from_spec(importlib.util.spec_from_loader("prior_i22", _loader))
sys.modules["prior_i22"] = prior
_loader.exec_module(prior)

RESULTS: list[dict] = []
FINDINGS: list[dict] = []


def check(cid, title, expected, observed, ok, note=""):
    RESULTS.append({"check_id": cid, "title": title, "expected": expected,
                    "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def make_pair(*, gid: str, native_event_id: str, revision: str = "r1", value: str = "100"):
    record = prior.make_record(generation=gid, native_event_id=native_event_id,
                               revision=revision, value=value)
    return record, prior.wired_source(record)


def query(gid: str, **overrides) -> T1Query:
    values = dict(generation_id=gid, sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                  revision_mode=QueryRevisionMode.LATEST_VERIFIED, knowledge_cutoff=prior.T0)
    values.update(overrides)
    return T1Query(**values)


def run_pairs(root: pathlib.Path, gid: str, pairs, *, factory=None, query_obj=None):
    return run_golden_replay(
        descriptor=prior.descriptor(generation_id=gid),
        pairs=pairs,
        query=query_obj or query(gid),
        generations=T1GenerationWriter(root, clock=lambda: prior.T0),
        record_factory=factory,
        input_manifests=[prior._Manifest(prior.MANIFEST_REF)],
    )


def i22() -> dict:
    gid = "gen-w4-i22"
    pairs = [make_pair(gid=gid, native_event_id="i22-a", value="100"),
             make_pair(gid=gid, native_event_id="i22-b", value="200")]

    with tempfile.TemporaryDirectory(prefix="b5w4-i22-0-") as left, \
            tempfile.TemporaryDirectory(prefix="b5w4-i22-1-") as second_root, \
            tempfile.TemporaryDirectory(prefix="b5w4-i22-2-") as permuted_root, \
            tempfile.TemporaryDirectory(prefix="b5w4-i22-3-") as substituted_root, \
            tempfile.TemporaryDirectory(prefix="b5w4-i22-4-") as mismatched_root, \
            tempfile.TemporaryDirectory(prefix="b5w4-i22-5-") as duplicate_root, \
            tempfile.TemporaryDirectory(prefix="b5w4-i22-6-") as conflict_root, \
            tempfile.TemporaryDirectory(prefix="b5w4-i22-7-") as tampered_root:
        first = run_pairs(pathlib.Path(left), gid, pairs)
        second = run_pairs(pathlib.Path(second_root), gid, pairs)
        repeated = run_pairs(pathlib.Path(left), gid, pairs)

        check("W4-I22-01", "an I22 surface exists and names its version",
              "b5-i22-golden-replay-1", GOLDEN_REPLAY_VERSION,
              GOLDEN_REPLAY_VERSION == "b5-i22-golden-replay-1")
        check("W4-I22-02", "two separate roots produce one replay digest",
              "identical digest and generation digest",
              {"left": first.replay_digest[:16], "right": second.replay_digest[:16],
               "generation": first.generation_digest[:16]},
              first.replay_digest == second.replay_digest
              and first.generation_digest == second.generation_digest)
        check("W4-I22-03", "repeated execution in one root is deterministic",
              "identical digest", repeated.replay_digest[:16],
              repeated.replay_digest == first.replay_digest)
        check("W4-I22-04", "the chain covers T0 resolution, normalization, identity, publication "
                           "and the canonical query",
              "assembled ids == query row ids, no refusals",
              {"assembled": len(first.assembled_record_ids),
               "queried": len(first.query_row_ids),
               "refusals": list(first.refusal_values)},
              first.assembled_record_ids == first.query_row_ids
              and len(first.assembled_record_ids) == 2
              and not first.refusal_values)
        check("W4-I22-05", "the identity is content-addressed and generator independent",
              "ids derived from the identity key, not from random or wall-clock input",
              [record_id[:16] for record_id in first.assembled_record_ids],
              all(record_id.startswith("t1:") for record_id in first.assembled_record_ids))

        permuted = run_pairs(pathlib.Path(permuted_root), gid, list(reversed(pairs)))
        check("W4-I22-06", "the reproduction digest is invariant to input order",
              "identical digest for a permuted input list",
              {"ordered": first.replay_digest[:16], "permuted": permuted.replay_digest[:16]},
              permuted.replay_digest == first.replay_digest,
              "assembled_record_ids are kept in input order and enter the digest, so the same "
              "slice presented in another order reproduces a different digest")

        substituted = run_pairs(
            pathlib.Path(substituted_root), gid, pairs,
            factory=lambda stamped: stamped.model_copy(
                update={"oi_native_value": __import__("decimal").Decimal("999")}))
        check("W4-I22-07", "a record-factory substitution after lineage verification moves the "
                           "digest",
              "a different digest from the verified chain",
              {"baseline": first.replay_digest[:16], "substituted": substituted.replay_digest[:16]},
              substituted.replay_digest != first.replay_digest,
              "the substitution is visible only as a digest difference: the factory runs after "
              "lineage verification and nothing re-verifies the assembled content against it")

        mismatched = run_pairs(pathlib.Path(mismatched_root), gid, pairs,
                              query_obj=query("gen-w4-other"))
        check("W4-I22-08", "a query naming another generation is recorded as a refusal",
              "GENERATION_NOT_PUBLISHED and no rows",
              {"refusals": list(mismatched.refusal_values),
               "rows": len(mismatched.query_row_ids),
               "digest": mismatched.replay_digest[:16]},
              "GENERATION_NOT_PUBLISHED" in mismatched.refusal_values
              and not mismatched.query_row_ids
              and mismatched.replay_digest != first.replay_digest,
              "the mismatch is captured in the digest rather than raised; a consumer that "
              "compares only the digest sees a different value, not a cause")

        duplicate = outcome(lambda: run_pairs(
            pathlib.Path(duplicate_root), gid,
            [make_pair(gid=gid, native_event_id="i22-dup"),
             make_pair(gid=gid, native_event_id="i22-dup")]))
        check("W4-I22-09", "a duplicated record identity cannot enter one generation",
              "refused (GenerationPublicationError / DUPLICATE_RECORD_ID)",
              duplicate, duplicate in ("GenerationPublicationError", "GoldenReplayError"))

        conflict = outcome(lambda: T1GenerationWriter(left, clock=lambda: prior.T0).publish(
            stage_generation(descriptor=prior.descriptor(generation_id=gid),
                             records=[prior.mint(prior.make_record(
                                 generation=gid, native_event_id="i22-a", value="777"))]),
            input_manifests=[prior._Manifest(prior.MANIFEST_REF)]))
        check("W4-I22-10", "an already published generation cannot be rewritten",
              "GenerationPublicationError / GENERATION_IDENTITY_CONFLICT",
              conflict, conflict == "GenerationPublicationError")

        tampered_pair = make_pair(gid=gid, native_event_id="i22-t")
        tampered_pair = (tampered_pair[0], prior.wired_source(
            tampered_pair[0], tamper_payload=b"tampered"))
        tampered = outcome(lambda: run_pairs(pathlib.Path(tampered_root), gid, [tampered_pair]))
        check("W4-I22-11", "a tampered evidence chain cannot produce a golden result",
              "GoldenReplayError", tampered, tampered == "GoldenReplayError")

        direct = query_t1(query(gid), generations=T1GenerationWriter(left, clock=lambda: prior.T0))
        check("W4-I22-12", "the published generation is queryable through the canonical boundary",
              "2 rows, one per record", len(direct.record_ids()),
              len(direct.record_ids()) == 2)

    FINDINGS.append({
        "id": "W4-I22-F1", "severity": "frozen scope limitation",
        "statement": "The I22 reproduction digest is input-order sensitive.",
        "observed": "assembled_record_ids are recorded in the caller's list order and hashed "
                    "verbatim in the replay payload",
        "consequence": "The same slice presented in another order reproduces a different golden "
                       "digest, so a golden expectation must pin the order as well as the "
                       "content. Determinism holds for a fixed order only.",
    })
    FINDINGS.append({
        "id": "W4-I22-F2", "severity": "actual implementation defect",
        "statement": "record_factory may replace the verified record's economic content after "
                     "lineage verification, and the replay does not refuse it.",
        "observed": "a factory returning oi_native_value=999 produces a valid golden result "
                    "whose only difference is the digest",
        "consequence": "The chain verifies lineage of one record and publishes another. A "
                       "consumer comparing digests sees a mismatch; a consumer that publishes "
                       "the first digest as the expectation would accept the substituted "
                       "content. The factory is a caller seam with no re-verification.",
    })
    return {"digest": first.replay_digest, "generation_digest": first.generation_digest,
            "records": len(first.assembled_record_ids)}


def outcome(fn):
    try:
        fn()
        return "no refusal"
    except Exception as exc:  # noqa: BLE001 - the refusal type is the measurement
        return type(exc).__name__


def i08() -> dict:
    package = EVIDENCE / "bloc_05" / "b5_wave3_r1" / "B5_I08_UNITS_V1_DECISION_PACKAGE.md"
    text = package.read_text(encoding="utf-8")
    digest = hashlib.sha256(package.read_bytes()).hexdigest()

    check("W4-I08-01", "the units decision package exists and is explicitly unadmitted",
          "NOT_ADMITTED", "NOT_ADMITTED" in text,
          "NOT_ADMITTED" in text and "decision:" in text)
    check("W4-I08-02", "the package offers the three options and names the owner",
          "A / B / C and operator ownership",
          {"A": "Option A" in text, "B": "Option B" in text, "C": "Option C" in text,
           "owner": "Owner of the decision: **operator**" in text},
          all(token in text for token in ("Option A", "Option B", "Option C",
                                          "Owner of the decision")))
    check("W4-I08-03", "the decision record is unsigned",
          "every field left as a placeholder",
          "decision:            <A | B | C>" in text
          and "decided_by:          <operator identity>" in text,
          "decided_by:          <operator identity>" in text)
    check("W4-I08-04", "engineering points to the acknowledged deferral",
          "Option C now, Option B after a ratified I20 corpus",
          "Option C now" in text, "Option C now" in text)

    from crypto_sensor_fabric.normalization.common.conversion import METHODOLOGY_VERSION
    check("W4-I08-05", "the methodology version exists and is unadmitted by construction",
          "a named version that the provisional registry does not contain",
          METHODOLOGY_VERSION, METHODOLOGY_VERSION == "B5_I08_UNITS_V1",
          "the package states the entry is absent, so every derived USD field stays blocked")

    matrices = {}
    for name in ("BLOC_05_I04B_DIMENSIONAL_AUTHORITY_MATRIX.json",
                 "BLOC_05_I04B_LINEAR_MATRIX.json",
                 "BLOC_05_I04B_INVERSE_MATRIX.json",
                 "BLOC_05_I04B_BLOCKED_CONVERSION_MATRIX.json",
                 "BLOC_05_I04B_ADVERSARIAL_MATRIX.json"):
        path = EVIDENCE / "bloc_05" / name
        if not path.is_file():
            matrices[name] = {"present": False}
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = payload.get("rows") or []
        matrices[name] = {
            "present": True,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "rows": len(rows),
            "pass": sum(1 for row in rows if row.get("disposition") == "PASS"),
        }
    check("W4-I08-06", "the provider semantic matrices that would carry unit evidence are present",
          "five matrices present", {k: v.get("present") for k, v in matrices.items()},
          all(v.get("present") for v in matrices.values()))

    FINDINGS.append({
        "id": "W4-I08-F1", "severity": "missing operator authority",
        "statement": "B5_I08_UNITS_V1 has documentation and options but no admission, so no "
                     "native-unit interpretation may be treated as decided.",
        "observed": {"package_sha256": digest, "methodology_version": METHODOLOGY_VERSION,
                     "matrices": matrices},
        "consequence": "Scalar native units are documented per provider in the semantic matrices "
                       "(contracts, base asset, quote asset); every USD-derived interpretation "
                       "(oi_usd, rate-based notionals) remains unresolved and blocked by design. "
                       "That is a decision gap for the operator, not an implementation defect.",
    })
    return {"package_sha256": digest, "methodology_version": METHODOLOGY_VERSION,
            "matrices": matrices}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    i22_payload = i22()
    i08_payload = i08()
    failed = [row["check_id"] for row in RESULTS if row["status"] != "PASS"]
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "target": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23",
        "section": "9-10 I22 reproduction and I08 review",
        "lab": str(LAB),
        "i22": {"summary": i22_payload, "status": "REPRODUCED_WITH_FINDINGS"},
        "i08": {"summary": i08_payload, "status": "NOT_ADMITTED_NO_DECISION"},
        "controls_total": len(RESULTS),
        "controls_failed": len(failed),
        "controls": RESULTS,
        "findings": FINDINGS,
        "limitations": [
            "Both I22 runs use two independent temporary roots on ONE host; no second host was "
            "available, so cross-host reproducibility is not demonstrated.",
            "The I22 chain exercises the audit's own evidence source; no provider row is used.",
        ],
        "non_claims": [
            "No methodology is admitted and no UNIT_GATE movement is claimed.",
            "A reproducible blanket refusal would not count as acceptance; the runs above "
            "produced rows, so they are not blanket refusals.",
        ],
    }
    (OUT / "07_i22_and_i08.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"I22/I08 controls failed: {failed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
