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

from dataclasses import dataclass

from qcae.core.errors import QcaeValidationError
from qcae.core.ports.external_egress import (
    EgressOutcome,
    EgressSearchSurface,
    ExternalEgressAdmission,
    ExternalEgressDecision,
    ExternalEgressEnvelope,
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
        admission_id="admission-" + reservation_id,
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


def assert_admission_authorizes(
    admission: ExternalEgressAdmission,
    authorization: SurfaceEgressAuthorization,
    *,
    surface: EgressSearchSurface,
    page_cursor: str,
    page_size: int,
    attempt_id: str,
    reservation_id: str,
) -> None:
    """Guarded transport boundary: refuse unless the admission admits *this*.

    Checks the consumed state, the requested surface, endpoint, provider,
    source class, query digest, envelope and decision identity/digest, and the
    exact page cursor/size/attempt/reservation. Any mismatch raises
    :class:`EgressAdmissionError` and the caller must not enter the transport.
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
    require_non_empty_str(attempt_id, "attempt_id")
    require_non_empty_str(reservation_id, "reservation_id")
    require_rfc3339_utc(admission.consumed_at, "consumed_at")
