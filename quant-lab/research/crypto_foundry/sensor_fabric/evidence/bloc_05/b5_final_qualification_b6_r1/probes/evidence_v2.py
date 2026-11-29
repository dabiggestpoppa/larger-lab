"""Evidence data for SENSOR-B5-QUALIFICATION-FINAL-B6-VERIFICATION-R1.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Every value here was measured or quoted in this lane.  Nothing is inherited from
the r5 matrix or from the earlier qualification package without being re-checked
against the retained bytes or a first-party document; where the bytes disagreed
with an inherited claim, the measured value is used and the disagreement is
recorded in ``results/06_checks.json`` -> ``corrections``.

Raw provider bytes stay outside the repository, addressed by SHA-256, exactly as
in the accepted disposition.  The one capture this lane ACQUIRED (the OKX Rubik
replacement) lives beside the other payloads in the external store; the twenty
retained captures are not touched, not re-downloaded and not re-written.
"""

from __future__ import annotations

LABEL = "SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT"

REFERENCE_LOCKS = {
    "qualification_publication": "25020de07781ef8dba95836ebcf64d91d07a5886",
    "final_accepted_candidate": "12298a610d8490f1f5272c8806015faec37c3af2",
    "b5_bounded_ratification_b6_plan": "d614c8960d7aa9ec5f5f4299dab1c20ff689f54a",
    "accepted_implementation": "8a1bc2d1072d5bb599ec6abce2fe85b0cf37fcb0",
    "canonical_publication": "15dbd38a00020ccfa0423bfe515650b42d350860",
}

#: The retained corpus is read from these stores; none is added to.
STORES = {
    "b5r2_raw": "C:\\tmp\\b5r2\\raw",
    "b5wave3_i20_raw": "C:\\tmp\\b5-wave3-i20\\raw",
    "in_repo_fixture": "bloc_05/b5_final_acceptance_r1/fixtures",
}

