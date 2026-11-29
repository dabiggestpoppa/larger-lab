"""SENSOR-B6-I04 — provider health from RECORDED readiness evidence.

``bloc_06/01`` §3.1 and F1 freeze the distinction this module exists to protect:
**provider reachability is not sensor usability**, and one failed sensor must not
quarantine its provider.

Two doctrine points are structural here:

* **no live network result is consumed.**  Provider health is computed from the
  accepted Bloc 3/5 readiness matrix (:class:`AdapterReadinessRecord`), never from
  a probe.  ``network_smoke_status`` is read as RECORDED evidence and ``NOT_RUN``
  yields ``UNVERIFIED`` — it is not silently read as healthy, and it is not read
  as down;
* **a provider-wide outage must be recorded as such.**  ``provider_wide_outage``
  is a parameter precisely because "one adapter is not implemented" is not an
  outage.

The access axis fails closed: ``free_only_pass=False`` is ``ACCESS_BLOCKED`` and a
provider with an unverified access class can never be ``HEALTHY`` (F9/free-only).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from ..contracts.base import coerce_utc
from ..contracts.enums import SensorFamily
from ..providers.readiness import AdapterReadinessRecord
from .enums import DecisionReason, FreeOnlyState, HealthStatus
from .models import (
    FrozenQualityModel,
    InfrastructureVersions,
    ProviderHealthSnapshot,
)

__all__ = [
    "ProviderEvidenceInput",
    "evaluate_provider_health",
    "health_precedence",
    "live_provider_health_boundary",
]

#: Full severity order for combining health axes, most severe first.
#: Every frozen member is listed so no combination can raise ``ValueError``
#: halfway through an evaluation, and so a later axis can never overwrite an
#: earlier one (a schema drift cannot hide an access block).
_PRECEDENCE: tuple[HealthStatus, ...] = (
    HealthStatus.ACCESS_BLOCKED,
    HealthStatus.PROVIDER_DOWN,
    HealthStatus.DATA_BLOCKED,
    HealthStatus.INTEGRITY_FAILURE,
    HealthStatus.REVISION_CONFLICT,
    HealthStatus.SEMANTIC_REVIEW_REQUIRED,
    HealthStatus.SCHEMA_DRIFT,
    HealthStatus.HISTORY_INCOMPLETE,
    HealthStatus.RATE_LIMITED,
    HealthStatus.STALE,
    HealthStatus.GAPPED,
    HealthStatus.PARTIAL,
    HealthStatus.DEGRADED,
    HealthStatus.UNVERIFIED,
    HealthStatus.HEALTHY,
)


def health_precedence(*states: HealthStatus) -> HealthStatus:
    """The most severe state, using the frozen health precedence."""
    ranked = sorted(states, key=_PRECEDENCE.index)
    return ranked[0]


class ProviderEvidenceInput(FrozenQualityModel):
    """Recorded provider-level evidence beyond the readiness matrix.

    Every field is something an operator or a recorded probe run established; no
    field is inferred here.
    """

    provider_wide_outage: bool = False
    rate_limited: bool = False
    latency_ms: float | None = None
    recent_error_rate: float | None = None
    last_success_at: datetime | None = None
    last_failure_at: datetime | None = None
    access_class_verified: bool = True
    evidence_refs: tuple[str, ...] = ("readiness_matrix",)


def _access_axis(
    records: Sequence[AdapterReadinessRecord], verified: bool
) -> tuple[HealthStatus, FreeOnlyState]:
    if any(not record.free_only_pass for record in records):
        return HealthStatus.ACCESS_BLOCKED, FreeOnlyState.FAIL
    classes = {record.access_class for record in records}
    if not verified or classes & {"UNVERIFIED", "PAID_EXCLUDED"}:
        return HealthStatus.UNVERIFIED, FreeOnlyState.UNVERIFIED
    return HealthStatus.HEALTHY, FreeOnlyState.PASS


def _reachability_axis(
    records: Sequence[AdapterReadinessRecord], outage: bool
) -> HealthStatus:
    if outage:
        return HealthStatus.PROVIDER_DOWN
    smoke = {record.network_smoke_status for record in records}
    if "PASS" in smoke or "VERIFIED" in smoke:
        return HealthStatus.HEALTHY
    if {"FAILED", "FAIL"} & smoke:
        return HealthStatus.PROVIDER_DOWN
    # NOT_RUN is the honest state of a recorded offline matrix.
    return HealthStatus.UNVERIFIED


def _schema_axis(records: Sequence[AdapterReadinessRecord]) -> HealthStatus:
    return (
        HealthStatus.HEALTHY
        if all(record.schema_pass for record in records)
        else HealthStatus.SCHEMA_DRIFT
    )


def evaluate_provider_health(
    records: Sequence[AdapterReadinessRecord],
    *,
    as_of: datetime,
    versions: InfrastructureVersions,
    evidence: ProviderEvidenceInput | None = None,
) -> ProviderHealthSnapshot:
    """Compute one provider's health from its recorded readiness rows.

    ``records`` must belong to exactly one provider; mixing providers would let
    one provider's outage be attributed to another, so it is refused.
    """
    if not records:
        raise ValueError(
            "provider health requires at least one recorded readiness row: an "
            "unmeasured provider is not a healthy one"
        )
    providers = {record.provider_id for record in records}
    if len(providers) != 1:
        raise ValueError(
            f"records span several providers {sorted(providers)}; evaluate one at a time"
        )
    evidence = evidence or ProviderEvidenceInput()
    provider_id = records[0].provider_id

    access_state, free_only_state = _access_axis(records, evidence.access_class_verified)
    reachability_state = _reachability_axis(records, evidence.provider_wide_outage)
    schema_state = _schema_axis(records)
    rate_limit_state = (
        HealthStatus.RATE_LIMITED if evidence.rate_limited else HealthStatus.HEALTHY
    )
    latency_state = (
        HealthStatus.HEALTHY
        if evidence.latency_ms is not None
        else HealthStatus.UNVERIFIED
    )
    coverage_axis = (
        HealthStatus.HEALTHY
        if all(record.implemented for record in records)
        else HealthStatus.PARTIAL
    )

    # ``UNVERIFIED`` axes are neutral: an axis nobody measured cannot make a
    # provider look worse than the axes that WERE measured, and if every axis is
    # unmeasured the answer is ``UNVERIFIED`` rather than an invented HEALTHY.
    measured = [
        state
        for state in (
            access_state,
            reachability_state,
            schema_state,
            rate_limit_state,
            coverage_axis,
        )
        if state is not HealthStatus.UNVERIFIED
    ]
    health_status = (
        health_precedence(*measured) if measured else HealthStatus.UNVERIFIED
    )

    # Two ceilings keep the aggregate honest.  A HEALTHY provider must have
    # passed the free-only gate (access is a precondition, not a warning), and a
    # provider whose reachability was never measured is UNVERIFIED rather than
    # optimistic.
    if health_status is HealthStatus.HEALTHY:
        if free_only_state is FreeOnlyState.UNVERIFIED:
            health_status = HealthStatus.UNVERIFIED
        elif free_only_state is FreeOnlyState.FAIL:
            health_status = HealthStatus.ACCESS_BLOCKED
        elif reachability_state is HealthStatus.UNVERIFIED:
            health_status = HealthStatus.UNVERIFIED

    reasons: list[DecisionReason] = []
    if access_state is HealthStatus.ACCESS_BLOCKED:
        reasons.append(DecisionReason.ACCESS_DISALLOWED)
    elif free_only_state is FreeOnlyState.UNVERIFIED:
        reasons.append(DecisionReason.FREE_ONLY_UNVERIFIED)
    if evidence.provider_wide_outage:
        reasons.append(DecisionReason.PROVIDER_WIDE_OUTAGE)
    if schema_state is HealthStatus.SCHEMA_DRIFT:
        reasons.append(DecisionReason.SCHEMA_DRIFT)
    if coverage_axis is HealthStatus.PARTIAL:
        reasons.append(DecisionReason.COVERAGE_INCOMPLETE)

    families: list[SensorFamily] = []
    for record in records:
        if record.sensor_family not in families:
            families.append(record.sensor_family)

    return ProviderHealthSnapshot(
        versions=versions,
        provider_id=provider_id,
        as_of=coerce_utc(as_of),
        reachability_state=reachability_state,
        access_state=access_state,
        schema_state=schema_state,
        rate_limit_state=rate_limit_state,
        latency_state=latency_state,
        free_only_gate_state=free_only_state,
        recent_error_rate=evidence.recent_error_rate,
        last_success_at=evidence.last_success_at,
        last_failure_at=evidence.last_failure_at,
        health_status=health_status,
        observed_sensor_families=tuple(families),
        evidence_refs=evidence.evidence_refs,
        reason_codes=tuple(reasons),
    )


def live_provider_health_boundary(
    records: Sequence[AdapterReadinessRecord],
    *,
    as_of: datetime,
    versions: InfrastructureVersions,
    evidence: ProviderEvidenceInput | None = None,
) -> tuple[ProviderHealthSnapshot, ...]:
    """The I17 boundary: recorded readiness in, health snapshots out, no I/O.

    This is deliberately a thin, deterministic projection.  It opens no socket,
    reads no credential and performs no probe: the live boundary Bloc 6 is
    allowed to expose is "given the recorded readiness state, what is provider
    health", because a live call is an operator authority this build does not
    have.
    """
    providers: list[str] = []
    for record in records:
        if record.provider_id not in providers:
            providers.append(record.provider_id)
    snapshots: list[ProviderHealthSnapshot] = []
    for provider_id in providers:
        subset = tuple(record for record in records if record.provider_id == provider_id)
        snapshots.append(
            evaluate_provider_health(
                subset, as_of=as_of, versions=versions, evidence=evidence
            )
        )
    return tuple(snapshots)
