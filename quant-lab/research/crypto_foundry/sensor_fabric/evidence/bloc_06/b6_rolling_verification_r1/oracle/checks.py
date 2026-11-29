"""Independent controls for Bloc 6 checkpoints I01-I08.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Each control asserts one frozen law against the oracle's own mechanisms using the
independently constructed fixtures.  These are MECHANISM controls: they show that
the frozen contract is executable and unambiguous.  They are NOT evidence that a
candidate implementation behaves the same way -- that is what
``verify_candidate.py`` is for, and it has nothing to run until an implementation
is published.
"""

from __future__ import annotations

from . import fixtures as fx
from . import health as hl
from . import mechanisms as mech
from .model import (
    Comparability,
    ContractError,
    DisagreementClass,
    FreshnessState,
    GapLayer,
    Missingness,
    OperatingMode,
    RedundancyClass,
    SensorFamily,
    UseCase,
    Versions,
    canonical_bytes,
    digest_of,
)
from .model import ScopeKey

CONTROLS: list[dict] = []


def control(check_id: str, checkpoint: str, claim: str, expected, observed, ok: bool, note: str = "") -> None:
    CONTROLS.append(
        {
            "check_id": check_id,
            "checkpoint": checkpoint,
            "claim": claim,
            "expected": expected,
            "observed": observed,
            "status": "PASS" if ok else "FAIL",
            "note": note,
        }
    )


def _raises(fn) -> str | None:
    try:
        fn()
    except ContractError as exc:  # expected refusal
        return str(exc)
    except Exception as exc:  # noqa: BLE001 - a wrong exception type is a finding
        return f"WRONG-EXCEPTION:{type(exc).__name__}:{exc}"
    return None


# ---------------------------------------------------------------------------
# I01 -- vocabulary, models, modes
# ---------------------------------------------------------------------------
def i01() -> None:
    counts = {
        "Missingness": len(Missingness),
        "FreshnessState": len(FreshnessState),
        "GapLayer": len(GapLayer),
        "Comparability": len(Comparability),
        "IndependenceClass": len(mech.IndependenceClass),
        "RedundancyClass": len(RedundancyClass),
        "DisagreementClass": len(DisagreementClass),
        "OperatingMode": len(OperatingMode),
    }
    expected = {
        "Missingness": 13,
        "FreshnessState": 5,
        "GapLayer": 5,
        "Comparability": 4,
        "IndependenceClass": 8,
        "RedundancyClass": 5,
        "DisagreementClass": 6,
        "OperatingMode": 5,
    }
    control(
        "I01-01",
        "SENSOR-B6-I01",
        "the frozen vocabularies are complete, not a subset chosen by the implementer",
        expected,
        counts,
        counts == expected,
        "counts come from the books: 13 missingness states, 5 layers G0-G4, 4 comparability classes, 5 modes",
    )

    refusal = _raises(lambda: ScopeKey(SensorFamily.FUNDING, "U0", "   ", "5m", "LIVE", UseCase.DESCRIPTIVE_RESEARCH))
    control(
        "I01-02",
        "SENSOR-B6-I01",
        "a decision object without its full scope key is unrepresentable",
        "ContractError naming the blank scope field",
        refusal,
        refusal is not None and "instrument_scope" in refusal,
    )

    refusal = _raises(lambda: mech.decisions_are_versioned(None, fx.scope()))
    control(
        "I01-03",
        "SENSOR-B6-I01",
        "no decision exists without policy/graph/registry/generation versions",
        "ContractError",
        refusal,
        refusal is not None and "versions" in refusal,
    )

    first = {"b": 2, "a": 1, "c": [3, {"z": 1, "y": 2}]}
    second = {"c": [3, {"y": 2, "z": 1}], "a": 1, "b": 2}
    control(
        "I01-04",
        "SENSOR-B6-I01",
        "equal content serialises to identical bytes regardless of insertion order",
        "identical canonical bytes and digest",
        {"equal_bytes": canonical_bytes(first) == canonical_bytes(second), "digest": digest_of(first)[:16]},
        canonical_bytes(first) == canonical_bytes(second) and digest_of(first) == digest_of(second),
    )

    outcomes = {}
    for semantics in ("UNKNOWN", "CONFIRMED_EMPTY", "CONFIRMED_MEASURED_ZERO"):
        exp = fx.expectation(family=SensorFamily.LIQUIDATIONS, cadence=300, empty_semantics=semantics)
        outcomes[semantics] = mech.classify_absence(
            exp, as_of=fx.T0, last_published_at=fx.T0 - 600, row_present=False
        )["state"].value
    control(
        "I01-05",
        "SENSOR-B6-I01",
        "VALID_ZERO is reachable only on declared measured-zero semantics, never defaulted",
        {"CONFIRMED_MEASURED_ZERO": "VALID_ZERO", "CONFIRMED_EMPTY": "PROVIDER_EMPTY_CONFIRMED", "UNKNOWN": "GAP_DETECTED"},
        outcomes,
        outcomes
        == {
            "CONFIRMED_MEASURED_ZERO": "VALID_ZERO",
            "CONFIRMED_EMPTY": "PROVIDER_EMPTY_CONFIRMED",
            "UNKNOWN": "GAP_DETECTED",
        },
        "the upstream Bloc 5 vocabulary has no VALID_ZERO member, so it cannot be faked by reusing a flag",
    )

    versions = Versions("policy-1", "graph-1", "registry-1", "gen-1")
    versioned = mech.decisions_are_versioned(versions, fx.scope())
    observed_versions = {
        name: getattr(versions, name)
        for name in (
            "policy_version",
            "dependency_graph_version",
            "registry_version",
            "generation_id",
        )
    }
    control(
        "I01-06",
        "SENSOR-B6-I01",
        "a fully versioned, fully scoped decision is constructible and carries both identities",
        "four versions plus the scope key present",
        {"versions": observed_versions, "scope_key": versioned["scope_digest"]},
        all(value for value in observed_versions.values()) and versioned["scope_digest"] is not None,
    )


