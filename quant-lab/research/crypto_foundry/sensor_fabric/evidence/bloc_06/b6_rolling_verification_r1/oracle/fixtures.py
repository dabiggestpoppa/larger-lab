"""Independently constructed synthetic fixtures for the Bloc 6 oracle.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Every venue here is FICTIONAL and every number is invented for mechanism testing.
No admitted provider, no real capture, no network call and no Agent 1 helper is
used.  Fixtures are deterministic: the same module import always produces the
same values, so a failure cannot be blamed on fixture drift.
"""

from __future__ import annotations

from .model import (
    Comparability,
    Expectation,
    Observation,
    SensorFamily,
    SourceNode,
    UseCase,
)

# t0 is an arbitrary fixed instant; nothing here reads a clock.
T0 = 1_800_000_000


def scope(family: SensorFamily = SensorFamily.FUNDING, use_case: UseCase = UseCase.CANONICAL_RESEARCH_PANEL):
    from .model import ScopeKey

    return ScopeKey(
        sensor_family=family,
        universe_scope="U0",
        instrument_scope="SYNTH-BTC-PERP",
        granularity="5m",
        historical_or_live="LIVE",
        use_case=use_case,
    )


def node(
    source_id: str,
    provider_id: str,
    *,
    provider_type: str = "FIRST_PARTY_EXCHANGE",
    venues: tuple[str, ...] | None = None,
    upstreams: tuple[str, ...] = (),
    aggregates: tuple[str, ...] = (),
    mirrors: str | None = None,
    group: str | None = None,
    confidence: str = "VERIFIED",
) -> SourceNode:
    return SourceNode(
        source_id=source_id,
        provider_id=provider_id,
        provider_type=provider_type,
        venue_ids=venues if venues is not None else (provider_id,),
        upstream_origins=upstreams,
        aggregates_sources=aggregates,
        mirrors_source=mirrors,
        independence_group_id=group,
        confidence=confidence,
        review_status="SYNTHETIC",
    )


def observation(
    source_id: str,
    *,
    family: SensorFamily = SensorFamily.FUNDING,
    value: float | None = 0.0001,
    venue: str | None = None,
    first_party: bool = True,
    comparability: Comparability = Comparability.EXACT_EQUIVALENT,
    unit_ok: bool = True,
    integrity_ok: bool = True,
    revision_ambiguous: bool = False,
    event: str = "NONE",
    at: int = T0,
) -> Observation:
    return Observation(
        source_id=source_id,
        provider_id=source_id,
        venue_id=venue or source_id,
        sensor_family=family,
        instrument_id="SYNTH-BTC-PERP",
        observed_at=at,
        value=value,
        first_party=first_party,
        comparability=comparability,
        unit_ok=unit_ok,
        integrity_ok=integrity_ok,
        revision_ambiguous=revision_ambiguous,
        event_context=event,
    )


def expectation(
    *,
    family: SensorFamily = SensorFamily.FUNDING,
    cadence: int | None = 28_800,
    lateness: int = 0,
    delay: int = 0,
    empty_semantics: str = "UNKNOWN",
    listing: str = "LISTED",
    archive: bool = False,
) -> Expectation:
    return Expectation(
        source_id="SYNTH-A",
        sensor_family=family,
        instrument_id="SYNTH-BTC-PERP",
        expected_cadence_seconds=cadence,
        allowed_lateness_seconds=lateness,
        source_publish_delay_seconds=delay,
        expected_empty_semantics=empty_semantics,
        listing_state=listing,
        archive_mode=archive,
    )


# --- scenario sets -----------------------------------------------------------

def three_raw_two_independent():
    """Two first-party venues plus one aggregator of both (02 s4)."""
    alpha = node("SYNTH-ALPHA", "ALPHA_EX", venues=("ALPHA",))
    beta = node("SYNTH-BETA", "BETA_EX", venues=("BETA",))
    gamma = node(
        "SYNTH-GAMMA-AGG",
        "GAMMA_AGG",
        provider_type="THIRD_PARTY_AGGREGATOR",
        venues=(),
        upstreams=("ALPHA_EX", "BETA_EX"),
        aggregates=("SYNTH-ALPHA", "SYNTH-BETA"),
    )
    return [alpha, beta, gamma]


def unknown_upstream():
    """An aggregator whose constituents are unknown (02 s4, s14)."""
    alpha = node("SYNTH-ALPHA", "ALPHA_EX", venues=("ALPHA",))
    gamma = node(
        "SYNTH-GAMMA-AGG",
        "GAMMA_AGG",
        provider_type="THIRD_PARTY_AGGREGATOR",
        venues=(),
        upstreams=(),
        confidence="UNKNOWN",
    )
    return [alpha, gamma]


def mirror_pair():
    """A community archive mirroring one venue directly (01 s12)."""
    alpha = node("SYNTH-ALPHA", "ALPHA_EX", venues=("ALPHA",))
    archive = node(
        "SYNTH-DELTA-MIRROR",
        "DELTA_ARCHIVE",
        provider_type="COMMUNITY_ARCHIVE",
        venues=("ALPHA",),
        mirrors="SYNTH-ALPHA",
    )
    return [alpha, archive]


def two_venues_same_origin_name():
    """Two adapters over one venue, different feeds (02 s3)."""
    return [
        node("SYNTH-ALPHA-REST", "ALPHA_EX", venues=("ALPHA",), group="ALPHA"),
        node("SYNTH-ALPHA-WS", "ALPHA_EX", venues=("ALPHA",), group="ALPHA"),
    ]


def funding_panel():
    """Three independent venues with plausible funding dispersion."""
    return [
        observation("SYNTH-ALPHA", value=0.00010, venue="ALPHA"),
        observation("SYNTH-BETA", value=0.000102, venue="BETA"),
        observation("SYNTH-EPSILON", value=0.00035, venue="EPSILON", event="KNOWN_VENUE_EVENT"),
    ]


def unit_bug_panel():
    """One venue reports a 100x value: the parser/unit signature."""
    return [
        observation("SYNTH-ALPHA", value=0.0001),
        observation("SYNTH-BETA", value=0.000102),
        observation("SYNTH-EPSILON", value=0.0102),
    ]


def liquidation_intervals():
    """Liquidation interval cases: measured zero, confirmed empty, silent absence."""
    return {
        "measured_zero": expectation(family=SensorFamily.LIQUIDATIONS, cadence=300, empty_semantics="CONFIRMED_MEASURED_ZERO"),
        "confirmed_empty": expectation(family=SensorFamily.LIQUIDATIONS, cadence=300, empty_semantics="CONFIRMED_EMPTY"),
        "silent": expectation(family=SensorFamily.LIQUIDATIONS, cadence=300, empty_semantics="UNKNOWN"),
    }


def archive_expectation():
    """A monthly historical archive is not stale because it is monthly (03 s2)."""
    return expectation(family=SensorFamily.OPEN_INTEREST, cadence=30 * 24 * 3600, archive=True)


def trade_expectation():
    return expectation(family=SensorFamily.ORDER_FLOW, cadence=5, lateness=10, delay=1)


def depth_pair():
    """Top-N levels on one venue vs fixed-bps depth on another (02 s6)."""
    return ("TOP_N_LEVELS", "FIXED_BPS_DEPTH")
