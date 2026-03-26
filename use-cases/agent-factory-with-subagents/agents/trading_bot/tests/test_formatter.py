"""Tests for message formatting."""

import pytest

from trading_bot.models import (
    AssetType,
    ShortnessRating,
    SignalDirection,
    TradeScenario,
    TradingScanResult,
)
from trading_bot.delivery.formatter import (
    format_trade_scenario,
    format_scan_summary,
    format_shortness_rating,
    _format_price,
    _pct_change,
    _direction_emoji,
)


class TestFormatPrice:
    """Tests for price formatting."""

    def test_large_price(self):
        """BTC-range prices should have comma separators."""
        assert _format_price(67200.0) == "$67,200.00"

    def test_small_price(self):
        """Small prices should show more decimals."""
        assert _format_price(0.168) == "$0.1680"

    def test_very_small_price(self):
        """Very small prices should show 6 decimals."""
        assert _format_price(0.00002345) == "$0.000023"

    def test_none_price(self):
        """None should return N/A."""
        assert _format_price(None) == "N/A"


class TestPctChange:
    """Tests for percentage change calculation."""

    def test_positive_change(self):
        """Increase should show positive %."""
        assert _pct_change(100.0, 105.0) == "+5.0%"

    def test_negative_change(self):
        """Decrease should show negative %."""
        assert _pct_change(100.0, 97.0) == "-3.0%"

    def test_zero_entry(self):
        """Zero entry should return 0%."""
        assert _pct_change(0, 100.0) == "0%"


class TestDirectionEmoji:
    """Tests for direction emoji mapping."""

    def test_short_is_red(self):
        assert _direction_emoji(SignalDirection.SHORT) == "🔴"

    def test_long_is_green(self):
        assert _direction_emoji(SignalDirection.LONG) == "🟢"

    def test_neutral_is_white(self):
        assert _direction_emoji(SignalDirection.NEUTRAL) == "⚪"


class TestFormatTradeScenario:
    """Tests for trade scenario formatting."""

    def test_short_signal_contains_key_info(self, sample_trade_scenario):
        """SHORT signal should contain all key elements."""
        msg = format_trade_scenario(sample_trade_scenario)
        assert "SHORT" in msg
        assert "BTC" in msg
        assert "Entry" in msg
        assert "Stop Loss" in msg
        assert "TP1" in msg
        assert "R/R" in msg

    def test_long_signal_format(self):
        """LONG signal should have green emoji and LONG label."""
        scenario = TradeScenario(
            symbol="ETH",
            asset_type=AssetType.CRYPTO,
            direction=SignalDirection.LONG,
            entry_price=3420.0,
            stop_loss=3340.0,
            take_profit_1=3580.0,
            risk_reward_ratio=2.0,
            score=7.5,
            confidence=72.0,
        )
        msg = format_trade_scenario(scenario)
        assert "🟢" in msg
        assert "LONG" in msg
        assert "ETH" in msg

    def test_aggressive_play_included(self):
        """Aggressive play section should appear when set."""
        scenario = TradeScenario(
            symbol="BTC",
            asset_type=AssetType.CRYPTO,
            direction=SignalDirection.SHORT,
            entry_price=67200.0,
            stop_loss=68100.0,
            take_profit_1=64500.0,
            risk_reward_ratio=2.8,
            score=8.2,
            confidence=74.0,
            aggressive_entry="3x leverage",
            aggressive_stop=67800.0,
            aggressive_target=60500.0,
        )
        msg = format_trade_scenario(scenario)
        assert "Aggressive Play" in msg
        assert "3x leverage" in msg

    def test_shortness_rating_in_short_signal(self, sample_trade_scenario):
        """SHORT signals should show shortness rating."""
        msg = format_trade_scenario(sample_trade_scenario)
        assert "Shortness" in msg


class TestFormatScanSummary:
    """Tests for scan summary formatting."""

    def test_summary_with_trades(self, sample_trade_scenario):
        """Summary should list all scanned assets."""
        result = TradingScanResult(
            risk_tolerance=7,
            scenarios=[sample_trade_scenario],
            best_trade=sample_trade_scenario,
            assets_scanned=5,
        )
        msg = format_scan_summary(result)
        assert "Watchlist Scan" in msg
        assert "Risk: 7/10" in msg
        assert "BTC" in msg
        assert "Best Trade" in msg
        assert "5 assets" in msg

    def test_empty_scan(self):
        """Empty scan should show 'No trade signals'."""
        result = TradingScanResult(risk_tolerance=5, assets_scanned=3)
        msg = format_scan_summary(result)
        assert "No trade signals" in msg

    def test_neutral_asset_format(self):
        """Neutral assets should show 'No clear setup'."""
        scenario = TradeScenario(
            symbol="AVAX",
            asset_type=AssetType.CRYPTO,
            direction=SignalDirection.NEUTRAL,
            entry_price=35.0,
            stop_loss=35.0,
            take_profit_1=35.0,
            risk_reward_ratio=0.0,
            score=0.0,
            confidence=0.0,
        )
        result = TradingScanResult(
            risk_tolerance=5,
            scenarios=[scenario],
            assets_scanned=1,
        )
        msg = format_scan_summary(result)
        assert "NEUTRAL" in msg
        assert "No clear setup" in msg


class TestFormatShortnessRating:
    """Tests for shortness rating formatting."""

    def test_rating_contains_score(self, sample_shortness_rating):
        """Rating should show score and grade."""
        msg = format_shortness_rating(sample_shortness_rating)
        assert "8.2/10" in msg
        assert "(A)" in msg

    def test_rating_contains_components(self, sample_shortness_rating):
        """Rating should list component scores."""
        msg = format_shortness_rating(sample_shortness_rating)
        assert "Rsi Overbought" in msg
        assert "News Sentiment" in msg

    def test_rating_contains_bar(self, sample_shortness_rating):
        """Rating should show a visual bar."""
        msg = format_shortness_rating(sample_shortness_rating)
        assert "█" in msg