# ---------------------------------------------------------------------------
# I02 -- expectation + freshness
# ---------------------------------------------------------------------------
def i02() -> None:
    trade = fx.trade_expectation()
    observed = {
        "at_+5s": mech.freshness(trade, as_of=fx.T0 + 5, last_published_at=fx.T0).value,
        "at_+10s": mech.freshness(trade, as_of=fx.T0 + 10, last_published_at=fx.T0).value,
        "at_+40s": mech.freshness(trade, as_of=fx.T0 + 40, last_published_at=fx.T0).value,
    }
    control(
        "I02-01",
        "SENSOR-B6-I02",
        "freshness is cadence-relative: fresh, then late within tolerance, then stale",
        {"at_+5s": "FRESH", "at_+10s": "LATE_WITHIN_TOLERANCE", "at_+40s": "STALE"},
        observed,
        observed == {"at_+5s": "FRESH", "at_+10s": "LATE_WITHIN_TOLERANCE", "at_+40s": "STALE"},
        "cadence 5s, allowed lateness 10s, publish delay 1s",
    )

    funding = fx.expectation(family=SensorFamily.FUNDING, cadence=28_800)
    observed = {
        "at_+7h": mech.freshness(funding, as_of=fx.T0 + 25_000, last_published_at=fx.T0).value,
        "at_+8.5h": mech.freshness(funding, as_of=fx.T0 + 30_600, last_published_at=fx.T0).value,
    }
    control(
        "I02-02",
        "SENSOR-B6-I02",
        "an 8-hour funding cadence is not judged by a trade threshold",
        {"at_+7h": "FRESH", "at_+8.5h": "STALE"},
        observed,
        observed == {"at_+7h": "FRESH", "at_+8.5h": "STALE"},
    )

    pre = fx.expectation(listing="PRE_LISTING")
    control(
        "I02-03",
        "SENSOR-B6-I02",
        "a pre-listing period is NOT_EXPECTED, never MISSING",
        "NOT_EXPECTED",
        mech.freshness(pre, as_of=fx.T0, last_published_at=None).value,
        mech.freshness(pre, as_of=fx.T0, last_published_at=None) is FreshnessState.NOT_EXPECTED,
    )

    unknown = fx.expectation(cadence=None)
    control(
        "I02-04",
        "SENSOR-B6-I02",
        "no expectation model means UNKNOWN_CADENCE, not a guessed staleness verdict",
        "UNKNOWN_CADENCE",
        mech.freshness(unknown, as_of=fx.T0, last_published_at=fx.T0 - 1).value,
        mech.freshness(unknown, as_of=fx.T0, last_published_at=fx.T0 - 1) is FreshnessState.UNKNOWN_CADENCE,
    )

    archive = fx.archive_expectation()
    control(
        "I02-05",
        "SENSOR-B6-I02",
        "a monthly archive is not stale for being monthly",
        "FRESH at 20 days",
        mech.freshness(archive, as_of=fx.T0 + 20 * 86_400, last_published_at=fx.T0).value,
        mech.freshness(archive, as_of=fx.T0 + 20 * 86_400, last_published_at=fx.T0) is FreshnessState.FRESH,
    )


