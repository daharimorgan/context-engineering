"""Tests for Trading Bot Pydantic models."""

import pytest
from datetime import datetime

from trading_bot.models import (
    AssetType,
    FundamentalSignal,
    MultiTimeframeTechnicalResult,
    OHLCVBar,
    OHLCVData,
    PriceData,
    SentimentData,
    ShortnessRating,
    SignalDirection,
    Timeframe,
    TechnicalIndicators,
    TechnicalSignal,
    TradeScenario,
    TradingScanResult,
    UserProfile,
)


class TestOHLCVBar:
    """Tests for OHLCVBar model."""

    def test_valid_bar(self):
        """Test creating a valid OHLCV bar."""
        bar = OHLCVBar(
            timestamp=datetime(2026, 3, 25, 12, 0),
            open=67000.0,
            high=67500.0,
            low=66800.0,
            close=67200.0,
            volume=1500.0,
        )
        assert bar.close == 67200.0
        assert bar.volume == 1500.0

    def test_zero_volume(self):
        """Edge case: zero volume bar is valid."""
        bar = OHLCVBar(
            timestamp=datetime(2026, 3, 25),
            open=100.0,
            high=100.0,
            low=100.0,
            close=100.0,
            volume=0.0,
        )
        assert bar.volume == 0.0

    def test_missing_required_field(self):
        """Failure case: missing required fields raises ValidationError."""
        with pytest.raises(Exception):
            OHLCVBar(
                timestamp=datetime(2026, 3, 25),
                open=100.0,
                high=100.0,
            )


class TestPriceData:
    """Tests for PriceData model."""

    def test_valid_price_data(self, sample_price_data):
        """Test creating valid price data."""
        assert sample_price_data.symbol == "BTC"
        assert sample_price_data.asset_type == AssetType.CRYPTO
        assert sample_price_data.current_price == 67200.0

    def test_optional_fields_default_none(self):
        """Edge case: optional fields default to None."""
        pd = PriceData(
            symbol="ETH",
            asset_type=AssetType.CRYPTO,
            current_price=3420.0,
        )
        assert pd.price_change_24h is None
        assert pd.volume_24h is None

    def test_fetched_at_auto_populated(self):
        """Test that fetched_at is auto-populated."""
        pd = PriceData(
            symbol="SOL",
            asset_type=AssetType.CRYPTO,
            current_price=142.0,
        )
        assert pd.fetched_at is not None


class TestTechnicalIndicators:
    """Tests for TechnicalIndicators model."""

    def test_all_optional(self):
        """Edge case: all fields are optional."""
        ti = TechnicalIndicators()
        assert ti.rsi_14 is None
        assert ti.ema_9 is None

    def test_full_indicators(self, sample_technical_indicators):
        """Test fully populated indicators."""
        assert sample_technical_indicators.rsi_14 == 72.3
        assert sample_technical_indicators.macd_histogram == -50.0
        assert sample_technical_indicators.bb_upper == 68500.0


class TestTechnicalSignal:
    """Tests for TechnicalSignal model."""

    def test_valid_signal(self, sample_technical_signal):
        """Test valid technical signal."""
        assert sample_technical_signal.symbol == "BTC"
        assert sample_technical_signal.trend_bias == SignalDirection.SHORT
        assert sample_technical_signal.signal_strength == 7.8

    def test_signal_strength_bounds(self):
        """Failure case: signal strength must be 0-10."""
        with pytest.raises(Exception):
            TechnicalSignal(
                symbol="BTC",
                timeframe=Timeframe.FOUR_HOUR,
                indicators=TechnicalIndicators(),
                signal_strength=15.0,
            )

    def test_default_patterns_empty(self):
        """Edge case: patterns default to empty list."""
        ts = TechnicalSignal(
            symbol="ETH",
            timeframe=Timeframe.ONE_DAY,
            indicators=TechnicalIndicators(),
        )
        assert ts.patterns_detected == []
        assert ts.trend_bias == SignalDirection.NEUTRAL


