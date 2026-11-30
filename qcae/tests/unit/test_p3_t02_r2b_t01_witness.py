"""P3-T02-R2B / T01 — one chronological execution witness (A-002 §6/§7).

Component-local event lists cannot prove cross-component chronology: two
lists with matching indices say nothing about causality between them. This
suite drives a real adapter whose authority, budget owner, admission boundary
and transport all append to **one** recorder, and asserts the normative
sequence with the actual identities:

1. Exact envelope authorized.
2. Decision validated.
3. Standing verified.
4. Exact page reservation created.
5. Admission consumed.
6. Reservation marked DISPATCHED.
7. Corresponding transport entered.
8. Actual outcome recorded.
9. Reservation settled.

The sequence is proven for a repository page and for a separately authorized
code page in the same run.
"""

from __future__ import annotations

from qcae.core.discovery.lead import AdapterStatus
from qcae.core.discovery.vocabulary import CostTier
from qcae.core.external_egress.witness import InMemoryExecutionWitness
from qcae.discovery.github.transport import FakeGitHubTransport, GitHubResponse

from qcae.tests.unit.test_a002_adversarial import (
    CONCRETE_QUERY,
    item,
    query,
    wired_adapter,
)

SEQUENCE = (
    "envelope_authorized",
    "decision_validated",
    "standing_verified",
    "page_reserved",
    "admission_consumed",
    "reservation_dispatched",
    "transport_entered",
    "outcome_recorded",
    "reservation_settled",
)


def witnessed_run():
    witness = InMemoryExecutionWitness()
    transport = FakeGitHubTransport()
    transport._responses[("repository", CONCRETE_QUERY, 1)] = GitHubResponse(
        status_code=200,
        headers={},
        body={"items": [item()], "total_count": 1},
    )
    transport._responses[("code", CONCRETE_QUERY, 1)] = GitHubResponse(
        status_code=200,
        headers={},
        body={"items": [item("owner/code-repo")], "total_count": 1},
    )
    tier3 = query(max_tier=CostTier.TIER_3_SOURCE_TREE)
    adapter = wired_adapter(
        transport=transport, code_grant=True, query_=tier3, witness=witness
    )
    outcome = adapter.search(tier3)
    return outcome, transport, witness


def one_page_sequence(witness, surface: str) -> list:
    """The first complete page of one surface, in recorded chronological order.

    Keeps the authority's own steps for this envelope plus every event that
    carries the page reservation id, so the result is the observed order, not
    a re-sorted one.
    """
    events = list(witness.events())
    start = next(
        index
        for index, event in enumerate(events)
        if event.operation == "envelope_authorized" and event.get("surface") == surface
    )
    consumed_index = next(
        index
        for index, event in enumerate(events[start:], start)
        if event.operation == "admission_consumed" and event.get("surface") == surface
    )
    reservation_id = events[consumed_index].get("reservation_id")
    end = next(
        index
        for index, event in enumerate(events[consumed_index:], consumed_index)
        if event.operation == "reservation_settled"
        and event.get("reservation_id") == reservation_id
    )
    authority_steps = {
        "envelope_authorized",
        "decision_validated",
        "standing_verified",
    }
    page: list = []
    seen_first_standing = False
    for event in events[start : end + 1]:
        if event.operation in authority_steps:
            if event.operation == "standing_verified":
                if seen_first_standing:
                    continue  # the pre-page re-check; the first is step 3
                seen_first_standing = True
            page.append(event)
            continue
        if event.get("reservation_id") == reservation_id:
            page.append(event)
    return page


