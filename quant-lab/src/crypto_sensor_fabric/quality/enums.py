"""SENSOR-B6-I01 — frozen Bloc 6 quality-control vocabularies.

Every member set below is copied from a frozen Bloc 6 planning document, and the
docstring of each enum names that document and paragraph.  Adding a member is a
plan change requiring operator review, never a convenience — the same freeze
discipline `contracts/enums.py` and `normalization/enums.py` already follow.

**Nothing here re-declares an accepted upstream vocabulary.**  Bloc 6 consumes:

* ``SensorFamily`` / ``QualityFlag`` / ``QualityState`` / ``MissingReason`` /
  ``SemanticEquivalence`` / ``EvidenceClass`` / ``AccessClass`` /
  ``NativeOIUnit`` / ``ContractType``  -- ``crypto_sensor_fabric.contracts``
* ``QualityDimensionState`` / ``NormalizationQualityFlag`` /
  ``MissingnessReason`` / ``LineageState`` / ``QuarantineReason``
  -- ``crypto_sensor_fabric.normalization.enums``
* ``CoverageState`` / ``RevisionState`` -- ``crypto_sensor_fabric.storage``
* ``Granularity`` -- ``crypto_sensor_fabric.probes.enums``

Two vocabularies are deliberately NEW rather than reused, because the frozen
Bloc 6 books name states the upstream layers do not have:

* :class:`MissingnessState` (``bloc_06/03`` §5) — the upstream
  ``MissingReason`` describes why a *fetch* produced nothing and has **no**
  ``VALID_ZERO``, no ``PROVIDER_EMPTY_CONFIRMED`` and no ``NOT_EXPECTED``.
  Bloc 6's missingness is about an *expected window*, so it is its own
  vocabulary, and :data:`MISSINGNESS_UPSTREAM_CAUSES` states the composition
  with ``MissingReason`` as frozen data instead of reusing a flag.
* :class:`QualityDimension` (``bloc_06/04`` §2) — the twelve quality
  coordinates.  ``normalization.enums.QualityDimensionState`` is the *per-T1
  dimension state*; these twelve are the control-plane dimensions, four of which
  (independence, redundancy, agreement, reproducibility) do not exist at T1.

``VALID_ZERO`` is an observation, never missingness and never a numeric zero
inventory: it is the one member of :class:`MissingnessState` that asserts the
provider *measured* zero, and :data:`PRESENCE_STATES` records that claim.
"""

from __future__ import annotations

from enum import Enum
from types import MappingProxyType
from typing import Mapping

from ..contracts.enums import MissingReason

__all__ = [
    "COMPARABILITY_USE_REQUIREMENTS",
    "DECISION_REASON_DOCUMENT",
    "F7_MISSINGNESS_DISTINCTIONS",
    "HARD_GATES",
    "MISSINGNESS_ABSENCE_STATES",
    "MISSINGNESS_FROM_T1_CAUSE",
    "MISSINGNESS_UPSTREAM_CAUSES",
    "OPERATING_MODE_RANK",
    "PRESENCE_STATES",
    "QUALITY_DIMENSIONS",
    "AlignmentState",
    "ComparabilityUse",
    "DecisionReason",
    "DisagreementClass",
    "EmptySemantics",
    "ExclusionReason",
    "ExpectationState",
    "FreeOnlyState",
    "FreshnessState",
    "GapLayer",
    "HardGate",
    "HardGateState",
    "HealthStatus",
    "HistoricalLive",
    "IndependenceClass",
    "IndependenceConfidence",
    "MeasurementOrigin",
    "MissingnessState",
    "OperatingMode",
    "OutlierDisposition",
    "ProviderType",
    "QualityDimension",
    "QualityStatus",
    "QuarantineCause",
    "RecoveryStatus",
    "ReconciliationState",
    "RedundancyClass",
    "RouteRole",
    "ScopeClaim",
    "T2Operation",
    "UniverseTier",
    "UseCase",
]


class _StrEnum(str, Enum):
    """Deterministic string-valued enum base (values equal member names)."""

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.value


# ---------------------------------------------------------------------------
# Health, missingness, freshness, gaps
# ---------------------------------------------------------------------------


class HealthStatus(_StrEnum):
    """Shared health status vocabulary (``bloc_06/01`` §5, frozen in ``07`` §3).

    Fifteen members, deliberately not one ``is_ok`` boolean: a provider can be
    reachable while a sensor is stale, and a sensor can be healthy while its
    provider is down (F1, G1).
    """

    HEALTHY = "HEALTHY"
    PARTIAL = "PARTIAL"
    DEGRADED = "DEGRADED"
    STALE = "STALE"
    GAPPED = "GAPPED"
    SCHEMA_DRIFT = "SCHEMA_DRIFT"
    SEMANTIC_REVIEW_REQUIRED = "SEMANTIC_REVIEW_REQUIRED"
    ACCESS_BLOCKED = "ACCESS_BLOCKED"
    RATE_LIMITED = "RATE_LIMITED"
    PROVIDER_DOWN = "PROVIDER_DOWN"
    HISTORY_INCOMPLETE = "HISTORY_INCOMPLETE"
    INTEGRITY_FAILURE = "INTEGRITY_FAILURE"
    REVISION_CONFLICT = "REVISION_CONFLICT"
    UNVERIFIED = "UNVERIFIED"
    DATA_BLOCKED = "DATA_BLOCKED"


