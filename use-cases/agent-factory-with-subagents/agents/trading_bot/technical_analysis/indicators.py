"""Pure computation functions for technical analysis indicators.

Computes technical indicators from OHLCV data using pandas_ta when
available, with a pure-pandas fallback for environments where
pandas_ta is not installed.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from ..models import OHLCVBar, SignalDirection, TechnicalIndicators

# Graceful fallback: prefer pandas_ta but work without it.
try:
    import pandas_ta  # noqa: F401

    _HAS_PANDAS_TA = True
except ImportError:
    _HAS_PANDAS_TA = False


# ---------------------------------------------------------------------------
# Helper: convert bars to DataFrame
# ---------------------------------------------------------------------------


def _bars_to_dataframe(bars: list[OHLCVBar]) -> pd.DataFrame:
    """Convert a list of OHLCVBar models to a pandas DataFrame.

    Args:
        bars: List of OHLCV bar objects.

    Returns:
        pd.DataFrame: DataFrame with columns open, high, low, close, volume.
    """
    records = [
        {
            "timestamp": bar.timestamp,
            "open": bar.open,
            "high": bar.high,
            "low": bar.low,
            "close": bar.close,
            "volume": bar.volume,
        }
        for bar in bars
    ]
    df = pd.DataFrame(records)
    if not df.empty:
        df.set_index("timestamp", inplace=True)
        df.sort_index(inplace=True)
    return df


# ---------------------------------------------------------------------------
# Fallback (pure-pandas) indicator calculations
# ---------------------------------------------------------------------------


def _ema_series(series: pd.Series, span: int) -> pd.Series:
    """Compute exponential moving average."""
    return series.ewm(span=span, adjust=False).mean()


def _rsi_series(series: pd.Series, length: int = 14) -> pd.Series:
    """Compute RSI manually from a close price series."""
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / length, min_periods=length, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / length, min_periods=length, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, float("nan"))
    return 100.0 - (100.0 / (1.0 + rs))


def _macd_series(
    series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Compute MACD line, signal line, and histogram."""
    ema_fast = _ema_series(series, fast)
    ema_slow = _ema_series(series, slow)
    macd_line = ema_fast - ema_slow
    signal_line = _ema_series(macd_line, signal)
    return macd_line, signal_line, macd_line - signal_line


def _bbands_series(
    series: pd.Series, length: int = 20, std: float = 2.0,
) -> tuple[pd.Series, pd.Series, pd.Series, pd.Series]:
    """Compute Bollinger Bands (upper, middle, lower) and bandwidth."""
    middle = series.rolling(window=length).mean()
    rolling_std = series.rolling(window=length).std()
    upper = middle + std * rolling_std
    lower = middle - std * rolling_std
    # Reason: bandwidth normalises band width relative to the middle band
    bandwidth = (upper - lower) / middle.replace(0, float("nan"))
    return upper, middle, lower, bandwidth


def _atr_series(
    high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14,
) -> pd.Series:
    """Compute Average True Range from high, low, close series."""
    prev_close = close.shift(1)
    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return true_range.ewm(alpha=1 / length, min_periods=length, adjust=False).mean()


def _stoch_rsi_series(
    series: pd.Series, length: int = 14, rsi_length: int = 14,
    k_smooth: int = 3, d_smooth: int = 3,
) -> tuple[pd.Series, pd.Series]:
    """Compute Stochastic RSI (%K and %D)."""
    rsi = _rsi_series(series, rsi_length)
    rsi_min = rsi.rolling(window=length).min()
    rsi_max = rsi.rolling(window=length).max()
    stoch_rsi = (rsi - rsi_min) / (rsi_max - rsi_min).replace(0, float("nan"))
    k = stoch_rsi.rolling(window=k_smooth).mean() * 100
    d = k.rolling(window=d_smooth).mean()
    return k, d


# ---------------------------------------------------------------------------
# Main indicator computation
# ---------------------------------------------------------------------------


