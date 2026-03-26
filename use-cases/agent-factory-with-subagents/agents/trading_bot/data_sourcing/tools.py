"""Data sourcing tool functions for fetching market data from free APIs.

Pure async functions that fetch price data and OHLCV candles from
CoinGecko and Binance public APIs. These are standalone functions
that get registered as agent tools in agent.py.
"""

from datetime import datetime, timezone
from typing import Optional

import httpx

from ..models import AssetType, OHLCVBar, OHLCVData, PriceData, Timeframe


# ---------------------------------------------------------------------------
# Symbol mapping helpers
# ---------------------------------------------------------------------------

SYMBOL_TO_COINGECKO_ID: dict[str, str] = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
    "BNB": "binancecoin",
    "XRP": "ripple",
    "ADA": "cardano",
    "DOGE": "dogecoin",
    "AVAX": "avalanche-2",
    "DOT": "polkadot",
    "MATIC": "matic-network",
    "LINK": "chainlink",
    "UNI": "uniswap",
    "ATOM": "cosmos",
    "LTC": "litecoin",
    "NEAR": "near",
    "ARB": "arbitrum",
    "OP": "optimism",
    "APT": "aptos",
    "SUI": "sui",
    "FIL": "filecoin",
}

# Timeframe -> Binance kline interval
_TIMEFRAME_TO_BINANCE_INTERVAL: dict[str, str] = {
    "1h": "1h",
    "4h": "4h",
    "1d": "1d",
}

# Reasonable default kline limits per timeframe
_TIMEFRAME_DEFAULT_LIMIT: dict[str, int] = {
    "1h": 168,   # ~7 days of hourly candles
    "4h": 180,   # ~30 days of 4h candles
    "1d": 90,    # ~3 months of daily candles
}


def _map_symbol_to_coingecko_id(symbol: str) -> str:
    """Map a ticker symbol to its CoinGecko API identifier.

    Falls back to the lower-cased symbol when no explicit mapping exists.

    Args:
        symbol: Upper-case ticker symbol (e.g. "BTC").

    Returns:
        str: CoinGecko coin identifier (e.g. "bitcoin").
    """
    return SYMBOL_TO_COINGECKO_ID.get(symbol.upper(), symbol.lower())


# ---------------------------------------------------------------------------
# Public tool functions
# ---------------------------------------------------------------------------


async def fetch_crypto_price(
    client: httpx.AsyncClient,
    symbol: str,
) -> PriceData:
    """Fetch current price data for a cryptocurrency from CoinGecko.

    Args:
        client: Shared async HTTP client.
        symbol: Upper-case ticker symbol (e.g. "BTC").

    Returns:
        PriceData: Current price snapshot including 24h change, volume,
            and market cap.

    Raises:
        httpx.HTTPStatusError: If the API returns a non-2xx status.
        KeyError: If the response payload is missing expected fields.
    """
    coin_id = _map_symbol_to_coingecko_id(symbol)
    url = (
        "https://api.coingecko.com/api/v3/simple/price"
        f"?ids={coin_id}"
        "&vs_currencies=usd"
        "&include_24hr_change=true"
        "&include_24hr_vol=true"
        "&include_market_cap=true"
    )

    try:
        response = await client.get(url)
        response.raise_for_status()
        data = response.json()

        coin_data = data.get(coin_id, {})
        if not coin_data:
            return PriceData(
                symbol=symbol.upper(),
                asset_type=AssetType.CRYPTO,
                current_price=0.0,
                price_change_24h=None,
                volume_24h=None,
                market_cap=None,
                fetched_at=datetime.now(timezone.utc),
            )

        return PriceData(
            symbol=symbol.upper(),
            asset_type=AssetType.CRYPTO,
            current_price=coin_data.get("usd", 0.0),
            price_change_24h=coin_data.get("usd_24h_change"),
            volume_24h=coin_data.get("usd_24h_vol"),
            market_cap=coin_data.get("usd_market_cap"),
            fetched_at=datetime.now(timezone.utc),
        )
    except httpx.HTTPStatusError as exc:
        # Reason: Re-raise HTTP errors so callers can decide on retry logic.
        raise exc
    except Exception as exc:
        # Reason: Return a zeroed-out PriceData so the agent can still
        # report that the fetch failed without crashing the whole pipeline.
        return PriceData(
            symbol=symbol.upper(),
            asset_type=AssetType.CRYPTO,
            current_price=0.0,
            price_change_24h=None,
            volume_24h=None,
            market_cap=None,
            fetched_at=datetime.now(timezone.utc),
        )