class MissingnessState(_StrEnum):
    """Expected-window missingness taxonomy (``bloc_06/03`` §5).

    Thirteen frozen members.  ``VALID_ZERO`` is an observation of a measured
    zero; ``PROVIDER_EMPTY_CONFIRMED`` is a provider that confirmed there is
    nothing to send; ``GAP_DETECTED`` is an expected window that produced no
    evidence.  Collapsing any two of them would make "no liquidation event"
    indistinguishable from "no liquidation data" (F7).
    """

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


#: States that assert evidence EXISTS for the window (F7: a valid zero is an
#: observation).  ``LATE`` is here because a late row is still a row; its
#: lateness is reported by :class:`FreshnessState`, not by absence.
PRESENCE_STATES: frozenset[MissingnessState] = frozenset(
    {
        MissingnessState.OBSERVED,
        MissingnessState.VALID_ZERO,
        MissingnessState.LATE,
    }
)

#: States that assert the window has NO usable evidence.  The complement of
#: :data:`PRESENCE_STATES`.
MISSINGNESS_ABSENCE_STATES: frozenset[MissingnessState] = frozenset(
    set(MissingnessState) - PRESENCE_STATES
)

#: The six distinctions F7 and acceptance gate G2 require to stay separate.
#: Exported as data so a test can assert the partition instead of restating it.
F7_MISSINGNESS_DISTINCTIONS: frozenset[MissingnessState] = frozenset(
    {
        MissingnessState.VALID_ZERO,
        MissingnessState.PROVIDER_EMPTY_CONFIRMED,
        MissingnessState.GAP_DETECTED,
        MissingnessState.UNSUPPORTED,
        MissingnessState.HISTORY_UNAVAILABLE,
        MissingnessState.NOT_EXPECTED,
    }
)

#: Composition with the accepted upstream ``MissingReason`` (F7 / G2).
#:
#: The value is the set of upstream *fetch-level* causes a Bloc 6 state may be
#: explained by; an EMPTY set means the state asserts presence (or, for
#: ``UNKNOWN``, that no cause is claimed).  ``VALID_ZERO`` is absent from every
#: value by construction, which is exactly the law: a valid zero is never a
#: missing-data reason, and no upstream member may be relabelled into one.
MISSINGNESS_UPSTREAM_CAUSES: Mapping[MissingnessState, frozenset[MissingReason]] = (
    MappingProxyType(
        {
            MissingnessState.OBSERVED: frozenset(),
            MissingnessState.VALID_ZERO: frozenset(),
            MissingnessState.LATE: frozenset({MissingReason.PROVIDER_GAP}),
            MissingnessState.PROVIDER_EMPTY_CONFIRMED: frozenset(
                {MissingReason.PROVIDER_GAP}
            ),
            MissingnessState.GAP_DETECTED: frozenset({MissingReason.PROVIDER_GAP}),
            MissingnessState.HISTORY_UNAVAILABLE: frozenset(
                {MissingReason.OUTSIDE_PROVIDER_HISTORY}
            ),
            MissingnessState.NOT_EXPECTED: frozenset(
                {
                    MissingReason.NOT_LISTED,
                    MissingReason.OUTSIDE_PROVIDER_HISTORY,
                }
            ),
            MissingnessState.UNSUPPORTED: frozenset({MissingReason.NOT_SUPPORTED}),
            MissingnessState.ACCESS_BLOCKED: frozenset(
                {
                    MissingReason.AUTH_BLOCKED,
                    MissingReason.GEO_BLOCKED,
                    MissingReason.RATE_LIMITED,
                    MissingReason.ENDPOINT_UNAVAILABLE,
                }
            ),
            MissingnessState.INTEGRITY_BLOCKED: frozenset(
                {MissingReason.PARSE_FAILED}
            ),
            MissingnessState.SEMANTIC_BLOCKED: frozenset(
                {MissingReason.SEMANTIC_UNRESOLVED}
            ),
            MissingnessState.REVISION_BLOCKED: frozenset({MissingReason.DATA_BLOCKED}),
            MissingnessState.UNKNOWN: frozenset(),
        }
    )
)