# ---------------------------------------------------------------------------
# I03 -- layered gaps
# ---------------------------------------------------------------------------
def i03() -> None:
    cases = fx.liquidation_intervals()
    measured = mech.classify_absence(
        cases["measured_zero"], as_of=fx.T0, last_published_at=fx.T0, row_present=False
    )
    control(
        "I03-01",
        "SENSOR-B6-I03",
        "a liquidation interval with a declared measured zero is VALID_ZERO, not a gap",
        {"state": "VALID_ZERO", "gap_layer": None},
        {"state": measured["state"].value, "gap_layer": measured["gap_layer"]},
        measured["state"] is Missingness.VALID_ZERO and measured["gap_layer"] is None,
        "no liquidation event is not no liquidation data",
    )

    empty = mech.classify_absence(
        cases["confirmed_empty"], as_of=fx.T0, last_published_at=fx.T0, row_present=False
    )
    control(
        "I03-02",
        "SENSOR-B6-I03",
        "a provider with confirmed empty semantics is PROVIDER_EMPTY_CONFIRMED, not GAP_DETECTED",
        "PROVIDER_EMPTY_CONFIRMED",
        empty["state"].value,
        empty["state"] is Missingness.PROVIDER_EMPTY_CONFIRMED,
    )

    silent = mech.classify_absence(
        cases["silent"], as_of=fx.T0, last_published_at=fx.T0 - 3_600, row_present=False
    )
    control(
        "I03-03",
        "SENSOR-B6-I03",
        "an absent interval with no empty semantics is a G1 source-interval gap",
        {"state": "GAP_DETECTED", "gap_layer": "G1_SOURCE_INTERVAL"},
        {"state": silent["state"].value, "gap_layer": silent["gap_layer"].value},
        silent["state"] is Missingness.GAP_DETECTED and silent["gap_layer"] is GapLayer.G1_SOURCE_INTERVAL,
    )

    transport = mech.classify_absence(
        cases["silent"], as_of=fx.T0, last_published_at=fx.T0, row_present=False, transport_ok=False
    )
    control(
        "I03-04",
        "SENSOR-B6-I03",
        "a missing fetch heartbeat is a G0 transport gap, and the layer is stated",
        {"state": "GAP_DETECTED", "gap_layer": "G0_TRANSPORT"},
        {"state": transport["state"].value, "gap_layer": transport["gap_layer"].value},
        transport["gap_layer"] is GapLayer.G0_TRANSPORT,
    )

    history = mech.classify_absence(
        cases["silent"], as_of=fx.T0, last_published_at=fx.T0, row_present=False, history_available=False
    )
    control(
        "I03-05",
        "SENSOR-B6-I03",
        "an as-of before the archive boundary is HISTORY_UNAVAILABLE, not a provider fault",
        "HISTORY_UNAVAILABLE",
        history["state"].value,
        history["state"] is Missingness.HISTORY_UNAVAILABLE,
    )

    refusals = {
        "ZERO_FILL": _raises(lambda: mech.heal("ZERO_FILL")),
        "FORWARD_FILL": _raises(lambda: mech.heal("FORWARD_FILL")),
        "INTERPOLATE": _raises(lambda: mech.heal("INTERPOLATE")),
        "RELABEL_VENUE": _raises(lambda: mech.heal("RELABEL_VENUE")),
        "BACKFILL_ARCHIVE": _raises(lambda: mech.heal("BACKFILL_ARCHIVE")),
    }
    control(
        "I03-06",
        "SENSOR-B6-I03",
        "healing refuses fabrication and accepts archive backfill",
        {"zero_fill": "refused", "forward_fill": "refused", "interpolate": "refused", "relabel": "refused", "backfill": "allowed"},
        {k.lower(): ("allowed" if v is None else "refused") for k, v in refusals.items()},
        all(refusals[k] is not None for k in ("ZERO_FILL", "FORWARD_FILL", "INTERPOLATE", "RELABEL_VENUE"))
        and refusals["BACKFILL_ARCHIVE"] is None,
    )


