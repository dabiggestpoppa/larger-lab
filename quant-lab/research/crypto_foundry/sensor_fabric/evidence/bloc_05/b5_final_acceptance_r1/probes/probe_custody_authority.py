#!/usr/bin/env python3
"""Wave 4 candidate custody-source authority acceptance.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Every record here is synthetic and every grant stays unadmitted: the point is to
measure what the checker binds, not to create authority.

  B5_WAVE2_LAB=<pinned candidate export> B5_MANIFEST=<approval_manifest.json> \
  python probes/probe_custody_authority.py
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import sys
from datetime import datetime, timedelta, timezone

LAB = pathlib.Path(os.environ["B5_WAVE2_LAB"]).resolve()
sys.path.insert(0, str(LAB / "src"))
MANIFEST = pathlib.Path(os.environ["B5_MANIFEST"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))

from crypto_sensor_fabric.normalization import authority as authority_module  # noqa: E402
from crypto_sensor_fabric.normalization.consumer.custody_authority import (  # noqa: E402
    SUPPORTED_RECORD_KINDS,
    CustodyAuthorityIdentity,
    derive_custody_authority,
)
from crypto_sensor_fabric.normalization.consumer.custody_source_authority import (  # noqa: E402
    ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS,
    CustodySourceAuthorityRecord,
    CustodySourceAuthorityRecordSet,
    CustodySourceAuthorityRefusal,
    authorize_custody_source,
)
from crypto_sensor_fabric.normalization.consumer.models import (  # noqa: E402
    CustodyAuthorityBasis,
)

UTC = timezone.utc
AT = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
CUTOFF = AT + timedelta(hours=1)
DIGEST = "a" * 64
RESULTS: list[dict] = []
FINDINGS: list[dict] = []


def check(cid, title, expected, observed, ok, note=""):
    RESULTS.append({"check_id": cid, "title": title, "expected": expected,
                    "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def source_record(**overrides):
    values = dict(source_id="source-1", store_id="store-1", operating_entity="operator-entity",
                  record_kinds=("TRADE",), providers=("BINANCE_USDM",), valid_from=AT,
                  valid_until=None, manifest_sha256=DIGEST, issued_by="operator")
    values.update(overrides)
    return CustodySourceAuthorityRecord(**values)


def authorize(records, **overrides):
    values = dict(records=CustodySourceAuthorityRecordSet(records=tuple(records)),
                  manifest_sha256=DIGEST, source_id="source-1", record_kind="TRADE",
                  provider="BINANCE_USDM", knowledge_cutoff=CUTOFF,
                  identity_sha256="c" * 64, expected_identity_sha256="c" * 64)
    values.update(overrides)
    return authorize_custody_source(**values)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    shipped = MANIFEST.read_bytes()
    digest = hashlib.sha256(shipped).hexdigest()
    payload = json.loads(shipped)

    check("W4-CU-01", "the shipped manifest is the reviewed production root",
          authority_module.TRUSTED_MANIFEST_SHA256, digest,
          digest == authority_module.TRUSTED_MANIFEST_SHA256)
    check("W4-CU-02", "the shipped root approves no artifact",
          "0 artifacts", len(payload.get("artifacts") or {}),
          not payload.get("artifacts"))

    identity = CustodyAuthorityIdentity(manifest_sha256=digest, artifact_id="synthetic.yaml",
                                        approval_id="SYNTHETIC", registry_digest="d" * 64,
                                        record_kind="TRADE", provider="BINANCE_USDM",
                                        knowledge_cutoff=AT)
    derivation = derive_custody_authority(manifest_bytes=shipped, identity=identity)
    check("W4-CU-03", "the shipped root yields INTEGRATION_REQUIRED, never AUTHORIZED",
          "INTEGRATION_REQUIRED", derivation.basis.value,
          derivation.basis is CustodyAuthorityBasis.INTEGRATION_REQUIRED)
    check("W4-CU-04", "the absent contract is named rather than invented",
          "OPERATOR_CUSTODY_SOURCE_AUTHORITY_RECORD_V1",
          (derivation.unresolved_contract or "")[:80],
          "OPERATOR_CUSTODY_SOURCE_AUTHORITY_RECORD_V1"
          in (derivation.unresolved_contract or ""))

    complete = authorize([source_record()])
    check("W4-CU-05", "a complete-looking source record still cannot authorize",
          "INTEGRATION_REQUIRED with no admission", complete.basis.value,
          complete.basis is CustodyAuthorityBasis.INTEGRATION_REQUIRED
          and not ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS)
    fabricated = authorize([source_record(issued_by="operator-look-alike")])
    check("W4-CU-06", "fabricated but well-formed authority metadata is not a grant",
          "INTEGRATION_REQUIRED", fabricated.basis.value,
          fabricated.basis is CustodyAuthorityBasis.INTEGRATION_REQUIRED,
          "the checker cannot tell an operator signature from a look-alike; the empty "
          "admission set is the only discriminator and it is what keeps this honest")

    cases = {
        "manifest root": (dict(manifest_sha256="d" * 64), {}, "MANIFEST_ROOT_MISMATCH"),
        "revoked": (dict(revoked=True), {}, "REVOKED"),
        "not yet valid": (dict(valid_from=AT + timedelta(days=1)), {}, "NOT_YET_VALID"),
        "expired": (dict(valid_until=AT), {}, "EXPIRED"),
        "kind": (dict(record_kinds=("LIQUIDATION",)), {}, "RECORD_KIND_NOT_GRANTED"),
        "provider": (dict(providers=("OKX",)), {}, "PROVIDER_NOT_GRANTED"),
        "identity digest": (dict(), dict(identity_sha256="e" * 64), "IDENTITY_DIGEST_MISMATCH"),
        "other source": (dict(), dict(source_id="source-2"), "UNLISTED_SOURCE"),
    }
    observed = {}
    for label, (record_overrides, call_overrides, _expected) in cases.items():
        verdict = authorize([source_record(**record_overrides)], **call_overrides)
        observed[label] = verdict.refusal.value if verdict.refusal else None
    check("W4-CU-07", "every negative branch is measured and each names its own cause",
          {label: expected for label, (_, _, expected) in cases.items()},
          observed,
          observed == {label: expected for label, (_, _, expected) in cases.items()})

    inert = {}
    for field, value in (("store_id", "store-2"), ("operating_entity", "another-entity")):
        inert[field] = authorize([source_record(**{field: value})]).basis.value
    check("W4-CU-08", "store and operating entity are authorization axes, not decoration",
          "a verdict that distinguishes them, or an explicit statement that they are metadata",
          inert, False,
          "the consumption identity carries no store or entity, so both values produce the same "
          "verdict; the record binds them but the checker can never compare them")

    orders = {}
    for label, records in (("valid then revoked", [source_record(), source_record(revoked=True)]),
                           ("revoked then valid", [source_record(revoked=True), source_record()])):
        verdict = authorize(records)
        orders[label] = {"basis": verdict.basis.value,
                         "refusal": verdict.refusal.value if verdict.refusal else None}
    check("W4-CU-09", "a revoked grant dominates a valid one for the same source",
          "UNAUTHORIZED/REVOKED in both record orders",
          orders,
          all(row["refusal"] == "REVOKED" for row in orders.values()),
          "the checker reads records.for_source(source_id)[0] only, so a revocation listed after "
          "a valid grant is never seen: revocation can be bypassed by append order")

    check("W4-CU-10", "a wildcard record kind cannot be constructed",
          "ValidationError", _outcome(lambda: source_record(record_kinds=("ANY",))),
          _outcome(lambda: source_record(record_kinds=("ANY",))) == "ValidationError")
    check("W4-CU-11", "the supported kinds are the frozen two",
          ["LIQUIDATION", "TRADE"], sorted(SUPPORTED_RECORD_KINDS),
          sorted(SUPPORTED_RECORD_KINDS) == ["LIQUIDATION", "TRADE"])

    failed = [r["check_id"] for r in RESULTS if r["status"] != "PASS"]
    FINDINGS.append({
        "id": "W4-CU-F1", "severity": "actual implementation defect",
        "statement": "The custody-source checker evaluates only the first record for a source, so "
                     "a revocation appended after a valid grant is ignored.",
        "observed": orders,
        "consequence": "Revocation is order-dependent. A source whose grant was revoked can still "
                       "be reported INTEGRATION_REQUIRED (not UNAUTHORIZED), which is the wrong "
                       "denial direction for an authority check.",
    })
    FINDINGS.append({
        "id": "W4-CU-F2", "severity": "missing evidence",
        "statement": "store_id and operating_entity are bound in the record but never compared.",
        "observed": inert,
        "consequence": "The mission's exact source/store/entity binding is only half measured: "
                       "source, kind, provider, manifest root, validity and revocation are "
                       "enforced; store and entity are carried metadata.",
    })
    output = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "target": "B5_FINAL_INDEPENDENT_IMPLEMENTATION_ACCEPTANCE_READY_FOR_I23",
        "section": "6 candidate custody authority",
        "lab": str(LAB),
        "manifest": {"path": str(MANIFEST), "sha256": digest,
                     "trusted_pin": authority_module.TRUSTED_MANIFEST_SHA256,
                     "artifacts": len(payload.get("artifacts") or {})},
        "admitted_source_record_digests": sorted(ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS),
        "controls_total": len(RESULTS),
        "controls_failed": len(failed),
        "controls": RESULTS,
        "findings": FINDINGS,
        "supported_record_kinds": sorted(SUPPORTED_RECORD_KINDS),
        "acceptance": {
            "mechanism": "MEASURED_ONLY",
            "positive_branch": "NOT_EXERCISED - no operator record exists and none may be "
                               "synthesised",
            "status": "NOT_ACCEPTED_AT_PINNED_CANDIDATE",
        },
        "non_claims": [
            "No source is authorized; no manifest is activated.",
            "Synthetic mechanism tests are not source authorization.",
        ],
    }
    (OUT / "06_custody_authority.json").write_text(
        json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"custody: {len(RESULTS) - len(failed)}/{len(RESULTS)} controls passed; failed={failed}")
    return 0


def _outcome(fn):
    try:
        fn()
        return "built"
    except Exception as exc:  # noqa: BLE001
        return type(exc).__name__


if __name__ == "__main__":
    sys.exit(main())