#: Composition in the other direction: the T1 missingness cause of a canonical
#: row (``normalization.enums.MissingnessReason``) mapped onto Bloc 6's
#: expected-window taxonomy.
#:
#: The three canonical-row blocking states are coarse by design.  Identity, time
#: and conversion failures all invalidate the row AS EVIDENCE (integrity), while a
#: denied semantic or a unit conversion block is a semantic failure.  Nothing is
#: mapped to ``VALID_ZERO`` or ``NOT_EXPECTED``: a blocked T1 row is never a
#: lifecycle statement and never a measured zero.
MISSINGNESS_FROM_T1_CAUSE: Mapping[str, MissingnessState] = MappingProxyType(
    {
        "NOT_REPORTED": MissingnessState.UNKNOWN,
        "NOT_SUPPORTED": MissingnessState.UNSUPPORTED,
        "NOT_YET_LISTED": MissingnessState.NOT_EXPECTED,
        "DELISTED": MissingnessState.NOT_EXPECTED,
        "HISTORY_UNAVAILABLE": MissingnessState.HISTORY_UNAVAILABLE,
        "PROVIDER_EMPTY": MissingnessState.PROVIDER_EMPTY_CONFIRMED,
        "ACCESS_BLOCKED": MissingnessState.ACCESS_BLOCKED,
        "SOURCE_GAP": MissingnessState.GAP_DETECTED,
        "IDENTITY_BLOCKED": MissingnessState.INTEGRITY_BLOCKED,
        "TIME_BLOCKED": MissingnessState.INTEGRITY_BLOCKED,
        "SEMANTICS_BLOCKED": MissingnessState.SEMANTIC_BLOCKED,
        "CONVERSION_BLOCKED": MissingnessState.SEMANTIC_BLOCKED,
        "QUARANTINED": MissingnessState.INTEGRITY_BLOCKED,
    }
)


class FreshnessState(_StrEnum):
    """Freshness of one observation against its expectation (``bloc_06/03`` §4).

    ``NOT_EXPECTED`` is a lifecycle answer, not a staleness answer, and is never
    collapsed into a gap.  ``UNKNOWN_CADENCE`` exists so an absent expectation
    model cannot be turned into a completeness percentage (``bloc_06/04`` §9).
    """

    FRESH = "FRESH"
    LATE_WITHIN_TOLERANCE = "LATE_WITHIN_TOLERANCE"
    STALE = "STALE"
    UNKNOWN_CADENCE = "UNKNOWN_CADENCE"
    NOT_EXPECTED = "NOT_EXPECTED"


class ExpectationState(_StrEnum):
    """Whether a window was expected at all (``bloc_06/03`` §3/§4).

    No gap may be declared without an expectation model, so "not expected" has
    to be a first-class answer rather than the absence of one.
    """

    EXPECTED = "EXPECTED"
    NOT_EXPECTED_PRE_LISTING = "NOT_EXPECTED_PRE_LISTING"
    NOT_EXPECTED_POST_DELISTING = "NOT_EXPECTED_POST_DELISTING"
    NOT_EXPECTED_UNSUPPORTED = "NOT_EXPECTED_UNSUPPORTED"
    UNKNOWN_CADENCE = "UNKNOWN_CADENCE"


class EmptySemantics(_StrEnum):
    """What an empty provider response MEANS for this endpoint (``bloc_06/03`` §5).

    ``MEASURED_ZERO_SUPPORTED`` is the only value that can ever produce
    ``VALID_ZERO``; it is a provider-specific semantic claim, so a synthetic
    fixture declares it explicitly instead of inferring it.
    """

    MEASURED_ZERO_SUPPORTED = "MEASURED_ZERO_SUPPORTED"
    EMPTY_CONFIRMED_SUPPORTED = "EMPTY_CONFIRMED_SUPPORTED"
    NO_EMPTY_SIGNAL = "NO_EMPTY_SIGNAL"


class GapLayer(_StrEnum):
    """Five-layer gap taxonomy (``bloc_06/03`` §6, F8).

    G0 transport, G1 source interval, G2 projection, G3 T1 normalization,
    G4 canonical sensor coverage.  A gap record always names its layer, because
    "we have no data" and "we have data we could not normalize" are different
    failures with different repairs.
    """

    G0_TRANSPORT = "G0_TRANSPORT"
    G1_SOURCE_INTERVAL = "G1_SOURCE_INTERVAL"
    G2_PROJECTION = "G2_PROJECTION"
    G3_T1_NORMALIZATION = "G3_T1_NORMALIZATION"
    G4_CANONICAL_COVERAGE = "G4_CANONICAL_COVERAGE"


# ---------------------------------------------------------------------------
# Independence, redundancy, comparability
# ---------------------------------------------------------------------------


class ProviderType(_StrEnum):
    """Source provenance shapes (``bloc_06/02`` §2).

    A local reconstruction from Binance public trades is still Binance-origin
    evidence, which is why ``LOCAL_RECONSTRUCTION`` is a provenance type and not
    an independence claim.
    """

    FIRST_PARTY_EXCHANGE = "FIRST_PARTY_EXCHANGE"
    FIRST_PARTY_PROTOCOL = "FIRST_PARTY_PROTOCOL"
    THIRD_PARTY_AGGREGATOR = "THIRD_PARTY_AGGREGATOR"
    COMMUNITY_ARCHIVE = "COMMUNITY_ARCHIVE"
    MIRROR = "MIRROR"
    LOCAL_RECONSTRUCTION = "LOCAL_RECONSTRUCTION"
    DERIVED_PROVIDER_ANALYTIC = "DERIVED_PROVIDER_ANALYTIC"