# ---------------------------------------------------------------------------
# I05 -- independence collapse
# ---------------------------------------------------------------------------
def i05() -> None:
    nodes = fx.three_raw_two_independent()
    result = mech.collapse(nodes)
    control(
        "I05-01",
        "SENSOR-B6-I05",
        "three raw sources over two venues collapse to two independent units",
        {"raw": 3, "independent": 2, "groups": [["SYNTH-ALPHA"], ["SYNTH-BETA"]]},
        {"raw": result["raw_source_count"], "independent": result["independent_source_count"], "groups": result["groups"]},
        result["independent_source_count"] == 2 and result["raw_source_count"] == 3,
        "the aggregator is an extra interface, not a third origin",
    )

    alpha, beta, gamma = nodes
    pairs = {
        "mirror": mech.independence_pair(*fx.mirror_pair()).value,
        "aggregator": mech.independence_pair(alpha, gamma).value,
        "venues": mech.independence_pair(alpha, beta).value,
        "same_venue": mech.independence_pair(*fx.two_venues_same_origin_name()).value,
    }
    control(
        "I05-02",
        "SENSOR-B6-I05",
        "pair relations are named, not inferred from provider names",
        {
            "mirror": "MIRROR_DEPENDENT",
            "aggregator": "AGGREGATOR_DEPENDENT",
            "venues": "INDEPENDENT_VENUES",
            "same_venue": "SAME_VENUE_DIFFERENT_FEED",
        },
        pairs,
        pairs
        == {
            "mirror": "MIRROR_DEPENDENT",
            "aggregator": "AGGREGATOR_DEPENDENT",
            "venues": "INDEPENDENT_VENUES",
            "same_venue": "SAME_VENUE_DIFFERENT_FEED",
        },
    )

    unknown = mech.collapse(fx.unknown_upstream())
    control(
        "I05-03",
        "SENSOR-B6-I05",
        "unknown upstream lineage is reported as ambiguity, not silently treated as independent",
        {"independent": 1, "ambiguous": True},
        {"independent": unknown["independent_source_count"], "ambiguous": unknown["ambiguous"]},
        unknown["independent_source_count"] == 1 and unknown["ambiguous"] is True,
    )

    mirror = mech.collapse(fx.mirror_pair())
    control(
        "I05-04",
        "SENSOR-B6-I05",
        "a mirror does not add an independent unit",
        {"raw": 2, "independent": 1},
        {"raw": mirror["raw_source_count"], "independent": mirror["independent_source_count"]},
        mirror["independent_source_count"] == 1,
    )

    same_venue = mech.collapse(fx.two_venues_same_origin_name())
    control(
        "I05-05",
        "SENSOR-B6-I05",
        "two feeds from one venue are one independent unit",
        {"raw": 2, "independent": 1},
        {"raw": same_venue["raw_source_count"], "independent": same_venue["independent_source_count"]},
        same_venue["independent_source_count"] == 1,
    )

    control(
        "I05-06",
        "SENSOR-B6-I05",
        "RX_DEPENDENCY_AMBIGUOUS is the class when lineage is ambiguous under a strict policy",
        {"strict": "RX_DEPENDENCY_AMBIGUOUS", "lenient": "R1_SINGLE_INDEPENDENT"},
        {
            "strict": mech.redundancy_class(1, ambiguous=True, strict=True).value,
            "lenient": mech.redundancy_class(1, ambiguous=True, strict=False).value,
        },
        mech.redundancy_class(1, ambiguous=True, strict=True) is RedundancyClass.RX_DEPENDENCY_AMBIGUOUS,
    )

    control(
        "I05-07",
        "SENSOR-B6-I05",
        "redundancy classes are assigned from the independent count, not the raw count",
        {"0": "R0_NONE", "1": "R1_SINGLE_INDEPENDENT", "2": "R2_TWO_INDEPENDENT", "3": "R3_THREE_PLUS_INDEPENDENT"},
        {str(n): mech.redundancy_class(n, ambiguous=False, strict=True).value for n in (0, 1, 2, 3)},
        mech.redundancy_class(2, ambiguous=False, strict=True) is RedundancyClass.R2_TWO_INDEPENDENT,
    )


