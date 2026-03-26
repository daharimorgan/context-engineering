"""Tools for fundamental analysis - news sentiment and on-chain data.

Provides async functions for fetching news sentiment from CryptoPanic,
market data from CoinGecko, and the Fear & Greed Index from Alternative.me.
"""

import logging
from typing import Optional

import httpx

from ..models import (
    AssetType,
    FundamentalSignal,
    OnChainMetrics,
    SentimentData,
    SignalDirection,
)

logger = logging.getLogger(__name__)

# Mapping from common ticker symbols to CoinGecko coin IDs.
SYMBOL_TO_COINGECKO_ID: dict[str, str] = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
    "BNB": "binancecoin",
    "ADA": "cardano",
    "DOGE": "dogecoin",
    "AVAX": "avalanche-2",
    "DOT": "polkadot",
    "MATIC": "matic-network",
    "LINK": "chainlink",
}


async def fetch_cryptopanic_news(
    client: httpx.AsyncClient,
    symbol: str,
    api_key: Optional[str] = None,
) -> SentimentData:
    """Fetch hot news from CryptoPanic and compute a simple sentiment score.

    Args:
        client: Shared async HTTP client.
        symbol: Crypto ticker symbol (e.g. "BTC").
        api_key: CryptoPanic API auth token. If ``None``, returns empty data.

    Returns:
        SentimentData: Aggregated sentiment from recent headlines.
    """
    if not api_key:
        return SentimentData(
            symbol=symbol,
            news_sentiment_score=0.0,
            headline_count=0,
            top_headlines=["No CryptoPanic API key provided"],
            sentiment_label="neutral",
        )

    url = (
        f"https://cryptopanic.com/api/free/v1/posts/"
        f"?auth_token={api_key}&currencies={symbol}&kind=news&filter=hot"
    )

    try:
        response = await client.get(url)
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("CryptoPanic request failed for %s: %s", symbol, exc)
        return SentimentData(
            symbol=symbol,
            news_sentiment_score=0.0,
            headline_count=0,
            top_headlines=[f"Error fetching news: {exc}"],
            sentiment_label="neutral",
        )

    posts = data.get("results", [])
    if not posts:
        return SentimentData(
            symbol=symbol,
            news_sentiment_score=0.0,
            headline_count=0,
            top_headlines=["No recent hot news found"],
            sentiment_label="neutral",
        )

    # Reason: CryptoPanic free API provides a votes dict with sentiment counts.
    positive = 0
    negative = 0
    neutral = 0
    top_headlines: list[str] = []

    for post in posts[:20]:
        title = post.get("title", "")
        if title:
            top_headlines.append(title)

        votes = post.get("votes", {})
        positive += votes.get("positive", 0)
        negative += votes.get("negative", 0)
        neutral += votes.get("important", 0) + votes.get("saved", 0)

    total_votes = positive + negative + neutral
    if total_votes > 0:
        sentiment_score = (positive - negative) / total_votes
    else:
        sentiment_score = 0.0

    # Clamp to [-1, 1]
    sentiment_score = max(-1.0, min(1.0, sentiment_score))

    if sentiment_score > 0.2:
        label = "bullish"
    elif sentiment_score < -0.2:
        label = "bearish"
    else:
        label = "neutral"

    return SentimentData(
        symbol=symbol,
        news_sentiment_score=round(sentiment_score, 4),
        headline_count=len(posts),
        top_headlines=top_headlines[:5],
        sentiment_label=label,
    )


async def fetch_coingecko_market_data(
    client: httpx.AsyncClient,
    symbol: str,
) -> OnChainMetrics:
    """Fetch market and on-chain data from the CoinGecko free API.

    Args:
        client: Shared async HTTP client.
        symbol: Crypto ticker symbol (e.g. "ETH").

    Returns:
        OnChainMetrics: Parsed market / supply metrics.
    """
    coin_id = SYMBOL_TO_COINGECKO_ID.get(symbol.upper())
    if not coin_id:
        logger.warning("No CoinGecko mapping for symbol %s", symbol)
        return OnChainMetrics(symbol=symbol)

    url = (
        f"https://api.coingecko.com/api/v3/coins/{coin_id}"
        f"?localization=false&tickers=false"
        f"&community_data=false&developer_data=false"
    )

    try:
        response = await client.get(url)
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("CoinGecko request failed for %s: %s", symbol, exc)
        return OnChainMetrics(symbol=symbol)

    market = data.get("market_data", {})

    return OnChainMetrics(
        symbol=symbol,
        market_cap_change_24h=market.get("market_cap_change_percentage_24h"),
        volume_change_24h=market.get("total_volume", {}).get("usd"),
        circulating_supply=market.get("circulating_supply"),
        total_supply=market.get("total_supply"),
        ath=market.get("ath", {}).get("usd"),
        ath_change_percentage=market.get("ath_change_percentage", {}).get("usd"),
    )