class IndependenceClass(_StrEnum):
    """Pairwise or group independence relation (``bloc_06/02`` §3).

    Only ``INDEPENDENT_VENUES`` contributes a full independent redundancy unit.
    ``PARTIALLY_DEPENDENT`` may corroborate but never satisfies a strict
    independent quorum on its own.
    """

    INDEPENDENT_VENUES = "INDEPENDENT_VENUES"
    SAME_VENUE_DIFFERENT_FEED = "SAME_VENUE_DIFFERENT_FEED"
    SAME_SOURCE_DIFFERENT_RETRIEVAL = "SAME_SOURCE_DIFFERENT_RETRIEVAL"
    AGGREGATOR_DEPENDENT = "AGGREGATOR_DEPENDENT"
    MIRROR_DEPENDENT = "MIRROR_DEPENDENT"
    SHARED_UPSTREAM_UNKNOWN = "SHARED_UPSTREAM_UNKNOWN"
    PARTIALLY_DEPENDENT = "PARTIALLY_DEPENDENT"
    UNKNOWN = "UNKNOWN"


class IndependenceConfidence(_StrEnum):
    """How well the dependency edge is evidenced (``bloc_06/02`` §14).

    ``UNKNOWN`` is the conservative default and does not increase strict
    independent quorum (F5).
    """

    VERIFIED = "VERIFIED"
    HIGH_CONFIDENCE = "HIGH_CONFIDENCE"
    PARTIAL = "PARTIAL"
    UNKNOWN = "UNKNOWN"


class RedundancyClass(_StrEnum):
    """Canonical redundancy vocabulary (``bloc_06/02`` §9, ``07`` §4).

    ``RX_DEPENDENCY_AMBIGUOUS`` is separate from ``R1``/``R0`` on purpose: an
    ambiguous graph is not evidence of one source, it is evidence that the
    independence claim cannot be made.
    """

    R0_NONE = "R0_NONE"
    R1_SINGLE_INDEPENDENT = "R1_SINGLE_INDEPENDENT"
    R2_TWO_INDEPENDENT = "R2_TWO_INDEPENDENT"
    R3_THREE_PLUS_INDEPENDENT = "R3_THREE_PLUS_INDEPENDENT"
    RX_DEPENDENCY_AMBIGUOUS = "RX_DEPENDENCY_AMBIGUOUS"


class ComparabilityUse(_StrEnum):
    """What a caller wants to do with a source set (``bloc_06/02`` §5).

    The classes are the accepted Bloc 1 ``SemanticEquivalence`` values; the USE
    is what Bloc 6 adds, because the same pair of sources can be comparable
    without being summable (§16, F20).
    """

    STRICT_NUMERIC_COMPARISON = "STRICT_NUMERIC_COMPARISON"
    DIRECTIONAL_CORROBORATION = "DIRECTIONAL_CORROBORATION"
    CROSS_VENUE_COMPOSITE = "CROSS_VENUE_COMPOSITE"
    NUMERIC_SUMMATION = "NUMERIC_SUMMATION"
    NO_COMPARISON = "NO_COMPARISON"


class ScopeClaim(_StrEnum):
    """Venue-local versus market-wide claims (``bloc_06/02`` §13, F16)."""

    VENUE_LOCAL_VALID = "VENUE_LOCAL_VALID"
    CROSS_VENUE_VALID = "CROSS_VENUE_VALID"
    MARKET_WIDE_PROXY = "MARKET_WIDE_PROXY"


class MeasurementOrigin(_StrEnum):
    """Provider analytic versus local reconstruction (``bloc_06/05`` §8).

    Kept distinct because a provider CVD and a locally reconstructed CVD are
    only comparable after aggressor convention, notional basis and interval
    semantics are verified.
    """

    PROVIDER_ANALYTIC = "PROVIDER_ANALYTIC"
    LOCAL_RECONSTRUCTION = "LOCAL_RECONSTRUCTION"
    RAW_MEASURE = "RAW_MEASURE"


# ---------------------------------------------------------------------------
# Disagreement, reconciliation, T2 boundary
# ---------------------------------------------------------------------------


class DisagreementClass(_StrEnum):
    """Frozen disagreement classes (``bloc_06/03`` §9, ``07`` §5).

    ``HIGH_ECONOMIC_HETEROGENEITY`` and ``SUSPECT_DATA_DIVERGENCE`` are the two
    answers that must never be conflated: the first is market structure, the
    second is a data problem (F12, G7).
    """

    LOW_EXPECTED = "LOW_EXPECTED"
    MODERATE_EXPECTED = "MODERATE_EXPECTED"
    HIGH_ECONOMIC_HETEROGENEITY = "HIGH_ECONOMIC_HETEROGENEITY"
    SUSPECT_DATA_DIVERGENCE = "SUSPECT_DATA_DIVERGENCE"
    SEMANTIC_MISMATCH = "SEMANTIC_MISMATCH"
    INSUFFICIENT_COMPARABLE_SOURCES = "INSUFFICIENT_COMPARABLE_SOURCES"


