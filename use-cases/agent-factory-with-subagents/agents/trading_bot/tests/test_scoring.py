"""Tests for shortness rating and trade scoring computation."""

import pytest

from trading_bot.models import (
    AssetType,
    FundamentalSignal,
    MultiTimeframeTechnicalResult,
    OnChainMetrics,
    SentimentData,
    ShortnessRating,
    SignalDirection,
    TechnicalIndicators,
    TechnicalSignal,
    Timeframe,
)
from trading_bot.orchestrator.scoring import (
    _score_rsi,
    _score_macd,
    _score_bb_position,
    _score_trend,
    _score_volume,
    _score_news_sentiment,
    _score_atr,
    compute_shortness_rating,
    compute_trade_direction,
    compute_entry_exit,
)


class TestScoreRSI:
    """Tests for RSI scoring."""

    def test_overbought_high(self):
        """RSI > 80 should score 10."""
        assert _score_rsi(85.0) == 10.0

    def test_overbought_moderate(self):
        """RSI 70-80 should score 7-10."""
        score = _score_rsi(75.0)
        assert 7.0 <= score <= 10.0

    def test_neutral(self):
        """RSI around 50 should score low."""
        score = _score_rsi(50.0)
        assert score < 4.0

    def test_oversold(self):
        """RSI < 30 should score 1 (bad for shorts)."""
        assert _score_rsi(20.0) == 1.0

    def test_none_returns_default(self):
        """None RSI should return neutral 5.0."""
        assert _score_rsi(None) == 5.0


class TestScoreMACD:
    """Tests for MACD histogram scoring."""

    def test_strong_bearish(self):
        """Very negative histogram should score high."""
        assert _score_macd(-150.0) == 9.0

    def test_mild_bearish(self):
        """Mildly negative histogram should score moderate."""
        assert _score_macd(-25.0) == 6.0

    def test_bullish(self):
        """Positive histogram should score low (bad for shorts)."""
        assert _score_macd(75.0) == 1.0

    def test_none_returns_default(self):
        """None histogram should return neutral 5.0."""
        assert _score_macd(None) == 5.0


class TestScoreBBPosition:
    """Tests for Bollinger Band position scoring."""

    def test_above_upper_band(self):
        """Price above upper BB should score high."""
        score = _score_bb_position(69000.0, 68500.0, 67000.0)
        assert score >= 9.0

    def test_at_middle(self):
        """Price at middle BB should score moderate."""
        score = _score_bb_position(67000.0, 68500.0, 67000.0)
        assert score <= 3.0

    def test_none_values(self):
        """None values should return default."""
        assert _score_bb_position(None, 68500.0, 67000.0) == 5.0


class TestScoreNewsSentiment:
    """Tests for news sentiment scoring."""

    def test_strong_bearish(self):
        """Very negative sentiment should score high (good for shorts)."""
        score = _score_news_sentiment(-0.8)
        assert score >= 8.0

    def test_neutral(self):
        """Neutral sentiment should score 5.0."""
        score = _score_news_sentiment(0.0)
        assert score == 5.0

    def test_strong_bullish(self):
        """Very positive sentiment should score low (bad for shorts)."""
        score = _score_news_sentiment(0.8)
        assert score <= 2.0


class TestComputeShortnessRating:
    """Tests for composite shortness rating."""

    def _make_ta_result(
        self, rsi=72.0, macd_hist=-50.0, bb_upper=68500.0, bb_middle=67000.0,
        ema_50=65000.0, ema_200=62000.0, vol=1400.0, vol_sma=1800.0,
        atr=1450.0, alignment=0.8, bias=SignalDirection.SHORT
    ):
        """Helper to create a TA result with specific values."""
        indicators = TechnicalIndicators(
            ema_9=67800.0, ema_21=67200.0, ema_50=ema_50, ema_200=ema_200,
            rsi_14=rsi, macd_line=150.0, macd_signal=200.0,
            macd_histogram=macd_hist, bb_upper=bb_upper, bb_middle=bb_middle,
            bb_lower=65500.0, volume_sma_20=vol_sma, current_volume=vol,
            atr_14=atr,
        )
        signal = TechnicalSignal(
            symbol="BTC", timeframe=Timeframe.FOUR_HOUR,
            indicators=indicators, trend_bias=bias, signal_strength=7.0,
        )
        return MultiTimeframeTechnicalResult(
            symbol="BTC", timeframe_results=[signal],
            overall_bias=bias, timeframe_alignment=alignment,
            ta_short_score=7.0, ta_long_score=3.0,
        )

    def _make_fa_result(self, sentiment=-0.6, short_score=7.2, long_score=3.0):
        """Helper to create an FA result."""
        return FundamentalSignal(
            symbol="BTC", asset_type=AssetType.CRYPTO,
            sentiment=SentimentData(
                symbol="BTC", news_sentiment_score=sentiment,
                headline_count=10, sentiment_label="bearish",
            ),
            overall_sentiment=SignalDirection.SHORT,
            fa_short_score=short_score, fa_long_score=long_score,
        )

    def test_all_bearish_scores_high(self):
        """All bearish indicators should produce a high shortness score."""
        ta = self._make_ta_result(rsi=82.0, macd_hist=-120.0, alignment=0.9)
        fa = self._make_fa_result(sentiment=-0.8, short_score=8.5)
        rating = compute_shortness_rating(ta, fa, 67200.0)
        assert rating.score >= 7.0
        assert rating.grade in ("A+", "A", "B+")

    def test_all_bullish_scores_low(self):
        """All bullish indicators should produce a low shortness score."""
        ta = self._make_ta_result(
            rsi=30.0, macd_hist=100.0, ema_50=66000.0, ema_200=62000.0,
            vol=2500.0, vol_sma=1800.0, alignment=0.1,
            bias=SignalDirection.LONG,
        )
        fa = self._make_fa_result(sentiment=0.7, short_score=2.0, long_score=8.0)
        rating = compute_shortness_rating(ta, fa, 67200.0)
        assert rating.score <= 4.0

    def test_mixed_signals_moderate(self):
        """Mixed signals should produce moderate score."""
        ta = self._make_ta_result(rsi=55.0, macd_hist=-10.0, alignment=0.5)
        fa = self._make_fa_result(sentiment=0.0, short_score=5.0)
        rating = compute_shortness_rating(ta, fa, 67200.0)
        assert 3.0 <= rating.score <= 7.0

    def test_rating_has_components(self):
        """Rating should include component breakdown."""
        ta = self._make_ta_result()
        fa = self._make_fa_result()
        rating = compute_shortness_rating(ta, fa, 67200.0)
        assert "rsi_overbought" in rating.components
        assert "news_sentiment" in rating.components
        assert len(rating.components) == 8


