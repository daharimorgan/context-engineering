"""Tool functions for the Technical Analysis agent.

These async functions bridge raw OHLCV data and the pure-computation
indicator layer, assembling results into the Pydantic models that the
agent returns.
"""

from __future__ import annotations

from ..models import (
    MultiTimeframeTechnicalResult,
    OHLCVBar,
    SignalDirection,
    TechnicalSignal,
    Timeframe,
)
from .indicators import classify_bias, compute_indicators, detect_patterns


async def analyze_timeframe(
    bars: list[OHLCVBar],
    symbol: str,
    timeframe: Timeframe,
) -> TechnicalSignal:
    """Run full technical analysis on a single timeframe.

    Computes indicators, detects chart patterns, and classifies
    directional bias for the given bars.

    Args:
        bars: OHLCV bar data for the timeframe.
        symbol: Asset ticker symbol (e.g. "BTC").
        timeframe: The chart timeframe being analysed.

    Returns:
        TechnicalSignal: Complete single-timeframe analysis result.
    """
    indicators = compute_indicators(bars)
    patterns = detect_patterns(bars, indicators)
    direction, strength = classify_bias(indicators)

    summary_parts: list[str] = [
        f"{symbol} {timeframe.value}: bias={direction.value} strength={strength:.1f}/10",
    ]
    if patterns:
        summary_parts.append(f"patterns=[{', '.join(patterns)}]")
    if indicators.rsi_14 is not None:
        summary_parts.append(f"RSI={indicators.rsi_14:.1f}")
    if indicators.macd_histogram is not None:
        hist_sign = "+" if indicators.macd_histogram >= 0 else ""
        summary_parts.append(f"MACD_hist={hist_sign}{indicators.macd_histogram:.4f}")

    return TechnicalSignal(
        symbol=symbol,
        timeframe=timeframe,
        indicators=indicators,
        patterns_detected=patterns,
        trend_bias=direction,
        signal_strength=strength,
        analysis_summary=" | ".join(summary_parts),
    )


async def multi_timeframe_analysis(
    ohlcv_data: dict[str, list[OHLCVBar]],
    symbol: str,
) -> MultiTimeframeTechnicalResult:
    """Analyse multiple timeframes and produce an aggregate result.

    Args:
        ohlcv_data: Mapping of timeframe string (e.g. "1h") to OHLCV
            bars for that timeframe.
        symbol: Asset ticker symbol.

    Returns:
        MultiTimeframeTechnicalResult: Aggregated multi-timeframe
        analysis with alignment score and per-direction scores.
    """
    timeframe_results: list[TechnicalSignal] = []

    for tf_str, bars in ohlcv_data.items():
        # Resolve Timeframe enum from string value
        timeframe = _resolve_timeframe(tf_str)
        if timeframe is None:
            continue
        signal = await analyze_timeframe(bars, symbol, timeframe)
        timeframe_results.append(signal)

    if not timeframe_results:
        return MultiTimeframeTechnicalResult(symbol=symbol)

    # --- Timeframe alignment ---
    directions = [r.trend_bias for r in timeframe_results]
    most_common = max(set(directions), key=directions.count)
    alignment = directions.count(most_common) / len(directions)

    # --- Aggregate per-direction scores ---
    long_scores: list[float] = []
    short_scores: list[float] = []

    for result in timeframe_results:
        if result.trend_bias == SignalDirection.LONG:
            long_scores.append(result.signal_strength)
        elif result.trend_bias == SignalDirection.SHORT:
            short_scores.append(result.signal_strength)
        else:
            # Neutral contributes moderately to both
            long_scores.append(result.signal_strength * 0.3)
            short_scores.append(result.signal_strength * 0.3)

    ta_long_score = round(
        sum(long_scores) / len(long_scores), 2
    ) if long_scores else 0.0
    ta_short_score = round(
        sum(short_scores) / len(short_scores), 2
    ) if short_scores else 0.0

    # Clamp to 0-10
    ta_long_score = min(10.0, max(0.0, ta_long_score))
    ta_short_score = min(10.0, max(0.0, ta_short_score))

    # --- Overall bias (majority vote weighted by strength) ---
    overall_bias = most_common

    # --- Combined summary ---
    summaries = [r.analysis_summary for r in timeframe_results]
    combined = (
        f"{symbol} multi-TF analysis: overall_bias={overall_bias.value}, "
        f"alignment={alignment:.0%}, "
        f"long_score={ta_long_score}, short_score={ta_short_score}\n"
        + "\n".join(f"  - {s}" for s in summaries)
    )

    return MultiTimeframeTechnicalResult(
        symbol=symbol,
        timeframe_results=timeframe_results,
        overall_bias=overall_bias,
        timeframe_alignment=round(alignment, 2),
        ta_short_score=ta_short_score,
        ta_long_score=ta_long_score,
        combined_summary=combined,
    )


def _resolve_timeframe(tf_str: str) -> Timeframe | None:
    """Map a timeframe string to its enum member.

    Args:
        tf_str: Timeframe value such as "1h", "4h", or "1d".

    Returns:
        Timeframe | None: Matching enum member or None if not found.
    """
    for member in Timeframe:
        if member.value == tf_str:
            return member
    return None
