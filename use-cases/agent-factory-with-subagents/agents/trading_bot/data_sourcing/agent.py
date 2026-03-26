"""Data Sourcing Agent for Trading Bot Multi-Agent System.

Fetches live price data and OHLCV candles from crypto/stock APIs.
Uses thin tool wrappers that delegate to the pure functions in tools.py.
"""

from pydantic_ai import Agent, RunContext

from ..dependencies import TradingBotDependencies
from ..providers import get_llm_model
from .tools import (
    fetch_crypto_ohlcv,
    fetch_crypto_price,
    fetch_market_overview,
)


# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

DATA_SOURCING_PROMPT = (
    "You are a data sourcing agent responsible for fetching live market data "
    "for the trading bot system. Your job is to retrieve accurate, up-to-date "
    "price information and OHLCV candlestick data for crypto assets.\n\n"
    "Available capabilities:\n"
    "- Fetch current price, 24h change, volume, and market cap for any crypto.\n"
    "- Fetch OHLCV candle data at 1h, 4h, or 1d timeframes.\n"
    "- Fetch a global crypto market overview.\n\n"
    "When asked for data:\n"
    "1. Identify which symbols and timeframes are needed.\n"
    "2. Call the appropriate tool(s) to fetch the data.\n"
    "3. Return the results clearly, noting any errors or missing data.\n\n"
    "Always use standard upper-case ticker symbols (BTC, ETH, SOL, etc.)."
)


# ---------------------------------------------------------------------------
# Agent definition
# ---------------------------------------------------------------------------

data_sourcing_agent = Agent(
    get_llm_model(),
    deps_type=TradingBotDependencies,
    system_prompt=DATA_SOURCING_PROMPT,
)


# ---------------------------------------------------------------------------
# Tool registrations (thin wrappers around pure functions in tools.py)
# ---------------------------------------------------------------------------


@data_sourcing_agent.tool
async def get_crypto_price(
    ctx: RunContext[TradingBotDependencies],
    symbol: str,
) -> str:
    """Fetch current price data for a cryptocurrency.

    Args:
        ctx: Agent run context with dependencies.
        symbol: Upper-case ticker symbol (e.g. "BTC", "ETH", "SOL").

    Returns:
        str: JSON-like summary of price data for the requested symbol.
    """
    price_data = await fetch_crypto_price(ctx.deps.http_client, symbol)
    return (
        f"Symbol: {price_data.symbol} | "
        f"Price: ${price_data.current_price:,.2f} | "
        f"24h Change: {price_data.price_change_24h or 0:.2f}% | "
        f"24h Volume: ${price_data.volume_24h or 0:,.0f} | "
        f"Market Cap: ${price_data.market_cap or 0:,.0f}"
    )


@data_sourcing_agent.tool
async def get_crypto_ohlcv(
    ctx: RunContext[TradingBotDependencies],
    symbol: str,
    timeframe: str = "4h",
    days: int = 30,
) -> str:
    """Fetch OHLCV candlestick data for a cryptocurrency.

    Args:
        ctx: Agent run context with dependencies.
        symbol: Upper-case ticker symbol (e.g. "BTC").
        timeframe: Candle interval - "1h", "4h", or "1d".
        days: Number of days of history to retrieve.

    Returns:
        str: Summary of the retrieved OHLCV data.
    """
    ohlcv = await fetch_crypto_ohlcv(ctx.deps.http_client, symbol, timeframe, days)

    if not ohlcv.bars:
        return f"No OHLCV data available for {symbol} at {timeframe} timeframe."

    latest = ohlcv.bars[-1]
    earliest = ohlcv.bars[0]
    return (
        f"Symbol: {ohlcv.symbol} | Timeframe: {ohlcv.timeframe.value} | "
        f"Bars: {len(ohlcv.bars)} | "
        f"Range: {earliest.timestamp.strftime('%Y-%m-%d %H:%M')} -> "
        f"{latest.timestamp.strftime('%Y-%m-%d %H:%M')} | "
        f"Latest Close: ${latest.close:,.2f} | "
        f"Latest Volume: {latest.volume:,.0f}"
    )


@data_sourcing_agent.tool
async def get_market_overview(
    ctx: RunContext[TradingBotDependencies],
) -> str:
    """Fetch a global crypto market overview.

    Args:
        ctx: Agent run context with dependencies.

    Returns:
        str: Summary of global crypto market statistics.
    """
    overview = await fetch_market_overview(ctx.deps.http_client)
    return (
        f"Total Market Cap: ${overview['total_market_cap']:,.0f} | "
        f"Total 24h Volume: ${overview['total_volume']:,.0f} | "
        f"BTC Dominance: {overview['btc_dominance']:.1f}% | "
        f"Market Cap 24h Change: {overview['market_cap_change_24h']:.2f}%"
    )