# ---------------------------------------------------------------------------
# 1. OKX positioning replacement capture
# ---------------------------------------------------------------------------
#
# The retained capture records no request URL and no request parameters, so its
# scope is not recoverable FROM ITS OWN BYTES.  This lane does not treat that as
# the end of the question: the retained series can be identified by VALUE
# REPLICATION.  A fresh currency-scoped request reproduces the retained series
# exactly at every shared timestamp (351/351), while the instrument-scoped and
# top-trader series are different populations.  That measures WHICH population
# the retained bytes describe; it does not pretend a request record exists.
#
# The replacement capture is therefore the same population, this time acquired
# with the request, the parameters and the response headers preserved.
OKX_REPLACEMENT = {
    "capture_id": "CAP-OKX-POSITIONING-BTC-CCY-REPLACEMENT-001",
    "status": "ACQUIRED",
    "replaces": "CAP-OKX-POSITIONING-BTC-LINEAR-001",
    "replacement_is_addition": True,
    "original_preserved": True,
    "provider": "OKX_SWAP",
    "sensor_family": "MECHANICAL_POSITIONING",
    "method": "GET",
    "endpoint": "https://www.okx.com/api/v5/rubik/stat/contracts/long-short-account-ratio",
    "request_url": (
        "https://www.okx.com/api/v5/rubik/stat/contracts/long-short-account-ratio"
        "?ccy=BTC&period=5m"
    ),
    "request_parameters": {
        "ccy": "BTC",
        "period": "5m",
        "begin": None,
        "end": None,
    },
    "parameters_defaulted_by_the_server": [
        "begin (omitted: server returns its default window)",
        "end (omitted: server returns its default window)",
    ],
    "authenticated": False,
    "user_agent": "senate-research/1.0 (+qualification lane; contact: operator)",
    "population_scope": (
        "currency-population: OKX accounts trading BTC instruments, aggregated by the venue; "
        "NOT one instrument and NOT the top-trader subset"
    ),
    "currency_scope": "BTC",
    "instrument_scope": None,
    "observation_window": {
        "first_ts_ms": "1795981200000",
        "last_ts_ms": "1795808700000",
        "rows": 576,
        "interval_seconds": 300,
        "direction": "descending by timestamp (newest first), as returned",
    },
    "acquisition": {
        "instant_utc": "2026-11-29T19:44:11Z",
        "http_status": 200,
        "response_date_header": "Sun, 29 Nov 2026 19:44:07 GMT",
        "server_cache_control": "no-cache, no-store, max-age=0, must-revalidate",
        "bytes": 14361,
        "sha256": "ff6d0052e55bed472bcc3045f5b9b2f16bc19131ace1f65355fcf4b5d198d7d7",
        "headers_sha256": None,  # computed by the probe from the stored header block; never asserted here
        "storage_path": (
            "C:\\tmp\\b5-wave3-i20\\replacements\\"
            "CAP-OKX-POSITIONING-BTC-CCY-REPLACEMENT-001.json"
        ),
        "headers_path": (
            "C:\\tmp\\b5-wave3-i20\\replacements\\"
            "CAP-OKX-POSITIONING-BTC-CCY-REPLACEMENT-001.headers"
        ),
    },
    "first_party_definition": {
        "source_url": "https://www.okx.com/docs-v5/en/",
        "doc_section": (
            "Trading Statistics - REST API - Get long/short ratio: request parameters "
            "(ccy, begin, end, period) and response parameters (ts, ratio)"
        ),
        "retrieved_at": "2026-11-29T19:44:11Z",
        "quoted_parameters": (
            "ccy | String | Yes | Currency ; period | String | No | Period, the default is 5m, "
            "e.g. [5m/1H/1D] ; 5m granularity can only query data within two days at most"
        ),
        "quoted_response": "ts | String | Timestamp ; ratio | String | Long/Short ratio ; "
        "The return value array order is: [ts,ratio]",
        "definition_establishes": [
            "the field is a ratio (dimensionless), not a quantity",
            "the series is scoped by currency, and the request states which currency",
            "the requested period is 5m and the venue caps 5m history at two days",
        ],
        "definition_does_not_establish": [
            "whether the ratio counts ACCOUNTS or POSITIONS as its denominator unit",
            "whether an account with both long and short positions is counted once or twice",
            "whether sub-accounts are folded into the master account",
        ],
        "payload_applies": True,
    },
    "field_readiness": "PARTIAL",
    "unresolved_fields": ["ratio.denominator_population_unit"],
    "why_partial": (
        "the request scope is now recorded and the population is measured, but the first-party "
        "document still does not state whether 'Long/Short ratio' counts accounts or positions; "
        "partial field readiness is not complete semantic approval"
    ),
}

