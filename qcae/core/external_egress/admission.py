"""Page admission for external egress (A-002 v1.1 §6).

Surface-specific execution. Repository search and code search are distinct
external surfaces: authorization for one does not authorize the other, and
each page is a separately admitted operation under its own surface envelope.

This module owns the *construction*, *consumption* and *verification* of a
page admission, so the adapter cannot re-implement a weaker local check:

* :class:`SurfaceEgressAuthorization` binds one surface envelope to the exact
  decision that authorized it.
* :func:`build_page_admission` creates the one-use page admission for that
  surface, page, cursor, size, attempt and reservation.
* :func:`consume_admission` consumes it exactly once.
* :func:`assert_admission_authorizes` is the guarded transport boundary: it
  refuses unless the consumed admission admits exactly this surface, endpoint,
  provider, query digest, envelope identity/digest and decision
  identity/digest.

A repository admission is therefore structurally incapable of authorizing code
transport, and an admission is never created merely to be validated and
discarded.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, replace
from typing import Optional

from qcae.core.errors import QcaeValidationError
from qcae.core.external_egress.budget import ReserveError
from qcae.core.ports.external_egress import (
    EgressOutcome,
    EgressSearchSurface,
    ExternalEgressAdmission,
    ExternalEgressDecision,
    ExternalEgressEnvelope,
    RunBudgetOwner,
)
from qcae.core.serialization import SerializableRecord
from qcae.core.validation import require_enum, require_non_empty_str, require_rfc3339_utc

__all__ = [
    "EgressAdmissionError",
    "SurfaceEgressAuthorization",
    "assert_admission_authorizes",
    "build_page_admission",
    "consume_admission",
]


class EgressAdmissionError(QcaeValidationError):
    """Raised when a page admission does not admit the attempted operation."""


#: The provider operation each surface dispatches. A surface maps to exactly
#: one endpoint; an admission for one surface can never admit another.
SURFACE_ENDPOINTS: dict[EgressSearchSurface, str] = {
    EgressSearchSurface.REPOSITORY_SEARCH: "https://api.github.com/search/repositories",
    EgressSearchSurface.CODE_SEARCH: "https://api.github.com/search/code",
}


@dataclass(frozen=True)
class SurfaceEgressAuthorization(SerializableRecord):
    """One authorizing surface envelope and the decision that granted it.

    Constructed only after the authority returned GRANT and the decision passed
    exact validation and standing verification. Treating the pair as one
    immutable record is what stops a page from being admitted under a
    different surface's envelope.
    """

    SCHEMA_VERSION = 1

    envelope: ExternalEgressEnvelope
    decision: ExternalEgressDecision

    _NESTED_RECORDS = {
        "envelope": ExternalEgressEnvelope,
        "decision": ExternalEgressDecision,
    }

    def validate(self) -> None:
        self.envelope.validate()
        self.decision.validate()
        if self.decision.outcome is not EgressOutcome.GRANT:
            raise EgressAdmissionError(
                "a surface authorization requires a GRANT decision, got "
                + self.decision.outcome.value
            )
        if self.decision.envelope_id != self.envelope.envelope_id:
            raise EgressAdmissionError(
                "decision envelope_id does not match the authorized envelope"
            )
        if self.decision.envelope_digest != self.envelope.digest():
            raise EgressAdmissionError(
                "decision envelope_digest does not match the authorized envelope"
            )

    @property
    def surface(self) -> EgressSearchSurface:
        return self.envelope.search_surface


def build_page_admission(
    authorization: SurfaceEgressAuthorization,
    *,
    attempt_id: str,
    reservation_id: str,
    page_cursor: str,
    page_size: int,
    created_at: str,
) -> ExternalEgressAdmission:
    """Build the one-use admission for one page of one authorized surface."""
    authorization.validate()
    admission = ExternalEgressAdmission(
        admission_id=_next_admission_id(),
        envelope_id=authorization.envelope.envelope_id,
        decision_id=authorization.decision.decision_id,
        envelope_digest=authorization.envelope.digest(),
        decision_digest=authorization.decision.digest(),
        attempt_id=attempt_id,
        provider_id=authorization.envelope.provider_id,
        endpoint=authorization.envelope.endpoint,
        search_surface=authorization.envelope.search_surface,
        source_class=authorization.envelope.source_class,
        query_digest=authorization.envelope.query_digest,
        page_cursor=page_cursor,
        page_size=page_size,
        reservation_id=reservation_id,
        created_at=created_at,
    )
    admission.validate()
    return admission


def consume_admission(
    admission: ExternalEgressAdmission,
    *,
    consumed_at: str,
    witness=None,
) -> ExternalEgressAdmission:
    """Consume a page admission exactly once, immediately before dispatch.

    When a shared execution witness is configured the consumption is recorded
    here, at the admission boundary itself, so the recorded order is observed
    rather than reconstructed by a caller.
    """
    admission.validate()
    consumed = admission.consume(consumed_at)
    if witness is not None:
        witness.record(
            "admission",
            "admission_consumed",
            envelope_id=admission.envelope_id,
            envelope_digest=admission.envelope_digest,
            decision_id=admission.decision_id,
            decision_digest=admission.decision_digest,
            surface=admission.search_surface.value,
            page_cursor=admission.page_cursor,
            page_size=admission.page_size,
            reservation_id=admission.reservation_id,
            attempt_id=admission.attempt_id,
            consumed_at=consumed.consumed_at,
        )
    return consumed


#: Authoritative claim registry: ``admission_id -> claimed_at``.
#: This is the single source of truth for the atomic one-use transport claim,
#: so concurrent callers sharing one frozen admission instance cannot both
#: succeed. It is process-local (offline qualification fixture) and is
#: suitable for later durable implementation without changing its normative
#: semantics.
_CLAIMED_ADMISSIONS: dict[str, str] = {}
_CLAIM_LOCK = threading.Lock()

#: Globally unique admission-id sequence. Admission ids must be unique across
#: the process (different budget owners can restart their reservation
#: counters), so the claim registry keyed by admission id stays correct. This
#: is an identifier generator, not a spend counter: it never tracks budget.
_ADMISSION_ID_SEQUENCE = 0
_ADMISSION_ID_LOCK = threading.Lock()


def _next_admission_id() -> str:
    global _ADMISSION_ID_SEQUENCE
    with _ADMISSION_ID_LOCK:
        _ADMISSION_ID_SEQUENCE += 1
        return "admission-%08d" % _ADMISSION_ID_SEQUENCE


def reset_admission_claim_state() -> None:
    """Clear the claim registry (test isolation helper)."""
    _CLAIMED_ADMISSIONS.clear()


def claim_admission_for_transport(
    admission: ExternalEgressAdmission,
    *,
    claimed_at: str,
) -> ExternalEgressAdmission:
    """Atomically claim a consumed admission for a single transport entry.

    This is the admission linearization point for transport: exactly one
    caller may claim a given admission, and once claimed it can never be
    claimed again. The check-and-claim is atomic under ``_CLAIM_LOCK`` and
    keyed by ``admission_id``, so concurrent callers sharing the same frozen
    admission instance cannot both succeed.

    Returns the claimed form of the admission. The caller must pass this
    returned record to :func:`assert_admission_authorizes` before entering
    the transport.
    """
    admission.validate()
    if not admission.consumed:
        raise EgressAdmissionError(
            f"admission {admission.admission_id} was not consumed before "
            "transport claim"
        )
    require_rfc3339_utc(claimed_at, "claimed_at")
    with _CLAIM_LOCK:
        if admission.admission_id in _CLAIMED_ADMISSIONS:
            raise EgressAdmissionError(
                f"admission {admission.admission_id} is already claimed for transport"
            )
        _CLAIMED_ADMISSIONS[admission.admission_id] = claimed_at
        claimed = replace(admission, claimed=True, claimed_at=claimed_at)
        claimed.validate()
    return claimed


def assert_admission_authorizes(
    admission: ExternalEgressAdmission,
    authorization: SurfaceEgressAuthorization,
    *,
    surface: EgressSearchSurface,
    page_cursor: str,
    page_size: int,
    attempt_id: str,
    reservation_id: str,
    budget_owner: Optional[RunBudgetOwner] = None,
) -> None:
    """Guarded transport boundary: refuse unless the admission admits *this*.

    Checks the consumed state, the requested surface, endpoint, provider,
    source class, query digest, envelope and decision identity/digest, and the
    exact page cursor/size/attempt/reservation. Any mismatch raises
    :class:`EgressAdmissionError` and the caller must not enter the transport.

    When ``budget_owner`` is supplied the boundary also verifies that the
    admission's reservation is known to the authoritative owner and is in a
    dispatchable (DISPATCHED) state, so a structurally valid admission bound
    to a nonexistent, cancelled, settled or unrelated reservation grants
    nothing. The envelope's own ``max_page_size`` is enforced against the
    admitted page size, not merely agreement between caller-provided fields.
    """
    if not isinstance(admission, ExternalEgressAdmission):
        raise EgressAdmissionError(
            "external egress requires an ExternalEgressAdmission at dispatch, got "
            + type(admission).__name__
        )
    admission.validate()
    if not admission.consumed:
        raise EgressAdmissionError(
            f"admission {admission.admission_id} was not consumed before transport"
        )
    if not admission.claimed:
        raise EgressAdmissionError(
            f"admission {admission.admission_id} was not claimed for transport"
        )
    require_enum(surface, EgressSearchSurface, "surface")
    if surface is not authorization.envelope.search_surface:
        raise EgressAdmissionError(
            "admission surface "
            + authorization.envelope.search_surface.value
            + " cannot authorize transport on "
            + surface.value
        )
    if admission.search_surface is not surface:
        raise EgressAdmissionError(
            "admission was issued for surface "
            + admission.search_surface.value
            + ", not "
            + surface.value
        )
    expected_endpoint = SURFACE_ENDPOINTS[surface]
    if admission.endpoint != expected_endpoint:
        raise EgressAdmissionError(
            "admission endpoint " + admission.endpoint + " is not " + expected_endpoint
        )
    if not admission.authorizes(
        envelope=authorization.envelope, decision=authorization.decision
    ):
        raise EgressAdmissionError(
            "admission does not bind the authorized envelope, decision, provider, "
            "endpoint, surface, source class and query digest"
        )
    if admission.page_cursor != page_cursor:
        raise EgressAdmissionError(
            "admission cursor " + admission.page_cursor + " is not " + page_cursor
        )
    if admission.page_size != page_size:
        raise EgressAdmissionError(
            f"admission page_size {admission.page_size} is not {page_size}"
        )
    # Enforce the envelope's own pagination bound, not merely agreement
    # between caller-provided fields.
    if admission.page_size > authorization.envelope.max_page_size:
        raise EgressAdmissionError(
            "admission page_size "
            + str(admission.page_size)
            + " exceeds the envelope max_page_size "
            + str(authorization.envelope.max_page_size)
        )
    if admission.attempt_id != attempt_id:
        raise EgressAdmissionError(
            "admission attempt " + admission.attempt_id + " is not " + attempt_id
        )
    if admission.reservation_id != reservation_id:
        raise EgressAdmissionError(
            "admission reservation "
            + admission.reservation_id
            + " is not "
            + reservation_id
        )
    if budget_owner is not None:
        # Verify the authoritative reservation/admission state against the
        # shared owner: no independent counter may diverge from it.
        try:
            if budget_owner.standing(reservation_id) is not RunBudgetOwner.State.DISPATCHED:
                raise EgressAdmissionError(
                    "reservation "
                    + reservation_id
                    + " is not in a dispatchable state"
                )
        except ReserveError:
            raise EgressAdmissionError(
                "reservation " + reservation_id + " is not known to the budget owner"
            )
    require_non_empty_str(attempt_id, "attempt_id")
    require_non_empty_str(reservation_id, "reservation_id")
    require_rfc3339_utc(admission.consumed_at, "consumed_at")
