"""Shortness rating and trade scoring computation.

Computes composite scores for short-selling quality and short-term
trade viability based on technical and fundamental analysis results.
"""

from ..models import (
    MultiTimeframeTechnicalResult,
    FundamentalSignal,
    ShortnessRating,
    SignalDirection,
    TechnicalIndicators,
)


# Component weights for shortness score
SHORTNESS_WEIGHTS = {
    "rsi_overbought": 0.15,
    "macd_bearish": 0.15,
    "bb_position": 0.10,
    "trend_sma": 0.10,
    "volume_decline": 0.10,
    "news_sentiment": 0.15,
    "atr_volatility": 0.10,
    "timeframe_alignment": 0.15,
}


def _score_rsi(rsi: float | None) -> float:
    """Score RSI for short-selling (higher RSI = better short).

    Args:
        rsi: RSI-14 value (0-100) or None.

    Returns:
        float: Score from 0-10.
    """
    if rsi is None:
        return 5.0
    if rsi >= 80:
        return 10.0
    elif rsi >= 70:
        return 7.0 + (rsi - 70) * 0.3
    elif rsi >= 60:
        return 4.0 + (rsi - 60) * 0.3
    elif rsi >= 50:
        return 2.0 + (rsi - 50) * 0.2
    return 1.0


def _score_macd(histogram: float | None) -> float:
    """Score MACD for short-selling (negative histogram = better short).

    Args:
        histogram: MACD histogram value or None.

    Returns:
        float: Score from 0-10.
    """
    if histogram is None:
        return 5.0
    if histogram < -100:
        return 9.0
    elif histogram < -50:
        return 7.5
    elif histogram < 0:
        return 6.0
    elif histogram < 50:
        return 3.0
    return 1.0


def _score_bb_position(
    close: float | None, bb_upper: float | None, bb_middle: float | None
) -> float:
    """Score Bollinger Band position for short-selling.

    Args:
        close: Current close price.
        bb_upper: Upper Bollinger Band.
        bb_middle: Middle Bollinger Band.

    Returns:
        float: Score from 0-10.
    """
    if close is None or bb_upper is None or bb_middle is None:
        return 5.0
    if bb_upper == bb_middle:
        return 5.0

    # Reason: position relative to bands indicates overbought/oversold
    position = (close - bb_middle) / (bb_upper - bb_middle)
    if position >= 1.0:
        return 9.0
    elif position >= 0.8:
        return 7.5
    elif position >= 0.5:
        return 5.0
    elif position >= 0.0:
        return 3.0
    return 1.5


def _score_trend(ema_50: float | None, ema_200: float | None) -> float:
    """Score trend for short-selling (death cross = better short).

    Args:
        ema_50: 50-period EMA.
        ema_200: 200-period EMA.

    Returns:
        float: Score from 0-10.
    """
    if ema_50 is None or ema_200 is None:
        return 5.0
    if ema_200 == 0:
        return 5.0

    ratio = ema_50 / ema_200
    if ratio < 0.95:
        return 9.0  # Strong death cross
    elif ratio < 1.0:
        return 7.0  # Death cross forming
    elif ratio < 1.02:
        return 5.0  # Near convergence
    elif ratio < 1.05:
        return 3.0  # Uptrend
    return 1.0  # Strong uptrend


def _score_volume(
    current_volume: float | None, volume_sma: float | None
) -> float:
    """Score volume decline for short-selling (declining volume on rally = bearish).

    Args:
        current_volume: Current bar volume.
        volume_sma: 20-period volume SMA.

    Returns:
        float: Score from 0-10.
    """
    if current_volume is None or volume_sma is None or volume_sma == 0:
        return 5.0

    ratio = current_volume / volume_sma
    if ratio < 0.5:
        return 9.0  # Very low volume
    elif ratio < 0.7:
        return 7.5
    elif ratio < 0.9:
        return 5.5
    elif ratio < 1.2:
        return 4.0
    return 2.0  # High volume (less favorable for shorts)


def _score_news_sentiment(sentiment_score: float) -> float:
    """Score news sentiment for short-selling (negative = better short).

    Args:
        sentiment_score: Sentiment from -1.0 (bearish) to 1.0 (bullish).

    Returns:
        float: Score from 0-10.
    """
    # Reason: map -1..1 to 10..0 linearly
    return max(0.0, min(10.0, 5.0 - (sentiment_score * 5.0)))


def _score_atr(atr: float | None, close: float | None) -> float:
    """Score ATR volatility (higher relative ATR = better short-term opportunity).

    Args:
        atr: ATR-14 value.
        close: Current close price.

    Returns:
        float: Score from 0-10.
    """
    if atr is None or close is None or close == 0:
        return 5.0

    atr_pct = (atr / close) * 100
    if atr_pct >= 5.0:
        return 9.0
    elif atr_pct >= 3.0:
        return 7.5
    elif atr_pct >= 2.0:
        return 6.0
    elif atr_pct >= 1.0:
        return 4.0
    return 2.0