class OutlierDisposition(_StrEnum):
    """Outlier handling vocabulary (``bloc_06/03`` §11, ``07`` §5).

    Peer disagreement alone can never produce ``DATA_OUTLIER_QUARANTINE``;
    a diagnostic must fire first.
    """

    ECONOMIC_OUTLIER_KEEP = "ECONOMIC_OUTLIER_KEEP"
    DATA_OUTLIER_QUARANTINE = "DATA_OUTLIER_QUARANTINE"
    UNKNOWN_REVIEW_REQUIRED = "UNKNOWN_REVIEW_REQUIRED"


class ReconciliationState(_StrEnum):
    """Frozen reconciliation states (``bloc_06/05`` §4, ``07`` §6)."""

    ALIGNED = "ALIGNED"
    ALIGNED_WITH_ECONOMIC_DISPERSION = "ALIGNED_WITH_ECONOMIC_DISPERSION"
    PARTIALLY_ALIGNED = "PARTIALLY_ALIGNED"
    CORROBORATION_ONLY = "CORROBORATION_ONLY"
    DEPENDENCY_AMBIGUOUS = "DEPENDENCY_AMBIGUOUS"
    SEMANTIC_MISMATCH = "SEMANTIC_MISMATCH"
    UNIT_MISMATCH = "UNIT_MISMATCH"
    TIME_ALIGNMENT_FAILED = "TIME_ALIGNMENT_FAILED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    DATA_QUALITY_CONFLICT = "DATA_QUALITY_CONFLICT"


class AlignmentState(_StrEnum):
    """Alignment verdict for one reconciliation axis (``bloc_06/05`` §5–§7)."""

    ALIGNED = "ALIGNED"
    PARTIALLY_ALIGNED = "PARTIALLY_ALIGNED"
    FAILED = "FAILED"


class T2Operation(_StrEnum):
    """Operations a T2 consumer may perform (``bloc_06/05`` §15, F19).

    Bloc 6 emits eligibility for these; it never computes any of them (F3, G11).
    """

    VENUE_LOCAL_FEATURES = "VENUE_LOCAL_FEATURES"
    CROSS_VENUE_BREADTH = "CROSS_VENUE_BREADTH"
    CROSS_VENUE_CONSENSUS = "CROSS_VENUE_CONSENSUS"
    CROSS_VENUE_DISPERSION = "CROSS_VENUE_DISPERSION"
    NOTIONAL_SUM = "NOTIONAL_SUM"
    WEIGHTED_AGGREGATION = "WEIGHTED_AGGREGATION"
    CORROBORATION_ONLY = "CORROBORATION_ONLY"


#: Which semantic class may support which comparability use (``bloc_06/02`` §5).
#:
#: Read as "minimum class set": a class not listed cannot support that use.
#: `NUMERIC_SUMMATION` is never wider than `STRICT_NUMERIC_COMPARISON`, which is
#: the F20 law that sum eligibility is at least as strict as comparison.
COMPARABILITY_USE_REQUIREMENTS: Mapping[ComparabilityUse, frozenset[str]] = (
    MappingProxyType(
        {
            ComparabilityUse.STRICT_NUMERIC_COMPARISON: frozenset(
                {"EXACT_EQUIVALENT", "NORMALIZABLE_COMPARABLE"}
            ),
            ComparabilityUse.CROSS_VENUE_COMPOSITE: frozenset(
                {"EXACT_EQUIVALENT", "NORMALIZABLE_COMPARABLE"}
            ),
            ComparabilityUse.NUMERIC_SUMMATION: frozenset(
                {"EXACT_EQUIVALENT"}
            ),
            ComparabilityUse.DIRECTIONAL_CORROBORATION: frozenset(
                {
                    "EXACT_EQUIVALENT",
                    "NORMALIZABLE_COMPARABLE",
                    "CORROBORATION_ONLY",
                }
            ),
            ComparabilityUse.NO_COMPARISON: frozenset(),
        }
    )
)


# ---------------------------------------------------------------------------
# Quality vector, hard gates, operating modes
# ---------------------------------------------------------------------------


class QualityDimension(_StrEnum):
    """Twelve frozen quality coordinates (``bloc_06/04`` §2, F13).

    Declaration order is canonical: a quality vector serialises in this order so
    two equal assessments produce identical bytes.
    """

    ACCESS = "ACCESS"
    INTEGRITY = "INTEGRITY"
    FRESHNESS = "FRESHNESS"
    COMPLETENESS = "COMPLETENESS"
    PIT_VALIDITY = "PIT_VALIDITY"
    IDENTITY_CONFIDENCE = "IDENTITY_CONFIDENCE"
    SEMANTIC_CONFIDENCE = "SEMANTIC_CONFIDENCE"
    INDEPENDENCE = "INDEPENDENCE"
    REDUNDANCY = "REDUNDANCY"
    AGREEMENT = "AGREEMENT"
    COVERAGE = "COVERAGE"
    REPRODUCIBILITY = "REPRODUCIBILITY"


