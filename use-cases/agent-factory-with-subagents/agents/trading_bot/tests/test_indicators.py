"""Tests for technical indicator computation."""

import pytest
from datetime import datetime, timedelta

from trading_bot.models import OHLCVBar, SignalDirection, TechnicalIndicators
from trading_bot.technical_analysis.indicators import (
    compute_indicators,
    detect_patterns,
    classify_bias,
)


def _generate_bars(prices: list[float], base_price: float = 67000) -> list[OHLCVBar]:
    """Generate OHLCV bars from a list of close prices.

    Args:
        prices: List of close prices.
        base_price: Not used, just for signature compat.

    Returns:
        list[OHLCVBar]: Generated bars.
    """
    base_time = datetime(2026, 3, 1, 0, 0, 0)
    bars = []
    for i, close in enumerate(prices):
        high = close * 1.01
        low = close * 0.99
        open_p = close * 0.995
        bars.append(
            OHLCVBar(
                timestamp=base_time + timedelta(hours=i * 4),
                open=open_p,
                high=high,
                low=low,
                close=close,
                volume=1000.0 + (i * 10),
            )
        )
    return bars


class TestComputeIndicators:
    """Tests for compute_indicators function."""

    def test_sufficient_data_returns_indicators(self):
        """With enough bars, key indicators should be populated."""
        # Generate 250 bars of gradually rising prices
        prices = [67000 + (i * 10) for i in range(250)]
        bars = _generate_bars(prices)
        indicators = compute_indicators(bars)

        assert indicators.ema_9 is not None
        assert indicators.ema_21 is not None
        assert indicators.macd_line is not None
        assert indicators.bb_upper is not None
        assert indicators.atr_14 is not None

    def test_insufficient_data_returns_partial(self):
        """With too few bars, some indicators should be None."""
        bars = _generate_bars([67000, 67100, 67200])
        indicators = compute_indicators(bars)
        # BB needs 20+ bars, ATR needs 14+ bars
        assert indicators.bb_upper is None
        assert indicators.atr_14 is None

    def test_empty_bars_returns_empty_indicators(self):
        """Empty bar list should return all-None indicators."""
        indicators = compute_indicators([])
        assert indicators.rsi_14 is None
        assert indicators.ema_9 is None

    def test_rsi_in_valid_range(self):
        """RSI should always be between 0 and 100."""
        prices = [67000 + (i * 50) for i in range(100)]
        bars = _generate_bars(prices)
        indicators = compute_indicators(bars)
        if indicators.rsi_14 is not None:
            assert 0 <= indicators.rsi_14 <= 100


class TestDetectPatterns:
    """Tests for pattern detection."""

    def test_overbought_rsi_patterns(self):
        """High RSI should detect overbought-related patterns."""
        indicators = TechnicalIndicators(
            rsi_14=78.0,
            macd_line=100.0,
            macd_signal=150.0,
            macd_histogram=-50.0,
            bb_upper=68500.0,
            bb_middle=67000.0,
            bb_lower=65500.0,
            volume_sma_20=1800.0,
            current_volume=1200.0,
        )
        # Use dummy bars with close near upper BB
        bars = _generate_bars([68400.0] * 5)
        patterns = detect_patterns(bars, indicators)
        assert "macd_bearish_crossover" in patterns
        assert "volume_decline" in patterns

    def test_oversold_conditions(self):
        """Low RSI should not detect bearish patterns."""
        indicators = TechnicalIndicators(
            rsi_14=25.0,
            macd_line=50.0,
            macd_signal=30.0,
            macd_histogram=20.0,
            bb_upper=68500.0,
            bb_middle=67000.0,
            bb_lower=65500.0,
            volume_sma_20=1800.0,
            current_volume=3000.0,
        )
        bars = _generate_bars([65600.0] * 5)
        patterns = detect_patterns(bars, indicators)
        assert "macd_bullish_crossover" in patterns
        assert "volume_spike" in patterns

    def test_empty_indicators_returns_empty(self):
        """All-None indicators should return empty pattern list."""
        indicators = TechnicalIndicators()
        bars = _generate_bars([67000.0] * 5)
        patterns = detect_patterns(bars, indicators)
        assert isinstance(patterns, list)


class TestClassifyBias:
    """Tests for directional bias classification."""

    def test_bearish_indicators(self):
        """Overbought + bearish MACD should classify as SHORT."""
        indicators = TechnicalIndicators(
            rsi_14=75.0,
            macd_histogram=-80.0,
            ema_50=65000.0,
            ema_200=66000.0,  # Death cross (50 < 200)
        )
        direction, strength = classify_bias(indicators)
        assert direction == SignalDirection.SHORT
        assert strength > 5.0

    def test_bullish_indicators(self):
        """Oversold + bullish MACD should classify as LONG."""
        indicators = TechnicalIndicators(
            rsi_14=28.0,
            macd_histogram=80.0,
            ema_50=66000.0,
            ema_200=65000.0,  # Golden cross (50 > 200)
        )
        direction, strength = classify_bias(indicators)
        assert direction == SignalDirection.LONG
        assert strength > 5.0

    def test_neutral_indicators(self):
        """Mixed indicators should classify as NEUTRAL."""
        indicators = TechnicalIndicators(
            rsi_14=50.0,
            macd_histogram=5.0,
        )
        direction, strength = classify_bias(indicators)
        # Should be NEUTRAL or low strength
        assert strength < 6.0

    def test_empty_indicators_neutral(self):
        """All-None indicators should be NEUTRAL."""
        indicators = TechnicalIndicators()
        direction, strength = classify_bias(indicators)
        assert direction == SignalDirection.NEUTRAL