class TestRepositoryPageSequence:
    def test_repository_page_follows_the_complete_sequence(self):
        outcome, transport, witness = witnessed_run()
        assert outcome.status is AdapterStatus.OK
        assert len(transport.repository_calls) == 1

        page = one_page_sequence(witness, "REPOSITORY_SEARCH")
        operations = [event.operation for event in page]
        # The normative nine-step order, with the query-level reserve that
        # legitimately precedes the page (it is a reservation too).
        filtered = [
            operation
            for operation in operations
            if operation in SEQUENCE
        ]
        assert filtered[: len(SEQUENCE)] == list(SEQUENCE), operations

    def test_repository_page_events_carry_the_actual_identities(self):
        _, _, witness = witnessed_run()
        page = one_page_sequence(witness, "REPOSITORY_SEARCH")
        authorized = page[0]
        reserved = next(e for e in page if e.operation == "page_reserved")
        consumed = next(e for e in page if e.operation == "admission_consumed")
        dispatched = next(e for e in page if e.operation == "reservation_dispatched")
        entered = next(e for e in page if e.operation == "transport_entered")
        settled = next(e for e in page if e.operation == "reservation_settled")

        # One identity thread runs through every step.
        envelope_id = authorized.get("envelope_id")
        assert envelope_id.endswith("-repository")
        assert reserved.get("reservation_id") == consumed.get("reservation_id")
        assert reserved.get("reservation_id") == entered.get("reservation_id")
        assert (
            reserved.get("reservation_id")
            == dispatched.get("reservation_id")
            == settled.get("reservation_id")
        )
        assert consumed.get("envelope_id") == envelope_id
        assert entered.get("endpoint").endswith("/search/repositories")
        assert settled.get("outcome") == AdapterStatus.OK.value

    def test_sequence_is_one_total_order_across_components(self):
        _, _, witness = witnessed_run()
        events = witness.events()
        sequences = [event.sequence for event in events]
        assert sequences == sorted(sequences)
        assert sequences == list(range(len(events)))
        components = {event.component for event in events}
        assert {"authority", "budget", "admission", "transport"} <= components

    def test_admission_claim_and_freshness_are_witnessed(self):
        # R2C-T01: the one-use admission claim and the final freshness check
        # are recorded into the shared witness, establishing the extended
        # ten-step sequence for a repository page.
        _, _, witness = witnessed_run()
        events = witness.events()
        claimed = [e for e in events if e.operation == "admission_claimed"]
        fresh = [e for e in events if e.operation == "freshness_verified"]
        assert claimed, "admission_claimed event was not recorded"
        assert fresh, "freshness_verified event was not recorded"
        # The final freshness check is recorded during page admission, and
        # the one-use claim is recorded at the guarded transport boundary,
        # which is entered after admission; both surround transport entry.
        assert fresh[0].sequence < claimed[0].sequence


class TestCodePageSequence:
    def test_code_page_follows_the_complete_sequence_under_its_own_grant(self):
        outcome, transport, witness = witnessed_run()
        assert len(transport.code_calls) == 1
        page = one_page_sequence(witness, "CODE_SEARCH")
        operations = [event.operation for event in page]
        filtered = [op for op in operations if op in SEQUENCE]
        assert filtered[: len(SEQUENCE)] == list(SEQUENCE), operations

    def test_code_page_binds_the_code_envelope_and_endpoint(self):
        _, _, witness = witnessed_run()
        page = one_page_sequence(witness, "CODE_SEARCH")
        authorized = page[0]
        entered = next(e for e in page if e.operation == "transport_entered")
        consumed = next(e for e in page if e.operation == "admission_consumed")
        assert authorized.get("envelope_id").endswith("-code")
        assert consumed.get("envelope_id").endswith("-code")
        assert entered.get("endpoint").endswith("/search/code")
        assert consumed.get("surface") == "CODE_SEARCH"

    def test_repository_and_code_pages_have_distinct_decisions(self):
        _, _, witness = witnessed_run()
        repo = one_page_sequence(witness, "REPOSITORY_SEARCH")
        code = one_page_sequence(witness, "CODE_SEARCH")
        repo_decision = next(
            e for e in repo if e.operation == "decision_validated"
        )
        code_decision = next(e for e in code if e.operation == "decision_validated")
        assert repo_decision.get("decision_id") != code_decision.get("decision_id")
        assert repo_decision.get("decision_digest") != code_decision.get(
            "decision_digest"
        )