async def fetch_fear_greed_index(
    client: httpx.AsyncClient,
) -> tuple[int, str]:
    """Fetch the latest Crypto Fear & Greed Index value.

    Args:
        client: Shared async HTTP client.

    Returns:
        tuple[int, str]: ``(value, classification)`` e.g. ``(35, "Fear")``.
    """
    url = "https://api.alternative.me/fng/?limit=1"

    try:
        response = await client.get(url)
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Fear & Greed Index request failed: %s", exc)
        return (50, "Neutral")

    entries = data.get("data", [])
    if not entries:
        return (50, "Neutral")

    entry = entries[0]
    value = int(entry.get("value", 50))
    classification = entry.get("value_classification", "Neutral")

    return (value, classification)


async def build_fundamental_signal(
    client: httpx.AsyncClient,
    symbol: str,
    asset_type: AssetType,
    api_key: Optional[str] = None,
) -> FundamentalSignal:
    """Orchestrate all fundamental data fetches and produce a combined signal.

    Calls :func:`fetch_cryptopanic_news`, :func:`fetch_coingecko_market_data`,
    and :func:`fetch_fear_greed_index` concurrently, then computes short and
    long opportunity scores.

    Args:
        client: Shared async HTTP client.
        symbol: Asset ticker symbol (e.g. "BTC").
        asset_type: Whether the asset is crypto or stock.
        api_key: Optional CryptoPanic API key.

    Returns:
        FundamentalSignal: Combined fundamental analysis signal.
    """
    import asyncio

    sentiment_task = fetch_cryptopanic_news(client, symbol, api_key)
    on_chain_task = fetch_coingecko_market_data(client, symbol)
    fng_task = fetch_fear_greed_index(client)

    sentiment, on_chain, (fng_value, fng_label) = await asyncio.gather(
        sentiment_task, on_chain_task, fng_task
    )

    # Attach fear/greed data to on-chain metrics.
    on_chain.fear_greed_index = fng_value
    on_chain.fear_greed_label = fng_label

    # --- Score computation ---
    # Reason: We derive short/long scores from sentiment polarity and
    # fear/greed level.  Fear + bearish sentiment favours shorts; greed +
    # bullish sentiment favours longs.
    sentiment_score = sentiment.news_sentiment_score  # -1 to 1
    fng_normalized = fng_value / 100.0  # 0 to 1 (0 = extreme fear)

    # Long score: higher when sentiment is positive and market is greedy.
    fa_long_score = round(
        max(0.0, min(10.0, 5.0 + sentiment_score * 3.0 + (fng_normalized - 0.5) * 4.0)),
        2,
    )

    # Short score: higher when sentiment is negative and market is fearful.
    fa_short_score = round(
        max(0.0, min(10.0, 5.0 - sentiment_score * 3.0 - (fng_normalized - 0.5) * 4.0)),
        2,
    )

    # ATH proximity bonus for short score (if far below ATH, less short appeal).
    if on_chain.ath_change_percentage is not None:
        ath_pct = on_chain.ath_change_percentage  # negative value
        if ath_pct > -10:
            # Near ATH - slightly boost short score.
            fa_short_score = min(10.0, fa_short_score + 1.0)
        elif ath_pct < -60:
            # Well below ATH - slightly boost long score.
            fa_long_score = min(10.0, fa_long_score + 1.0)

    # Determine overall sentiment direction.
    if fa_long_score - fa_short_score > 1.5:
        overall = SignalDirection.LONG
    elif fa_short_score - fa_long_score > 1.5:
        overall = SignalDirection.SHORT
    else:
        overall = SignalDirection.NEUTRAL

    summary_parts = [
        f"Sentiment: {sentiment.sentiment_label} ({sentiment.news_sentiment_score:.2f})",
        f"Fear/Greed: {fng_value} ({fng_label})",
    ]
    if on_chain.ath_change_percentage is not None:
        summary_parts.append(f"ATH change: {on_chain.ath_change_percentage:.1f}%")
    if on_chain.market_cap_change_24h is not None:
        summary_parts.append(
            f"Market cap 24h: {on_chain.market_cap_change_24h:+.2f}%"
        )

    return FundamentalSignal(
        symbol=symbol,
        asset_type=asset_type,
        sentiment=sentiment,
        on_chain=on_chain,
        overall_sentiment=overall,
        fa_short_score=fa_short_score,
        fa_long_score=fa_long_score,
        analysis_summary=" | ".join(summary_parts),
    )