def _safe_last(series: Optional[pd.Series]) -> Optional[float]:
    """Return the last non-NaN value of a series, or None.

    Args:
        series: A pandas Series (may be None).

    Returns:
        Optional[float]: Last valid value or None.
    """
    if series is None or series.empty:
        return None
    last = series.iloc[-1]
    if pd.isna(last):
        return None
    return float(last)


def compute_indicators(bars: list[OHLCVBar]) -> TechnicalIndicators:
    """Compute all technical indicators from OHLCV bars.

    Uses pandas_ta when available; otherwise falls back to pure-pandas
    implementations.

    Args:
        bars: List of OHLCV bar data. At least 200 bars recommended
              for full indicator coverage.

    Returns:
        TechnicalIndicators: Latest values for every indicator. Fields
        are None when there are not enough bars to compute them.
    """
    if not bars:
        return TechnicalIndicators()

    df = _bars_to_dataframe(bars)

    if _HAS_PANDAS_TA:
        return _compute_with_pandas_ta(df)
    return _compute_with_pandas(df)


def _build_result(
    df: pd.DataFrame,
    ema_9: Optional[pd.Series], ema_21: Optional[pd.Series],
    ema_50: Optional[pd.Series], ema_200: Optional[pd.Series],
    rsi_14: Optional[pd.Series],
    macd_line: Optional[pd.Series], macd_signal: Optional[pd.Series],
    macd_histogram: Optional[pd.Series],
    bb_upper: Optional[pd.Series], bb_middle: Optional[pd.Series],
    bb_lower: Optional[pd.Series], bb_bandwidth: Optional[pd.Series],
    atr_14: Optional[pd.Series],
    stoch_k: Optional[pd.Series], stoch_d: Optional[pd.Series],
    volume_sma_20: Optional[pd.Series],
) -> TechnicalIndicators:
    """Assemble a TechnicalIndicators model from computed series.

    Args:
        df: Source OHLCV DataFrame (used for current volume).
        ema_9 .. volume_sma_20: Individual indicator series.

    Returns:
        TechnicalIndicators: Latest values for every indicator.
    """
    return TechnicalIndicators(
        ema_9=_safe_last(ema_9), ema_21=_safe_last(ema_21),
        ema_50=_safe_last(ema_50), ema_200=_safe_last(ema_200),
        rsi_14=_safe_last(rsi_14),
        macd_line=_safe_last(macd_line), macd_signal=_safe_last(macd_signal),
        macd_histogram=_safe_last(macd_histogram),
        bb_upper=_safe_last(bb_upper), bb_middle=_safe_last(bb_middle),
        bb_lower=_safe_last(bb_lower), bb_bandwidth=_safe_last(bb_bandwidth),
        volume_sma_20=_safe_last(volume_sma_20),
        current_volume=float(df["volume"].iloc[-1]),
        atr_14=_safe_last(atr_14),
        stoch_rsi_k=_safe_last(stoch_k), stoch_rsi_d=_safe_last(stoch_d),
    )


def _compute_with_pandas_ta(df: pd.DataFrame) -> TechnicalIndicators:
    """Compute indicators using the pandas_ta library.

    Args:
        df: OHLCV DataFrame with columns open, high, low, close, volume.

    Returns:
        TechnicalIndicators: Computed indicator values.
    """
    import pandas_ta as ta  # noqa: F811 – guarded by _HAS_PANDAS_TA

    macd_df = df.ta.macd(fast=12, slow=26, signal=9)
    bb_df = df.ta.bbands(length=20, std=2)
    stoch_rsi_df = df.ta.stochrsi(length=14)

    return _build_result(
        df,
        df.ta.ema(length=9), df.ta.ema(length=21),
        df.ta.ema(length=50), df.ta.ema(length=200),
        df.ta.rsi(length=14),
        macd_df.iloc[:, 0] if macd_df is not None else None,
        macd_df.iloc[:, 1] if macd_df is not None else None,
        macd_df.iloc[:, 2] if macd_df is not None else None,
        bb_df.iloc[:, 2] if bb_df is not None else None,
        bb_df.iloc[:, 1] if bb_df is not None else None,
        bb_df.iloc[:, 0] if bb_df is not None else None,
        bb_df.iloc[:, 3] if bb_df is not None else None,
        df.ta.atr(length=14),
        stoch_rsi_df.iloc[:, 0] if stoch_rsi_df is not None else None,
        stoch_rsi_df.iloc[:, 1] if stoch_rsi_df is not None else None,
        df["volume"].rolling(20).mean(),
    )