#: Canonical dimension order as a tuple, for deterministic iteration.
QUALITY_DIMENSIONS: tuple[QualityDimension, ...] = tuple(QualityDimension)


class HardGate(_StrEnum):
    """Non-compensatory hard gates (``bloc_06/04`` §4, F13).

    These six cannot be averaged into a pass: a perfect freshness score next to
    ``SEMANTIC_CONFIDENCE = incompatible`` is still unusable (G9).
    """

    ACCESS = "ACCESS"
    INTEGRITY = "INTEGRITY"
    PIT_VALIDITY = "PIT_VALIDITY"
    IDENTITY_CONFIDENCE = "IDENTITY_CONFIDENCE"
    SEMANTIC_CONFIDENCE = "SEMANTIC_CONFIDENCE"
    REVISION_STATE = "REVISION_STATE"


#: Canonical gate order (``bloc_06/04`` §4 declaration order).
HARD_GATES: tuple[HardGate, ...] = tuple(HardGate)


class HardGateState(_StrEnum):
    """Outcome of one hard gate.

    ``NOT_EVALUATED`` is not a pass and not a fail: it records that the input
    needed to decide was never determined, which cannot support ``FULL``.
    """

    PASS = "PASS"
    FAIL = "FAIL"
    NOT_EVALUATED = "NOT_EVALUATED"


class QualityStatus(_StrEnum):
    """Quality status hierarchy after the hard gates (``bloc_06/04`` §5)."""

    HIGH = "HIGH"
    GOOD = "GOOD"
    FAIR = "FAIR"
    LOW = "LOW"
    UNUSABLE = "UNUSABLE"


class OperatingMode(_StrEnum):
    """Five explicit operating modes (``bloc_06/01`` §6, F14, G8)."""

    FULL = "FULL"
    DEGRADED_REDUNDANT = "DEGRADED_REDUNDANT"
    DEGRADED_PARTIAL = "DEGRADED_PARTIAL"
    RESEARCH_ONLY = "RESEARCH_ONLY"
    DATA_BLOCKED = "DATA_BLOCKED"


#: Mode lattice rank: a downstream object may hold or LOWER this value, never
#: raise it (``bloc_06/04`` §16, F14).  ``FULL`` is the only maximum.
OPERATING_MODE_RANK: Mapping[OperatingMode, int] = MappingProxyType(
    {
        OperatingMode.DATA_BLOCKED: 0,
        OperatingMode.RESEARCH_ONLY: 1,
        OperatingMode.DEGRADED_PARTIAL: 2,
        OperatingMode.DEGRADED_REDUNDANT: 3,
        OperatingMode.FULL: 4,
    }
)


class UniverseTier(_StrEnum):
    """Universe tiers as frozen in the provider/priority registries."""

    U0 = "U0"
    U1 = "U1"
    U2 = "U2"


class HistoricalLive(_StrEnum):
    """The ``historical_vs_live`` policy axis (``bloc_06/02`` §7, F24)."""

    HISTORICAL = "HISTORICAL"
    LIVE = "LIVE"


class UseCase(_StrEnum):
    """Continuation policy keys (``bloc_06/02`` §7 and ``bloc_06/04`` §7).

    The two frozen documents list five each and differ by two members
    (``DESCRIPTIVE_RESEARCH``/``CORROBORATION_ONLY`` versus
    ``EXPLORATORY_RESEARCH``/``CROSSCHECK``).  Both lists are frozen, so the
    union is implemented: dropping either pair would silently remove a use case
    a frozen document requires.
    """

    STRICT_HISTORICAL_REPLAY = "STRICT_HISTORICAL_REPLAY"
    CANONICAL_RESEARCH_PANEL = "CANONICAL_RESEARCH_PANEL"
    SHADOW_LIVE_RUNTIME = "SHADOW_LIVE_RUNTIME"
    DESCRIPTIVE_RESEARCH = "DESCRIPTIVE_RESEARCH"
    EXPLORATORY_RESEARCH = "EXPLORATORY_RESEARCH"
    CORROBORATION_ONLY = "CORROBORATION_ONLY"
    CROSSCHECK = "CROSSCHECK"


# ---------------------------------------------------------------------------
# Routing, recovery, quarantine, access
# ---------------------------------------------------------------------------


class RouteRole(_StrEnum):
    """Why a source sits in a selected source set (``bloc_06/03`` §12).

    ``SPECIALIST`` is how a source such as Deribit liquidation-tagged trades
    stays valuable without being counted as a numerically equivalent broad
    total (F17).
    """

    PREFERRED = "PREFERRED"
    FALLBACK = "FALLBACK"
    SPECIALIST = "SPECIALIST"


class RecoveryStatus(_StrEnum):
    """Anti-flap recovery states (``bloc_06/03`` §17, F23)."""

    FAILED = "FAILED"
    RECOVERING = "RECOVERING"
    HEALTHY = "HEALTHY"


