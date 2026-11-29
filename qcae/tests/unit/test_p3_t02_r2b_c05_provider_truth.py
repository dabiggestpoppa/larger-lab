"""P3-T02-R2B / C05 — provider truth and accounting closure (A-002 §8/§9).

Closes the remaining provider-truth edge cases:

1. Malformed result entries count against the inspection budget.
2. Invalid entries are not silently filtered into an exhaustive NO_RESULTS.
3. Entries beyond the admitted page allowance are not processed.
4. Actual spend is preserved on a later-page 401/403 failure.
5. A failed later page does not erase prior usable findings.
6. Skipped code coverage is distinguished from completed code coverage.
7. No further calls after provider exhaustion, including Retry-After.

All cases are offline and use the fake transport only. No durable artifact,
revision anchor or capability verification is fabricated anywhere here.
"""

from __future__ import annotations

from qcae.core.discovery.lead import AdapterStatus
from qcae.core.discovery.vocabulary import CostTier
from qcae.discovery.github.transport import FakeGitHubTransport, GitHubResponse

from qcae.tests.unit.test_a002_adversarial import (
    CONCRETE_QUERY,
    item,
    query,
    seeded_transport,
    wired_adapter,
)


def paged(pages: dict, *, total: int) -> FakeGitHubTransport:
    transport = FakeGitHubTransport()
    for page, response in pages.items():
        transport._responses[("repository", CONCRETE_QUERY, page)] = response
    return transport


def ok_body(entries, total):
    return GitHubResponse(status_code=200, headers={}, body={"items": list(entries), "total_count": total})


class TestInspectionAccounting:
    def test_malformed_entries_are_counted_against_inspection_budget(self):
        transport = paged(
            {1: ok_body([item("ok/repo"), "not-an-object", 42], 3)},
            total=3,
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 1
        # All three entries were examined; two were malformed.
        assert outcome.results_inspected == 3
        assert len(outcome.leads) == 1

    def test_malformed_only_page_is_not_an_exhaustive_empty_search(self):
        transport = paged({1: ok_body([{}, {"no_identity": True}, None], 3)}, total=3)
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.results_inspected == 3
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS
        assert len(outcome.leads) == 0
        assert "no usable provider identity" in outcome.completeness_note

    def test_entries_beyond_the_admitted_page_allowance_are_not_processed(self):
        many = [item("owner/repo-%d" % index) for index in range(20)]
        transport = paged({1: ok_body(many, 20)}, total=20)
        adapter = wired_adapter(transport=transport, query_=query(max_results=50))
        outcome = adapter.search(query(max_results=50))
        assert outcome.results_inspected <= 10, (
            "processed more entries than the admitted page allowance: %d"
            % outcome.results_inspected
        )
        assert len(outcome.leads) <= 10
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS
        assert "result limit reached" in outcome.completeness_note

    def test_duplicate_entries_each_consume_inspection_capacity(self):
        body = ok_body([item("same/repo"), item("same/repo")], 2)
        transport = paged({1: body}, total=2)
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.results_inspected == 2


class TestLaterPageFailure:
    def test_401_on_later_page_preserves_findings_and_spend(self):
        transport = paged(
            {
                1: ok_body([item("a/one"), item("b/two")], 10),
                2: GitHubResponse(status_code=401, headers={}, body={}),
            },
            total=10,
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 2
        # Prior usable findings are retained; the attempt is still spent.
        assert len(outcome.leads) == 2
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS
        assert outcome.results_inspected == 2
        assert "401" in outcome.completeness_note
        assert "findings retained" in outcome.completeness_note

    def test_403_rate_limit_on_later_page_preserves_findings(self):
        transport = paged(
            {
                1: ok_body([item("a/one")], 10),
                2: GitHubResponse(
                    status_code=403,
                    headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1793000000"},
                    body={},
                ),
            },
            total=10,
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 2
        assert len(outcome.leads) == 1
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS

    def test_first_page_failure_has_no_findings_and_no_fabrication(self):
        transport = paged({1: GitHubResponse(status_code=401, headers={}, body={})}, total=10)
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.AUTH_FAILURE
        assert outcome.leads == ()
        assert outcome.results_inspected == 0


class TestProviderExhaustion:
    def test_rate_limit_exhaustion_stops_further_calls(self):
        transport = paged(
            {
                1: GitHubResponse(
                    status_code=200,
                    headers={"X-RateLimit-Remaining": "0"},
                    body={"items": [item("a/one")], "total_count": 10},
                ),
                2: ok_body([item("b/two")], 10),
            },
            total=10,
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert len(transport.repository_calls) == 1, (
            "a subsequent call was issued after the provider signalled exhaustion"
        )
        assert len(outcome.leads) == 1
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS

    def test_retry_after_is_a_duration_not_an_epoch(self):
        transport = paged(
            {
                1: GitHubResponse(
                    status_code=429,
                    headers={"X-RateLimit-Reset": "1793000000"},
                    body={},
                )
            },
            total=10,
        )
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert outcome.status is AdapterStatus.RATE_LIMITED
        assert outcome.retry_after_seconds is not None
        # A duration bounded by the injected clock, never the raw epoch.
        assert 0 <= outcome.retry_after_seconds < 10_000


class TestCodeCoverageHonesty:
    def test_code_surface_searched_when_authorized(self):
        transport = paged({1: ok_body([item()], 1)}, total=1)
        transport._responses[("code", CONCRETE_QUERY, 1)] = ok_body([item("b/code")], 1)
        tier3 = query(max_tier=CostTier.TIER_3_SOURCE_TREE)
        adapter = wired_adapter(transport=transport, code_grant=True, query_=tier3)
        outcome = adapter.search(tier3)
        assert len(transport.repository_calls) == 1
        assert len(transport.code_calls) == 1
        assert "code surface not authorized" not in outcome.completeness_note
        assert "code coverage incomplete" not in outcome.completeness_note

    def test_code_surface_skipped_is_stated_as_incomplete(self):
        # Tier 1 cannot reach the code surface: complete coverage of the
        # authorized surfaces only, stated explicitly.
        transport = paged({1: ok_body([item()], 1)}, total=1)
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        assert len(transport.code_calls) == 0
        assert "not attempted" in outcome.completeness_note
        assert "authorized surfaces only" in outcome.completeness_note

    def test_unauthorized_code_surface_is_not_silently_complete(self):
        transport = paged({1: ok_body([item()], 1)}, total=1)
        transport._responses[("code", CONCRETE_QUERY, 1)] = ok_body([item("b/code")], 1)
        tier3 = query(max_tier=CostTier.TIER_3_SOURCE_TREE)
        adapter = wired_adapter(transport=transport, code_grant=False, query_=tier3)
        outcome = adapter.search(tier3)
        assert len(transport.code_calls) == 0
        assert "code" in outcome.completeness_note
        assert outcome.status is AdapterStatus.PARTIAL_RESULTS


class TestProvenanceFirewall:
    def test_leads_carry_no_fabricated_revision_or_verification(self):
        transport = seeded_transport([item()])
        adapter = wired_adapter(transport=transport)
        outcome = adapter.search(query())
        lead = outcome.leads[0]
        # GitHub search returns mutable metadata, never an immutable revision.
        assert lead.retrieved_revision == ""
        # Popularity is a raw observed signal, never capability evidence.
        assert lead.popularity_signals.get("stargazers_count") is not None
        # The raw ref is a response fingerprint, explicitly non-durable — it is
        # not a retrievable evidence artifact and never claims to be one.
        assert "not a retrievable evidence artifact" in lead.notes
        assert lead.completeness is not None