class TestShortnessRating:
    """Tests for ShortnessRating model."""

    def test_valid_rating(self, sample_shortness_rating):
        """Test valid shortness rating."""
        assert sample_shortness_rating.score == 8.2
        assert sample_shortness_rating.grade == "A"
        assert len(sample_shortness_rating.components) == 8

    def test_score_to_grade_mapping(self):
        """Test all grade boundaries."""
        assert ShortnessRating.score_to_grade(9.5) == "A+"
        assert ShortnessRating.score_to_grade(9.0) == "A+"
        assert ShortnessRating.score_to_grade(8.5) == "A"
        assert ShortnessRating.score_to_grade(7.0) == "B+"
        assert ShortnessRating.score_to_grade(6.0) == "B"
        assert ShortnessRating.score_to_grade(5.0) == "C"
        assert ShortnessRating.score_to_grade(4.0) == "D"
        assert ShortnessRating.score_to_grade(3.0) == "F"

    def test_score_out_of_bounds(self):
        """Failure case: score must be 0-10."""
        with pytest.raises(Exception):
            ShortnessRating(score=11.0, grade="A+", reasoning="test")


class TestTradeScenario:
    """Tests for TradeScenario model."""

    def test_valid_short_scenario(self, sample_trade_scenario):
        """Test valid SHORT trade scenario."""
        assert sample_trade_scenario.direction == SignalDirection.SHORT
        assert sample_trade_scenario.entry_price == 67200.0
        assert sample_trade_scenario.stop_loss == 68100.0
        assert sample_trade_scenario.take_profit_1 == 64500.0
        assert sample_trade_scenario.risk_reward_ratio == 2.8

    def test_valid_long_scenario(self):
        """Test valid LONG trade scenario."""
        ts = TradeScenario(
            symbol="ETH",
            asset_type=AssetType.CRYPTO,
            direction=SignalDirection.LONG,
            entry_price=3420.0,
            stop_loss=3340.0,
            take_profit_1=3580.0,
            take_profit_2=3720.0,
            risk_reward_ratio=2.0,
            score=7.5,
            confidence=72.0,
        )
        assert ts.direction == SignalDirection.LONG
        assert ts.take_profit_2 == 3720.0

    def test_aggressive_play_fields(self):
        """Test aggressive play fields for high-risk users."""
        ts = TradeScenario(
            symbol="BTC",
            asset_type=AssetType.CRYPTO,
            direction=SignalDirection.SHORT,
            entry_price=67200.0,
            stop_loss=68100.0,
            take_profit_1=64500.0,
            take_profit_3=60500.0,
            risk_reward_ratio=2.8,
            score=8.2,
            confidence=74.0,
            aggressive_entry="3x leverage",
            aggressive_stop=67800.0,
            aggressive_target=60500.0,
        )
        assert ts.aggressive_entry == "3x leverage"
        assert ts.take_profit_3 == 60500.0

    def test_confidence_out_of_bounds(self):
        """Failure case: confidence must be 0-100."""
        with pytest.raises(Exception):
            TradeScenario(
                symbol="BTC",
                asset_type=AssetType.CRYPTO,
                direction=SignalDirection.SHORT,
                entry_price=67200.0,
                stop_loss=68100.0,
                take_profit_1=64500.0,
                risk_reward_ratio=2.8,
                score=8.0,
                confidence=150.0,
            )


class TestTradingScanResult:
    """Tests for TradingScanResult model."""

    def test_valid_scan_result(self, sample_trade_scenario):
        """Test valid scan result."""
        result = TradingScanResult(
            risk_tolerance=7,
            scenarios=[sample_trade_scenario],
            market_overview="Bearish bias across crypto",
            best_trade=sample_trade_scenario,
            assets_scanned=5,
        )
        assert result.risk_tolerance == 7
        assert len(result.scenarios) == 1
        assert result.best_trade.symbol == "BTC"

    def test_empty_scan(self):
        """Edge case: scan with no signals."""
        result = TradingScanResult(
            risk_tolerance=5,
            assets_scanned=3,
        )
        assert result.scenarios == []
        assert result.best_trade is None

    def test_risk_tolerance_bounds(self):
        """Failure case: risk tolerance must be 1-10."""
        with pytest.raises(Exception):
            TradingScanResult(risk_tolerance=0)


class TestUserProfile:
    """Tests for UserProfile model."""

    def test_valid_profile(self, sample_user_profile):
        """Test valid user profile."""
        assert sample_user_profile.risk_tolerance == 7
        assert "BTC" in sample_user_profile.watchlist_crypto

    def test_default_values(self):
        """Test default profile values."""
        profile = UserProfile(chat_id="999")
        assert profile.risk_tolerance == 5
        assert profile.watchlist_crypto == ["BTC", "ETH", "SOL"]
        assert profile.watchlist_stocks == []

    def test_risk_tolerance_bounds(self):
        """Failure case: risk tolerance must be 1-10."""
        with pytest.raises(Exception):
            UserProfile(chat_id="999", risk_tolerance=15)