# ---------------------------------------------------------------------------
# I06 -- comparability
# ---------------------------------------------------------------------------
def i06() -> None:
    matrix = {
        cls.value: {
            claim: mech.comparability_allows(cls, claim)
            for claim in ("STRICT_NUMERIC", "DIRECTIONAL_CORROBORATION", "CROSS_VENUE_COMPOSITE")
        }
        for cls in Comparability
    }
    expected = {
        "EXACT_EQUIVALENT": {"STRICT_NUMERIC": True, "DIRECTIONAL_CORROBORATION": True, "CROSS_VENUE_COMPOSITE": True},
        "NORMALIZABLE_COMPARABLE": {"STRICT_NUMERIC": True, "DIRECTIONAL_CORROBORATION": True, "CROSS_VENUE_COMPOSITE": True},
        "CORROBORATION_ONLY": {"STRICT_NUMERIC": False, "DIRECTIONAL_CORROBORATION": True, "CROSS_VENUE_COMPOSITE": False},
        "NOT_COMPARABLE": {"STRICT_NUMERIC": False, "DIRECTIONAL_CORROBORATION": False, "CROSS_VENUE_COMPOSITE": False},
    }
    control(
        "I06-01",
        "SENSOR-B6-I06",
        "the four comparability classes gate each of the three claims as the book states",
        expected,
        matrix,
        matrix == expected,
        "CORROBORATION_ONLY supports direction, never a number",
    )

    funding = {
        "unfrozen": mech.funding_comparability({1, 8}, interval_methodology_frozen=False).value,
        "frozen": mech.funding_comparability({1, 8}, interval_methodology_frozen=True).value,
        "same_interval": mech.funding_comparability({8}, interval_methodology_frozen=False).value,
    }
    control(
        "I06-02",
        "SENSOR-B6-I06",
        "funding rates at different intervals are comparable only with frozen interval semantics",
        {"unfrozen": "CORROBORATION_ONLY", "frozen": "NORMALIZABLE_COMPARABLE", "same_interval": "EXACT_EQUIVALENT"},
        funding,
        funding
        == {"unfrozen": "CORROBORATION_ONLY", "frozen": "NORMALIZABLE_COMPARABLE", "same_interval": "EXACT_EQUIVALENT"},
    )

    control(
        "I06-03",
        "SENSOR-B6-I06",
        "top-N depth and fixed-bps depth are not the same statistic",
        "NOT_COMPARABLE",
        mech.depth_comparability(*fx.depth_pair()).value,
        mech.depth_comparability(*fx.depth_pair()) is Comparability.NOT_COMPARABLE,
    )

    refusal = _raises(lambda: mech.comparability_allows(Comparability.EXACT_EQUIVALENT, "SCORE_IT"))
    control(
        "I06-04",
        "SENSOR-B6-I06",
        "comparability is a filter with named claims, not an open-ended score",
        "ContractError for an unknown claim",
        refusal,
        refusal is not None,
    )


