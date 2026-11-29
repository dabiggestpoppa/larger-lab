#!/usr/bin/env python3
"""B5 I20 first-party provider semantics — recorded definitions, not inferences.

SECOND-AGENT TECHNICAL VERIFICATION - NOT ORGANIZATIONALLY INDEPENDENT.

Every row here is a *quotation* of a first-party provider document or of a
provider instrument-metadata document retrieved on 2026-11-29 UTC.  No row is
derived from a community post, from another exchange's convention, or from the
magnitude of an observed number.

Each row carries:

* ``source_url``    the first-party document (or public metadata endpoint)
* ``retrieved_at``  retrieval instant (UTC)
* ``definition``    the exact relevant sentence / field definition
* ``applies_to``    instrument or contract class the definition governs
* ``evidence``      the local artefact whose digest pins what was read
* ``limitations``   what the definition does NOT establish
* ``payload_applies`` whether the definition governs the retained payload

``payload_applies`` is the audit decision: a definition that is real but does
not govern the retained instrument (for example a linear multiplier cited for an
inverse contract) must not be used to authenticate that instrument's reading.

This module is DATA.  It admits nothing: the methodology proposal and the
authority records are separate, unsigned documents.
"""

from __future__ import annotations

RETRIEVED_AT = "2026-11-29T19:10:00Z"

#: Local artefacts whose bytes were read for each provider.  Digests are
#: computed by the probe, never written by hand.
META_FILES = {
    "okx_instruments_btcusdt": "meta/okx_instruments_btcusdt.json",
    "okx_instruments_btcusd": "meta/okx_instruments_btcusd.json",
    "okx_instruments_ethusdt": "meta/okx_instruments_ethusdt.json",
    "deribit_instrument_btcperp": "meta/deribit_instrument_btcperp.json",
    "deribit_instrument_ethperp": "meta/deribit_instrument_ethperp.json",
    "kraken_instruments": "meta/kraken_instruments.json",
    "kraken_funding_history": "meta/kraken_funding_history.json",
    "gate_delivery_contract": "meta/gate_delivery_contract.json",
}

