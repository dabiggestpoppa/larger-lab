"""R4 adapted production controls for the six Bloc 6 material findings.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

The R2 lane's controls are imported read-only from
``r2_counterexamples/probe`` (byte-identical copies of
``b6_r2_independent_acceptance/probe``); this module never rewrites an R2
expectation.  Where a repair changed the legitimate call interface, the control
is RE-EXPRESSED against the repaired interface while keeping the original
INTENDED expected behaviour.  Every adapted row names the R2 control it stands
for and what was changed, so a reader can audit the adaptation instead of taking
it on trust.

Nothing here reads a provider, a capture, a credential or the network.  Every
identifier is fictional (``SYNTH-*``) and every number is invented.

Rows carry the same schema as the R2 controls:

  check_id / checkpoint / claim / oracle_expected / production_observed /
  verdict / note

verdict is one of:

  AGREE                      production matches the original intended behaviour
  DISAGREE                   production does not
  BOUNDED_DEBT               production is weaker than its own docstring claims,
                             but the frozen requirement still holds
  OBSERVATION                recorded behaviour with no frozen expectation
  ERROR                      the control itself could not execute
"""

from __future__ import annotations

import hashlib
import inspect
import sys
from datetime import timedelta
from pathlib import Path

ITEMS: list[dict] = []


def add(
    check_id: str,
    checkpoint: str,
    claim: str,
    expectation,
    observed,
    verdict: str,
    note: str = "",
    *,
    adapted_from: str | None = None,
    adaptation: str | None = None,
    frozen: str | None = None,
) -> None:
    ITEMS.append(
        {
            "check_id": check_id,
            "checkpoint": checkpoint,
            "claim": claim,
            "oracle_expected": expectation,
            "production_observed": observed,
            "verdict": verdict,
            "note": note,
            "adapted_from": adapted_from,
            "adaptation": adaptation,
            "frozen_reference": frozen,
        }
    )