# ---------------------------------------------------------------------------
# I07 -- quorum
# ---------------------------------------------------------------------------
def i07() -> None:
    nodes = {node.source_id: node for node in fx.three_raw_two_independent()}
    observations = [
        fx.observation("SYNTH-ALPHA", value=0.0001),
        fx.observation("SYNTH-BETA", value=0.000102),
        fx.observation("SYNTH-GAMMA-AGG", value=0.0000999, first_party=False),
    ]
    u0 = mech.quorum(mech.DEFAULT_POLICY, observations, nodes)
    control(
        "I07-01",
        "SENSOR-B6-I07",
        "U0 quorum is met by two independent first-party venues and reports FULL",
        {"quorum_met": True, "mode": "FULL", "independent": 2, "redundancy": "R2_TWO_INDEPENDENT"},
        {
            "quorum_met": u0["quorum_met"],
            "mode": u0["operating_mode"],
            "independent": u0["independent_source_count"],
            "redundancy": u0["redundancy_class"],
        },
        u0["quorum_met"] and u0["operating_mode"] == "FULL" and u0["independent_source_count"] == 2,
    )

    aggregator_only = {
        "SYNTH-ALPHA": nodes["SYNTH-ALPHA"],
        "SYNTH-GAMMA-AGG": nodes["SYNTH-GAMMA-AGG"],
    }
    short = mech.quorum(
        mech.DEFAULT_POLICY,
        [fx.observation("SYNTH-ALPHA"), fx.observation("SYNTH-GAMMA-AGG", first_party=False)],
        aggregator_only,
    )
    control(
        "I07-02",
        "SENSOR-B6-I07",
        "an aggregator cannot stand in for a second independent venue under U0",
        {"quorum_met": False, "mode": "DATA_BLOCKED"},
        {"quorum_met": short["quorum_met"], "mode": short["operating_mode"], "independent": short["independent_source_count"]},
        short["quorum_met"] is False and short["operating_mode"] == "DATA_BLOCKED",
    )

    reduced = mech.quorum(
        {**mech.DEFAULT_POLICY, "policy_id": "SYNTH-U1", "permits_reduced_quorum": True},
        [fx.observation("SYNTH-ALPHA")],
        {"SYNTH-ALPHA": nodes["SYNTH-ALPHA"]},
    )
    control(
        "I07-03",
        "SENSOR-B6-I07",
        "a reduced-quorum venue set is DEGRADED_PARTIAL, never FULL",
        {"quorum_met": False, "mode": "DEGRADED_PARTIAL"},
        {"quorum_met": reduced["quorum_met"], "mode": reduced["operating_mode"]},
        reduced["quorum_met"] is False and reduced["operating_mode"] == "DEGRADED_PARTIAL",
    )

    u2 = mech.quorum(
        mech.U2_POLICY, [fx.observation("SYNTH-ALPHA")], {"SYNTH-ALPHA": nodes["SYNTH-ALPHA"]}
    )
    label = mech.research_only_label(mech.U2_POLICY, UseCase.DESCRIPTIVE_RESEARCH, 1)
    control(
        "I07-04",
        "SENSOR-B6-I07",
        "a U2 single-source descriptive claim stays RESEARCH_ONLY and explicitly labelled",
        {"mode": "RESEARCH_ONLY", "label": "R1_SINGLE_SOURCE_RESEARCH_ONLY"},
        {"mode": u2["operating_mode"], "label": label},
        u2["operating_mode"] == "RESEARCH_ONLY" and label == "R1_SINGLE_SOURCE_RESEARCH_ONLY",
    )

    stale = mech.quorum(
        mech.DEFAULT_POLICY,
        observations,
        nodes,
        freshness_by_source={"SYNTH-BETA": FreshnessState.STALE},
    )
    control(
        "I07-05",
        "SENSOR-B6-I07",
        "a stale source is excluded from quorum but its evidence is not deleted",
        {"quorum_met": False, "excluded": ["SYNTH-BETA"], "reason": "FRESHNESS_FAILED"},
        {
            "quorum_met": stale["quorum_met"],
            "excluded": stale["excluded_sources"],
            "reasons": stale["exclusion_reasons"],
            "independent": stale["independent_source_count"],
        },
        stale["quorum_met"] is False
        and "SYNTH-BETA" in stale["excluded_sources"]
        and "FRESHNESS_FAILED" in stale["exclusion_reasons"]
        and stale["raw_source_count"] == 3,
    )

    refusal = _raises(lambda: mech.quorum({"policy_id": "INCOMPLETE"}, observations, nodes))
    control(
        "I07-06",
        "SENSOR-B6-I07",
        "a quorum policy that does not state its floors is refused, not defaulted",
        "ContractError naming the missing floors",
        refusal,
        refusal is not None and "minimum_independent_sources" in refusal,
    )

    transitions = {
        "upgrade_unpermitted": mech.transition_mode(
            OperatingMode.RESEARCH_ONLY, OperatingMode.FULL, downgrade_permitted=False
        ),
        "downgrade_unpermitted": mech.transition_mode(
            OperatingMode.FULL, OperatingMode.RESEARCH_ONLY, downgrade_permitted=False
        ),
        "downgrade_permitted": mech.transition_mode(
            OperatingMode.FULL, OperatingMode.RESEARCH_ONLY, downgrade_permitted=True
        ),
    }
    control(
        "I07-07",
        "SENSOR-B6-I07",
        "operating modes are inherited: neither an upgrade nor a downgrade happens silently",
        {
            "upgrade_unpermitted": ("RESEARCH_ONLY", True),
            "downgrade_unpermitted": ("FULL", True),
            "downgrade_permitted": ("RESEARCH_ONLY", False),
        },
        {
            key: (value["mode_after"], value["refused"])
            for key, value in transitions.items()
        },
        transitions["upgrade_unpermitted"]["refused"]
        and transitions["downgrade_unpermitted"]["refused"]
        and not transitions["downgrade_permitted"]["refused"],
    )