#: Scope discrimination.  These are NOT corpus captures: they exist to measure that
#: the populations are distinct, which is what makes the replacement's population a
#: statement about the venue rather than about our request.
OKX_SCOPE_DISCRIMINATION = {
    "measured_at_utc": "2026-11-29T19:44:11Z",
    "note": "probes, not captures; no probe is added to the corpus",
    "series": [
        {
            "name": "currency_scoped",
            "endpoint": "https://www.okx.com/api/v5/rubik/stat/contracts/long-short-account-ratio",
            "params": {"ccy": "BTC", "period": "5m"},
            "http_status": 200,
            "rows": 576,
            "first": ["1795981200000", "3.06"],
            "value_precision": "2 decimals",
            "overlap_with_retained": 351,
            "exact_equal_at_overlap": 351,
        },
        {
            "name": "instrument_scoped",
            "endpoint": (
                "https://www.okx.com/api/v5/rubik/stat/contracts/"
                "long-short-account-ratio-contract"
            ),
            "params": {"instId": "BTC-USDT-SWAP", "period": "5m"},
            "http_status": 200,
            "rows": 100,
            "first": ["1795981200000", "2.9206641238501234"],
            "value_precision": "full float",
            "overlap_with_retained": 0,
            "exact_equal_at_overlap": 0,
            "definition": (
                "Get contract long/short ratio - instId required; response longShortAcctRatio "
                "'Long/short position num ratio of all traders'"
            ),
            "internal_doc_conflict": (
                "the endpoint description says 'account long/short ratio' while the field "
                "description says 'position num ratio'; the first-party text does not settle "
                "which unit it publishes, so the instrument series is recorded as a distinct "
                "population and not admitted"
            ),
        },
        {
            "name": "top_trader_instrument_scoped",
            "endpoint": (
                "https://www.okx.com/api/v5/rubik/stat/contracts/"
                "long-short-account-ratio-contract-top-trader"
            ),
            "params": {"instId": "BTC-USDT-SWAP", "period": "5m"},
            "http_status": 200,
            "rows": 100,
            "first": ["1795981200000", "2.0253342716396904"],
            "value_precision": "full float",
            "overlap_with_retained": 0,
            "exact_equal_at_overlap": 0,
            "definition": "Get top traders contract long/short ratio - longShortAcctRatio",
        },
        {
            "name": "top_trader_by_position",
            "endpoint": (
                "https://www.okx.com/api/v5/rubik/stat/contracts/"
                "long-short-account-ratio-contract-top-trader-by-position"
            ),
            "params": {"instId": "BTC-USDT-SWAP", "period": "5m"},
            "http_status": 404,
            "note": "the path does not exist at this server; recorded so no scope is invented",
        },
    ],
    "conclusion": (
        "the retained 576-row series is reproduced exactly by the currency-scoped endpoint at "
        "every shared timestamp and matches no instrument-scoped series; its population is "
        "currency-wide. The request itself is still unrecorded in the retained capture, so this "
        "is a value-replication identification, not a recovered request log."
    ),
}