#: One row per resolved semantic question.  ``question`` is the exact gap the
#: r5 operator-action matrix named, so the closure is auditable row by row.
SEMANTICS: list[dict] = [
    # ------------------------------------------------------------------ OKX
    {
        "id": "OKX-OI-01",
        "provider": "OKX_SWAP",
        "question": "Is public open interest 'oi' a contract count?",
        "field": "oi",
        "reading": "CONTRACTS",
        "source_url": "https://www.okx.com/docs-v5/en",
        "doc_section": "Public Data REST - GET /api/v5/public/open-interest - Response Parameters",
        "definition": "oi | String | Open interest in number of contracts",
        "applies_to": "FUTURES / SWAP / OPTION contracts",
        "evidence": ["okx_instruments_btcusdt", "okx_instruments_btcusd", "okx_instruments_ethusdt"],
        "limitations": [
            "the document defines the field, not any single instrument's contract value",
            "oiCcy and oiUsd are separate published fields, not conversions of oi by this document",
        ],
        "payload_applies": True,
        "resolves": ["CAP-OKX-OI-BTC-LINEAR-001", "CAP-OKX-OI-BTC-INVERSE-001",
                     "CAP-OKX-OI-ETH-LINEAR-001"],
    },
    {
        "id": "OKX-OI-02",
        "provider": "OKX_SWAP",
        "question": "What are oiCcy and oiUsd, and do they differ from oi?",
        "field": "oiCcy, oiUsd",
        "reading": "BASE_ASSET_QUANTITY, USD_NOTIONAL",
        "source_url": "https://www.okx.com/docs-v5/en",
        "doc_section": "Public Data REST - GET /api/v5/public/open-interest - Response Parameters",
        "definition": ("oiCcy | String | Open interest in number of coin; "
                       "oiUsd | String | Open interest in number of USD"),
        "applies_to": "FUTURES / SWAP / OPTION contracts",
        "evidence": ["okx_instruments_btcusdt", "okx_instruments_btcusd", "okx_instruments_ethusdt"],
        "limitations": [
            "the document does not state how oiUsd is computed for an inverse contract; the "
            "measured identity oi x ctVal = oiUsd holds for the retained inverse capture",
        ],
        "payload_applies": True,
        "resolves": ["CAP-OKX-OI-BTC-LINEAR-001", "CAP-OKX-OI-BTC-INVERSE-001",
                     "CAP-OKX-OI-ETH-LINEAR-001"],
    },
    {
        "id": "OKX-CTVAL-01",
        "provider": "OKX_SWAP",
        "question": "What is ctVal, and does it differ between linear and inverse?",
        "field": "ctVal, ctValCcy, ctType",
        "reading": "0.01 BTC (linear BTC-USDT-SWAP); 100 USD (inverse BTC-USD-SWAP); 0.1 ETH (linear ETH-USDT-SWAP)",
        "source_url": "https://www.okx.com/docs-v5/en",
        "doc_section": "Public Data REST - GET /api/v5/public/instruments - Response Parameters",
        "definition": ("ctVal | String | Face value of one contract. Denomination depends on "
                       "ctType: for linear contracts, ctVal is in the base currency "
                       "(e.g., ctVal=0.01 BTC for BTC-USDT-SWAP); for inverse contracts, ctVal "
                       "is in USD (e.g., ctVal=100 USD for BTC-USD-SWAP). Notional: linear = "
                       "sz x ctVal x markPx (in quote ccy); inverse = sz x ctVal (in USD, fixed)"),
        "applies_to": "per-instrument metadata published by the venue",
        "evidence": ["okx_instruments_btcusdt", "okx_instruments_btcusd", "okx_instruments_ethusdt"],
        "limitations": [
            "the multiplier is CURRENT instrument metadata retrieved 2026-11-29, not the "
            "multiplier in force at the 2026-11-28 capture instant; the retained payload's own "
            "oi/oiCcy/oiUsd triple is the only contemporaneous check and it agrees exactly",
            "a current multiplier does not establish a historical multiplier",
        ],
        "payload_applies": True,
        "resolves": ["CAP-OKX-OI-BTC-LINEAR-001", "CAP-OKX-OI-BTC-INVERSE-001",
                     "CAP-OKX-OI-ETH-LINEAR-001", "CAP-OKX-BOOK-BTC-LINEAR-001",
                     "CAP-OKX-TRADE-BTC-LINEAR-001", "CAP-OKX-LIQUIDATION-BTC-LINEAR-001"],
    },
    {
        "id": "OKX-FUND-01",
        "provider": "OKX_SWAP",
        "question": "What is fundingRate, and how is the funding interval determined?",
        "field": "fundingRate, fundingTime, nextFundingTime, prevFundingTime",
        "reading": "RATE_FRACTION per interval; interval 28,800 s measured from the payload",
        "source_url": "https://www.okx.com/docs-v5/en",
        "doc_section": "Public Data REST - GET /api/v5/public/funding-rate",
        "definition": ("fundingRate | String | Current funding rate; fundingTime | String | "
                       "Settlement time; nextFundingTime | String | Forecasted funding time for "
                       "the next period; ... the funding rate collection frequency, currently set "
                       "at 8 hours, may be adjusted to higher frequencies such as 6 hours, 4 "
                       "hours, 2 hours, or 1 hour. Thus, users should focus on the difference "
                       "between fundingTime and nextFundingTime fields to determine the funding "
                       "fee interval of a contract."),
        "applies_to": "SWAP and X-Perps FUTURES",
        "evidence": ["okx_instruments_btcusdt", "okx_instruments_ethusdt"],
        "limitations": [
            "the interval is contract-specific and may change; it must be read per observation",
            "the document does not state that fundingRate is annualized, and it must not be "
            "annualized without an admitted method",
        ],
        "payload_applies": True,
        "resolves": ["CAP-OKX-FUNDING-BTC-LINEAR-001", "CAP-OKX-FUNDING-ETH-LINEAR-001"],
    },
    {
        "id": "OKX-FUND-02",
        "provider": "OKX_SWAP",
        "question": "Is the empty nextFundingRate a zero?",
        "field": "nextFundingRate",
        "reading": "EMPTY_STRING_NOT_ZERO",
        "source_url": "https://www.okx.com/docs-v5/en",
        "doc_section": "Public Data REST - GET /api/v5/public/funding-rate - Response Parameters",
        "definition": "nextFundingRate | String | (no longer supported)",
        "applies_to": "all instruments on this endpoint",
        "evidence": ["okx_instruments_btcusdt"],
        "limitations": [
            "the field is documented as unsupported rather than as absent, so a reader must not "
            "coerce the empty string to 0 and must not treat it as a prediction",
        ],
        "payload_applies": True,
        "resolves": ["CAP-OKX-FUNDING-BTC-LINEAR-001", "CAP-OKX-FUNDING-ETH-LINEAR-001"],
    },
    {
        "id": "OKX-BOOK-01",
        "provider": "OKX_SWAP",
        "question": "What is the order-book level quantity unit?",
        "field": "data[0].bids[i][1]",
        "reading": "CONTRACTS",
        "source_url": "https://www.okx.com/docs-v5/en",
        "doc_section": "Market Data REST - GET /api/v5/market/books - Response Parameters",
        "definition": ("An example of the array of asks and bids values: [\"411.8\", \"10\", \"4\"] "
                       "- \"411.8\" is the depth price - \"10\" is the quantity at the price "
                       "(number of contracts for derivatives, quantity in base currency for Spot "
                       "and Spot Margin) - \"4\" is the number of orders at the price."),
        "applies_to": "FUTURES / SWAP derivatives",
        "evidence": ["okx_instruments_btcusdt"],
        "limitations": [
            "the retained level arrays carry FOUR elements, not the three the document's example "
            "shows; the trailing element is the per-level order count and the third element is "
            "constant \"0\" in the retained payload, so the third element's meaning is not "
            "authenticated by this document",
            "sz=5 requests a bounded depth, so the snapshot is not full depth",
        ],
        "payload_applies": True,
        "resolves": ["CAP-OKX-BOOK-BTC-LINEAR-001"],
    },
    {
        "id": "OKX-TRADE-01",
        "provider": "OKX_SWAP",
        "question": "What is a public trade 'sz' unit?",
        "field": "sz",
        "reading": "CONTRACTS",
        "source_url": "https://www.okx.com/docs-v5/en",
        "doc_section": "Market Data REST - GET /api/v5/market/trades - Response Parameters",
        "definition": ("sz | String | Trade quantity For spot trading, the unit is base currency "
                       "For FUTURES / SWAP / OPTION, the unit is contract."),
        "applies_to": "FUTURES / SWAP / OPTION",
        "evidence": ["okx_instruments_btcusdt"],
        "limitations": [
            "the document gives the unit, not the contract multiplier; the multiplier is the "
            "separate per-instrument ctVal row",
        ],
        "payload_applies": True,
        "resolves": ["CAP-OKX-TRADE-BTC-LINEAR-001"],
    },
    {
        "id": "OKX-LIQ-01",
        "provider": "OKX_SWAP",
        "question": "What are liquidation-order sz and bkPx, and what is the bucket?",
        "field": "details[i].sz, details[i].bkPx",
        "reading": "CONTRACTS at a liquidation mark price, grouped per bucket",
        "source_url": "https://www.okx.com/docs-v5/en",
        "doc_section": "Public Data - GET /api/v5/public/liquidation-orders (liquidation-orders channel fields)",
        "definition": ("bkPx | String | Liquidation mark price. The price of the transaction with "
                       "the system's liquidation account, only applicable to FUTURES / SWAP; "
                       "sz | String | Quantity of liquidation ... For FUTURES/SWAP, the unit is "
                       "contract. ; 'Retrieve the recent liquidation orders. This data doesn't "
                       "represent the total number of liquidations on OKX.'"),
        "applies_to": "FUTURES / SWAP",
        "evidence": ["okx_instruments_btcusdt"],
        "limitations": [
            "the venue states the feed is not a complete population of liquidations, so the "
            "capture cannot support a total-liquidation measure",
            "bkPx is a liquidation mark price, not the traded price of the liquidation",
            "the retained payload nests per-fill details under one instId bucket; the document "
            "does not pin the bucket window, so the aggregation scope is recorded as a provider "
            "multi-event aggregate and no window is asserted",
        ],
        "payload_applies": True,
        "resolves": ["CAP-OKX-LIQUIDATION-BTC-LINEAR-001"],
    },
    {
        "id": "OKX-POS-01",
        "provider": "OKX_SWAP",
        "question": "Which Rubik endpoint produced the retained ratio series?",
        "field": "longShortRatio series",
        "reading": "UNRESOLVED — scope not recoverable from the retained bytes",
        "source_url": "https://www.okx.com/docs-v5/en",
        "doc_section": ("Trading Data - GET /api/v5/rubik/stat/contracts/long-short-account-ratio "
                        "(ccy) and .../long-short-account-ratio-contract (instId)"),
        "definition": ("currency variant: 'Retrieve the long/short ratio' keyed by ccy; contract "
                       "variant: 'Retrieve the account long/short ratio of a contract' with "
                       "instId | String | Yes | Instrument ID, eg: BTC-USDT-SWAP"),
        "applies_to": "two distinct populations: a currency-wide aggregate across expiry and "
                      "perpetual futures, and a single contract",
        "evidence": [],
        "limitations": [
            "both endpoints return the same [ts, ratio] array shape, so the response body does "
            "not identify its own scope",
            "the retained capture records no request URL and no request parameters, so the ccy "
            "vs instId binding cannot be recovered from the bytes or from the capture record",
            "a currency-level population must not be presented as instrument-specific",
        ],
        "payload_applies": False,
        "resolves": [],
    },
    # -------------------------------------------------------------- DERIBIT
    {
        "id": "DERI-INST-01",
        "provider": "DERIBIT",
        "question": "What is the inverse contract's type and contract size?",
        "field": "instrument_type, contract_size",
        "reading": "reversed (inverse), contract_size 10.0 USD (BTC-PERPETUAL), 1.0 USD (ETH-PERPETUAL)",
        "source_url": "https://www.deribit.com/api/v2/public/get_instrument",
        "doc_section": "public/get_instrument - result.instrument_type, result.contract_size",
        "definition": ("instrument_type: 'reversed'; contract_size: 10.0; quote_currency: USD; "
                       "settlement_currency: BTC; min_trade_amount: 10.0 (BTC-PERPETUAL). "
                       "ETH-PERPETUAL: contract_size 1.0, min_trade_amount 1.0."),
        "applies_to": "per-instrument metadata published by the venue",
        "evidence": ["deribit_instrument_btcperp", "deribit_instrument_ethperp"],
        "limitations": [
            "retrieved 2026-11-29; a contract size change would not be visible in the retained "
            "2026-11-28 payload, which is why the payload's own amount/contracts pair is used as "
            "the contemporaneous check",
        ],
        "payload_applies": True,
        "resolves": ["CAP-DERIBIT-BOOK-BTC-INVERSE-001", "CAP-DERIBIT-BOOK-ETH-INVERSE-001",
                     "CAP-DERIBIT-OI-BTC-INVERSE-001", "CAP-DERIBIT-TRADE-BTC-INVERSE-001"],
    },
    {
        "id": "DERI-BOOK-01",
        "provider": "DERIBIT",
        "question": "What are order-book level amounts and their ordering?",
        "field": "result.bids[i][1], result.asks[i][1], ordering",
        "reading": "USD notional per level; bids descending, asks ascending",
        "source_url": "https://docs.deribit.com/api-reference/market-data/public-get_order_book",
        "doc_section": "public/get_order_book",
        "definition": ("'The response includes price levels sorted by price (bids descending, asks "
                       "ascending).' bids: 'List of bids (price-amount pairs)'; asks: 'List of asks "
                       "(price-amount pairs)'."),
        "applies_to": "perpetual and inverse futures on this venue",
        "evidence": ["deribit_instrument_btcperp", "deribit_instrument_ethperp"],
        "limitations": [
            "the schema labels the pair 'price-amount' and does not repeat the amount unit on the "
            "order-book page; the USD reading rests on the venue's amount-unit convention stated "
            "for open_interest and trades plus the instrument contract_size, and is corroborated "
            "by the retained levels all being exact multiples of that contract_size on "
            "BTC-PERPETUAL",
        ],
        "payload_applies": True,
        "resolves": ["CAP-DERIBIT-BOOK-BTC-INVERSE-001", "CAP-DERIBIT-BOOK-ETH-INVERSE-001"],
    },
    {
        "id": "DERI-OI-01",
        "provider": "DERIBIT",
        "question": "What is open_interest's denomination and availability?",
        "field": "open_interest",
        "reading": "USD notional for perpetual and inverse futures; reported with an 8-hour delay",
        "source_url": "https://docs.deribit.com/api-reference/market-data/public-get_book_summary_by_instrument",
        "doc_section": "public/get_book_summary_by_instrument - result.open_interest",
        "definition": ("'The total amount of outstanding contracts in the corresponding amount "
                       "units. For perpetual and inverse futures the amount is in USD units. For "
                       "options and linear futures it is the underlying base currency coin. "
                       "Always reported with an 8-hour delay, i.e. the open interest as of 8 hours "
                       "ago, regardless of trade type (on-screen, Block Trade or Block RFQ).'"),
        "applies_to": "derivatives only",
        "evidence": ["deribit_instrument_btcperp"],
        "limitations": [
            "the value is an 8-hour-lagged reading: its observation instant is not the capture "
            "instant, and a consumer that timestamps it at the response time back-dates the market "
            "state by up to 8 hours",
            "the venue does not publish the lagged reference instant in the payload",
        ],
        "payload_applies": True,
        "resolves": ["CAP-DERIBIT-OI-BTC-INVERSE-001"],
    },
    {
        "id": "DERI-TRADE-01",
        "provider": "DERIBIT",
        "question": "What are trade 'amount' and 'contracts'?",
        "field": "amount, contracts",
        "reading": "amount = USD notional; contracts = contract count",
        "source_url": "https://docs.deribit.com/api-reference/market-data/public-get_last_trades_by_instrument",
        "doc_section": "public/get_last_trades_by_instrument - result.trades[]",
        "definition": ("amount: 'Trade amount. For perpetual and inverse futures the amount is in "
                       "USD units. For options and linear futures it is the underlying base "
                       "currency coin.' contracts: 'Trade size in contract units (optional, may be "
                       "absent in historical trades)'"),
        "applies_to": "perpetual and inverse futures",
        "evidence": ["deribit_instrument_btcperp"],
        "limitations": [
            "the document notes contracts may be absent in historical trades, so a reader must "
            "not require it for every trade",
        ],
        "payload_applies": True,
        "resolves": ["CAP-DERIBIT-TRADE-BTC-INVERSE-001"],
    },
    # ------------------------------------------------------------------ GATE
    {
        "id": "GATE-OI-01",
        "provider": "GATE_FUTURES",
        "question": "What is ticker total_size, and is the multiplier in the same payload?",
        "field": "total_size, position_size, quanto_multiplier",
        "reading": "total_size = CONTRACTS; quanto_multiplier present in the ticker itself",
        "source_url": "https://www.gate.com/docs/developers/apiv4/en/futures/",
        "doc_section": "Futures - GET /futures/{settle}/tickers (FuturesTicker) and GET /futures/{settle}/contracts",
        "definition": ("total_size: current total open interest of the contract (zh: "
                       "'当前合约总持仓量'); quanto_multiplier | string | 'The contract multiplier "
                       "indicates how many units of the underlying asset the face value of one "
                       "contract represents.'; type: 'inverse - inverse contract, direct - direct "
                       "contract'"),
        "applies_to": "USDT-settled linear contracts with type=direct",
        "evidence": [],
        "limitations": [
            "the English ticker schema labels total_size without a unit; the contract-count "
            "reading rests on the multiplier definition plus the payload's own "
            "total_size x quanto_multiplier consistency, and is recorded as a provisional native "
            "reading rather than as a quoted unit sentence",
            "the retained ticker carries no event time, so the observation instant is the capture "
            "instant, not a venue-published one",
        ],
        "payload_applies": True,
        "resolves": ["CAP-GATE-OI-BTC-LINEAR-001"],
    },
    {
        "id": "GATE-FUND-01",
        "provider": "GATE_FUTURES",
        "question": "Is the funding interval published in the retained contract document?",
        "field": "funding_interval, funding_next_apply, funding_rate",
        "reading": "28,800 s published in the payload; RATE_FRACTION per interval",
        "source_url": "https://www.gate.com/docs/developers/apiv4/en/futures/",
        "doc_section": "Futures - GET /futures/{settle}/contracts/{contract} (Contract)",
        "definition": ("funding_interval | integer | 'Funding application interval, unit in "
                       "seconds'; funding_next_apply | number | 'Next funding time'; funding_rate "
                       "| string | 'Current funding rate'"),
        "applies_to": "per-contract metadata",
        "evidence": [],
        "limitations": [
            "the retained document's funding_rate is the current rate, not a realized settlement "
            "for a closed interval",
        ],
        "payload_applies": True,
        "resolves": ["CAP-GATE-FUNDING-BTC-LINEAR-001"],
    },
    {
        "id": "GATE-BASIS-01",
        "provider": "GATE_DELIVERY",
        "question": "Does the retained delivery payload carry native basis fields?",
        "field": "basis_rate, basis_value",
        "reading": "basis_value = ABSOLUTE_PRICE (native); basis_rate convention undocumented",
        "source_url": "https://www.gate.com/docs/developers/apiv4/en/delivery/",
        "doc_section": "Delivery - GET /delivery/{settle}/contracts/{contract} (DeliveryContract)",
        "definition": ("basis_rate | string | 'Fair basis rate'; basis_value | string | 'Fair basis "
                       "value'; basis_impact_value | string | 'Funding used for calculating impact "
                       "bid, ask price'"),
        "applies_to": "delivery contracts",
        "evidence": ["gate_delivery_contract"],
        "limitations": [
            "the document names the fields 'fair basis rate/value' and states no formula, no "
            "annualization period and no denominator; the basis_rate convention is therefore NOT "
            "established and must not be derived",
            "the retained capture carries both fields, so the earlier CAPTURE_INCOMPLETE "
            "classification is contradicted by its own bytes",
        ],
        "payload_applies": True,
        "resolves": ["CAP-GATE-BASIS-BTC-DELIVERY-001"],
    },
    # ---------------------------------------------------------------- KRAKEN
    {
        "id": "KRKN-INST-01",
        "provider": "KRAKEN_FUTURES",
        "question": "What contract class is PF_XBTUSD?",
        "field": "type, contractSize, base, quote",
        "reading": "flexible_futures (multi-collateral, linear), contractSize 1, base BTC, quote USD",
        "source_url": "https://docs.kraken.com/api/docs/futures-api/trading/get-instruments/",
        "doc_section": "Get instruments - Instrument.type / Instrument.contractSize",
        "definition": ("type: 'flexible_futures — multi-collateral perpetuals and dated futures; "
                       "futures_inverse — inverse perpetuals (BTC-settled)'; contractSize: 'The "
                       "contract size of the Futures.'"),
        "applies_to": "per-instrument metadata; governs PF_ symbols",
        "evidence": ["kraken_instruments"],
        "limitations": [
            "the retained capture's own contract_type label says INVERSE_PERPETUAL, which this "
            "first-party metadata contradicts; the inherited label is wrong and is corrected here",
            "the document defines contractSize without naming its denomination; the base-asset "
            "reading is corroborated by the venue's own ticker definitions (vol24h = sum of "
            "sizes, volumeQuote = sum of size x price) applied to the retained ticker",
        ],
        "payload_applies": True,
        "resolves": ["CAP-KRAKEN-FUNDING-BTC-INVERSE-001", "CAP-KRAKEN-BOOK-BTC-INVERSE-001"],
    },
    {
        "id": "KRKN-FUND-01",
        "provider": "KRAKEN_FUTURES",
        "question": "What are fundingRate and relativeFundingRate, and what is the interval?",
        "field": "fundingRate, relativeFundingRate",
        "reading": "fundingRate = absolute USD-per-contract; relativeFundingRate = dimensionless "
                   "fraction per 1-hour period",
        "source_url": "https://docs.kraken.com/api-reference/market-data/get-tickers",
        "doc_section": "Get tickers - fundingRate / relativeFundingRate; and Kraken Support, "
                       "Linear Multi-M Derivatives contract specifications",
        "definition": ("fundingRate: 'The current absolute funding rate.'; relativeFundingRate: "
                       "'The current relative funding rate.'; websocket ticker: 'relative_funding_"
                       "rate: The absolute funding rate relative to the spot price at the time of "
                       "funding rate calculation.'; support: 'The price difference is calculated "
                       "hourly ... standardised to a per-hour basis. Permissible range per 1 "
                       "hours: [-0.5%, +0.5%]'"),
        "applies_to": "perpetual markets (flexible_futures and futures_inverse)",
        "evidence": ["kraken_funding_history", "kraken_instruments"],
        "limitations": [
            "the tickers document does not itself state the interval; the 1-hour interval rests "
            "on the venue's contract specification page and on the retained historical funding "
            "endpoint, whose published timestamps are hourly",
            "fundingRate is an absolute amount, not a fraction, and must not be read as a rate "
            "fraction",
        ],
        "payload_applies": True,
        "resolves": ["CAP-KRAKEN-FUNDING-BTC-INVERSE-001"],
    },
    {
        "id": "KRKN-BOOK-01",
        "provider": "KRAKEN_FUTURES",
        "question": "What is the order-book level size unit, and what is the documented ordering?",
        "field": "orderBook.bids[i][1], orderBook.asks[i][1], ordering",
        "reading": "size = base asset (BTC); documented bids DESCENDING, observed bids ASCENDING",
        "source_url": "https://docs.kraken.com/api-reference/market-data/get-orderbook",
        "doc_section": "Get orderbook - OrderBook.asks / OrderBook.bids",
        "definition": ("asks: 'The first value of the inner list is the ask price, the second is "
                       "the ask size. The outer list is sorted ascending by ask price.'; bids: "
                       "'The first value of the inner list is the bid price, the second is the bid "
                       "size. The outer list is sorted descending by bid price.'"),
        "applies_to": "all listed Futures contracts",
        "evidence": ["kraken_instruments"],
        "limitations": [
            "the retained bytes contradict the documented bid ordering: bid prices ascend from 1 "
            "to 59,900, so a consumer following the document would read price 1 as the best bid",
            "the contemporaneous retained ticker resolves the tie: its bid 59,900 / bidSize 0.1867 "
            "equals the LAST bid level and its ask 59,901 / askSize 0.308 equals the FIRST ask "
            "level, so the true best bid is the maximum-price level",
            "the size unit is not stated on the order-book page; the base-asset reading rests on "
            "contractSize 1 plus the venue's ticker definitions applied to the retained ticker",
        ],
        "payload_applies": True,
        "resolves": ["CAP-KRAKEN-BOOK-BTC-INVERSE-001"],
    },
    {
        "id": "KRKN-METRIC-01",
        "provider": "KRAKEN_FUTURES",
        "question": "Is the analytics liquidity or slippage series unit documented?",
        "field": "data.bid.liquidity05, data.bid.slippage1m",
        "reading": "UNRESOLVED — series names are documented, units are not",
        "source_url": "https://docs.kraken.com/api-reference/analytics/get-liquidity-pool-statistic",
        "doc_section": "Market Analytics - AnalyticsSlippageData / orderbook liquidity schema",
        "definition": ("AnalyticsSlippageData exposes slippage_1k, slippage_10k, slippage_100k, "
                       "slippage_1m as NullableBigDecimal arrays; the orderbook analytics exposes "
                       "liquidity_005, liquidity_01, liquidity_025, liquidity_05, liquidity_10, "
                       "liquidity_100"),
        "applies_to": "Market Analytics orderbook series",
        "evidence": [],
        "limitations": [
            "the schema publishes the band/size labels in the field NAMES and states no unit, no "
            "currency and no denominator for either series",
            "therefore neither the liquidity unit nor the slippage denomination is established; "
            "both are retained unresolved rather than inferred from magnitude",
        ],
        "payload_applies": False,
        "resolves": [],
    },
]

