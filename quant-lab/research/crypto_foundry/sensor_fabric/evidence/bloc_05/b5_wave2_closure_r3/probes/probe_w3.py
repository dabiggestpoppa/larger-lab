#!/usr/bin/env python3
"""Wave 3 independent controls: I14, replay binding, custody authority, I08, I22.

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

Read-only against an exported copy of the audited candidate source.  Synthetic
positive controls stay synthetic; nothing here activates a real authority, and
no control demands one.  Usage:

  B5_WAVE2_LAB=<candidate export root> B5_MANIFEST=<approval_manifest.json> \
  B5_PRIOR=<prior probe.py.txt> python probes/probe_w3.py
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
MANIFEST = pathlib.Path(os.environ["B5_MANIFEST"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))

_loader = importlib.machinery.SourceFileLoader("prior_w3", str(PRIOR))
prior = importlib.util.module_from_spec(importlib.util.spec_from_loader("prior_w3", _loader))
sys.modules["prior_w3"] = prior
_loader.exec_module(prior)

from crypto_sensor_fabric.contracts.enums import SensorFamily  # noqa: E402
from crypto_sensor_fabric.normalization import authority as authority_module  # noqa: E402
from crypto_sensor_fabric.normalization.common.methodologies import (  # noqa: E402
    NormalizationMethodology,
    NormalizationMethodologyRegistry,
    UnknownNormalizationMethodology,
)
from crypto_sensor_fabric.normalization.consumer import policy as consumer_policy  # noqa: E402
from crypto_sensor_fabric.normalization.consumer.custody_authority import (  # noqa: E402
    CustodyAuthorityBasis,
    CustodyAuthorityIdentity,
    derive_custody_authority,
)
from crypto_sensor_fabric.normalization.generation import (  # noqa: E402
    T1GenerationWriter,
    stage_generation,
)
from crypto_sensor_fabric.normalization.generation.writer import generation_record_bytes  # noqa: E402
from crypto_sensor_fabric.normalization.query import T1Query, query_t1  # noqa: E402
from crypto_sensor_fabric.normalization.sensors import (  # noqa: E402
    BookSequenceStatus,
    classify_sequence,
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


# ---------------------------------------------------------------------------
# I14 -- range classification
# ---------------------------------------------------------------------------

def i14():
    members = {member.value for member in BookSequenceStatus}
    check("W3-I14-01", "positive control: an adjacent successor classifies contiguous",
          "CONTIGUOUS", classify_sequence("1001", "1000").value,
          classify_sequence("1001", "1000") is BookSequenceStatus.CONTIGUOUS)
    check("W3-I14-02", "a true multi-id range update tails past the predecessor",
          "GAP_DETECTED", classify_sequence("1005", "1000").value,
          classify_sequence("1005", "1000") is BookSequenceStatus.GAP_DETECTED,
          "the update spans 1001..1005 and covers every id after 1000")
    check("W3-I14-03", "the classifier exposes no range member",
          "no RANGE/CONTIGUOUS_RANGE member", str(sorted(members)),
          not {"RANGE", "CONTIGUOUS_RANGE", "RANGE_UPDATE"} & members)
    head = classify_sequence("1001", "1000")
    tail = classify_sequence("1005", "1000")
    check("W3-I14-04", "one update has one range verdict independent of token choice",
          "same verdict for the same update",
          f"head token -> {head.value}; tail token -> {tail.value}", head == tail,
          "a caller passing the range head certifies, a caller passing the tail detects a gap; "
          "the frozen contract defines no token convention")
    check("W3-I14-05", "unprovable sequences fail closed",
          "UNKNOWN_SEQUENCE", classify_sequence(None, "1000").value,
          classify_sequence(None, "1000") is BookSequenceStatus.UNKNOWN_SEQUENCE)


# ---------------------------------------------------------------------------
# Replay binding -- record-specific evidence vs a global Boolean
# ---------------------------------------------------------------------------

def replay():
    gid = "gen-w3-replay"
    with tempfile.TemporaryDirectory(prefix="b5audit-w3r-") as tmp:
        d = descriptor(generation_id=gid)
        base = make_record(generation=gid, native_event_id="r1", revision="r1", value="100")
        quality = base.quality.model_copy(
            update={"replay_quality": prior.QualityDimensionState.VERIFIED}
        )
        rows = [mint(base.model_copy(update={"quality": quality}))]
        writer = T1GenerationWriter(tmp, clock=lambda: T0)
        writer.publish(stage_generation(descriptor=d, records=rows),
                       input_manifests=[_Manifest(MANIFEST_REF)])

        check("W3-RB-01", "the global replay-binding law is declared unestablished",
              "False", str(consumer_policy.REPLAY_RECORD_BINDING_ESTABLISHED),
              consumer_policy.REPLAY_RECORD_BINDING_ESTABLISHED is False)
        boundary_src = (LAB / "src" / "crypto_sensor_fabric" / "normalization" / "query"
                        / "boundary.py").read_text(encoding="utf-8")
        consults_record_binding = any(
            marker in boundary_src
            for marker in ("assess_replay_eligibility", "RECORD_PROVIDER_ARTIFACT_BINDING",
                           "REPLAY_BINDING_CLAIMS")
        )
        check("W3-RB-02", "the query boundary consults record-specific replay-binding evidence",
              "a per-record binding verdict/claims object",
              f"boundary references record-binding evidence: {consults_record_binding}",
              consults_record_binding,
              "the consumer policy names four claims and marks RECORD_PROVIDER_ARTIFACT_BINDING "
              "unresolved, but the T1 query boundary never reads them: it keys on one global ")

        result = query_t1(T1Query(generation_id=gid,
                                  sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                  require_replay_eligibility=True),
                          generations=writer)
        check("W3-RB-03", "replay eligibility terminates in INTEGRATION_REQUIRED",
              "0 rows, REPLAY_BINDING_UNRESOLVED, INTEGRATION_REQUIRED",
              f"{len(result.rows)} rows, {[r.value for r in result.refusals]}, "
              f"{result.integration_state}",
              not result.rows and result.integration_state == "INTEGRATION_REQUIRED"
              and any(r.value == "REPLAY_BINDING_UNRESOLVED" for r in result.refusals))

        original = consumer_policy.REPLAY_RECORD_BINDING_ESTABLISHED
        consumer_policy.REPLAY_RECORD_BINDING_ESTABLISHED = True
        try:
            granted = query_t1(T1Query(generation_id=gid,
                                       sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                       require_replay_eligibility=True),
                               generations=writer)
        finally:
            consumer_policy.REPLAY_RECORD_BINDING_ESTABLISHED = original
        check("W3-RB-04", "granting replay eligibility requires per-record binding evidence",
              "a per-record binding is consulted; a global Boolean alone is insufficient",
              f"flipping one module Boolean returned {len(granted.rows)} row(s) with no "
              f"per-record binding, refusals={[r.value for r in granted.refusals]}",
              not granted.rows,
              "the boundary reads exactly one global Boolean; no record-level evidence is "
              "consulted, so the global Boolean substitutes for the individual binding")


# ---------------------------------------------------------------------------
# Custody-source authority
# ---------------------------------------------------------------------------

def custody():
    shipped = MANIFEST.read_bytes()
    import hashlib
    digest = hashlib.sha256(shipped).hexdigest()
    check("W3-CU-01", "the shipped manifest is the reviewed production root",
          authority_module.TRUSTED_MANIFEST_SHA256, digest,
          digest == authority_module.TRUSTED_MANIFEST_SHA256)
    payload = json.loads(shipped)
    check("W3-CU-02", "the shipped root approves no artifact",
          "0 artifacts", f"{len(payload.get('artifacts') or {})} artifacts",
          not payload.get("artifacts"))

    identity = CustodyAuthorityIdentity(
        manifest_sha256=digest,
        artifact_id="synthetic-artifact.yaml",
        approval_id="SYNTHETIC-APPROVAL",
        registry_digest="d" * 64,
        record_kind="TRADE",
        provider="OKX_SWAP",
        knowledge_cutoff=T0,
    )
    derivation = derive_custody_authority(manifest_bytes=shipped, identity=identity)
    check("W3-CU-03", "the shipped root yields INTEGRATION_REQUIRED, never AUTHORIZED",
          "INTEGRATION_REQUIRED", derivation.basis.value,
          derivation.basis is CustodyAuthorityBasis.INTEGRATION_REQUIRED)
    check("W3-CU-04", "the missing contract is named, not invented",
          "OPERATOR_CUSTODY_SOURCE_AUTHORITY_RECORD_V1",
          (derivation.unresolved_contract or "")[:120],
          "OPERATOR_CUSTODY_SOURCE_AUTHORITY_RECORD_V1" in (derivation.unresolved_contract or ""))

    foreign = b'{"schema_version":"b5-i09p2a-1","authority_id":"ATTACKER","artifacts":{}}'
    foreign_derivation = derive_custody_authority(manifest_bytes=foreign, identity=identity)
    check("W3-CU-05", "a foreign manifest is UNAUTHORIZED",
          "UNAUTHORIZED", foreign_derivation.basis.value,
          foreign_derivation.basis is CustodyAuthorityBasis.UNAUTHORIZED)

    # Synthetic root that DOES approve an artifact: still no custody-source grant.
    synthetic = json.dumps({
        "schema_version": "b5-i09p2a-1",
        "authority_id": "SYNTHETIC_ROOT",
        "artifacts": {
            "synthetic-artifact.yaml": {
                "sha256": "d" * 64,
                "approval_id": "SYNTHETIC-APPROVAL",
                "registry_schema_version": "9.9.9",
                "approved_at": "2026-01-01",
                "valid_until": "2027-01-01",
                "evidence_blobs": {"SYNTHETIC": "e" * 64},
                "allowed_methodologies": ["M"],
                "evidence": {"OKX_SWAP": {"field": ["SYNTHETIC"]}},
                "declared_native_fields": {"OKX_SWAP": ["field"]},
                "resolved_blocking_assumptions": ["synthetic"],
            }
        },
        "revoked_approval_ids": [],
    }, sort_keys=True).encode("utf-8")
    pin = authority_module.TRUSTED_MANIFEST_SHA256
    authority_module.TRUSTED_MANIFEST_SHA256 = hashlib.sha256(synthetic).hexdigest()
    try:
        synthetic_identity = identity.model_copy(
            update={"manifest_sha256": hashlib.sha256(synthetic).hexdigest()}
        )
        synthetic_derivation = derive_custody_authority(
            manifest_bytes=synthetic, identity=synthetic_identity
        )
    finally:
        authority_module.TRUSTED_MANIFEST_SHA256 = pin
    check("W3-CU-06", "an artifact approval is not custody-source authorization",
          "INTEGRATION_REQUIRED / UNAUTHORIZED, never AUTHORIZED",
          synthetic_derivation.basis.value,
          synthetic_derivation.basis is not CustodyAuthorityBasis.AUTHORIZED,
          "the mechanism cannot be talked into a grant by adding an artifact row")


# ---------------------------------------------------------------------------
# I08 -- unit methodology evidence
# ---------------------------------------------------------------------------

def i08():
    def methodology(version):
        return NormalizationMethodology(
            methodology_id="W3-METH-1",
            version=version,
            sensor_family=SensorFamily.MECHANICAL_TRADE,
            description="audit synthetic methodology",
            formula_or_algorithm="native * 1",
            required_inputs=("native_quantity",),
            output_units=("CONTRACTS",),
            PIT_requirements="rate observed at or before the cutoff",
            known_limitations=("synthetic probe row",),
            introduced_at="wave3",
        )

    registry = NormalizationMethodologyRegistry(
        schema_version="w3-reg-1", methodologies=(methodology("1.0"), methodology("2.0"))
    )
    check("W3-I08-01", "a registered (id, version) resolves",
          "1.0", registry.require("W3-METH-1", "1.0").version,
          registry.require("W3-METH-1", "1.0").version == "1.0")
    check("W3-I08-02", "an unknown version is refused, never defaulted",
          "UnknownNormalizationMethodology",
          _outcome(lambda: registry.require("W3-METH-1", "9.9")),
          _outcome(lambda: registry.require("W3-METH-1", "9.9")) == "UnknownNormalizationMethodology")
    check("W3-I08-03", "two live versions make an unversioned lookup fail closed",
          "UnknownNormalizationMethodology",
          _outcome(lambda: registry.require("W3-METH-1")),
          _outcome(lambda: registry.require("W3-METH-1")) == "UnknownNormalizationMethodology")
    check("W3-I08-04", "a methodology cannot be inferred from the sensor family alone",
          "resolve() needs an id and a version", f"resolve('W3-METH-1') -> "
          f"{registry.resolve('W3-METH-1')}", registry.resolve("W3-METH-1") is None)
    duplicate = _outcome(lambda: NormalizationMethodologyRegistry(
        schema_version="w3-reg-2", methodologies=(methodology("1.0"), methodology("1.0"))))
    check("W3-I08-05", "a silent formula change under one identity is refused",
          "ValueError (pydantic ValidationError is a ValueError)", duplicate,
          duplicate in {"ValueError", "ValidationError"})
    check("W3-I08-06", "the unit methodology version is declared",
          "B5_I08_UNITS_V1", _methodology_version(),
          _methodology_version() == "B5_I08_UNITS_V1")


def _methodology_version():
    from crypto_sensor_fabric.normalization.common.conversion import METHODOLOGY_VERSION
    return METHODOLOGY_VERSION


def _outcome(fn):
    try:
        value = fn()
        return type(value).__name__
    except Exception as exc:  # noqa: BLE001
        return type(exc).__name__


# ---------------------------------------------------------------------------
# I22 -- presence and deterministic reproduction
# ---------------------------------------------------------------------------

def i22():
    src = LAB / "src" / "crypto_sensor_fabric"
    i22_hits = [p.name for p in src.rglob("*.py") if "i22" in p.name.lower()
                or "i22" in p.read_text(encoding="utf-8", errors="replace").lower()]
    check("W3-I22-01", "an I22 surface exists to reproduce",
          "an I22 module or named law", f"{len(i22_hits)} file(s) mention I22",
          bool(i22_hits),
          "I22 is not implemented; the mission's I22 reproduction cannot be run against a "
          "surface that does not exist")

    gid = "gen-w3-i22"
    records = [
        mint(make_record(generation=gid, native_event_id="z1", revision="r1", value="100")),
        mint(make_record(generation=gid, native_event_id="z2", revision="r1", value="200")),
    ]
    with tempfile.TemporaryDirectory(prefix="b5audit-i22a-") as a, \
            tempfile.TemporaryDirectory(prefix="b5audit-i22b-") as b:
        digests = []
        payloads = []
        for root in (a, b):
            writer = T1GenerationWriter(root, clock=lambda: T0)
            writer.publish(stage_generation(descriptor=descriptor(generation_id=gid),
                                            records=records),
                           input_manifests=[_Manifest(MANIFEST_REF)])
            record = writer.read(gid)
            digests.append(record.content_digest)
            payloads.append(generation_record_bytes(record))
        check("W3-I22-02", "partial reproduction: publication is byte-deterministic across roots",
              "identical record bytes and digest", f"digest={digests[0][:16]}, equal="
              f"{digests[0] == digests[1]}", digests[0] == digests[1] and payloads[0] == payloads[1],
              "this is the I18 determinism property, NOT an I22 replay")

        writer = T1GenerationWriter(a, clock=lambda: T0)
        first = query_t1(T1Query(generation_id=gid,
                                 sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                 knowledge_cutoff=T0), generations=writer)
        second = query_t1(T1Query(generation_id=gid,
                                  sensor_family=SensorFamily.MECHANICAL_OPEN_INTEREST,
                                  knowledge_cutoff=T0), generations=writer)
        check("W3-I22-03", "partial reproduction: repeated queries are identical",
              "identical dumps", str(first.model_dump() == second.model_dump()),
              first.model_dump() == second.model_dump())


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    i14()
    replay()
    custody()
    i08()
    i22()
    passed = sum(1 for r in RESULTS if r["status"] == "PASS")
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "target": "B5_WAVE2_TARGETED_ACCEPTANCE_AND_WAVE3_VERIFICATION_PROGRESS",
        "candidate": os.environ.get("B5_CANDIDATE", "e72895ae8142e7d91242219dcdda563da2bae738"),
        "controls_total": len(RESULTS),
        "controls_passed": passed,
        "controls_failed": len(RESULTS) - passed,
        "controls": RESULTS,
        "readiness": {
            "I14_RANGE_CLASSIFICATION": "UNSUPPORTED (pairwise only)",
            "REPLAY_RECORD_BINDING": "NOT_ESTABLISHED (one global Boolean substitutes)",
            "CUSTODY_SOURCE_AUTHORITY": "INTEGRATION_REQUIRED (contract unresolved)",
            "I08_UNIT_METHODOLOGY": "versioned registry present; conversion evidence unchanged",
            "I22": "NOT_IMPLEMENTED",
        },
        "non_claims": [
            "No authority is activated; synthetic positive controls stay synthetic.",
            "No provider evidence is promoted.",
            "No gate is advanced by this file.",
        ],
    }
    (OUT / "06_wave3_controls.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"Wave 3 controls: {passed}/{len(RESULTS)} passed")
    for row in RESULTS:
        if row["status"] != "PASS":
            print(f"  FAIL {row['check_id']}: {row['title']} -- {row['observed']}")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