def _compute_with_pandas(df: pd.DataFrame) -> TechnicalIndicators:
    """Compute indicators using pure pandas (fallback).

    Args:
        df: OHLCV DataFrame with columns open, high, low, close, volume.

    Returns:
        TechnicalIndicators: Computed indicator values.
    """
    close, high, low = df["close"], df["high"], df["low"]
    macd_line, macd_signal, macd_hist = _macd_series(close)
    bb_upper, bb_middle, bb_lower, bb_bw = _bbands_series(close)
    stoch_k, stoch_d = _stoch_rsi_series(close)

    return _build_result(
        df,
        _ema_series(close, 9), _ema_series(close, 21),
        _ema_series(close, 50), _ema_series(close, 200),
        _rsi_series(close, 14),
        macd_line, macd_signal, macd_hist,
        bb_upper, bb_middle, bb_lower, bb_bw,
        _atr_series(high, low, close, 14),
        stoch_k, stoch_d,
        df["volume"].rolling(20).mean(),
    )


# ---------------------------------------------------------------------------
# Pattern detection
# ---------------------------------------------------------------------------


def detect_patterns(
    bars: list[OHLCVBar],
    indicators: TechnicalIndicators,
) -> list[str]:
    """Detect chart patterns based on indicator values and price action.

    Args:
        bars: List of OHLCV bars (most recent last).
        indicators: Pre-computed technical indicators.

    Returns:
        list[str]: Names of detected patterns.
    """
    patterns: list[str] = []

    if not bars:
        return patterns

    current_close = bars[-1].close

    # --- RSI divergences (simplified heuristic) ---
    if indicators.rsi_14 is not None:
        if indicators.rsi_14 > 70 and len(bars) >= 5:
            # Reason: price making higher highs while RSI stays elevated
            recent_closes = [b.close for b in bars[-5:]]
            if recent_closes[-1] > recent_closes[0]:
                rsi_trend_flat = indicators.rsi_14 < 75
                if rsi_trend_flat:
                    patterns.append("bearish_rsi_divergence")

        if indicators.rsi_14 < 30 and len(bars) >= 5:
            recent_closes = [b.close for b in bars[-5:]]
            if recent_closes[-1] < recent_closes[0]:
                rsi_trend_flat = indicators.rsi_14 > 25
                if rsi_trend_flat:
                    patterns.append("bullish_rsi_divergence")

    # --- Bollinger Band patterns ---
    if indicators.bb_upper is not None and indicators.bb_lower is not None:
        bb_range = indicators.bb_upper - indicators.bb_lower
        if bb_range > 0:
            upper_dist = abs(current_close - indicators.bb_upper) / bb_range
            lower_dist = abs(current_close - indicators.bb_lower) / bb_range
            if upper_dist < 0.05 or current_close > indicators.bb_upper:
                patterns.append("bollinger_rejection_upper")
            if lower_dist < 0.05 or current_close < indicators.bb_lower:
                patterns.append("bollinger_rejection_lower")

    if indicators.bb_bandwidth is not None and indicators.bb_bandwidth < 0.03:
        patterns.append("bollinger_squeeze")

    # --- EMA crosses ---
    if indicators.ema_50 is not None and indicators.ema_200 is not None:
        ema_diff_pct = abs(indicators.ema_50 - indicators.ema_200) / indicators.ema_200
        # Reason: cross detection uses proximity threshold for approximate detection
        if indicators.ema_50 < indicators.ema_200 and ema_diff_pct < 0.02:
            patterns.append("ema_death_cross")
        if indicators.ema_50 > indicators.ema_200 and ema_diff_pct < 0.02:
            patterns.append("ema_golden_cross")

    # --- MACD crossovers ---
    if (
        indicators.macd_line is not None
        and indicators.macd_signal is not None
        and indicators.macd_histogram is not None
    ):
        if indicators.macd_line < indicators.macd_signal and indicators.macd_histogram < 0:
            patterns.append("macd_bearish_crossover")
        if indicators.macd_line > indicators.macd_signal and indicators.macd_histogram > 0:
            patterns.append("macd_bullish_crossover")

    # --- Volume anomalies ---
    if indicators.current_volume is not None and indicators.volume_sma_20 is not None:
        if indicators.current_volume < indicators.volume_sma_20 * 0.7:
            patterns.append("volume_decline")
        if indicators.current_volume > indicators.volume_sma_20 * 1.5:
            patterns.append("volume_spike")

    return patterns