class QuarantineCause(_StrEnum):
    """Frozen quarantine causes (``bloc_06/05`` §13).

    Quarantine is scoped: a Kraken OI parser error never quarantines Kraken
    funding or liquidations (F21).
    """

    PARSER_ERROR = "PARSER_ERROR"
    UNIT_ERROR = "UNIT_ERROR"
    SCHEMA_DRIFT = "SCHEMA_DRIFT"
    SEMANTIC_DRIFT = "SEMANTIC_DRIFT"
    INTEGRITY_FAILURE = "INTEGRITY_FAILURE"
    IMPOSSIBLE_VALUE = "IMPOSSIBLE_VALUE"
    TIME_ALIGNMENT_BUG = "TIME_ALIGNMENT_BUG"
    REVISION_CONFLICT = "REVISION_CONFLICT"


class FreeOnlyState(_StrEnum):
    """Result of the free-only access gate for one source.

    ``UNVERIFIED`` fails closed exactly like ``FAIL`` for any required-runtime
    claim, but stays distinguishable so an operator can see what is missing.
    """

    PASS = "PASS"
    FAIL = "FAIL"
    UNVERIFIED = "UNVERIFIED"


class ExclusionReason(_StrEnum):
    """Why a source was excluded from a quorum/route set (``bloc_06/02`` §11).

    Exclusion is never deletion: the source stays visible with its reason.
    """

    ACCESS_DISALLOWED = "ACCESS_DISALLOWED"
    FRESHNESS_FAILED = "FRESHNESS_FAILED"
    INTEGRITY_FAILED = "INTEGRITY_FAILED"
    SCHEMA_DRIFT = "SCHEMA_DRIFT"
    SEMANTIC_INSUFFICIENT = "SEMANTIC_INSUFFICIENT"
    UNIT_MISMATCH = "UNIT_MISMATCH"
    TIME_ALIGNMENT_FAILED = "TIME_ALIGNMENT_FAILED"
    INSTRUMENT_UNRESOLVED = "INSTRUMENT_UNRESOLVED"
    REVISION_AMBIGUOUS = "REVISION_AMBIGUOUS"
    HISTORY_UNAVAILABLE = "HISTORY_UNAVAILABLE"
    UPSTREAM_DUPLICATE = "UPSTREAM_DUPLICATE"
    EVIDENCE_FLOOR = "EVIDENCE_FLOOR"
    QUARANTINED = "QUARANTINED"
    PIT_UNAVAILABLE = "PIT_UNAVAILABLE"


