"""Shared test fixtures for Trading Bot tests."""

import pytest
from datetime import datetime, timedelta

from trading_bot.models import (
    AssetType,
    OHLCVBar,
    OHLCVData,
    PriceData,
    SignalDirection,
    Timeframe,
    TechnicalIndicators,
    TechnicalSignal,
    SentimentData,
    OnChainMetrics,
    FundamentalSignal,
    ShortnessRating,
    TradeScenario,
    UserProfile,
)


@pytest.fixture
def sample_ohlcv_bars():
    """Generate realistic OHLCV bars for BTC."""
    base_time = datetime(2026, 3, 25, 12, 0, 0)
    bars = []
    prices = [
        (67000, 67500, 66800, 67200, 1500.0),
        (67200, 67800, 67000, 67600, 1200.0),
        (67600, 68200, 67400, 67100, 1800.0),
        (67100, 67300, 66500, 66800, 2000.0),
        (66800, 67000, 66200, 66500, 1600.0),
    ]
    for i, (o, h, l, c, v) in enumerate(prices):
        bars.append(
            OHLCVBar(
                timestamp=base_time + timedelta(hours=i * 4),
                open=o,
                high=h,
                low=l,
                close=c,
                volume=v,
            )
        )
    return bars


@pytest.fixture
def sample_price_data():
    """Sample BTC price data."""
    return PriceData(
        symbol="BTC",
        asset_type=AssetType.CRYPTO,
        current_price=67200.0,
        price_change_24h=-1.5,
        volume_24h=28000000000.0,
        market_cap=1320000000000.0,
    )


@pytest.fixture
def sample_technical_indicators():
    """Sample technical indicators showing overbought conditions."""
    return TechnicalIndicators(
        ema_9=67800.0,
        ema_21=67200.0,
        ema_50=65500.0,
        ema_200=62000.0,
        rsi_14=72.3,
        macd_line=150.0,
        macd_signal=200.0,
        macd_histogram=-50.0,
        bb_upper=68500.0,
        bb_middle=67000.0,
        bb_lower=65500.0,
        bb_bandwidth=0.045,
        volume_sma_20=1800.0,
        current_volume=1400.0,
        atr_14=1450.0,
        stoch_rsi_k=82.0,
        stoch_rsi_d=78.0,
    )


@pytest.fixture
def sample_technical_signal(sample_technical_indicators):
    """Sample technical signal for BTC (bearish)."""
    return TechnicalSignal(
        symbol="BTC",
        timeframe=Timeframe.FOUR_HOUR,
        indicators=sample_technical_indicators,
        patterns_detected=["bearish_rsi_divergence", "bollinger_rejection"],
        trend_bias=SignalDirection.SHORT,
        signal_strength=7.8,
        analysis_summary="Overbought RSI with bearish divergence, BB rejection",
    )


@pytest.fixture
def sample_sentiment_data():
    """Sample bearish sentiment data."""
    return SentimentData(
        symbol="BTC",
        news_sentiment_score=-0.6,
        headline_count=15,
        top_headlines=[
            "Bitcoin faces regulatory pressure",
            "Exchange inflows surge as whales move BTC",
        ],
        sentiment_label="bearish",
    )


@pytest.fixture
def sample_fundamental_signal(sample_sentiment_data):
    """Sample fundamental signal (bearish)."""
    return FundamentalSignal(
        symbol="BTC",
        asset_type=AssetType.CRYPTO,
        sentiment=sample_sentiment_data,
        on_chain=OnChainMetrics(
            symbol="BTC",
            market_cap_change_24h=-2.3,
            volume_change_24h=-15.0,
            fear_greed_index=35,
            fear_greed_label="Fear",
        ),
        overall_sentiment=SignalDirection.SHORT,
        fa_short_score=7.2,
        fa_long_score=3.0,
        analysis_summary="Negative sentiment with declining on-chain activity",
    )


@pytest.fixture
def sample_shortness_rating():
    """Sample shortness rating."""
    return ShortnessRating(
        score=8.2,
        grade="A",
        components={
            "rsi_overbought": 8.5,
            "macd_bearish": 7.0,
            "bb_position": 8.0,
            "trend": 6.5,
            "volume_decline": 7.5,
            "news_sentiment": 8.0,
            "atr_volatility": 7.0,
            "timeframe_alignment": 9.0,
        },
        reasoning="Strong overbought conditions with multi-timeframe bearish alignment",
    )


@pytest.fixture
def sample_trade_scenario(sample_shortness_rating):
    """Sample SHORT trade scenario for BTC."""
    return TradeScenario(
        symbol="BTC",
        asset_type=AssetType.CRYPTO,
        direction=SignalDirection.SHORT,
        timeframe="4h",
        entry_price=67200.0,
        stop_loss=68100.0,
        take_profit_1=64500.0,
        take_profit_2=62100.0,
        risk_reward_ratio=2.8,
        score=8.2,
        shortness_rating=sample_shortness_rating,
        confidence=74.0,
        technical_summary="RSI 78 overbought, MACD bearish cross, upper BB rejection",
        fundamental_summary="Negative sentiment, exchange inflows rising",
        reasoning="Mean reversion likely with declining volume on rally",
    )


@pytest.fixture
def sample_user_profile():
    """Sample aggressive user profile."""
    return UserProfile(
        chat_id="123456789",
        risk_tolerance=7,
        watchlist_crypto=["BTC", "ETH", "SOL"],
    )
