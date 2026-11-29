"""Bloc 6 reference vocabulary and objects for independent verification.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

This module is an INDEPENDENT reference model, not the implementation under test.
It is derived from the frozen books (bloc_06/01-07) only: no production source is
imported, no Agent 1 test helper is used, and no network or admitted provider is
required.  Its purpose is to state, executably, what the frozen contract says so
that a published implementation can be compared against something that was built
without seeing it.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from enum import Enum


class SensorFamily(str, Enum):
    LIQUIDATIONS = "LIQUIDATIONS"
    OPEN_INTEREST = "OPEN_INTEREST"
    FUNDING = "FUNDING"
    ORDER_FLOW = "ORDER_FLOW"
    DEPTH_LIQUIDITY = "DEPTH_LIQUIDITY"


class UseCase(str, Enum):
    STRICT_HISTORICAL_REPLAY = "STRICT_HISTORICAL_REPLAY"
    CANONICAL_RESEARCH_PANEL = "CANONICAL_RESEARCH_PANEL"
    SHADOW_LIVE_RUNTIME = "SHADOW_LIVE_RUNTIME"
    DESCRIPTIVE_RESEARCH = "DESCRIPTIVE_RESEARCH"
    CORROBORATION_ONLY = "CORROBORATION_ONLY"


class Missingness(str, Enum):
    """bloc_06/03 s5, minimum taxonomy."""

    OBSERVED = "OBSERVED"
    VALID_ZERO = "VALID_ZERO"
    PROVIDER_EMPTY_CONFIRMED = "PROVIDER_EMPTY_CONFIRMED"
    LATE = "LATE"
    GAP_DETECTED = "GAP_DETECTED"
    HISTORY_UNAVAILABLE = "HISTORY_UNAVAILABLE"
    NOT_EXPECTED = "NOT_EXPECTED"
    UNSUPPORTED = "UNSUPPORTED"
    ACCESS_BLOCKED = "ACCESS_BLOCKED"
    INTEGRITY_BLOCKED = "INTEGRITY_BLOCKED"
    SEMANTIC_BLOCKED = "SEMANTIC_BLOCKED"
    REVISION_BLOCKED = "REVISION_BLOCKED"
    UNKNOWN = "UNKNOWN"


class FreshnessState(str, Enum):
    FRESH = "FRESH"
    LATE_WITHIN_TOLERANCE = "LATE_WITHIN_TOLERANCE"
    STALE = "STALE"
    UNKNOWN_CADENCE = "UNKNOWN_CADENCE"
    NOT_EXPECTED = "NOT_EXPECTED"


class GapLayer(str, Enum):
    """G0-G4, bloc_06/03 s6."""

    G0_TRANSPORT = "G0_TRANSPORT"
    G1_SOURCE_INTERVAL = "G1_SOURCE_INTERVAL"
    G2_PROJECTION = "G2_PROJECTION"
    G3_NORMALIZATION = "G3_NORMALIZATION"
    G4_CANONICAL_COVERAGE = "G4_CANONICAL_COVERAGE"


class Comparability(str, Enum):
    EXACT_EQUIVALENT = "EXACT_EQUIVALENT"
    NORMALIZABLE_COMPARABLE = "NORMALIZABLE_COMPARABLE"
    CORROBORATION_ONLY = "CORROBORATION_ONLY"
    NOT_COMPARABLE = "NOT_COMPARABLE"


class IndependenceClass(str, Enum):
    INDEPENDENT_VENUES = "INDEPENDENT_VENUES"
    SAME_VENUE_DIFFERENT_FEED = "SAME_VENUE_DIFFERENT_FEED"
    SAME_SOURCE_DIFFERENT_RETRIEVAL = "SAME_SOURCE_DIFFERENT_RETRIEVAL"
    AGGREGATOR_DEPENDENT = "AGGREGATOR_DEPENDENT"
    MIRROR_DEPENDENT = "MIRROR_DEPENDENT"
    SHARED_UPSTREAM_UNKNOWN = "SHARED_UPSTREAM_UNKNOWN"
    PARTIALLY_DEPENDENT = "PARTIALLY_DEPENDENT"
    UNKNOWN = "UNKNOWN"


class RedundancyClass(str, Enum):
    R0_NONE = "R0_NONE"
    R1_SINGLE_INDEPENDENT = "R1_SINGLE_INDEPENDENT"
    R2_TWO_INDEPENDENT = "R2_TWO_INDEPENDENT"
    R3_THREE_PLUS_INDEPENDENT = "R3_THREE_PLUS_INDEPENDENT"
    RX_DEPENDENCY_AMBIGUOUS = "RX_DEPENDENCY_AMBIGUOUS"


class DisagreementClass(str, Enum):
    LOW_EXPECTED = "LOW_EXPECTED"
    MODERATE_EXPECTED = "MODERATE_EXPECTED"
    HIGH_ECONOMIC_HETEROGENEITY = "HIGH_ECONOMIC_HETEROGENEITY"
    SUSPECT_DATA_DIVERGENCE = "SUSPECT_DATA_DIVERGENCE"
    SEMANTIC_MISMATCH = "SEMANTIC_MISMATCH"
    INSUFFICIENT_COMPARABLE_SOURCES = "INSUFFICIENT_COMPARABLE_SOURCES"


class OutlierVerdict(str, Enum):
    ECONOMIC_OUTLIER_KEEP = "ECONOMIC_OUTLIER_KEEP"
    DATA_OUTLIER_QUARANTINE = "DATA_OUTLIER_QUARANTINE"
    UNKNOWN_REVIEW_REQUIRED = "UNKNOWN_REVIEW_REQUIRED"


class OperatingMode(str, Enum):
    FULL = "FULL"
    DEGRADED_REDUNDANT = "DEGRADED_REDUNDANT"
    DEGRADED_PARTIAL = "DEGRADED_PARTIAL"
    RESEARCH_ONLY = "RESEARCH_ONLY"
    DATA_BLOCKED = "DATA_BLOCKED"


MODE_ORDER = {
    OperatingMode.FULL: 0,
    OperatingMode.DEGRADED_REDUNDANT: 1,
    OperatingMode.DEGRADED_PARTIAL: 2,
    OperatingMode.RESEARCH_ONLY: 3,
    OperatingMode.DATA_BLOCKED: 4,
}


class ContractError(ValueError):
    """A frozen law was violated; the message names which one."""


@dataclass(frozen=True)
class ScopeKey:
    """bloc_06 F2: a decision without the full scope key is unrepresentable."""

    sensor_family: SensorFamily
    universe_scope: str
    instrument_scope: str
    granularity: str
    historical_or_live: str
    use_case: UseCase

    def __post_init__(self) -> None:
        for name in (
            "universe_scope",
            "instrument_scope",
            "granularity",
            "historical_or_live",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ContractError(f"scope.{name} must be a non-empty string")

    def key(self) -> tuple:
        return (
            self.sensor_family.value,
            self.universe_scope,
            self.instrument_scope,
            self.granularity,
            self.historical_or_live,
            self.use_case.value,
        )


@dataclass(frozen=True)
class Versions:
    """bloc_06 F22: no decision object without its versions."""

    policy_version: str
    dependency_graph_version: str
    registry_version: str
    generation_id: str

    def __post_init__(self) -> None:
        for name in (
            "policy_version",
            "dependency_graph_version",
            "registry_version",
            "generation_id",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ContractError(f"versions.{name} is required; a decision without it is unpriced")


@dataclass(frozen=True)
class Expectation:
    """bloc_06/03 s3 ObservationExpectation."""

    source_id: str
    sensor_family: SensorFamily
    instrument_id: str
    expected_cadence_seconds: int | None
    allowed_lateness_seconds: int = 0
    source_publish_delay_seconds: int = 0
    expected_empty_semantics: str = "UNKNOWN"  # CONFIRMED_MEASURED_ZERO | CONFIRMED_EMPTY | UNKNOWN
    listing_state: str = "LISTED"  # LISTED | PRE_LISTING | POST_DELISTING | UNSUPPORTED_INSTRUMENT
    archive_mode: bool = False


@dataclass
class SourceNode:
    """bloc_06/02 s2 SourceDependencyGraph node."""

    source_id: str
    provider_id: str
    provider_type: str
    venue_ids: tuple[str, ...]
    upstream_origins: tuple[str, ...] = ()
    aggregates_sources: tuple[str, ...] = ()
    mirrors_source: str | None = None
    shared_methodology_ids: tuple[str, ...] = ()
    independence_group_id: str | None = None
    confidence: str = "VERIFIED"  # VERIFIED | HIGH_CONFIDENCE | PARTIAL | UNKNOWN
    review_status: str = "SYNTHETIC"
    valid_from: str = "2026-01-01"
    valid_to: str | None = None


@dataclass
class Observation:
    """One provider x sensor x instrument reading, synthetic."""

    source_id: str
    provider_id: str
    venue_id: str
    sensor_family: SensorFamily
    instrument_id: str
    observed_at: int
    value: float | None
    first_party: bool = True
    comparability: Comparability = Comparability.EXACT_EQUIVALENT
    unit_ok: bool = True
    integrity_ok: bool = True
    revision_ambiguous: bool = False
    native_currency: str = "USD"
    native_unit: str = "SYNTHETIC_UNIT"
    event_context: str = "NONE"  # NONE | KNOWN_VENUE_EVENT
    extra: dict = field(default_factory=dict)


def canonical_bytes(payload: object) -> bytes:
    """Byte-identical serialisation for equal content (F22/determinism)."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")


def digest_of(payload: object) -> str:
    return hashlib.sha256(canonical_bytes(payload)).hexdigest()