class DecisionReason(_StrEnum):
    """Typed decision reasons carried by every quality decision (F22, G12).

    A decision without reasons is unauditable, so the reason vocabulary is
    frozen here rather than being free text at each call site.
    """

    EXPECTED_OBSERVATION_PRESENT = "EXPECTED_OBSERVATION_PRESENT"
    EXPECTED_EVIDENCE_ABSENT = "EXPECTED_EVIDENCE_ABSENT"
    VALID_ZERO_CONFIRMED = "VALID_ZERO_CONFIRMED"
    PROVIDER_EMPTY_CONFIRMED = "PROVIDER_EMPTY_CONFIRMED"
    EXPECTATION_NOT_APPLICABLE = "EXPECTATION_NOT_APPLICABLE"
    PRE_LISTING = "PRE_LISTING"
    POST_DELISTING = "POST_DELISTING"
    SENSOR_UNSUPPORTED = "SENSOR_UNSUPPORTED"
    CADENCE_UNKNOWN = "CADENCE_UNKNOWN"
    HISTORY_UNAVAILABLE = "HISTORY_UNAVAILABLE"
    ACCESS_DISALLOWED = "ACCESS_DISALLOWED"
    FREE_ONLY_UNVERIFIED = "FREE_ONLY_UNVERIFIED"
    FRESHNESS_STALE = "FRESHNESS_STALE"
    FRESHNESS_LATE = "FRESHNESS_LATE"
    INTEGRITY_FAILED = "INTEGRITY_FAILED"
    SCHEMA_DRIFT = "SCHEMA_DRIFT"
    SEMANTIC_INCOMPATIBLE = "SEMANTIC_INCOMPATIBLE"
    SEMANTIC_REVIEW_REQUIRED = "SEMANTIC_REVIEW_REQUIRED"
    IDENTITY_UNRESOLVED = "IDENTITY_UNRESOLVED"
    REVISION_AMBIGUOUS = "REVISION_AMBIGUOUS"
    UNIT_MISMATCH = "UNIT_MISMATCH"
    DEPENDENCY_AMBIGUOUS = "DEPENDENCY_AMBIGUOUS"
    UPSTREAM_DUPLICATE = "UPSTREAM_DUPLICATE"
    QUORUM_MET = "QUORUM_MET"
    QUORUM_NOT_MET = "QUORUM_NOT_MET"
    ELIGIBLE_QUORUM_NOT_MET = "ELIGIBLE_QUORUM_NOT_MET"
    INDEPENDENT_QUORUM_NOT_MET = "INDEPENDENT_QUORUM_NOT_MET"
    FIRST_PARTY_QUORUM_NOT_MET = "FIRST_PARTY_QUORUM_NOT_MET"
    HIGH_ECONOMIC_HETEROGENEITY = "HIGH_ECONOMIC_HETEROGENEITY"
    SUSPECT_DATA_DIVERGENCE = "SUSPECT_DATA_DIVERGENCE"
    INSUFFICIENT_COMPARABLE_SOURCES = "INSUFFICIENT_COMPARABLE_SOURCES"
    QUARANTINED = "QUARANTINED"
    QUARANTINE_RELEASED = "QUARANTINE_RELEASED"
    IMPOSSIBLE_VALUE = "IMPOSSIBLE_VALUE"
    PARSER_ERROR = "PARSER_ERROR"
    TIME_ALIGNMENT_FAILED = "TIME_ALIGNMENT_FAILED"
    ECONOMIC_DISPERSION = "ECONOMIC_DISPERSION"
    HARD_GATE_FAILED = "HARD_GATE_FAILED"
    HARD_GATE_NOT_EVALUATED = "HARD_GATE_NOT_EVALUATED"
    MODE_INHERITED = "MODE_INHERITED"
    MODE_UPGRADE_REFUSED = "MODE_UPGRADE_REFUSED"
    GRANULARITY_DOWNGRADE_USED = "GRANULARITY_DOWNGRADE_USED"
    GRANULARITY_REQUIREMENT_UNMET = "GRANULARITY_REQUIREMENT_UNMET"
    INSTRUMENT_SCOPE_MISMATCH = "INSTRUMENT_SCOPE_MISMATCH"
    FAILOVER_CONTINUATION_ALLOWED = "FAILOVER_CONTINUATION_ALLOWED"
    FAILOVER_BLOCKED = "FAILOVER_BLOCKED"
    COVERAGE_INCOMPLETE = "COVERAGE_INCOMPLETE"
    PARTIAL_COVERAGE = "PARTIAL_COVERAGE"
    RECOVERY_CONFIRMED = "RECOVERY_CONFIRMED"
    RECOVERY_PENDING = "RECOVERY_PENDING"
    RECOVERY_FLAP_SUPPRESSED = "RECOVERY_FLAP_SUPPRESSED"
    T1_GENERATION_VERIFIED = "T1_GENERATION_VERIFIED"
    T1_GENERATION_UNVERIFIED = "T1_GENERATION_UNVERIFIED"
    #: One independent source supports research, never a comparative claim
    #: (B6 I07-04): a source-count law, not a failed gate.
    R1_SINGLE_SOURCE_RESEARCH_ONLY = "R1_SINGLE_SOURCE_RESEARCH_ONLY"
    #: A row's lineage is not verified, so a strict historical claim cannot rest
    #: on it (B6 I16).
    LINEAGE_NOT_VERIFIED = "LINEAGE_NOT_VERIFIED"
    #: The provider feeding this sensor is unavailable as of the assessment
    #: instant (B6 I04-03).
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    #: Configured redundancy is present and unused: availability, not
    #: degradation (B6 I13-08).
    STANDBY_REDUNDANCY_AVAILABLE = "STANDBY_REDUNDANCY_AVAILABLE"
    REPLAY_NOT_ELIGIBLE = "REPLAY_NOT_ELIGIBLE"
    PROVIDER_WIDE_OUTAGE = "PROVIDER_WIDE_OUTAGE"
    SPECIALIST_CORROBORATION_ONLY = "SPECIALIST_CORROBORATION_ONLY"
    SUM_NOT_ELIGIBLE = "SUM_NOT_ELIGIBLE"
    COMPARISON_ELIGIBLE = "COMPARISON_ELIGIBLE"
    POOLING_NOT_ELIGIBLE = "POOLING_NOT_ELIGIBLE"
    DENOMINATOR_EXCLUDED = "DENOMINATOR_EXCLUDED"
    POLICY_VERSION_CHANGED = "POLICY_VERSION_CHANGED"


#: Which frozen document defines each reason group.  Kept as data so the
#: evidence note can cite the vocabulary without re-deriving it, and so a test
#: can prove the mapping is exhaustive.
DECISION_REASON_DOCUMENT: Mapping[str, str] = MappingProxyType(
    {
        "missingness": "bloc_06/03 §5-§7",
        "independence": "bloc_06/02 §3-§14",
        "quorum": "bloc_06/02 §10-§12",
        "disagreement": "bloc_06/03 §8-§11",
        "reconciliation": "bloc_06/05 §4-§16",
        "quality": "bloc_06/04 §4-§5",
        "modes": "bloc_06/04 §6-§16",
        "routing": "bloc_06/03 §12-§18",
        "recovery": "bloc_06/03 §17-§18",
        "quarantine": "bloc_06/05 §13-§14",
        "versions": "bloc_06/04 §17 / F22",
    }
)