# ---------------------------------------------------------------------------
# I08 -- disagreement
# ---------------------------------------------------------------------------
def i08() -> None:
    economic = mech.disagreement(fx.funding_panel())
    control(
        "I08-01",
        "SENSOR-B6-I08",
        "high dispersion among comparable, integrity-passing venues is economic heterogeneity",
        {"class": "HIGH_ECONOMIC_HETEROGENEITY", "outlier_verdict": "ECONOMIC_OUTLIER_KEEP"},
        {
            "class": economic["disagreement_class"],
            "outlier_verdict": economic["outliers"][0]["verdict"] if economic["outliers"] else None,
            "dispersion": round(economic["normalized_dispersion"], 4) if economic["normalized_dispersion"] else None,
        },
        economic["disagreement_class"] == DisagreementClass.HIGH_ECONOMIC_HETEROGENEITY.value
        and economic["outliers"]
        and economic["outliers"][0]["verdict"] == "ECONOMIC_OUTLIER_KEEP",
        "an outlier is diagnostic, never auto-discarded",
    )

    unit = mech.disagreement(fx.unit_bug_panel())
    control(
        "I08-02",
        "SENSOR-B6-I08",
        "an order-of-magnitude break is suspect data divergence with a typed quarantine reason",
        {"class": "SUSPECT_DATA_DIVERGENCE", "verdict": "DATA_OUTLIER_QUARANTINE", "source": "SYNTH-EPSILON"},
        {
            "class": unit["disagreement_class"],
            "verdict": unit["outliers"][0]["verdict"] if unit["outliers"] else None,
            "source": unit["outliers"][0]["source_id"] if unit["outliers"] else None,
        },
        unit["disagreement_class"] == DisagreementClass.SUSPECT_DATA_DIVERGENCE.value
        and unit["outliers"][0]["verdict"] == "DATA_OUTLIER_QUARANTINE",
    )

    semantic = mech.disagreement(
        fx.funding_panel() + [fx.observation("SYNTH-ZETA", value=1.0, comparability=Comparability.NOT_COMPARABLE)]
    )
    control(
        "I08-03",
        "SENSOR-B6-I08",
        "a NOT_COMPARABLE source produces SEMANTIC_MISMATCH rather than being compared anyway",
        {"class": "SEMANTIC_MISMATCH", "all_sources_retained": 4},
        {"class": semantic["disagreement_class"], "all_sources_retained": len(semantic["all_sources"])},
        semantic["disagreement_class"] == DisagreementClass.SEMANTIC_MISMATCH.value
        and len(semantic["all_sources"]) == 4,
    )

    single = mech.disagreement([fx.observation("SYNTH-ALPHA")])
    control(
        "I08-04",
        "SENSOR-B6-I08",
        "one source cannot produce a dispersion statistic",
        {"class": "INSUFFICIENT_COMPARABLE_SOURCES", "spread": None},
        {"class": single["disagreement_class"], "spread": single["spread"]},
        single["disagreement_class"] == DisagreementClass.INSUFFICIENT_COMPARABLE_SOURCES.value
        and single["spread"] is None,
    )

    majority = mech.majority_is_not_evidence(
        [("A", True), ("B", True), ("C", True), ("D", False)],
        {"A": "UPSTREAM-1", "B": "UPSTREAM-1", "C": "UPSTREAM-1", "D": "UPSTREAM-2"},
    )
    control(
        "I08-05",
        "SENSOR-B6-I08",
        "three votes from one upstream do not outvote one independent venue",
        {"majority_by_raw": True, "majority_by_group": False, "usable": False},
        {
            "majority_by_raw": majority["majority_by_raw_count"],
            "majority_by_group": majority["majority_by_independent_group"],
            "usable": majority["usable_as_evidence"],
        },
        majority["majority_by_raw_count"] is True
        and majority["majority_by_independent_group"] is False
        and majority["usable_as_evidence"] is False,
        "no blind majority vote: raw agreement is not evidence",
    )


