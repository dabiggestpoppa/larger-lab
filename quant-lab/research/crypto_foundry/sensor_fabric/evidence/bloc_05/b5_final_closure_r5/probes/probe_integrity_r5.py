#!/usr/bin/env python3
"""Test-integrity reattack: are the two mutation controls still load-bearing?

SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT.

The R3 audit found the two P3 mutation controls asserting ``REFUSE`` after the
mutation.  That passed, but only because a downstream missing-binding refusal
masked the corrupted intermediate control: the test would pass whether the
control worked or not.

The final candidate adds a real per-record binding surface and a positive
acceptance control.  This probe rebuilds both mutation experiments directly:
with a binding derived from the record's own lineage and an explicitly synthetic
admission, removing ``_rebind`` / the replay gate must make the forbidden
``ACCEPT_FIELD_BINDING`` reachable.  It also shows the old shape (no binding) is
masked, which is what made it vacuous.

  B5_PIN_WT=<detached worktree at FINAL> python probes/probe_integrity_r5.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import subprocess
import sys

import pytest

WT = pathlib.Path(os.environ["B5_PIN_WT"]).resolve()
OUT = pathlib.Path(os.environ.get("B5_OUT", pathlib.Path(__file__).resolve().parents[1] / "results"))
FINAL = "12298a610d8490f1f5272c8806015faec37c3af2"
TEST_FILE = WT / "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_p3_consumer_security.py"
POLICY_TEST = WT / "quant-lab/tests/crypto_sensor_fabric/normalization/test_b5_p3_consumer_policy.py"

CHECKS: list[dict] = []


def check(cid, claim, expected, observed, ok, note=""):
    CHECKS.append({"check_id": cid, "claim": claim, "expected": expected,
                   "observed": observed, "status": "PASS" if ok else "FAIL", "note": note})


def load_test_module():
    sys.path.insert(0, str(WT / "quant-lab/src"))
    spec = importlib.util.spec_from_file_location("b5r5_security_controls", TEST_FILE)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def verdict_row(verdict) -> dict:
    return {
        "decision": getattr(verdict.decision, "value", str(verdict.decision)),
        "refusal_reason": getattr(getattr(verdict, "refusal_reason", None), "value",
                                  getattr(verdict, "refusal_reason", None)),
        "refusal_detail": (getattr(verdict, "refusal_detail", None) or "")[:300],
        "custody_status": getattr(verdict, "custody_status", None),
        "replay_status": getattr(verdict, "replay_status", None),
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=WT, capture_output=True,
                          encoding="utf-8", check=False).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=WT, capture_output=True,
                           encoding="utf-8", check=False).stdout.strip()
    check("IG-01", "the integrity worktree is the final candidate and clean",
          {"head": FINAL, "dirty": "empty"}, {"head": head, "dirty": dirty.splitlines()[:3]},
          head == FINAL and not dirty)

    mod = load_test_module()
    source = TEST_FILE.read_text(encoding="utf-8", errors="replace")
    policy_source = POLICY_TEST.read_text(encoding="utf-8", errors="replace")
    check("IG-02", "the final candidate carries a positive acceptance control",
          "a minted binding test reaching ACCEPT_FIELD_BINDING",
          "def test_a_minted_binding_reaches_the_accepting_branch" in policy_source
          and "assert verdict.decision is ConsumerDecision.ACCEPT_FIELD_BINDING" in policy_source,
          "def test_a_minted_binding_reaches_the_accepting_branch" in policy_source)
    check("IG-03", "both mutation controls assert the forbidden ACCEPT after mutation",
          "two '# forbidden' ACCEPT assertions",
          {"markers": source.count("assert mutated.decision is ConsumerDecision.ACCEPT_FIELD_BINDING")},
          source.count("assert mutated.decision is ConsumerDecision.ACCEPT_FIELD_BINDING") >= 2,
          "the R3 version asserted REFUSE here, which the downstream guard supplied anyway")

    mp = pytest.MonkeyPatch()
    try:
        record = mod._staged(mod._trade_record(mp))
        binding, artifacts = mod._record_binding(record)
        mod.binding_module.OPERATOR_ADMITTED_BINDING_VERSIONS = frozenset(
            {mod.REPLAY_BINDING_SCHEMA_VERSION})
        mod.policy_module.REPLAY_RECORD_BINDING_ESTABLISHED = True
        request = mod._request(
            record,
            replay_record_binding=binding,
            replay_verified_artifacts=artifacts,
        )

        # -- the rebinding mutation, with a real binding ----------------------
        guarded = mod._policy(
            mod._manifest(),
            custody=mod.FlipCustody(mod.DOC_BYTES, mod.TAMPERED_BYTES),
            source=mod._Source(mod.CustodyAuthorityBasis.AUTHORIZED),
        ).evaluate(request)
        guarded_row = verdict_row(guarded)
        check("IG-04", "the intact rebinding control refuses the swapped bytes",
              "REFUSE naming the artifact/evidence, not the missing binding",
              guarded_row,
              guarded_row["decision"] == "REFUSE"
              and "no per-record binding" not in (guarded_row["refusal_detail"] or ""),
              "the refusal is the specific control, so the measurement is not masked")

        mp.setattr(mod.TrustConsumerPolicy, "_rebind", lambda self, *args, **kwargs: None)
        mutated = mod._policy(
            mod._manifest(),
            custody=mod.FlipCustody(mod.DOC_BYTES, mod.TAMPERED_BYTES),
            source=mod._Source(mod.CustodyAuthorityBasis.AUTHORIZED),
        ).evaluate(request)
        mutated_row = verdict_row(mutated)
        check("IG-05", "removing rebinding now lets the swapped bytes through",
              "ACCEPT_FIELD_BINDING (the forbidden outcome becomes reachable)",
              mutated_row, mutated_row["decision"] == "ACCEPT_FIELD_BINDING",
              "the mutation is detectable with the binding present")
        mp.undo()

        # -- the old shape: no binding, same mutation ------------------------
        mp = pytest.MonkeyPatch()
        mod._pin(mp, mod._manifest())
        no_binding = mod._request(record)
        masked_guard = mod._policy(
            mod._manifest(),
            custody=mod.FlipCustody(mod.DOC_BYTES, mod.TAMPERED_BYTES),
            source=mod._Source(mod.CustodyAuthorityBasis.AUTHORIZED),
        ).evaluate(no_binding)
        mp.setattr(mod.TrustConsumerPolicy, "_rebind", lambda self, *args, **kwargs: None)
        masked_mutated = mod._policy(
            mod._manifest(),
            custody=mod.FlipCustody(mod.DOC_BYTES, mod.TAMPERED_BYTES),
            source=mod._Source(mod.CustodyAuthorityBasis.AUTHORIZED),
        ).evaluate(no_binding)
        masked_guard_row, masked_row = verdict_row(masked_guard), verdict_row(masked_mutated)
        check("IG-06", "without a binding the same mutation is masked, as R3 measured",
              "both guarded and mutated REFUSE for the missing binding",
              {"guarded": masked_guard_row, "mutated": masked_row},
              masked_guard_row["decision"] == "REFUSE" and masked_row["decision"] == "REFUSE"
              and "no per-record binding" in (masked_row["refusal_detail"] or ""),
              "this is why the R3 expectation was vacuous, and why the positive path is required")
        mp.undo()

        # -- the replay-gate mutation, with a real binding -------------------
        mp = pytest.MonkeyPatch()
        mod._pin(mp, mod._manifest())
        blocked = mod._replay_evidence(interval_complete=False)
        source = mod._Source(mod.CustodyAuthorityBasis.AUTHORIZED)
        gate_guarded = mod._policy(mod._manifest(), source=source).evaluate(
            mod._request(
                record,
                replay_evidence=blocked,
                replay_record_binding=binding,
                replay_verified_artifacts=artifacts,
            )
        )
        gate_guarded_row = verdict_row(gate_guarded)
        check("IG-07", "the intact replay gate refuses an interval-incomplete record",
              "REFUSE naming the replay block",
              gate_guarded_row,
              gate_guarded_row["decision"] == "REFUSE"
              and "no per-record binding" not in (gate_guarded_row["refusal_detail"] or ""))

        def eligible(self, evidence):
            return mod.policy_module._ReplayAdjudication(
                status="ELIGIBLE", blocked=False, detail="")

        mp.setattr(mod.TrustConsumerPolicy, "_adjudicate_replay", eligible)
        mp.setattr(mod.policy_module, "REPLAY_RECORD_BINDING_ESTABLISHED", True)
        gate_mutated = mod._policy(mod._manifest(), source=source).evaluate(
            mod._request(
                record,
                replay_evidence=blocked,
                replay_record_binding=binding,
                replay_verified_artifacts=artifacts,
            )
        )
        gate_mutated_row = verdict_row(gate_mutated)
        check("IG-08", "removing the replay gate now lets the blocked record through",
              "ACCEPT_FIELD_BINDING (the forbidden outcome becomes reachable)",
              gate_mutated_row, gate_mutated_row["decision"] == "ACCEPT_FIELD_BINDING")
        mp.undo()

        # -- the positive path is evidence, not a flag -----------------------
        mp = pytest.MonkeyPatch()
        mod._pin(mp, mod._manifest())
        mod.binding_module.OPERATOR_ADMITTED_BINDING_VERSIONS = frozenset()
        mod.policy_module.REPLAY_RECORD_BINDING_ESTABLISHED = True
        unadmitted = mod._policy(
            mod._manifest(), source=mod._Source(mod.CustodyAuthorityBasis.AUTHORIZED)
        ).evaluate(mod._request(
            record,
            replay_record_binding=binding,
            replay_verified_artifacts=artifacts,
        ))
        unadmitted_row = verdict_row(unadmitted)
        check("IG-09", "a binding without an admission does not reach acceptance",
              "not ACCEPT_FIELD_BINDING",
              unadmitted_row, unadmitted_row["decision"] != "ACCEPT_FIELD_BINDING",
              "the positive control requires an explicit, labelled admission, not the flag")
        mp.undo()
    finally:
        try:
            mp.undo()
        except Exception:  # noqa: BLE001 - the process is about to end
            pass

    # -- shipped state in a fresh interpreter --------------------------------
    probe = (
        "import sys; sys.path.insert(0, r'%s'); "
        "from crypto_sensor_fabric.normalization.consumer import policy, replay_binding as rb; "
        "print(policy.REPLAY_RECORD_BINDING_ESTABLISHED); "
        "print(sorted(rb.OPERATOR_ADMITTED_BINDING_VERSIONS))"
    ) % (WT / "quant-lab/src")
    fresh = subprocess.run([sys.executable, "-c", probe], cwd=WT, capture_output=True,
                           encoding="utf-8", errors="replace", check=False,
                           env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    lines = (fresh.stdout or "").splitlines()
    check("IG-10", "the shipped build admits nothing in a fresh interpreter",
          {"flag": "False", "admitted": "[]"},
          {"flag": lines[0] if lines else None, "admitted": lines[1] if len(lines) > 1 else None,
           "stderr": (fresh.stderr or "")[-200:]},
          lines[:2] == ["False", "[]"], "no test patch leaks out of the probe")
    check("IG-11", "the positive control admits the schema only through monkeypatch",
          "the test patches OPERATOR_ADMITTED_BINDING_VERSIONS for its own duration",
          "monkeypatch.setattr(\n        binding_module,\n        \"OPERATOR_ADMITTED_BINDING_VERSIONS\""
          in policy_source.replace("\r\n", "\n"),
          "monkeypatch.setattr(\n        binding_module,\n        \"OPERATOR_ADMITTED_BINDING_VERSIONS\""
          in policy_source.replace("\r\n", "\n"))
    check("IG-12", "no operator authority is required or fabricated by the audit",
          "synthetic admission is test-local and restored; the shipped set is empty",
          {"flag": "False", "admitted": "empty", "audit_grants": "none"},
          lines[:2] == ["False", "[]"])

    failed = [row["check_id"] for row in CHECKS if row["status"] != "PASS"]
    payload = {
        "label": "SECOND-AGENT TECHNICAL AUDIT - NOT ORGANIZATIONALLY INDEPENDENT",
        "section": "3 test integrity and mutation-control non-vacuity",
        "candidate": FINAL,
        "worktree": str(WT),
        "method": "both mutation experiments were rebuilt independently with the candidate's own "
                  "binding helpers; the same experiment was also run in the R3 shape (no binding) "
                  "to show where the masking came from",
        "checks": CHECKS,
        "checks_passed": len(CHECKS) - len(failed),
        "checks_total": len(CHECKS),
        "findings": ([{
            "id": "R5-IG-F1", "severity": "material",
            "statement": "The two P3 mutation controls were vacuous at 35985fe and are "
                         "load-bearing at 12298a610.",
            "observed": "with no binding, guarded and mutated both REFUSE for the missing "
                        "binding; with a lineage-derived binding and a synthetic admission, "
                        "removing _rebind or the replay gate reaches ACCEPT_FIELD_BINDING",
            "consequence": "The final controls measure the intermediate security control "
                           "rather than a downstream refusal; the R3 version did not.",
        }] if "IG-05" in [r["check_id"] for r in CHECKS if r["status"] == "PASS"]
            and "IG-08" in [r["check_id"] for r in CHECKS if r["status"] == "PASS"] else []),
        "non_claims": [
            "The synthetic admission is a test seam, not an operator admission.",
            "The shipped flag remains False and the shipped admitted set remains empty.",
        ],
    }
    (OUT / "03_integrity.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    for row in CHECKS:
        print(row["status"], row["check_id"], str(row["observed"])[:180])
    print(f"integrity: {len(CHECKS) - len(failed)}/{len(CHECKS)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