class TestComputeTradeDirection:
    """Tests for trade direction computation."""

    def test_strong_short_signal(self):
        """Strong bearish signals should return SHORT."""
        ta = MultiTimeframeTechnicalResult(
            symbol="BTC", ta_short_score=8.0, ta_long_score=2.0,
            overall_bias=SignalDirection.SHORT,
        )
        fa = FundamentalSignal(
            symbol="BTC", asset_type=AssetType.CRYPTO,
            sentiment=SentimentData(symbol="BTC"),
            fa_short_score=7.5, fa_long_score=2.5,
        )
        direction, score, confidence = compute_trade_direction(ta, fa)
        assert direction == SignalDirection.SHORT
        assert score >= 7.0

    def test_strong_long_signal(self):
        """Strong bullish signals should return LONG."""
        ta = MultiTimeframeTechnicalResult(
            symbol="ETH", ta_short_score=2.0, ta_long_score=8.0,
            overall_bias=SignalDirection.LONG,
        )
        fa = FundamentalSignal(
            symbol="ETH", asset_type=AssetType.CRYPTO,
            sentiment=SentimentData(symbol="ETH"),
            fa_short_score=2.5, fa_long_score=7.5,
        )
        direction, score, confidence = compute_trade_direction(ta, fa)
        assert direction == SignalDirection.LONG
        assert score >= 7.0

    def test_conflicting_signals_neutral(self):
        """Conflicting TA/FA should return NEUTRAL."""
        ta = MultiTimeframeTechnicalResult(
            symbol="SOL", ta_short_score=5.5, ta_long_score=5.0,
        )
        fa = FundamentalSignal(
            symbol="SOL", asset_type=AssetType.CRYPTO,
            sentiment=SentimentData(symbol="SOL"),
            fa_short_score=5.0, fa_long_score=5.5,
        )
        direction, _, _ = compute_trade_direction(ta, fa)
        assert direction == SignalDirection.NEUTRAL


class TestComputeEntryExit:
    """Tests for entry/exit level computation."""

    def test_short_levels(self):
        """SHORT: stop above entry, targets below."""
        levels = compute_entry_exit(SignalDirection.SHORT, 67200.0, 1450.0, 5)
        assert levels["entry"] == 67200.0
        assert levels["stop_loss"] > 67200.0
        assert levels["tp1"] < 67200.0
        assert levels["tp2"] < levels["tp1"]

    def test_long_levels(self):
        """LONG: stop below entry, targets above."""
        levels = compute_entry_exit(SignalDirection.LONG, 3420.0, 80.0, 5)
        assert levels["entry"] == 3420.0
        assert levels["stop_loss"] < 3420.0
        assert levels["tp1"] > 3420.0

    def test_aggressive_play_at_high_risk(self):
        """Risk > 6 should include TP3 and aggressive levels."""
        levels = compute_entry_exit(SignalDirection.SHORT, 67200.0, 1450.0, 8)
        assert levels["tp3"] is not None
        assert levels["aggressive_stop"] is not None

    def test_no_aggressive_at_low_risk(self):
        """Risk <= 6 should NOT include TP3 or aggressive levels."""
        levels = compute_entry_exit(SignalDirection.SHORT, 67200.0, 1450.0, 5)
        assert levels["tp3"] is None
        assert levels["aggressive_stop"] is None

    def test_neutral_returns_current_price(self):
        """NEUTRAL direction should return entry=stop=tp1=current_price."""
        levels = compute_entry_exit(SignalDirection.NEUTRAL, 142.0, 5.0, 5)
        assert levels["entry"] == 142.0
        assert levels["stop_loss"] == 142.0

    def test_none_atr_uses_default(self):
        """None ATR should use 2% of price as default."""
        levels = compute_entry_exit(SignalDirection.LONG, 100.0, None, 5)
        assert levels["stop_loss"] < 100.0
        assert levels["tp1"] > 100.0