def _err(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"


def _digest_of(records) -> str:
    payload = "\n".join(
        f"{row.t1_record_id}|{row.provider}|{row.venue}|"
        f"{','.join(str(quantity.native_value) for quantity in row.native_values)}"
        for row in sorted(records, key=lambda item: item.t1_record_id)
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class VerifiedGeneration:
    """The verified-generation surface ``bind_verified_generation`` consumes.

    The writer's real ``GenerationIntegrityReport`` carries ``state`` and
    ``content_digest`` but no row membership, so a caller that holds the rows
    joins report and members.  This stand-in exposes exactly the attributes the
    binding reads (``state``, ``generation_id``, ``content_digest``,
    ``records``), which is what makes the interface testable without a capture.
    """

    def __init__(
        self,
        generation_id: str,
        records,
        *,
        state: str = "VERIFIED",
        content_digest: str | None = None,
    ) -> None:
        self.generation_id = generation_id
        self.records = tuple(records)
        self.state = state
        self.content_digest = content_digest or _digest_of(self.records)


def run(candidate_root: Path, quality_dir: Path | None, r2_dir: Path) -> list[dict]:
    sys_path = str(r2_dir)
    if sys_path not in sys.path:
        sys.path.insert(0, sys_path)

    from probe import controls_b as cb  # noqa: PLC0415
    from probe import support as sp  # noqa: PLC0415

    from crypto_sensor_fabric.normalization.enums import (  # noqa: PLC0415
        LineageState,
        NormalizationQualityFlag,
        NormalizationStatus,
        QualityDimensionState,
    )
    from crypto_sensor_fabric.contracts.enums import SemanticEquivalence  # noqa: PLC0415
    from crypto_sensor_fabric.quality import enums as qe  # noqa: PLC0415
    from crypto_sensor_fabric.quality import models as qm  # noqa: PLC0415
    from crypto_sensor_fabric.quality.feed_health import (  # noqa: PLC0415
        evaluate_feed_health,
    )
    from crypto_sensor_fabric.quality.freshness import (  # noqa: PLC0415
        FreshnessPolicy,
        assess_freshness,
    )
    from crypto_sensor_fabric.quality.observation_health import (  # noqa: PLC0415
        ADMITTED_GENERATION_DIGESTS,
        BatchAuthority,
        BatchGenerationBinding,
        BatchRow,
        bind_verified_generation,
        run_batch_quality_pass,
    )
    from crypto_sensor_fabric.quality.reconciliation import reconcile  # noqa: PLC0415
    from crypto_sensor_fabric.quality.routing import (  # noqa: PLC0415
        RouteTable,
        RoutingRequest,
        select_sources,
    )
    from crypto_sensor_fabric.storage.enums import RevisionState  # noqa: PLC0415

    scope = sp.scope()
    versions = sp.versions()
    expectation = sp.expectation()
    policy = FreshnessPolicy(policy_version="fp-synth-1")
    good_freshness = assess_freshness(
        expectation=expectation, observed_at=sp.T0, as_of=sp.at(300), policy=policy
    )
    stale_freshness = assess_freshness(
        expectation=expectation, observed_at=sp.T0, as_of=sp.at(400_000), policy=policy
    )
    base_row = cb.t1_row()

    def row(record=None, freshness=None):
        return BatchRow(
            record=record or base_row,
            expectation=expectation,
            freshness=freshness or good_freshness,
        )

    def pass_for(binding, rows=None, authority=None, versions_override=None):
        kwargs = {"scope": scope, "versions": versions_override or versions, "binding": binding}
        if authority is not None:
            kwargs["authority"] = authority
        return run_batch_quality_pass(rows or [row()], **kwargs)

    # ------------------------------------------------------------------ I16
    bound = bind_verified_generation(
        VerifiedGeneration("gen-synth-1", [base_row]), synthetic=True
    )

    # I16-01 (retained positive path, unadapted interface is only where it lives)
    try:
        positive = pass_for(bound)
        assessment = positive.assessments[0]
        add(
            "I16-01",
            "SENSOR-B6-I16",
            "a valid synthetic generation member is replay-eligible, and the pass "
            "still reports itself as synthetic with no real-observation authority",
            {
                "replay_eligible": True,
                "data_blocked": False,
                "synthetic_generation": True,
                "real_observation_authority": False,
            },
            {
                "replay_eligible": assessment.replay_eligible,
                "data_blocked": assessment.data_blocked,
                "synthetic_generation": positive.synthetic_generation,
                "real_observation_authority": positive.real_observation_authority,
                "replay_eligible_count": positive.replay_eligible_count,
                "reasons": [reason.value for reason in assessment.reasons],
            },
            "AGREE"
            if assessment.replay_eligible
            and not assessment.data_blocked
            and positive.synthetic_generation
            and not positive.real_observation_authority
            else "DISAGREE",
            "the meaningful positive synthetic path survives the repair",
            adapted_from="I16-01",
            adaptation="call signature only: bind_verified_generation(...) replaces the "
            "caller-supplied generation_id/admitted/synthetic_generation keywords",
        )
    except Exception as exc:  # noqa: BLE001
        add(
            "I16-01",
            "SENSOR-B6-I16",
            "a valid synthetic generation member is replay-eligible",
            {"replay_eligible": True},
            {"error": _err(exc)},
            "ERROR",
            adapted_from="I16-01",
        )

    # I16-03 foreign generation: the declared generation differs from the binding
    foreign_versions = sp.versions(t1_generation="gen-foreign-9")
    try:
        pass_for(bound, versions_override=foreign_versions)
        observed, verdict = {"refused": False, "error": None}, "DISAGREE"
    except Exception as exc:  # noqa: BLE001
        observed, verdict = {"refused": True, "error": _err(exc)}, "AGREE"
    add(
        "I16-03",
        "SENSOR-B6-I16",
        "a row bound to another generation is refused, not passed through",
        {"refused": True},
        observed,
        verdict,
        "R2 controlled a caller-supplied generation_id string; the repaired pass "
        "compares versions.t1_generation against the binding's verified generation",
        adapted_from="I16-03",
        adaptation="the foreign generation is now expressed by the decision context "
        "(versions.t1_generation) because the pass no longer accepts a caller "
        "generation_id; the intended expectation (refusal) is unchanged",
        frozen="bloc_06/01 I16: a quality pass may only speak about the generation it "
        "was bound to",
    )

    # I16-03b matching declared generation but a foreign member
    try:
        pass_for(
            bound,
            rows=[row(cb.t1_row(record_id="T1-FOREIGN-2"))],
        )
        observed, verdict = {"refused": False}, "DISAGREE"
    except Exception as exc:  # noqa: BLE001
        observed, verdict = {"refused": True, "error": _err(exc)}, "AGREE"
    add(
        "I16-03b",
        "SENSOR-B6-I16",
        "a row outside the bound generation is refused even when the generation id matches",
        {"refused": True},
        observed,
        verdict,
        "membership, not identifier equality, decides whether a row belongs to the pass",
        adapted_from="I16-03",
        adaptation="new control enabled by the repaired interface (the R2 interface had "
        "no membership to test); intended behaviour is I16-03's",
    )

    # I16-03c mixed generations in one pass
    try:
        pass_for(bound, rows=[row(), row(cb.t1_row(record_id="T1-FOREIGN-2"))])
        observed, verdict = {"refused": False}, "DISAGREE"
    except Exception as exc:  # noqa: BLE001
        observed, verdict = {"refused": True, "error": _err(exc)}, "AGREE"
    add(
        "I16-03c",
        "SENSOR-B6-I16",
        "a mixed-generation batch is refused rather than partially assessed",
        {"refused": True},
        observed,
        verdict,
        adapted_from="I16-03",
        adaptation="new control enabled by the repaired interface",
    )

    # I16-03d empty / unverified generation cannot bind
    empty_verified = None
    try:
        bind_verified_generation(VerifiedGeneration("gen-empty", []))
        empty_verified = "ACCEPTED"
    except Exception as exc:  # noqa: BLE001
        empty_verified = _err(exc)
    unverified = None
    try:
        bind_verified_generation(
            VerifiedGeneration("gen-synth-1", [base_row], state="UNVERIFIED")
        )
        unverified = "ACCEPTED"
    except Exception as exc:  # noqa: BLE001
        unverified = _err(exc)
    add(
        "I16-03d",
        "SENSOR-B6-I16",
        "an empty generation cannot bind a batch",
        {"empty": "ValueError"},
        {"empty": empty_verified},
        "AGREE" if empty_verified.startswith("ValueError") else "DISAGREE",
        adapted_from="I16-04",
        adaptation="new control: the binding refuses to be minted from a generation with "
        "no members",
    )
    add(
        "I16-03f",
        "SENSOR-B6-I16",
        "the writer-verification test is a substring match, so a state string that merely "
        "CONTAINS 'VERIFIED' binds",
        {"unverified": "refused", "substring_states": ["UNVERIFIED", "NOT_VERIFIED"]},
        {"unverified": unverified},
        "BOUNDED_DEBT" if unverified == "ACCEPTED" else "AGREE",
        "`bind_verified_generation` tests `if \"VERIFIED\" not in state`, and "
        "'VERIFIED' is a substring of 'UNVERIFIED' and 'NOT_VERIFIED', so a generation "
        "whose own state says it was NOT verified still binds. The writer's real states "
        "(GenerationIntegrity: VERIFIED, FILE_MISSING, UNREADABLE, DIGEST_MISMATCH, "
        "PARTITION_*) never contain the substring, so real writer output is not "
        "affected, and no operator authority follows (see I16-04b/c); the docstring's "
        "\"an unverified generation never binds\" is nevertheless not true as written. "
        "Enum equality (state is GenerationIntegrity.VERIFIED) is the honest test",
        adapted_from="I16-04",
        adaptation="new control; the R2 lane had no generation state surface",
    )

    # I16-03e tampered generation content after binding
    tampered = base_row.model_copy(
        update={"native_values": (base_row.native_values[0].model_copy(update={"native_value": "9.9999"}),)}
    )
    try:
        tamper_pass = pass_for(bound, rows=[row(tampered)])
        tamper_observed = {
            "accepted": tamper_pass.assessments[0].replay_eligible,
            "digest_rechecked_by_pass": False,
            "binding_digest": bound.content_digest[:16],
            "content_digest_now": _digest_of([tampered])[:16],
        }
        tamper_verdict = "BOUNDED_DEBT"
    except Exception as exc:  # noqa: BLE001
        tamper_observed = {"refused": True, "error": _err(exc)}
        tamper_verdict = "AGREE"
    add(
        "I16-03e",
        "SENSOR-B6-I16",
        "tampered generation content is caught at the writer boundary, not re-derived by "
        "the batch pass",
        {"detected": "by the writer that verified the generation"},
        tamper_observed,
        tamper_verdict,
        "the pass trusts the writer's verification: it checks WHICH generation it serves "
        "and which rows are members, and never re-derives content bytes. Tampering after "
        "verification is therefore invisible to the pass. The writer does re-derive "
        "(`content_digest_of` vs `record.content_digest` in "
        "normalization/generation/writer.py, raising GenerationIntegrityError), and no "
        "operator authority follows, so this is bounded debt rather than a material "
        "reopening",
        adapted_from="I16-03",
        adaptation="the R2 lane had no content-digest surface; the control is new",
    )

    # I16-04 admission is an authority, not a caller boolean
    signature = inspect.signature(run_batch_quality_pass)
    params = list(signature.parameters)
    caller_binding = BatchGenerationBinding(
        generation_id="gen-synth-1",
        content_digest=bound.content_digest,
        record_ids=(),  # a caller who asserts verification but proves no membership
        synthetic=True,
        verified_by_writer=True,
    )
    try:
        pass_for(caller_binding)
        forged_membership = "ACCEPTED"
    except Exception as exc:  # noqa: BLE001
        forged_membership = _err(exc)
    unverified_binding = BatchGenerationBinding(
        generation_id="gen-synth-1",
        content_digest=bound.content_digest,
        record_ids=(base_row.t1_record_id,),
        synthetic=True,
        verified_by_writer=False,
    )
    unverified_pass = pass_for(unverified_binding)
    add(
        "I16-04",
        "SENSOR-B6-I16",
        "the admission is an authority, not a caller-supplied boolean",
        {
            "admitted_parameter": None,
            "binding_parameter": True,
            "unverified_binding_blocks_rows": True,
            "real_authority": False,
        },
        {
            "admitted_parameter": "admitted" if "admitted" in params else None,
            "binding_parameter": "binding" in params,
            "unverified_binding_blocks_rows": unverified_pass.assessments[0].data_blocked,
            "unverified_binding_reasons": [
                reason.value for reason in unverified_pass.assessments[0].reasons
            ],
            "caller_binding_without_membership": forged_membership,
            "admitted_digests": len(ADMITTED_GENERATION_DIGESTS),
        },
        "AGREE"
        if "admitted" not in params
        and "binding" in params
        and unverified_pass.assessments[0].data_blocked
        and forged_membership != "ACCEPTED"
        and not ADMITTED_GENERATION_DIGESTS
        else "DISAGREE",
        "the caller boolean is gone; an unverified binding blocks every row and an "
        "operator admission would have to come from the operator-populated digest set, "
        "which is empty",
        adapted_from="I16-04",
        adaptation="the R2 control inspected the `admitted: bool = True` parameter; the "
        "same requirement (admission must be an authority) is now checked on the "
        "repaired signature, the unverified-binding path and the empty admission set",
        frozen="bloc_06/01 I16 + accepted Bloc 5 boundary: generation integrity does not "
        "grant operator authority",
    )

    # I16-04b a fabricated writer proof is forgeable, but grants no authority
    forged = BatchGenerationBinding(
        generation_id="gen-synth-1",
        content_digest=bound.content_digest,
        record_ids=(base_row.t1_record_id,),
        synthetic=False,
        verified_by_writer=True,
    )
    forged_pass = pass_for(forged)
    add(
        "I16-04b",
        "SENSOR-B6-I16",
        "a hand-built binding cannot be distinguished from a writer-minted one",
        {
            "forgeable": True,
            "real_observation_authority": False,
            "note": "NamedTuple fields, no capability token",
        },
        {
            "forgeable": forged_pass.assessments[0].replay_eligible,
            "reported_synthetic_generation": forged_pass.synthetic_generation,
            "real_observation_authority": forged_pass.real_observation_authority,
        },
        "BOUNDED_DEBT"
        if forged_pass.real_observation_authority is False
        else "DISAGREE",
        "`BatchGenerationBinding` is a NamedTuple, so `verified_by_writer` and `synthetic` "
        "are caller-writable and the docstring's \"only bind_verified_generation sets "
        "verified_by_writer\" is a convention, not an enforcement. Real-observation "
        "authority is unaffected (non-synthetic AND operator-admitted digest, and the "
        "admitted set is empty), but the PASS-LEVEL `synthetic_generation` label follows "
        "the forged flag, so a forged binding can present a synthetic generation as "
        "non-synthetic in the report",
        adapted_from="I16-04",
        adaptation="new control (R2's finding was the boolean; this is the residual "
        "property of the replacement mechanism)",
    )

    # I16-04c synthetic binding presented as real authority
    try:
        pass_for(bound, authority=BatchAuthority.OPERATOR_ADMITTED)
        synthetic_authority = "ACCEPTED"
    except Exception as exc:  # noqa: BLE001
        synthetic_authority = _err(exc)
    add(
        "I16-04c",
        "SENSOR-B6-I16",
        "a synthetic binding presented as real historical authority is refused",
        {"refused": True},
        {
            "refused": synthetic_authority.startswith("ValueError"),
            "error": synthetic_authority,
            "real_observation_authority": bound.authorizes_real_observations,
        },
        "AGREE"
        if synthetic_authority.startswith("ValueError")
        and not bound.authorizes_real_observations
        else "DISAGREE",
        adapted_from="I16-04",
        adaptation="new control enabled by the repaired interface",
        frozen="bloc_06/01 I16: generation integrity does not grant operator authority",
    )

    # I16-05 missing record-specific replay eligibility -> DATA_BLOCKED
    partial_lineage = base_row.model_copy(
        update={
            "lineage_state": LineageState.LINEAGE_PARTIAL,
            "quality_flags": (NormalizationQualityFlag.LINEAGE_PARTIAL,),
        }
    )
    partial_replay = cb.t1_row(replay=QualityDimensionState.PARTIAL)
    eligibility = {}
    for label, record in (("partial_lineage", partial_lineage), ("partial_replay", partial_replay)):
        result = pass_for(bound, rows=[row(record)]).assessments[0]
        eligibility[label] = {
            "replay_eligible": result.replay_eligible,
            "data_blocked": result.data_blocked,
            "reasons": [reason.value for reason in result.reasons],
        }
    add(
        "I16-05",
        "SENSOR-B6-I16",
        "a row without record-specific replay eligibility reports DATA_BLOCKED, not a "
        "quiet exclusion",
        {
            "partial_lineage": "DATA_BLOCKED",
            "partial_replay": "DATA_BLOCKED",
        },
        eligibility,
        "AGREE"
        if all(item["data_blocked"] and not item["replay_eligible"] for item in eligibility.values())
        else "DISAGREE",
        "PARTIAL is not replay-ready for a strict historical pass even though it passes the "
        "hard-gate classifier (see I11-02b): the two uses are distinguished",
        adapted_from="I16-02",
        adaptation="new control for the repaired DATA_BLOCKED path",
    )

    # I16-06 stale, mutated and quarantined rows
    stale_pass = pass_for(bound, rows=[row(freshness=stale_freshness)]).assessments[0]
    mutated_pass = pass_for(
        bound, rows=[row(cb.t1_row(revision=RevisionState.SOURCE_MUTATION))]
    ).assessments[0]
    add(
        "I16-06",
        "SENSOR-B6-I16",
        "a stale row and a source mutation are not replay-eligible",
        {"stale": False, "mutated": False},
        {
            "stale": stale_pass.replay_eligible,
            "mutated": mutated_pass.replay_eligible,
            "stale_blocked": stale_pass.data_blocked,
            "mutated_blocked": mutated_pass.data_blocked,
        },
        "AGREE"
        if not stale_pass.replay_eligible and not mutated_pass.replay_eligible
        else "DISAGREE",
        adapted_from="I16-02",
        adaptation="call signature only",
    )

    # I16-06b a QUARANTINED axis is replay-eligible: the pass reads only the replay axis
    quarantined_axes = {}
    for axis in (
        "replay_quality",
        "time_quality",
        "identity_quality",
        "semantic_quality",
        "source_integrity_quality",
    ):
        record = cb.t1_row()
        record = record.model_copy(
            update={
                "quality": record.quality.model_copy(
                    update={axis: QualityDimensionState.QUARANTINED}
                )
            }
        )
        result = pass_for(bound, rows=[row(record)]).assessments[0]
        quarantined_axes[axis] = {
            "replay_eligible": result.replay_eligible,
            "data_blocked": result.data_blocked,
            "quality_status": result.quality_status.value,
        }
    leaks = [
        axis for axis, item in quarantined_axes.items() if item["replay_eligible"]
    ]
    add(
        "I16-06b",
        "SENSOR-B6-I16",
        "a QUARANTINED observation is not replay-eligible, and its eligibility agrees with "
        "its own hard-gate verdict",
        {"every quarantined axis": "not replay-eligible"},
        {"axes": quarantined_axes, "eligible_despite_quarantine": leaks},
        "DISAGREE" if leaks else "AGREE",
        "`run_batch_quality_pass` builds replay eligibility from the replay axis, "
        "lineage, normalization status, freshness and revision state only. A row whose "
        "time, identity, semantic or integrity axis is QUARANTINED is therefore "
        "replay_eligible=True while the same assessment reports quality_status=UNUSABLE "
        "and a FAILED hard gate: two contradictory statements about one row. The repaired "
        "exhaustive classifier (I11-02) is not consulted by the eligibility test, so the "
        "R2 finding (I16-02: a blocked replay state is not eligible) is fixed only for "
        "the replay axis. A strict replay consumer filtering on replay_eligible can pull "
        "quarantined evidence into a strict claim",
        adapted_from="I16-02",
        adaptation="new control: the R2 lane attacked only the replay axis, and the repair's "
        "claim covers the whole observation",
        frozen="bloc_06/04 §5 (a failed hard gate is UNUSABLE) + I11 exhaustive "
        "classification; bloc_06/04 §21.1 'hard semantic failure blocks despite high "
        "other scores'",
    )

    # ------------------------------------------------------------------ I11
    axis_gate = {
        "replay_quality": "PIT_VALIDITY",
        "time_quality": "PIT_VALIDITY",
        "identity_quality": "IDENTITY_CONFIDENCE",
        "semantic_quality": "SEMANTIC_CONFIDENCE",
        "source_integrity_quality": "INTEGRITY",
    }
    matrix: dict[str, dict[str, str]] = {}
    statuses: dict[str, str] = {}
    for state in QualityDimensionState:
        row_result: dict[str, str] = {}
        for axis, gate in axis_gate.items():
            assessment = cb.assess(
                t1_quality=cb.quality_inputs().t1_quality.model_copy(update={axis: state})
            )
            row_result[f"{axis}->{gate}"] = cb.gate_states(assessment)[gate]
        matrix[state.value] = row_result
        assessment = cb.assess(
            t1_quality=cb.quality_inputs().t1_quality.model_copy(
                update={"replay_quality": state}
            )
        )
        statuses[state.value] = assessment.quality_status.value

    def gate_states_for(state_name: str, gate: str) -> list[str]:
        return [
            value
            for key, value in matrix[state_name].items()
            if key.endswith(f"->{gate}")
        ]

    hard_fail_ok = all(
        value == "FAIL"
        for state_name in ("QUARANTINED", "BLOCKED")
        for value in matrix[state_name].values()
    )
    add(
        "I11-02",
        "SENSOR-B6-I11",
        "a QUARANTINED or BLOCKED replay, time, identity, semantic or integrity dimension "
        "cannot fall through a gate to PASS",
        {"every gate": "FAIL", "status": "UNUSABLE"},
        {
            "matrix": matrix,
            "status": {name: statuses[name] for name in ("QUARANTINED", "BLOCKED")},
        },
        "AGREE"
        if hard_fail_ok
        and statuses["QUARANTINED"] == "UNUSABLE"
        and statuses["BLOCKED"] == "UNUSABLE"
        else "DISAGREE",
        "R2's finding was that PIT, identity and semantic tested only BLOCKED and the "
        "unmeasured set; the classifier is now exhaustive",
        adapted_from="I11-02",
        adaptation="same control, exhaustive over every declared state per gate rather than "
        "only the quarantined axes R2 attacked",
    )

    partial_gates = {gate: gate_states_for("PARTIAL", gate) for gate in axis_gate.values()}
    partial_strict = pass_for(
        bound, rows=[row(cb.t1_row(replay=QualityDimensionState.PARTIAL))]
    ).assessments[0]
    add(
        "I11-02b",
        "SENSOR-B6-I11",
        "PARTIAL passes the hard-gate classifier on the measured axes, is NOT equivalent to "
        "VERIFIED, and keeps its applicable restrictions",
        {
            "pit/identity/semantic": "PASS with a 0.5 coordinate",
            "integrity": "NOT_EVALUATED (integrity admits only VERIFIED/ACCEPTABLE_WITH_FLAGS)",
            "strict replay eligibility": "excluded",
        },
        {
            "gates": partial_gates,
            "statuses": {
                name: statuses[name] for name in ("PARTIAL", "VERIFIED")
            },
            "partial_vector_score": cb.assess(
                t1_quality=cb.quality_inputs().t1_quality.model_copy(
                    update={"replay_quality": QualityDimensionState.PARTIAL}
                )
            ).vector.pit_score,
            "strict_replay_eligible": partial_strict.replay_eligible,
            "strict_replay_data_blocked": partial_strict.data_blocked,
        },
        "AGREE"
        if partial_gates["PIT_VALIDITY"] == ["PASS", "PASS"]
        and partial_gates["IDENTITY_CONFIDENCE"] == ["PASS"]
        and partial_gates["SEMANTIC_CONFIDENCE"] == ["PASS"]
        and partial_gates["INTEGRITY"] == ["NOT_EVALUATED"]
        and not partial_strict.replay_eligible
        else "DISAGREE",
        "Agent 1 reports that PARTIAL passes the classifier. That is true for the PIT, "
        "identity and semantic gates and false for INTEGRITY, so the blanket statement is "
        "imprecise. The frozen books list PARTIAL as a dimension state (bloc_05/05 §10) and "
        "require 'all hard gates pass' for FULL (bloc_06/04 §5) without mapping PARTIAL to "
        "a gate outcome, so passing it is a disclosed POLICY judgement, not a frozen law, "
        "and no stricter law is invented here. PARTIAL is not VERIFIED: its coordinate is "
        "0.5, integrity stops at NOT_EVALUATED, and strict historical replay excludes it "
        "(I16-05). Two consequences are recorded for the operator rather than judged: a "
        "PARTIAL axis can still sit inside a HIGH status when every other dimension is "
        "perfect (observed status HIGH), and a PARTIAL PIT axis is exactly the case "
        "bloc_06/04 §21.5 says must be DATA_BLOCKED in strict replay and may be "
        "RESEARCH_ONLY in exploratory mode",
        adapted_from="I11-02",
        adaptation="new control for the PARTIAL question raised by Agent 1",
        frozen="bloc_05/05 §10 (dimension states); bloc_06/04 §5 and §21.5 (status after "
        "hard gates, PIT ambiguity by use case)",
    )

    add(
        "I11-02c",
        "SENSOR-B6-I11",
        "UNKNOWN is measured as not-evaluated and cannot become a pass",
        {"gates": "NOT_EVALUATED", "status": "LOW"},
        {
            "gates": {gate: gate_states_for("UNKNOWN", gate) for gate in axis_gate.values()},
            "status": statuses["UNKNOWN"],
        },
        "AGREE"
        if all(
            value == "NOT_EVALUATED"
            for value in matrix["UNKNOWN"].values()
        )
        and statuses["UNKNOWN"] == "LOW"
        else "DISAGREE",
        adapted_from="I11-04",
        adaptation="call signature only",
    )

    add(
        "I11-02d",
        "SENSOR-B6-I11",
        "ACCEPTABLE_WITH_FLAGS passes only where the policy admits it, and VALID VERIFIED "
        "controls survive",
        {"acceptable": "PASS", "verified": "PASS"},
        {
            "acceptable": matrix["ACCEPTABLE_WITH_FLAGS"],
            "verified": matrix["VERIFIED"],
        },
        "AGREE"
        if all(
            value == "PASS"
            for value in list(matrix["VERIFIED"].values())
            + list(matrix["ACCEPTABLE_WITH_FLAGS"].values())
        )
        else "DISAGREE",
        adapted_from="I11-01",
        adaptation="call signature only",
    )

    # non-compensation survives
    high_average = cb.assess(
        t1_quality=cb.quality_inputs().t1_quality.model_copy(
            update={"source_integrity_quality": QualityDimensionState.BLOCKED}
        )
    )
    add(
        "I11-03",
        "SENSOR-B6-I11",
        "a high average cannot compensate for a failed hard gate",
        {"status": "UNUSABLE", "blocking": ["INTEGRITY"]},
        {
            "status": high_average.quality_status.value,
            "blocking": [gate.value for gate in high_average.blocking_gates],
            "composite": high_average.composite_score,
        },
        "AGREE"
        if high_average.quality_status is qe.QualityStatus.UNUSABLE
        and qe.HardGate.INTEGRITY in high_average.blocking_gates
        else "DISAGREE",
        adapted_from="I11-03",
        adaptation="call signature only",
    )

    # ------------------------------------------------------------------ I09
    def reconcile_rows(observations, *, collapse=None, mode=qe.OperatingMode.FULL):
        return reconcile(
            observations,
            scope=scope,
            versions=versions,
            window_start=sp.T0,
            window_end=sp.at(300),
            time_alignment_state=qe.AlignmentState.ALIGNED,
            unit_alignment_state=qe.AlignmentState.ALIGNED,
            methodology_alignment_state=qe.AlignmentState.ALIGNED,
            quality_mode=mode,
            coverage=sp.coverage(),
            dependency_collapse=collapse,
        )

    base_obs = [
        cb.observation("OBS-A", group="ALPHA"),
        cb.observation("OBS-B", group="BETA"),
    ]
    positive_recon, positive_elig = reconcile_rows(base_obs)
    semantic_recon, semantic_elig = reconcile_rows(
        [
            cb.observation("OBS-A", group="ALPHA"),
            cb.observation("OBS-Z", group="ZETA", semantic=SemanticEquivalence.NOT_COMPARABLE),
        ]
    )
    numeric = {"NOTIONAL_SUM", "WEIGHTED_AGGREGATION", "CROSS_VENUE_BREADTH"}
    numeric_ops = [op.value for op in semantic_elig.allowed_operations if op.value in numeric]
    add(
        "I09-03",
        "SENSOR-B6-I09",
        "a NOT_COMPARABLE observation leaves the eligible set, and numeric permissions "
        "refer only to genuinely eligible observations",
        {
            "eligible": ["OBS-A"],
            "excluded": ["OBS-Z"],
            "reason": "SEMANTIC_INSUFFICIENT",
            "numeric_ops": [],
            "positive_eligible": ["OBS-A", "OBS-B"],
            "positive_numeric": True,
        },
        {
            "eligible": list(semantic_elig.eligible_source_ids),
            "excluded": [entry.source_id for entry in semantic_recon.excluded_observations],
            "reasons": [entry.reason.value for entry in semantic_recon.excluded_observations],
            "state": semantic_recon.reconciliation_state.value,
            "semantic_compatibility": semantic_elig.semantic_compatibility.value,
            "numeric_ops": numeric_ops,
            "positive_eligible": list(positive_elig.eligible_source_ids),
            "positive_numeric": sorted(
                op.value for op in positive_elig.allowed_operations if op.value in numeric
            ),
        },
        "AGREE"
        if list(semantic_elig.eligible_source_ids) == ["OBS-A"]
        and [entry.source_id for entry in semantic_recon.excluded_observations] == ["OBS-Z"]
        and not numeric_ops
        and semantic_recon.reconciliation_state is qe.ReconciliationState.SEMANTIC_MISMATCH
        and list(positive_elig.eligible_source_ids) == ["OBS-A", "OBS-B"]
        and "NOTIONAL_SUM" in [op.value for op in positive_elig.allowed_operations]
        else "DISAGREE",
        "R2 found the eligible set was built from the caller's exclusion flag; the "
        "candidate now builds it from the observation's own semantic class. The positive "
        "control (two exact-equivalent aligned sources keep NOTIONAL_SUM) is retained",
        adapted_from="I09-03",
        adaptation="same control; the positive path is asserted in the same row",
    )

    flagged = cb.observation(
        "OBS-C", group="GAMMA", exclusion=qe.ExclusionReason.SEMANTIC_INSUFFICIENT
    )
    _, flagged_elig = reconcile_rows([base_obs[0], base_obs[1], flagged])
    add(
        "I09-03b",
        "SENSOR-B6-I09",
        "a caller flag can still remove an observation but cannot add an incompatible one",
        {"flagged_removed": True, "caller_declared_independence": "cannot override collapse"},
        {
            "flagged_removed": "OBS-C" not in flagged_elig.eligible_source_ids,
            "eligible": list(flagged_elig.eligible_source_ids),
        },
        "AGREE" if "OBS-C" not in flagged_elig.eligible_source_ids else "DISAGREE",
        "exclusion is subtractive only; the semantic class decides inclusion",
        adapted_from="I09-03",
        adaptation="new control for the subtractive direction",
    )

    ambiguous = qm.DependencyCollapse(
        graph_version="dg-synth-1",
        raw_source_count=2,
        independent_source_count=1,
        corroboration_source_count=2,
        ambiguous=True,
        redundancy_class=qe.RedundancyClass.RX_DEPENDENCY_AMBIGUOUS,
    )
    ambiguous_recon, ambiguous_elig = reconcile_rows(base_obs, collapse=ambiguous)
    independent_probe = [
        sp.candidate("SYNTH-A", group="ALPHA", independence=qe.IndependenceClass.INDEPENDENT_VENUES),
        sp.candidate("SYNTH-B", group="BETA", independence=qe.IndependenceClass.INDEPENDENT_VENUES),
    ]
    declared = qm.DependencyCollapse(
        graph_version="dg-synth-1",
        raw_source_count=2,
        independent_source_count=2,
        corroboration_source_count=2,
        ambiguous=False,
        redundancy_class=qe.RedundancyClass.R2_TWO_INDEPENDENT,
    )
    add(
        "I09-03c",
        "SENSOR-B6-I09",
        "caller-declared independence labels cannot override dependency collapse",
        {"ambiguous_state": "DEPENDENCY_AMBIGUOUS", "ambiguous_ops": []},
        {
            "ambiguous_state": ambiguous_recon.reconciliation_state.value,
            "ambiguous_ops": [op.value for op in ambiguous_elig.allowed_operations],
            "declared_labels": [candidate.independence_class.value for candidate in independent_probe],
            "declared_collapse_independent": declared.independent_source_count,
            "collapsed_units": ambiguous.independent_source_count,
        },
        "AGREE"
        if ambiguous_recon.reconciliation_state is qe.ReconciliationState.DEPENDENCY_AMBIGUOUS
        and not ambiguous_elig.allowed_operations
        else "DISAGREE",
        "the collapse result, not the label on the candidate, decides the unit count",
        adapted_from="I09-04",
        adaptation="new control for the label-override question",
    )

    # ------------------------------------------------------------------ I04
    versions_infra = qm.InfrastructureVersions(
        quality_policy_version="qp-synth-1", readiness_matrix_version="rm-synth-1"
    )

    def provider_snapshot(
        provider_id: str,
        status: HealthStatus,
        *,
        as_of=None,
        families=(),
    ):
        return qm.ProviderHealthSnapshot(
            versions=versions_infra,
            provider_id=provider_id,
            as_of=as_of or sp.T0,
            reachability_state=status,
            access_state=HealthStatus.HEALTHY if status is not HealthStatus.PROVIDER_DOWN else status,
            schema_state=HealthStatus.HEALTHY,
            rate_limit_state=HealthStatus.HEALTHY,
            latency_state=HealthStatus.HEALTHY,
            free_only_gate_state=qe.FreeOnlyState.PASS,
            health_status=status,
            observed_sensor_families=families,
        )

    from crypto_sensor_fabric.quality.enums import HealthStatus  # noqa: PLC0415

    down_rows = [sp.readiness("ALPHA_EX", smoke="FAIL", schema_pass=False)]
    capped = evaluate_feed_health(
        down_rows,
        as_of=sp.T0,
        versions=versions_infra,
        freshness_state=qe.FreshnessState.FRESH,
        provider_health=provider_snapshot("ALPHA_EX", HealthStatus.PROVIDER_DOWN),
    )[0]
    healthy = evaluate_feed_health(
        [sp.readiness("ALPHA_EX")],
        as_of=sp.T0,
        versions=versions_infra,
        freshness_state=qe.FreshnessState.FRESH,
        provider_health=provider_snapshot("ALPHA_EX", HealthStatus.HEALTHY),
    )[0]
    no_statement = evaluate_feed_health(
        [sp.readiness("ALPHA_EX")],
        as_of=sp.T0,
        versions=versions_infra,
        freshness_state=qe.FreshnessState.FRESH,
    )[0]
    add(
        "I04-03",
        "SENSOR-B6-I04",
        "a feed never reports healthier than its provider, and without a provider statement "
        "it fails closed",
        {
            "feed_of_down_provider": "PROVIDER_DOWN",
            "feed_with_healthy_provider": "HEALTHY",
            "feed_without_statement": "UNVERIFIED",
            "reason": "PROVIDER_UNAVAILABLE",
        },
        {
            "feed_of_down_provider": capped.health_status.value,
            "reasons": [reason.value for reason in capped.reason_codes],
            "feed_with_healthy_provider": healthy.health_status.value,
            "feed_without_statement": no_statement.health_status.value,
        },
        "AGREE"
        if capped.health_status is HealthStatus.PROVIDER_DOWN
        and qe.DecisionReason.PROVIDER_UNAVAILABLE in capped.reason_codes
        and healthy.health_status is HealthStatus.HEALTHY
        and no_statement.health_status is HealthStatus.UNVERIFIED
        else "DISAGREE",
        "R2 found the feed could be HEALTHY above a DOWN provider; the provider axis is now "
        "mandatory and worst-first",
        adapted_from="I04-03",
        adaptation="call signature only: the control now passes the provider snapshot R2 "
        "found missing; the intended expectation (a feed is never healthier than its "
        "provider) is unchanged",
        frozen="bloc_06/01 §4.2 + F1/G1 layering",
    )

    try:
        evaluate_feed_health(
            [sp.readiness("ALPHA_EX")],
            as_of=sp.T0,
            versions=versions_infra,
            provider_health=provider_snapshot("BETA_EX", HealthStatus.PROVIDER_DOWN),
        )
        foreign_provider = "ACCEPTED"
    except Exception as exc:  # noqa: BLE001
        foreign_provider = _err(exc)
    add(
        "I04-03b",
        "SENSOR-B6-I04",
        "another provider's outage cannot be attributed to this feed",
        {"refused": True},
        {"error": foreign_provider, "refused": foreign_provider.startswith("ValueError")},
        "AGREE" if foreign_provider.startswith("ValueError") else "DISAGREE",
        adapted_from="I04-03",
        adaptation="new control for the attribution direction",
    )

    later = evaluate_feed_health(
        [sp.readiness("ALPHA_EX")],
        as_of=sp.T0,
        versions=versions_infra,
        freshness_state=qe.FreshnessState.FRESH,
        provider_health=provider_snapshot(
            "ALPHA_EX", HealthStatus.PROVIDER_DOWN, as_of=sp.at(86_400)
        ),
    )[0]
    add(
        "I04-03c",
        "SENSOR-B6-I04",
        "a later outage does not invalidate evidence already acquired",
        {"health": "HEALTHY", "provider_axis_applied": False},
        {
            "health": later.health_status.value,
            "reasons": [reason.value for reason in later.reason_codes],
        },
        "AGREE"
        if later.health_status is HealthStatus.HEALTHY
        and qe.DecisionReason.PROVIDER_UNAVAILABLE not in later.reason_codes
        else "DISAGREE",
        adapted_from="I04-03",
        adaptation="new control for the temporal direction",
        frozen="bloc_06/01: a later condition is not evidence about an earlier instant",
    )

    # ------------------------------------------------------------------ I13
    live = cb.route()
    table = RouteTable(
        version="rt-synth-1",
        live=(live,),
        historical=(
            cb.route(route_id="R-HIST", mode=qe.HistoricalLive.HISTORICAL),
        ),
    )
    alpha = sp.candidate("ALPHA", group="ALPHA")
    beta = sp.candidate("BETA", group="BETA")
    request = RoutingRequest(
        sensor_family=sp.FUNDING,
        historical_or_live=qe.HistoricalLive.LIVE,
        universe_tier=qe.UniverseTier.U0,
        granularity=Granularity_G5M(),
        instrument_family="BTC-PERP",
    )
    with_fallback = select_sources(
        request=request,
        table=table,
        candidates=[alpha, beta],
        permissions=sp.permissions(),
        scope=scope,
        versions=versions,
    )
    activated = select_sources(
        request=request,
        table=table,
        candidates=[beta],
        permissions=sp.permissions(),
        scope=scope,
        versions=versions,
    )
    add(
        "I13-08",
        "SENSOR-B6-I13",
        "a healthy configured fallback is redundancy, not degradation, and an activated "
        "fallback is reported as such",
        {
            "with_standby": "FULL + STANDBY_REDUNDANCY_AVAILABLE",
            "activated": "DEGRADED_REDUNDANT + PARTIAL_COVERAGE",
        },
        {
            "with_standby": with_fallback.mode.value,
            "with_standby_reasons": [reason.value for reason in with_fallback.reason_codes],
            "selected": [item.source_id for item in with_fallback.selected_sources],
            "activated": activated.mode.value,
            "activated_reasons": [reason.value for reason in activated.reason_codes],
            "activated_selected": [item.source_id for item in activated.selected_sources],
        },
        "AGREE"
        if with_fallback.mode is qe.OperatingMode.FULL
        and qe.DecisionReason.STANDBY_REDUNDANCY_AVAILABLE in with_fallback.reason_codes
        and activated.mode is qe.OperatingMode.DEGRADED_REDUNDANT
        and qe.DecisionReason.PARTIAL_COVERAGE in activated.reason_codes
        else "DISAGREE",
        "R2 found a healthy standby forced DEGRADED_REDUNDANT; availability and activation "
        "are now distinguished, and activation carries an explicit reason",
        adapted_from="I13-08",
        adaptation="same control; the activated-fallback direction is asserted in the same "
        "row because the repair's claim is a distinction between the two",
    )

    capped_mode = select_sources(
        request=request,
        table=table,
        candidates=[alpha, beta],
        permissions=sp.permissions(),
        scope=scope,
        versions=versions,
        authoritative_mode=qe.OperatingMode.RESEARCH_ONLY,
    )
    downgrade_request = request.model_copy(update={"granularity": Granularity_G1M()})
    refused = select_sources(
        request=downgrade_request,
        table=table,
        candidates=[alpha, beta],
        permissions=sp.permissions(),
        scope=scope,
        versions=versions,
        authoritative_mode=qe.OperatingMode.RESEARCH_ONLY,
    )
    add(
        "I13-08b",
        "SENSOR-B6-I13",
        "routing cannot state a stronger mode than the authoritative I12 decision, "
        "including on the granularity-refusal path",
        {"capped": "RESEARCH_ONLY", "refusal_path": "not stronger than RESEARCH_ONLY"},
        {
            "capped": capped_mode.mode.value,
            "refusal_path": refused.mode.value,
            "refusal_reasons": [reason.value for reason in refused.reason_codes],
        },
        "AGREE"
        if capped_mode.mode is qe.OperatingMode.RESEARCH_ONLY
        and refused.mode
        in (qe.OperatingMode.RESEARCH_ONLY, qe.OperatingMode.DATA_BLOCKED)
        else "DISAGREE",
        adapted_from="I13-08",
        adaptation="new control for the second half of the R2 finding (two mode producers)",
        frozen="bloc_06/04: a downstream node cannot upgrade a parent's mode",
    )

    # -------------------------------------------------------------- adjacent
    three = [
        sp.candidate("SYNTH-ALPHA", venue_id="ALPHA", group="ALPHA"),
        sp.candidate("SYNTH-BETA", venue_id="BETA", group="BETA"),
        sp.candidate(
            "SYNTH-GAMMA-AGG",
            venue_id="GAMMA",
            group="GAMMA",
            evidence=__import__(
                "crypto_sensor_fabric.contracts.enums", fromlist=["EvidenceClass"]
            ).EvidenceClass.THIRD_PARTY_AGGREGATOR,
            independence=qe.IndependenceClass.AGGREGATOR_DEPENDENT,
            ambiguous_lineage=True,
        ),
    ]
    from crypto_sensor_fabric.quality.quorum import (  # noqa: PLC0415
        evaluate_quorum,
        partial_mode_for,
    )

    ambiguous_quorum = evaluate_quorum(
        _quorum_policy(qm, qe, sp), three, scope=scope, versions=versions
    )
    add(
        "I07-01",
        "SENSOR-B6-I07",
        "RX dependency ambiguity is a quorum refusal, not a label beside a met quorum",
        {"quorum_met": False, "unmet": "INDEPENDENCE_RESOLVABLE"},
        {
            "quorum_met": ambiguous_quorum.quorum_met,
            "unmet": list(ambiguous_quorum.unmet_dimensions),
            "redundancy": ambiguous_quorum.redundancy_class.value,
            "reasons": [reason.value for reason in ambiguous_quorum.reason_codes],
        },
        "AGREE"
        if not ambiguous_quorum.quorum_met
        and "INDEPENDENCE_RESOLVABLE" in ambiguous_quorum.unmet_dimensions
        else "DISAGREE",
        "the candidate now refuses the quorum it cannot resolve",
        adapted_from="I07-01",
        adaptation="call signature only",
    )

    u2_policy = _quorum_policy(
        qm,
        qe,
        sp,
        policy_id="qp-synth-u2",
        minimum_eligible=1,
        minimum_independent=1,
        minimum_first_party=0,
        use_case=qe.UseCase.DESCRIPTIVE_RESEARCH,
        universe=qe.UniverseTier.U2,
        allow_research=True,
    )
    u2_scope = sp.scope(
        use_case=qe.UseCase.DESCRIPTIVE_RESEARCH, universe=qe.UniverseTier.U2
    )
    single = evaluate_quorum(
        u2_policy,
        [sp.candidate("SYNTH-ALPHA", venue_id="ALPHA", group="ALPHA")],
        scope=u2_scope,
        versions=versions,
    )
    single_decision = cb.decide(
        quality=cb.assess(),
        quorum=single,
        coverage=sp.coverage(),
        permissions=sp.permissions(allow_research_only=True),
    )
    add(
        "I07-04",
        "SENSOR-B6-I07",
        "a single independent source is an explicit research-only disposition, labelled",
        {
            "single_source_research_only": True,
            "mode": "RESEARCH_ONLY",
            "label": "R1_SINGLE_SOURCE_RESEARCH_ONLY",
        },
        {
            "single_source_research_only": single.single_source_research_only,
            "quorum_met": single.quorum_met,
            "labels": [reason.value for reason in single.reason_codes],
            "mode": single_decision.mode.value,
            "blockers": [reason.value for reason in single_decision.blockers],
        },
        "AGREE"
        if single.single_source_research_only
        and qe.DecisionReason.R1_SINGLE_SOURCE_RESEARCH_ONLY in single.reason_codes
        and single_decision.mode is qe.OperatingMode.RESEARCH_ONLY
        and qe.DecisionReason.R1_SINGLE_SOURCE_RESEARCH_ONLY in single_decision.blockers
        else "DISAGREE",
        "R2 found a one-source U2 set met the quorum with no research-only rule; the cap is "
        "now explicit in both the quorum result and the operating mode",
        adapted_from="I07-04",
        adaptation="call signature only",
    )

    blank_fields = {}
    for field in ("source_id", "provider_id", "venue_id", "independence_group_id"):
        try:
            if field == "source_id":
                sp.candidate("   ")
            else:
                sp.candidate("SYNTH-X", **{field: "   "})
            blank_fields[field] = "ACCEPTED"
        except Exception as exc:  # noqa: BLE001
            blank_fields[field] = type(exc).__name__
    add(
        "I19-01",
        "SENSOR-B6-I19",
        "a whitespace-only identity is refused on all four identity fields",
        {
            "source_id": "ValidationError",
            "provider_id": "ValidationError",
            "venue_id": "ValidationError",
            "independence_group_id": "ValidationError",
        },
        blank_fields,
        "AGREE" if all(value == "ValidationError" for value in blank_fields.values()) else "DISAGREE",
        "R2 found min_length=1 admitted '   ' for source_id; the field validator now refuses "
        "all four",
        adapted_from="I19-01",
        adaptation="widened from source_id to the four identity fields the repair covers",
    )

    # freshness band: recorded, not resolved
    band = {}
    for state in qe.FreshnessState:
        candidate_row = cb.assess(freshness=state)
        band[state.value] = {
            "status": candidate_row.quality_status.value,
            "freshness_score": candidate_row.vector.freshness_score,
        }
    add(
        "I19-02",
        "SENSOR-B6-I19",
        "the documented freshness-band ambiguity is preserved, not resolved by invention",
        {"band": "unchanged policy readings", "unknown_cadence": "not a pass"},
        {"states": band},
        "OBSERVATION",
        "no repair claims to settle the freshness readings; UNKNOWN_CADENCE and "
        "NOT_EXPECTED score None (unmeasured) and STALE scores 0.25. The ambiguity named in "
        "the R3 limitations is retained as a policy question, and no stricter law is "
        "invented here",
        adapted_from=None,
        adaptation="new observation control; there is no frozen expectation to agree with",
    )

    return ITEMS


def Granularity_G5M():
    from crypto_sensor_fabric.probes.enums import Granularity  # noqa: PLC0415

    return Granularity.G5M


def Granularity_G1M():
    from crypto_sensor_fabric.probes.enums import Granularity  # noqa: PLC0415

    return Granularity.G1M


def _quorum_policy(
    qm,
    qe,
    sp,
    *,
    policy_id: str = "qp-synth-u0",
    minimum_eligible: int = 2,
    minimum_independent: int = 2,
    minimum_first_party: int = 1,
    use_case=None,
    universe=None,
    allow_partial: bool = False,
    allow_research: bool = False,
):
    granularity = Granularity_G5M()
    return qm.QuorumPolicy(
        policy_id=policy_id,
        version="1",
        sensor_family=sp.FUNDING,
        universe_tier=universe or qe.UniverseTier.U0,
        use_case=use_case or qe.UseCase.CANONICAL_RESEARCH_PANEL,
        historical_or_live=qe.HistoricalLive.LIVE,
        granularity=granularity,
        instrument_family="BTC-PERP",
        minimum_eligible_sources=minimum_eligible,
        minimum_independent_sources=minimum_independent,
        minimum_first_party_sources=minimum_first_party,
        allow_partial_mode=allow_partial,
        allow_research_only=allow_research,
        allowed_modes=(
            qe.OperatingMode.FULL,
            qe.OperatingMode.DEGRADED_REDUNDANT,
            qe.OperatingMode.DEGRADED_PARTIAL,
            qe.OperatingMode.RESEARCH_ONLY,
            qe.OperatingMode.DATA_BLOCKED,
        ),
    )
