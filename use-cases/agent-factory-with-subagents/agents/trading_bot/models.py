"""Pydantic models for Trading Bot Multi-Agent System.

Central data contracts used across all agents and components.
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class AssetType(str, Enum):
    """Type of tradable asset."""

    CRYPTO = "crypto"
    STOCK = "stock"


class SignalDirection(str, Enum):
    """Direction of a trade signal."""

    LONG = "long"
    SHORT = "short"
    NEUTRAL = "neutral"


class Timeframe(str, Enum):
    """Chart timeframe for analysis."""

    ONE_HOUR = "1h"
    FOUR_HOUR = "4h"
    ONE_DAY = "1d"


# --- Price / OHLCV Data ---


class OHLCVBar(BaseModel):
    """A single OHLCV candlestick bar."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


class PriceData(BaseModel):
    """Current price snapshot for an asset."""

    symbol: str
    asset_type: AssetType
    current_price: float
    price_change_24h: Optional[float] = None
    volume_24h: Optional[float] = None
    market_cap: Optional[float] = None
    fetched_at: datetime = Field(default_factory=datetime.utcnow)


class OHLCVData(BaseModel):
    """OHLCV candle data for an asset at a specific timeframe."""

    symbol: str
    asset_type: AssetType
    timeframe: Timeframe
    bars: list[OHLCVBar]
    fetched_at: datetime = Field(default_factory=datetime.utcnow)


# --- Technical Analysis Models ---


class TechnicalIndicators(BaseModel):
    """Computed technical indicator values."""

    # EMA
    ema_9: Optional[float] = None
    ema_21: Optional[float] = None
    ema_50: Optional[float] = None
    ema_200: Optional[float] = None

    # RSI
    rsi_14: Optional[float] = None

    # MACD
    macd_line: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None

    # Bollinger Bands
    bb_upper: Optional[float] = None
    bb_middle: Optional[float] = None
    bb_lower: Optional[float] = None
    bb_bandwidth: Optional[float] = None

    # Volume
    volume_sma_20: Optional[float] = None
    current_volume: Optional[float] = None

    # ATR
    atr_14: Optional[float] = None

    # Stochastic RSI
    stoch_rsi_k: Optional[float] = None
    stoch_rsi_d: Optional[float] = None


class TechnicalSignal(BaseModel):
    """Technical analysis result for a single timeframe."""

    symbol: str
    timeframe: Timeframe
    indicators: TechnicalIndicators
    patterns_detected: list[str] = Field(default_factory=list)
    trend_bias: SignalDirection = SignalDirection.NEUTRAL
    signal_strength: float = Field(
        default=0.0, ge=0.0, le=10.0, description="Strength of signal (0-10)"
    )
    analysis_summary: str = ""


class MultiTimeframeTechnicalResult(BaseModel):
    """Technical analysis across multiple timeframes."""

    symbol: str
    timeframe_results: list[TechnicalSignal] = Field(default_factory=list)
    overall_bias: SignalDirection = SignalDirection.NEUTRAL
    timeframe_alignment: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="How aligned timeframes are (0-1)",
    )
    ta_short_score: float = Field(
        default=0.0, ge=0.0, le=10.0, description="Technical short-selling score"
    )
    ta_long_score: float = Field(
        default=0.0, ge=0.0, le=10.0, description="Technical long score"
    )
    combined_summary: str = ""


# --- Fundamental Analysis Models ---


class SentimentData(BaseModel):
    """News and social sentiment for an asset."""

    symbol: str
    news_sentiment_score: float = Field(
        default=0.0, ge=-1.0, le=1.0, description="Aggregate news sentiment (-1 to 1)"
    )
    headline_count: int = 0
    top_headlines: list[str] = Field(default_factory=list)
    sentiment_label: str = "neutral"  # bearish, neutral, bullish


class OnChainMetrics(BaseModel):
    """On-chain metrics for crypto assets."""

    symbol: str
    market_cap_change_24h: Optional[float] = None
    volume_change_24h: Optional[float] = None
    circulating_supply: Optional[float] = None
    total_supply: Optional[float] = None
    ath: Optional[float] = None
    ath_change_percentage: Optional[float] = None
    fear_greed_index: Optional[int] = None
    fear_greed_label: Optional[str] = None


class FundamentalSignal(BaseModel):
    """Fundamental analysis result for an asset."""

    symbol: str
    asset_type: AssetType
    sentiment: SentimentData
    on_chain: Optional[OnChainMetrics] = None
    overall_sentiment: SignalDirection = SignalDirection.NEUTRAL
    fa_short_score: float = Field(
        default=0.0, ge=0.0, le=10.0, description="Fundamental short score"
    )
    fa_long_score: float = Field(
        default=0.0, ge=0.0, le=10.0, description="Fundamental long score"
    )
    analysis_summary: str = ""


# --- Scoring and Trade Signals ---


class ShortnessRating(BaseModel):
    """Composite shortness rating for a trade."""

    score: float = Field(ge=0.0, le=10.0, description="Overall shortness score (0-10)")
    grade: str = Field(description="Letter grade: A+, A, B+, B, C, D, F")
    components: dict[str, float] = Field(
        default_factory=dict,
        description="Individual component scores",
    )
    reasoning: str = ""

    @staticmethod
    def score_to_grade(score: float) -> str:
        """Convert a numeric score to a letter grade.

        Args:
            score: Numeric score from 0.0 to 10.0.

        Returns:
            str: Letter grade (A+ through F).
        """
        if score >= 9.0:
            return "A+"
        elif score >= 8.0:
            return "A"
        elif score >= 7.0:
            return "B+"
        elif score >= 6.0:
            return "B"
        elif score >= 5.0:
            return "C"
        elif score >= 4.0:
            return "D"
        return "F"


class TradeScenario(BaseModel):
    """A complete trade suggestion with firm entry/exit levels."""

    symbol: str
    asset_type: AssetType
    direction: SignalDirection
    timeframe: str = "4h"

    # Firm entry/exit levels
    entry_price: float
    stop_loss: float
    take_profit_1: float
    take_profit_2: Optional[float] = None
    take_profit_3: Optional[float] = None  # Aggressive target (risk > 6)
    risk_reward_ratio: float = Field(ge=0.0)

    # Scoring
    score: float = Field(ge=0.0, le=10.0, description="Overall trade score (0-10)")
    shortness_rating: Optional[ShortnessRating] = None
    confidence: float = Field(
        ge=0.0, le=100.0, description="Confidence percentage (0-100)"
    )

    # Analysis summaries
    technical_summary: str = ""
    fundamental_summary: str = ""
    reasoning: str = ""

    # Aggressive play (populated when risk > 6)
    aggressive_entry: Optional[str] = None  # e.g. "3x leverage"
    aggressive_stop: Optional[float] = None
    aggressive_target: Optional[float] = None

    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TradingScanResult(BaseModel):
    """Result of a full watchlist scan."""

    scan_timestamp: datetime = Field(default_factory=datetime.utcnow)
    risk_tolerance: int = Field(ge=1, le=10)
    scenarios: list[TradeScenario] = Field(default_factory=list)
    market_overview: str = ""
    best_trade: Optional[TradeScenario] = None
    assets_scanned: int = 0


class UserProfile(BaseModel):
    """User profile with risk preferences."""

    chat_id: str
    risk_tolerance: int = Field(default=5, ge=1, le=10)
    watchlist_crypto: list[str] = Field(default_factory=lambda: ["BTC", "ETH", "SOL"])
    watchlist_stocks: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