# ---------------------------------------------------------------------------
# 2. Contract classes, verified from first-party instrument metadata
# ---------------------------------------------------------------------------
CONTRACT_CLASSES = {
    "OKX_SWAP|BTC-USDT-SWAP": {
        "contract_class": "LINEAR_PERPETUAL",
        "evidence": "OKX public/instruments: ctType=linear, ctVal=0.01, ctValCcy=BTC, settleCcy=USDT",
        "source_url": "https://www.okx.com/api/v5/public/instruments?instType=SWAP&instId=BTC-USDT-SWAP",
    },
    "OKX_SWAP|ETH-USDT-SWAP": {
        "contract_class": "LINEAR_PERPETUAL",
        "evidence": "OKX public/instruments: ctType=linear, ctVal=0.1, ctValCcy=ETH, settleCcy=USDT",
        "source_url": "https://www.okx.com/api/v5/public/instruments?instType=SWAP&instId=ETH-USDT-SWAP",
    },
    "OKX_SWAP|BTC-USD-SWAP": {
        "contract_class": "INVERSE_PERPETUAL",
        "evidence": "OKX public/instruments: ctType=inverse, ctVal=100, ctValCcy=USD",
        "source_url": "https://www.okx.com/api/v5/public/instruments?instType=SWAP&instId=BTC-USD-SWAP",
        "note": "re-read in this lane at 2026-11-29T19:40:00Z: ctType=inverse, ctVal=100, ctValCcy=USD",
    },
    "DERIBIT|BTC-PERPETUAL": {
        "contract_class": "INVERSE_PERPETUAL",
        "evidence": "deribit public/get_instrument: instrument_type=reversed, contract_size=10, quote_currency=USD, settlement_currency=BTC",
        "source_url": "https://www.deribit.com/api/v2/public/get_instrument?instrument_name=BTC-PERPETUAL",
    },
    "DERIBIT|ETH-PERPETUAL": {
        "contract_class": "INVERSE_PERPETUAL",
        "evidence": "deribit public/get_instrument: instrument_type=reversed, contract_size=1, settlement_currency=ETH",
        "source_url": "https://www.deribit.com/api/v2/public/get_instrument?instrument_name=ETH-PERPETUAL",
    },
    "GATE_DELIVERY|BTC_USDT_20261225": {
        "contract_class": "LINEAR_DELIVERY",
        "evidence": "delivery/usdt/contracts: quanto_multiplier=0.0001, settle=usdt, delivery date 20261225",
        "source_url": "https://api.gateio.ws/api/v4/delivery/usdt/contracts/BTC_USDT_20261225",
    },
    "GATE_FUTURES|BTC_USDT": {
        "contract_class": "LINEAR_PERPETUAL",
        "evidence": "futures/usdt/contracts: quanto_multiplier=0.0001, funding_interval=28800",
        "source_url": "https://api.gateio.ws/api/v4/futures/usdt/contracts/BTC_USDT",
    },
    "KRAKEN_FUTURES|PF_XBTUSD": {
        "contract_class": "FLEXIBLE_FUTURES_MULTI_COLLATERAL",
        "evidence": "derivatives/api/v3/instruments: type=flexible_futures, contractSize=1, base BTC",
        "source_url": "https://futures.kraken.com/derivatives/api/v3/instruments",
        "note": "NOT INVERSE_PERPETUAL: the inherited label is withdrawn",
    },
    "KRAKEN_FUTURES|pi_xbtusd": {
        "contract_class": "FLEXIBLE_FUTURES_MULTI_COLLATERAL",
        "evidence": "pi_xbtusd is the Market Analytics symbol for the same PF_XBTUSD flexible future",
        "source_url": "https://futures.kraken.com/derivatives/api/v3/instruments",
    },
    "DERIBIT|BTC futures board": {
        "contract_class": "MULTI_CONTRACT_BOARD",
        "evidence": "the payload is a board summary over many expiries, not one instrument contract",
        "source_url": "https://docs.deribit.com/",
    },
    "OKX_SWAP|BTC currency population": {
        "contract_class": "CURRENCY_POPULATION_ACROSS_CONTRACTS",
        "evidence": "Rubik currency-scoped ratios aggregate the venue's BTC contracts; not one instrument",
        "source_url": "https://www.okx.com/docs-v5/en/",
    },
}

