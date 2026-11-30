"""P3-T02-R2B / C01 — exact surface admission binding (A-002 §6).

Closes F13 and F16. Each case starts from a functioning positive control — a
consumed admission that *does* authorize the dispatch it was issued for — and
changes exactly one property under examination.

Qualifies:

* the code page is admitted under the code envelope, endpoint and surface (not
  the repository envelope a closure happened to capture);
* one consumed admission exists per transport call, and it is consumed exactly
  once;
* a repository admission cannot authorize code transport, and a code admission
  cannot authorize repository transport;
* an admission for another provider/endpoint/query digest grants nothing;
* a page admission for the wrong cursor/size/attempt/reservation grants
  nothing.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from qcae.core.discovery.plan import CostTier
from qcae.core.errors import QcaeValidationError
from qcae.core.external_egress.admission import (
    SURFACE_ENDPOINTS,
    EgressAdmissionError,
    assert_admission_authorizes,
    build_page_admission,
    claim_admission_for_transport,
    consume_admission,
    reset_admission_claim_state,
)
from qcae.core.ports.external_egress import EgressSearchSurface

from qcae.tests.unit.test_a002_adversarial import (
    CODE_ENDPOINT,
    NOW,
    REPO_ENDPOINT,
    github_allocation,
    query,
    wired_adapter,
)


@pytest.fixture(autouse=True)
def _reset_admission_claim_state():
    reset_admission_claim_state()


def claimed_for(adapter, authorization, *, page: int = 1, page_size: int = 10):
    """Build, consume and claim a one-use page admission for transport."""
    admission = consumed(adapter, authorization, page=page, page_size=page_size)
    return claim_admission_for_transport(admission, claimed_at=NOW)


def tier2_query():
    return query(max_tier=CostTier.TIER_2_DOCS_PACKAGE_METADATA)


def authorization_for(surface: EgressSearchSurface):
    """Authorize one surface through the real adapter boundary."""
    adapter = wired_adapter(query_=tier2_query(), code_grant=True)
    alloc = github_allocation(adapter._plan)
    return adapter, adapter._authorize_surface(
        tier2_query(), adapter._plan, alloc, adapter._plan.budget, surface=surface
    )


def consumed(adapter, authorization, *, page: int = 1, page_size: int = 10):
    admission = build_page_admission(
        authorization,
        attempt_id="attempt-1",
        reservation_id="resv-1",
        page_cursor=str(page),
        page_size=page_size,
        created_at=NOW,
    )
    return consume_admission(admission, consumed_at=NOW)


# -- positive control --------------------------------------------------------


class TestPositiveControl:
    def test_consumed_admission_authorizes_its_own_repository_dispatch(self):
        adapter, authorization = authorization_for(EgressSearchSurface.REPOSITORY_SEARCH)
        admission = claimed_for(adapter, authorization)
        # Positive control: the exact operation it was issued for is admitted.
        assert_admission_authorizes(
            admission,
            authorization,
            surface=EgressSearchSurface.REPOSITORY_SEARCH,
            page_cursor="1",
            page_size=10,
            attempt_id="attempt-1",
            reservation_id="resv-1",
        )
        assert admission.consumed is True
        assert admission.consumed_at == NOW
        assert admission.claimed is True

    def test_consumed_admission_authorizes_its_own_code_dispatch(self):
        adapter, authorization = authorization_for(EgressSearchSurface.CODE_SEARCH)
        admission = claimed_for(adapter, authorization)
        assert_admission_authorizes(
            admission,
            authorization,
            surface=EgressSearchSurface.CODE_SEARCH,
            page_cursor="1",
            page_size=10,
            attempt_id="attempt-1",
            reservation_id="resv-1",
        )
        assert admission.endpoint == CODE_ENDPOINT

    def test_code_admission_binds_the_code_envelope_identity(self):
        adapter, repo = authorization_for(EgressSearchSurface.REPOSITORY_SEARCH)
        _, code = authorization_for(EgressSearchSurface.CODE_SEARCH)
        repo_admission = consumed(adapter, repo)
        code_admission = consumed(adapter, code)
        assert repo_admission.endpoint == REPO_ENDPOINT
        assert code_admission.endpoint == CODE_ENDPOINT
        assert repo_admission.envelope_id != code_admission.envelope_id
        assert repo_admission.decision_id != code_admission.decision_id
        assert (
            repo_admission.search_surface is EgressSearchSurface.REPOSITORY_SEARCH
        )
        assert code_admission.search_surface is EgressSearchSurface.CODE_SEARCH
        # A distinct search surface over the same source class.
        assert repo_admission.source_class is code_admission.source_class


# -- surface incapacity ------------------------------------------------------


class TestSurfaceIncapacity:
    def test_repository_admission_cannot_authorize_code_transport(self):
        adapter, repo = authorization_for(EgressSearchSurface.REPOSITORY_SEARCH)
        admission = claimed_for(adapter, repo)
        with pytest.raises(EgressAdmissionError):
            assert_admission_authorizes(
                admission,
                repo,
                surface=EgressSearchSurface.CODE_SEARCH,
                page_cursor="1",
                page_size=10,
                attempt_id="attempt-1",
                reservation_id="resv-1",
            )

    def test_code_admission_cannot_authorize_repository_transport(self):
        adapter, code = authorization_for(EgressSearchSurface.CODE_SEARCH)
        admission = claimed_for(adapter, code)
        with pytest.raises(EgressAdmissionError):
            assert_admission_authorizes(
                admission,
                code,
                surface=EgressSearchSurface.REPOSITORY_SEARCH,
                page_cursor="1",
                page_size=10,
                attempt_id="attempt-1",
                reservation_id="resv-1",
            )

    def test_repository_admission_cannot_be_used_with_a_code_authorization(self):
        adapter, repo = authorization_for(EgressSearchSurface.REPOSITORY_SEARCH)
        _, code = authorization_for(EgressSearchSurface.CODE_SEARCH)
        admission = claimed_for(adapter, repo)
        with pytest.raises(EgressAdmissionError):
            assert_admission_authorizes(
                admission,
                code,
                surface=EgressSearchSurface.CODE_SEARCH,
                page_cursor="1",
                page_size=10,
                attempt_id="attempt-1",
                reservation_id="resv-1",
            )

    def test_surface_endpoints_are_distinct(self):
        assert (
            SURFACE_ENDPOINTS[EgressSearchSurface.REPOSITORY_SEARCH]
            != SURFACE_ENDPOINTS[EgressSearchSurface.CODE_SEARCH]
        )


# -- single consumption and exact binding -----------------------------------


class TestSingleConsumption:
    def test_a_second_consumption_is_refused(self):
        adapter, authorization = authorization_for(EgressSearchSurface.REPOSITORY_SEARCH)
        admission = consumed(adapter, authorization)
        with pytest.raises(QcaeValidationError):
            consume_admission(admission, consumed_at=NOW)

    def test_unconsumed_admission_is_refused_at_dispatch(self):
        adapter, authorization = authorization_for(EgressSearchSurface.REPOSITORY_SEARCH)
        admission = build_page_admission(
            authorization,
            attempt_id="attempt-1",
            reservation_id="resv-1",
            page_cursor="1",
            page_size=10,
            created_at=NOW,
        )
        with pytest.raises(EgressAdmissionError):
            assert_admission_authorizes(
                admission,
                authorization,
                surface=EgressSearchSurface.REPOSITORY_SEARCH,
                page_cursor="1",
                page_size=10,
                attempt_id="attempt-1",
                reservation_id="resv-1",
            )

    @pytest.mark.parametrize(
        "field,value",
        [
            ("provider_id", "gitlab"),
            ("endpoint", "https://api.github.com/search/code"),
            ("query_digest", "f" * 64),
            ("page_cursor", "2"),
            ("page_size", 5),
            ("attempt_id", "attempt-2"),
            ("reservation_id", "resv-2"),
        ],
    )
    def test_a_changed_binding_property_grants_nothing(self, field, value):
        adapter, authorization = authorization_for(EgressSearchSurface.REPOSITORY_SEARCH)
        admission = claimed_for(adapter, authorization)
        tampered = replace(admission, **{field: value})
        # The attempted operation is unchanged; only the admission was
        # tampered with, so the boundary must refuse.
        kwargs = dict(
            surface=EgressSearchSurface.REPOSITORY_SEARCH,
            page_cursor="1",
            page_size=10,
            attempt_id="attempt-1",
            reservation_id="resv-1",
        )
        with pytest.raises(EgressAdmissionError):
            assert_admission_authorizes(tampered, authorization, **kwargs)

    def test_admission_carries_every_required_binding_field(self):
        adapter, authorization = authorization_for(EgressSearchSurface.CODE_SEARCH)
        admission = consumed(adapter, authorization)
        for name in (
            "provider_id",
            "endpoint",
            "search_surface",
            "source_class",
            "query_digest",
            "envelope_id",
            "envelope_digest",
            "decision_id",
            "decision_digest",
            "page_cursor",
            "page_size",
            "attempt_id",
            "reservation_id",
        ):
            assert getattr(admission, name) not in ("", None)
        assert admission.envelope_digest == authorization.envelope.digest()
        assert admission.decision_digest == authorization.decision.digest()


# -- dispatch attribution ----------------------------------------------------


class TestCodeDispatchAttribution:
    def test_code_transport_receives_the_code_surface_not_the_repository_one(self):
        """Actual code dispatch, not only code refusal."""
        from qcae.tests.unit.test_a002_adversarial import seeded_transport, item

        transport = seeded_transport([item()])
        adapter = wired_adapter(
            transport=transport, query_=tier2_query(), code_grant=True
        )
        outcome = adapter.search(tier2_query())
        assert len(transport.repository_calls) == 1
        assert len(transport.code_calls) == 1
        assert outcome.pages_inspected == 2
        # The code request is attributed to the code surface.
        assert transport.code_calls[0][0] == tier2_query().concrete_query