def compute_shortness_rating(
    ta_result: MultiTimeframeTechnicalResult,
    fa_result: FundamentalSignal,
    current_price: float | None = None,
) -> ShortnessRating:
    """Compute the composite shortness rating.

    Combines technical and fundamental analysis into a weighted score
    that measures both short-selling opportunity quality and short-term
    trade viability.

    Args:
        ta_result: Multi-timeframe technical analysis result.
        fa_result: Fundamental analysis result.
        current_price: Current asset price for ATR-relative calculation.

    Returns:
        ShortnessRating: Composite rating with component breakdown.
    """
    # Use the primary timeframe's indicators (first result, typically 4h)
    indicators = TechnicalIndicators()
    if ta_result.timeframe_results:
        indicators = ta_result.timeframe_results[0].indicators

    close = current_price
    if close is None and indicators.ema_9 is not None:
        close = indicators.ema_9

    components = {
        "rsi_overbought": _score_rsi(indicators.rsi_14),
        "macd_bearish": _score_macd(indicators.macd_histogram),
        "bb_position": _score_bb_position(
            close, indicators.bb_upper, indicators.bb_middle
        ),
        "trend_sma": _score_trend(indicators.ema_50, indicators.ema_200),
        "volume_decline": _score_volume(
            indicators.current_volume, indicators.volume_sma_20
        ),
        "news_sentiment": _score_news_sentiment(
            fa_result.sentiment.news_sentiment_score
        ),
        "atr_volatility": _score_atr(indicators.atr_14, close),
        "timeframe_alignment": ta_result.timeframe_alignment * 10.0,
    }

    # Compute weighted score
    weighted_score = sum(
        components[k] * SHORTNESS_WEIGHTS[k] for k in SHORTNESS_WEIGHTS
    )
    weighted_score = round(min(10.0, max(0.0, weighted_score)), 1)

    # Build reasoning from top contributors
    top_components = sorted(components.items(), key=lambda x: x[1], reverse=True)[:3]
    reasoning_parts = []
    for name, value in top_components:
        readable_name = name.replace("_", " ").title()
        reasoning_parts.append(f"{readable_name}: {value:.1f}/10")

    reasoning = f"Score {weighted_score}/10 driven by: {', '.join(reasoning_parts)}"

    return ShortnessRating(
        score=weighted_score,
        grade=ShortnessRating.score_to_grade(weighted_score),
        components=components,
        reasoning=reasoning,
    )


def compute_trade_direction(
    ta_result: MultiTimeframeTechnicalResult,
    fa_result: FundamentalSignal,
) -> tuple[SignalDirection, float, float]:
    """Determine the best trade direction from combined analysis.

    Args:
        ta_result: Technical analysis result.
        fa_result: Fundamental analysis result.

    Returns:
        tuple: (direction, score for that direction 0-10, confidence 0-100)
    """
    short_score = (ta_result.ta_short_score * 0.6) + (fa_result.fa_short_score * 0.4)
    long_score = (ta_result.ta_long_score * 0.6) + (fa_result.fa_long_score * 0.4)

    if short_score >= 6.0 and short_score > long_score + 1.0:
        confidence = min(100.0, short_score * 10.0)
        return SignalDirection.SHORT, round(short_score, 1), round(confidence, 0)
    elif long_score >= 6.0 and long_score > short_score + 1.0:
        confidence = min(100.0, long_score * 10.0)
        return SignalDirection.LONG, round(long_score, 1), round(confidence, 0)

    # Neutral — no clear edge
    return SignalDirection.NEUTRAL, 0.0, 0.0


def compute_entry_exit(
    direction: SignalDirection,
    current_price: float,
    atr: float | None,
    risk_tolerance: int = 5,
) -> dict[str, float | None]:
    """Compute firm entry, stop-loss, and take-profit levels.

    Uses ATR-based positioning for realistic levels.

    Args:
        direction: Trade direction (LONG or SHORT).
        current_price: Current asset price.
        atr: ATR-14 value for volatility-based levels.
        risk_tolerance: User risk tolerance (1-10).

    Returns:
        dict: Keys: entry, stop_loss, tp1, tp2, tp3, aggressive_stop, aggressive_target
    """
    if atr is None or atr == 0:
        atr = current_price * 0.02  # Default 2% if ATR unavailable

    # Reason: scale stop/target distances by risk tolerance
    risk_multiplier = 0.8 + (risk_tolerance * 0.04)  # 0.84 to 1.2

    if direction == SignalDirection.SHORT:
        entry = round(current_price, 2)
        stop_loss = round(current_price + (atr * 1.0 * risk_multiplier), 2)
        tp1 = round(current_price - (atr * 2.0), 2)
        tp2 = round(current_price - (atr * 3.5), 2)
        tp3 = round(current_price - (atr * 5.0), 2) if risk_tolerance > 6 else None
        aggressive_stop = (
            round(current_price + (atr * 0.5), 2) if risk_tolerance > 6 else None
        )
        aggressive_target = tp3
    elif direction == SignalDirection.LONG:
        entry = round(current_price, 2)
        stop_loss = round(current_price - (atr * 1.0 * risk_multiplier), 2)
        tp1 = round(current_price + (atr * 2.0), 2)
        tp2 = round(current_price + (atr * 3.5), 2)
        tp3 = round(current_price + (atr * 5.0), 2) if risk_tolerance > 6 else None
        aggressive_stop = (
            round(current_price - (atr * 0.5), 2) if risk_tolerance > 6 else None
        )
        aggressive_target = tp3
    else:
        return {
            "entry": current_price,
            "stop_loss": current_price,
            "tp1": current_price,
            "tp2": None,
            "tp3": None,
            "aggressive_stop": None,
            "aggressive_target": None,
        }

    return {
        "entry": entry,
        "stop_loss": stop_loss,
        "tp1": tp1,
        "tp2": tp2,
        "tp3": tp3,
        "aggressive_stop": aggressive_stop,
        "aggressive_target": aggressive_target,
    }