async def fetch_crypto_ohlcv(
    client: httpx.AsyncClient,
    symbol: str,
    timeframe: str = "4h",
    days: int = 30,
) -> OHLCVData:
    """Fetch OHLCV candlestick data from the Binance public API.

    Args:
        client: Shared async HTTP client.
        symbol: Upper-case ticker symbol (e.g. "BTC").
        timeframe: Candle interval - one of "1h", "4h", "1d".
        days: Number of days of history to fetch (used to compute limit).

    Returns:
        OHLCVData: Parsed OHLCV bars for the requested symbol and timeframe.

    Raises:
        httpx.HTTPStatusError: If the API returns a non-2xx status.
    """
    interval = _TIMEFRAME_TO_BINANCE_INTERVAL.get(timeframe, "4h")

    # Compute a sensible limit from the requested days
    candles_per_day = {"1h": 24, "4h": 6, "1d": 1}.get(interval, 6)
    limit = min(days * candles_per_day, 1000)  # Binance max is 1000

    binance_symbol = f"{symbol.upper()}USDT"
    url = (
        "https://api.binance.com/api/v3/klines"
        f"?symbol={binance_symbol}"
        f"&interval={interval}"
        f"&limit={limit}"
    )

    try:
        response = await client.get(url)
        response.raise_for_status()
        raw_klines: list[list] = response.json()

        bars: list[OHLCVBar] = []
        for kline in raw_klines:
            # Binance kline format:
            # [0] open_time, [1] open, [2] high, [3] low, [4] close,
            # [5] volume, [6] close_time, ...
            bars.append(
                OHLCVBar(
                    timestamp=datetime.fromtimestamp(
                        kline[0] / 1000, tz=timezone.utc
                    ),
                    open=float(kline[1]),
                    high=float(kline[2]),
                    low=float(kline[3]),
                    close=float(kline[4]),
                    volume=float(kline[5]),
                )
            )

        # Resolve Timeframe enum value
        tf_enum = Timeframe(timeframe) if timeframe in Timeframe._value2member_map_ else Timeframe.FOUR_HOUR

        return OHLCVData(
            symbol=symbol.upper(),
            asset_type=AssetType.CRYPTO,
            timeframe=tf_enum,
            bars=bars,
            fetched_at=datetime.now(timezone.utc),
        )
    except httpx.HTTPStatusError:
        raise
    except Exception:
        # Reason: Return empty OHLCVData so callers get a typed response
        # even when parsing fails.
        tf_enum = Timeframe(timeframe) if timeframe in Timeframe._value2member_map_ else Timeframe.FOUR_HOUR
        return OHLCVData(
            symbol=symbol.upper(),
            asset_type=AssetType.CRYPTO,
            timeframe=tf_enum,
            bars=[],
            fetched_at=datetime.now(timezone.utc),
        )


async def fetch_market_overview(client: httpx.AsyncClient) -> dict:
    """Fetch a high-level overview of the global crypto market from CoinGecko.

    Args:
        client: Shared async HTTP client.

    Returns:
        dict: Simplified market overview with keys:
            - total_market_cap (float): Total crypto market cap in USD.
            - total_volume (float): Total 24h trading volume in USD.
            - btc_dominance (float): Bitcoin dominance percentage.
            - market_cap_change_24h (float): 24h market cap change percentage.
    """
    url = "https://api.coingecko.com/api/v3/global"

    try:
        response = await client.get(url)
        response.raise_for_status()
        data = response.json().get("data", {})

        return {
            "total_market_cap": data.get("total_market_cap", {}).get("usd", 0.0),
            "total_volume": data.get("total_volume", {}).get("usd", 0.0),
            "btc_dominance": data.get("market_cap_percentage", {}).get("btc", 0.0),
            "market_cap_change_24h": data.get(
                "market_cap_change_percentage_24h_usd", 0.0
            ),
        }
    except Exception:
        # Reason: Return zeroed dict so the agent can gracefully report
        # that global data is unavailable.
        return {
            "total_market_cap": 0.0,
            "total_volume": 0.0,
            "btc_dominance": 0.0,
            "market_cap_change_24h": 0.0,
        }