# ---------------------------------------------------------------------------
# Bias classification
# ---------------------------------------------------------------------------


def classify_bias(
    indicators: TechnicalIndicators,
) -> tuple[SignalDirection, float]:
    """Classify overall directional bias and strength from indicators.

    A simple scoring system tallies bullish and bearish signals, then
    computes a net direction and normalised strength score (0-10).

    Args:
        indicators: Pre-computed technical indicators.

    Returns:
        tuple: (SignalDirection, strength) where strength is 0.0-10.0.
    """
    bullish_score = 0.0
    bearish_score = 0.0
    total_weight = 0.0

    # --- RSI ---
    if indicators.rsi_14 is not None:
        total_weight += 2.0
        if indicators.rsi_14 < 30:
            bullish_score += 2.0  # Oversold -> bullish
        elif indicators.rsi_14 < 45:
            bullish_score += 1.0
        elif indicators.rsi_14 > 70:
            bearish_score += 2.0  # Overbought -> bearish
        elif indicators.rsi_14 > 55:
            bearish_score += 1.0

    # --- MACD histogram ---
    if indicators.macd_histogram is not None:
        total_weight += 2.0
        if indicators.macd_histogram > 0:
            bullish_score += 2.0
        else:
            bearish_score += 2.0

    # --- Bollinger Band position ---
    if (
        indicators.bb_upper is not None
        and indicators.bb_lower is not None
        and indicators.bb_middle is not None
    ):
        total_weight += 1.5
        if indicators.bb_upper > 0:
            # Reason: simple proxy – check if latest close is implied near band edges
            mid = indicators.bb_middle
            if mid and indicators.bb_lower:
                # Close above upper band -> bearish pressure
                # Close below lower band -> bullish opportunity
                if indicators.ema_9 is not None:
                    if indicators.ema_9 > indicators.bb_upper:
                        bearish_score += 1.5
                    elif indicators.ema_9 < indicators.bb_lower:
                        bullish_score += 1.5

    # --- EMA alignment ---
    if indicators.ema_50 is not None and indicators.ema_200 is not None:
        total_weight += 2.0
        if indicators.ema_50 > indicators.ema_200:
            bullish_score += 2.0  # Golden cross territory
        else:
            bearish_score += 2.0  # Death cross territory

    # --- EMA short-term trend ---
    if indicators.ema_9 is not None and indicators.ema_21 is not None:
        total_weight += 1.5
        if indicators.ema_9 > indicators.ema_21:
            bullish_score += 1.5
        else:
            bearish_score += 1.5

    # --- Stochastic RSI ---
    if indicators.stoch_rsi_k is not None:
        total_weight += 1.0
        if indicators.stoch_rsi_k < 20:
            bullish_score += 1.0
        elif indicators.stoch_rsi_k > 80:
            bearish_score += 1.0

    # Compute net bias
    if total_weight == 0:
        return SignalDirection.NEUTRAL, 0.0

    net = bullish_score - bearish_score
    # Normalise to 0-10 scale
    strength = min(10.0, (abs(net) / total_weight) * 10.0)

    if net > 0.5:
        return SignalDirection.LONG, round(strength, 2)
    elif net < -0.5:
        return SignalDirection.SHORT, round(strength, 2)
    return SignalDirection.NEUTRAL, round(strength, 2)