#: provider|sensor_family|instrument -> classification, for the 20 retained captures
#: plus the one acquired replacement.  Classification is the r5 vocabulary, corrected.
ROWS = [
    ("CAP-DERIBIT-BOOK-BTC-INVERSE-001", "DERIBIT", "MECHANICAL_BOOK_SNAPSHOT", "BTC-PERPETUAL", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-DERIBIT-BOOK-ETH-INVERSE-001", "DERIBIT", "MECHANICAL_BOOK_SNAPSHOT", "ETH-PERPETUAL", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-DERIBIT-OI-BTC-INVERSE-001", "DERIBIT", "MECHANICAL_OPEN_INTEREST", "BTC-PERPETUAL", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-DERIBIT-SUMMARY-BTC-INVERSE-001", "DERIBIT", "CONTRACT_SUMMARY_METADATA", "BTC futures board", "UNSUPPORTED"),
    ("CAP-DERIBIT-TRADE-BTC-INVERSE-001", "DERIBIT", "MECHANICAL_TRADE", "BTC-PERPETUAL", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-GATE-BASIS-BTC-DELIVERY-001", "GATE_DELIVERY", "MECHANICAL_BASIS", "BTC_USDT_20261225", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-GATE-FUNDING-BTC-LINEAR-001", "GATE_FUTURES", "MECHANICAL_FUNDING", "BTC_USDT", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-GATE-OI-BTC-LINEAR-001", "GATE_FUTURES", "MECHANICAL_OPEN_INTEREST", "BTC_USDT", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-KRAKEN-BOOK-BTC-INVERSE-001", "KRAKEN_FUTURES", "MECHANICAL_BOOK_SNAPSHOT", "PF_XBTUSD", "SEMANTIC_CONFLICT"),
    ("CAP-KRAKEN-BOOK-METRIC-BTC-INVERSE-001", "KRAKEN_FUTURES", "MECHANICAL_BOOK_METRIC", "pi_xbtusd", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-KRAKEN-FUNDING-BTC-INVERSE-001", "KRAKEN_FUTURES", "MECHANICAL_FUNDING", "PF_XBTUSD", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-OKX-BOOK-BTC-LINEAR-001", "OKX_SWAP", "MECHANICAL_BOOK_SNAPSHOT", "BTC-USDT-SWAP", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-OKX-FUNDING-BTC-LINEAR-001", "OKX_SWAP", "MECHANICAL_FUNDING", "BTC-USDT-SWAP", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-OKX-FUNDING-ETH-LINEAR-001", "OKX_SWAP", "MECHANICAL_FUNDING", "ETH-USDT-SWAP", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-OKX-LIQUIDATION-BTC-LINEAR-001", "OKX_SWAP", "MECHANICAL_LIQUIDATION", "BTC-USDT-SWAP", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-OKX-OI-BTC-INVERSE-001", "OKX_SWAP", "MECHANICAL_OPEN_INTEREST", "BTC-USD-SWAP", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-OKX-OI-BTC-LINEAR-001", "OKX_SWAP", "MECHANICAL_OPEN_INTEREST", "BTC-USDT-SWAP", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-OKX-OI-ETH-LINEAR-001", "OKX_SWAP", "MECHANICAL_OPEN_INTEREST", "ETH-USDT-SWAP", "READY_FOR_OPERATOR_REVIEW"),
    ("CAP-OKX-POSITIONING-BTC-LINEAR-001", "OKX_SWAP", "MECHANICAL_POSITIONING", "BTC currency population", "CAPTURE_INCOMPLETE"),
    ("CAP-OKX-TRADE-BTC-LINEAR-001", "OKX_SWAP", "MECHANICAL_TRADE", "BTC-USDT-SWAP", "READY_FOR_OPERATOR_REVIEW"),
]

#: Instrument label correction.  The retained capture's own instrument cell said
#: "BTC-USDT-SWAP family", which is an instrument claim the bytes do not support:
#: the 576-row currency series covers every BTC contract on the venue.  Measured,
#: not asserted, by value replication against the currency-scoped endpoint.
POSITIONING_LABEL_CORRECTION = {
    "capture_id": "CAP-OKX-POSITIONING-BTC-LINEAR-001",
    "previous_instrument_label": "BTC-USDT-SWAP family",
    "corrected_instrument_label": "BTC currency population",
    "basis": (
        "351/351 shared timestamps match the currency-scoped series exactly; the instrument-"
        "scoped and top-trader series do not overlap the retained window at all (100 rows each, "
        "newer window), so they cannot be the population support"
    ),
    "does_not_support": (
        "an instrument-level claim: the previous label 'BTC-USDT-SWAP family' is withdrawn because "
        "the retained series is currency-wide"
    ),
}

# ---------------------------------------------------------------------------
# 3. Kraken order book: is the ordering transformation permitted?
# ---------------------------------------------------------------------------
KRAKEN_ORDERBOOK = {
    "endpoint": "https://futures.kraken.com/derivatives/api/v3/orderbook",
    "source_url": "https://docs.kraken.com/api-reference/market-data/get-orderbook",
    "retrieved_at": "2026-11-29T19:45:01Z",
    "documented_contract": {
        "bids": "The first value of the inner list is the bid price, the second is the bid size. "
        "The outer list is sorted descending by bid price.",
        "asks": "The first value of the inner list is the ask price, the second is the ask size. "
        "The outer list is sorted ascending by ask price.",
    },
    "retained_payload": {
        "capture_id": "CAP-KRAKEN-BOOK-BTC-INVERSE-001",
        "bids": "ascending from price 1 to 59,900",
        "asks": "ascending",
        "deviation": "bids contradict the documented descending order; asks obey the document",
    },
    "live_reproduction": {
        "measured_at_utc": "2026-11-29T19:45:01Z",
        "http_status": 200,
        "bytes": 44931,
        "bids": 1184,
        "asks": 1533,
        "bids_ascending": True,
        "bids_descending": False,
        "asks_ascending": True,
        "first_bid_level": [1, 1332.37],
        "first_ask_level": [60352, 0.597],
        "conclusion": (
            "a fresh unauthenticated response from the documented endpoint reproduces the ascending "
            "bid order, including a real resting level at price 1; the deviation is the PRODUCER's, "
            "not an artefact of the retained capture pipeline"
        ),
    },
    "transformations": {
        "T_book_sort_by_price": {
            "rule": (
                "stable sort each side by price (bids descending, asks ascending) and read index 0 as "
                "the best level; the operation is a function of the level set only, so it does not "
                "depend on the producer's ordering at all"
            ),
            "position_independent": True,
            "changes_bytes": False,
            "changes_derived_reading": True,
            "corroboration": (
                "the retained ticker's bid 59,900 / 0.1867 equals the maximum-price bid level and its "
                "ask 59,901 / 0.308 equals the minimum-price ask level, so the sorted reading "
                "reproduces the venue's own best bid and offer"
            ),
            "permitted_now": False,
            "why_not_permitted": (
                "the documented contract says the producer sorts; the producer does not. A consumer "
                "that silently re-sorts is choosing a convention on the operator's behalf. The "
                "transformation is specified and corroborated here, and stays unadmitted until an "
                "operator reviews it."
            ),
        }
    },
    "resolution": (
        "the ordering conflict is a reproducible producer deviation, not a capture defect; a "
        "deterministic position-independent transformation exists and is specified, but permission "
        "to apply it is an operator decision, so SEMANTIC_CONFLICT is retained"
    ),
    "size_unit": "UNKNOWN - the order-book document states no size unit or currency",
}

# ---------------------------------------------------------------------------
# 4. Fields this lane keeps unresolved, with the exact reason
# ---------------------------------------------------------------------------
UNRESOLVED = [
    {
        "field": "GATE_DELIVERY.basis_rate",
        "state": "UNRESOLVED_DOCUMENTATION",
        "why": (
            "the retained and a fresh payload both carry basis_rate 0.082225 while basis_value moved "
            "360.35 -> 355.11, so basis_rate is not a function of that observation; the venue states "
            "'fair basis rate' with no formula, no denominator and no annualisation period"
        ),
        "consequence": "the field is excluded from admission; basis_value alone is proposed",
    },
    {
        "field": "KRAKEN_FUTURES.book_metric.liquidity_*",
        "state": "UNRESOLVED_UNIT",
        "why": "the schema publishes band labels in the field NAMES and states no unit, currency or denominator",
        "consequence": "native preservation only; never numerical pooling",
    },
    {
        "field": "KRAKEN_FUTURES.book_metric.slippage_*",
        "state": "UNRESOLVED_UNIT",
        "why": "the schema publishes size labels in the field NAMES and states no unit or price basis",
        "consequence": "native preservation only; never numerical pooling",
    },
    {
        "field": "OKX_SWAP.positioning.ratio",
        "state": "PARTIALLY_RESOLVED",
        "why": "request scope and population are now recorded; the account-vs-position denominator remains unspecified",
        "consequence": "dimensionless ratio readable per record; not poolable across venues",
    },
    {
        "field": "any funding annualisation",
        "state": "BLOCKED",
        "why": "no first-party annualisation convention; intervals differ (1h, 8h, 4h) and are native",
        "consequence": "rates stay per-native-interval",
    },
]

# ---------------------------------------------------------------------------
# 5. Authority surface, read out of the accepted candidate's own code
# ---------------------------------------------------------------------------
AUTHORITY_SURFACE = {
    "read_at_commit": "12298a610d8490f1f5272c8806015faec37c3af2",
    "schema_identifiers_established_by_code": [
        {
            "schema_id": "b5-replay-evidence-record-binding-2",
            "constant": "REPLAY_BINDING_SCHEMA_VERSION",
            "module": "normalization/consumer/replay_binding.py",
            "admission_set": "OPERATOR_ADMITTED_BINDING_VERSIONS",
            "admission_set_state": "EMPTY",
            "meaning": "the version string a replay consumer may bind; an unadmitted version reports CANDIDATE_IMPLEMENTED_NOT_ADMITTED",
        },
        {
            "schema_id": "b5-operator-custody-source-authority-1",
            "constant": "OPERATOR_CUSTODY_SOURCE_AUTHORITY_VERSION",
            "module": "normalization/consumer/custody_source_authority.py",
            "admission_set": "ADMITTED_CUSTODY_SOURCE_RECORD_DIGESTS",
            "admission_set_state": "EMPTY",
            "meaning": "one operator-signed custody-source grant, bound to one manifest root",
        },
        {
            "schema_id": "b5-i09p2a-1",
            "constant": "TRUSTED_MANIFEST_SCHEMA_VERSION",
            "module": "normalization/authority/__init__.py",
            "meaning": "the provider-semantic approval manifest; ships with artifacts == {}",
        },
    ],
    "record_kinds_supported_by_implementation": ["TRADE", "LIQUIDATION"],
    "record_kinds_evidence": (
        "replay_binding._RECORD_KINDS maps MECHANICAL_TRADE->TRADE and MECHANICAL_LIQUIDATION->LIQUIDATION; "
        "custody_authority.SUPPORTED_RECORD_KINDS == ('TRADE', 'LIQUIDATION'); every other kind is refused "
        "by CustodySourceAuthorityRecord._grant_laws"
    ),
    "record_kinds_proposed_future": [
        "OPEN_INTEREST",
        "FUNDING",
        "BOOK_SNAPSHOT",
        "BOOK_METRIC",
        "BASIS",
        "POSITIONING",
        "REVISION",
        "SUMMARY_METADATA",
    ],
    "manifest_root": {
        "relpath": "config/crypto_sensor_fabric/provider_semantics/approval_manifest.json",
        "sha256": "3d707c59fbf1fe96f28b2080811a0da189d2ad5c2859c97faa01a367c7042654",
        "approved_artifacts": 0,
        "note": "the shipping manifest approves nothing; a grant issued under it can bind no artifact",
    },
    "evidence_stores": [
        {"store": "b5r2_raw", "path": "C:\\tmp\\b5r2\\raw", "payloads": 13},
        {"store": "b5wave3_i20_raw", "path": "C:\\tmp\\b5-wave3-i20\\raw", "payloads": 6},
        {"store": "in_repo_fixture", "path": "bloc_05/b5_final_acceptance_r1/fixtures", "payloads": 1},
    ],
    "operating_entity": None,
    "producer_identity": None,
    "validity_and_revocation": {
        "grant_shape": "valid_from, valid_until (nullable), revoked flag",
        "approval_shape": "approved_at, available_at, available_at_instant, valid_until, revoked_approval_ids",
        "refusals": [
            "NOT_YET_VALID",
            "EXPIRED",
            "REVOKED",
            "MANIFEST_ROOT_MISMATCH",
            "AMBIGUOUS_SOURCE_RECORD",
        ],
    },
}

#: Exact mismatches between the scope an operator might sign and what the code can
#: actually support.  An operator cannot create implementation support by signing.
AUTHORITY_MISMATCHES = [
    {
        "id": "MISMATCH-01",
        "scope_proposed": "all eight measured sensor families replay-bindable",
        "implementation_support": "two record kinds: TRADE, LIQUIDATION",
        "effect": (
            "six families (OPEN_INTEREST, FUNDING, BOOK_SNAPSHOT, BOOK_METRIC, BASIS, POSITIONING) "
            "have no record kind; a signature naming them cannot bind them"
        ),
        "resolution_required": "a code change to _RECORD_KINDS and SUPPORTED_RECORD_KINDS, separately authorized",
    },
    {
        "id": "MISMATCH-02",
        "scope_proposed": "one custody source covering the corpus",
        "implementation_support": "a grant names exactly one store_id and one operating_entity; a different store refuses STORE_MISMATCH",
        "effect": "the corpus spans three stores, so one grant cannot cover it",
        "resolution_required": "three separate source records, or a consolidated store",
    },
    {
        "id": "MISMATCH-03",
        "scope_proposed": "the 20 raw captures are the bound records",
        "implementation_support": "a binding names record_id, provider, record_kind, artifact, source_revision_id, knowledge_cutoff, producer provenance",
        "effect": "raw T0 bytes carry no T1 record identity or producer chain, so they are not bindable at all",
        "resolution_required": "bind T1 rows reproduced from the captures, not the captures",
    },
    {
        "id": "MISMATCH-04",
        "scope_proposed": "a signature is enough to activate admission",
        "implementation_support": "both admission sets are code constants, empty in the build",
        "effect": "a signed record still reports INTEGRATION_REQUIRED until an admitted digest exists in code",
        "resolution_required": "an operator-approved code change adding the digest; the signature alone does not admit",
    },
]

# ---------------------------------------------------------------------------
# 6. Second-host reproduction
# ---------------------------------------------------------------------------
SECOND_HOST = {
    "state": "NOT_MEASURED",
    "reason": (
        "one physical host is available to this lane; two worktrees, two temporary roots or two "
        "virtual environments on one machine are not a second host"
    ),
    "i22_slice": {
        "checkpoint": "SENSOR-B5-I22",
        "candidate": "12298a610d8490f1f5272c8806015faec37c3af2",
        "surface_version": "b5-i22-golden-replay-3",
        "expected_replay_digest": "0bf26d3426763c8cca317ff99fc13ded75c09a0091b08f85391ac7b7be5846fd",
        "expected_replay_digest_16": "0bf26d3426763c8c",
        "expected_generation_digest": "69dc824f1b3897a39b49048151515e50f3e05b24b8a76bfcf2e9ba038f2f6de6",
        "expected_ids": [
            "t1:7051adadb865af5c65ed92135463494b2fc9b08a55789bea247fbb0ce163b160",
            "t1:d80128ebee35b4af091b4ba96884cbfdcf5b44ce3ad443f8e8bfd37c9a5c7ec1",
        ],
        "probe": "probes/probe_i22_r5.py",
        "probe_home": "evidence/bloc_05/b5_final_closure_r5/probes/probe_i22_r5.py",
        "environment": {
            "B5_WAVE2_LAB": "<worktree at 12298a610 or later>/quant-lab",
            "B5_PRIOR": "<exported prior probe module: probe_wave2.py>",
            "B5_OUT": "<results dir outside the checkout>",
        },
        "command": (
            "B5_WAVE2_LAB=$LAB B5_PRIOR=$PRIOR B5_OUT=$OUT "
            "python probes/probe_i22_r5.py"
        ),
        "expected_controls": "18 PASS, I22-16 NOT_MEASURED (that control IS the second host)",
        "not_repeated": "the 5,395-node canonical suite is not re-run by this lane",
    },
}

PROHIBITIONS_IN_FORCE = [
    "no production modification",
    "no methodology admission",
    "no operator signature",
    "no manifest activation",
    "no gate promotion",
    "no production merge",
    "no Bloc 7 advancement",
    "no provider self-ratification",
    "no USD-derived value",
]