#: Capture-level corrections this lane establishes against the r5 matrix.
CORRECTIONS: list[dict] = [
    {
        "capture_id": "CAP-GATE-BASIS-BTC-DELIVERY-001",
        "r5_classification": "CAPTURE_INCOMPLETE",
        "r5_claim": "'the captured contract detail carries no basis field at all'",
        "measured": ("the retained bytes carry basis_rate \"0.082225\" and basis_value \"360.35\"; "
                     "basis_value equals mark_price - index_price exactly (360.35 = 59,604.94 - "
                     "59,244.59), and the same identity holds in a fresh retrieval"),
        "consequence": ("corrected to READY_FOR_OPERATOR_REVIEW for basis_value as an "
                        "ABSOLUTE_PRICE native reading; basis_rate stays undocumented"),
    },
    {
        "capture_id": "CAP-GATE-FUNDING-BTC-LINEAR-001",
        "r5_classification": "DOCUMENTATION_INCOMPLETE",
        "r5_claim": "'the 8h interval is assumed'; 'funding_interval / funding_next_apply in the payload'",
        "measured": ("the retained bytes carry funding_interval = 28800 and funding_next_apply = "
                     "1795852800; the interval is measured from the payload, not assumed"),
        "consequence": "corrected to READY_FOR_OPERATOR_REVIEW with the interval read from bytes",
    },
    {
        "capture_id": "CAP-GATE-OI-BTC-LINEAR-001",
        "r5_classification": "DOCUMENTATION_INCOMPLETE",
        "r5_claim": "'Gate contract-multiplier table for BTC_USDT' missing",
        "measured": "the retained ticker carries quanto_multiplier \"0.0001\" in the same object as total_size",
        "consequence": "corrected to READY_FOR_OPERATOR_REVIEW; no second endpoint is needed",
    },
    {
        "capture_id": "CAP-KRAKEN-BOOK-BTC-INVERSE-001",
        "r5_classification": "DOCUMENTATION_INCOMPLETE",
        "r5_claim": ("'the retained orderBook levels are not a price-ordered book ... the field "
                     "semantics are unresolved and no transformation is inferred'"),
        "measured": ("the levels ARE price-ordered, in the documented ask direction and against "
                     "the documented bid direction; the price-1 level with size 140 is a real "
                     "resting order, and the ticker proves max-price is the best bid"),
        "consequence": ("reclassified SEMANTIC_CONFLICT: the ordering must be admitted as "
                        "position-independent before any best-price derivation"),
    },
    {
        "capture_id": "CAP-KRAKEN-FUNDING-BTC-INVERSE-001",
        "r5_classification": "DOCUMENTATION_INCOMPLETE",
        "r5_claim": "instrument class INVERSE_PERPETUAL; funding interval undocumented",
        "measured": ("PF_XBTUSD is flexible_futures per the venue's instrument metadata, and the "
                     "funding period is 1 hour per the venue's contract specification and its "
                     "hourly historical funding timestamps"),
        "consequence": "corrected to READY_FOR_OPERATOR_REVIEW with the contract class corrected",
    },
    {
        "capture_id": "CAP-OKX-POSITIONING-BTC-LINEAR-001",
        "r5_classification": "DOCUMENTATION_INCOMPLETE",
        "r5_claim": "'longShortRatio denominator population / account scope' undocumented",
        "measured": ("the documentation DOES distinguish the two Rubik scopes, but both return "
                     "the same [ts, ratio] shape and the capture records no URL or request "
                     "parameters, so this payload's scope is not recoverable"),
        "consequence": ("refined to CAPTURE_INCOMPLETE on provenance: the missing artefact is the "
                        "request scope, not the provider document"),
    },
]