def i04() -> None:
    down = hl.provider_health(reachable=False, schema_ok=True)
    others = [
        {"source_id": "SYNTH-BETA", "state": hl.observation_health(feed_state="HEALTHY")},
        {"source_id": "SYNTH-EPSILON", "state": hl.observation_health(feed_state="HEALTHY")},
    ]
    down_source = {
        "source_id": "SYNTH-ALPHA",
        "state": hl.observation_health(feed_state=hl.feed_health(provider_state=down, freshness=FreshnessState.FRESH)),
    }
    canonical = hl.canonical_sensor_health([down_source] + others)
    control(
        "I04-01",
        "SENSOR-B6-I04",
        "one provider down does not make the economic sensor unhealthy when independent coverage remains",
        {"provider": "PROVIDER_DOWN", "canonical": "HEALTHY"},
        {"provider": down, "canonical": canonical["status"], "healthy_sources": canonical["healthy_sources"]},
        down == "PROVIDER_DOWN" and canonical["status"] == "HEALTHY",
        "provider health and sensor health are separate statements",
    )

    degraded = hl.canonical_sensor_health(others[:1])
    control(
        "I04-02",
        "SENSOR-B6-I04",
        "one remaining source is DEGRADED coverage, not DATA_BLOCKED",
        {"canonical": "DEGRADED", "healthy_sources": 1},
        {"canonical": degraded["status"], "healthy_sources": degraded["healthy_sources"]},
        degraded["status"] == "DEGRADED",
    )

    stale_feed = hl.feed_health(provider_state="HEALTHY", freshness=FreshnessState.STALE)
    blocked_feed = hl.feed_health(provider_state="ACCESS_BLOCKED", freshness=FreshnessState.FRESH)
    control(
        "I04-03",
        "SENSOR-B6-I04",
        "a feed never reports healthier than its provider, and staleness is a feed statement",
        {"stale": "STALE", "blocked": "ACCESS_BLOCKED"},
        {"stale": stale_feed, "blocked": blocked_feed},
        stale_feed == "STALE" and blocked_feed == "ACCESS_BLOCKED",
    )

    other_sensor_same_provider = hl.observation_health(
        feed_state="HEALTHY", integrity_ok=True, semantic_review_required=False
    )
    failing_sensor = hl.observation_health(feed_state="HEALTHY", integrity_ok=False)
    control(
        "I04-04",
        "SENSOR-B6-I04",
        "a failing observation on a provider does not quarantine the provider's other sensors",
        {"failing": "INTEGRITY_FAILURE", "sibling": "HEALTHY"},
        {"failing": failing_sensor, "sibling": other_sensor_same_provider},
        failing_sensor == "INTEGRITY_FAILURE" and other_sensor_same_provider == "HEALTHY",
        "no provider-wide quarantine: health is per provider x sensor x instrument",
    )

    scoped = hl.scoped_health(
        {
            "U0": {"status": "HEALTHY", "universe": "U0"},
            "U1": {"status": "PARTIAL", "universe": "U1"},
        }
    )
    control(
        "I04-05",
        "SENSOR-B6-I04",
        "U0 and U1 health remain distinct scopes",
        {"U0": "HEALTHY", "U1": "PARTIAL"},
        {"U0": scoped["U0"]["status"], "U1": scoped["U1"]["status"]},
        scoped["U0"]["status"] == "HEALTHY" and scoped["U1"]["status"] == "PARTIAL",
    )


def run() -> list[dict]:
    CONTROLS.clear()
    for function in (i01, i02, i03, i04, i05, i06, i07, i08):
        function()
    return list(CONTROLS)
