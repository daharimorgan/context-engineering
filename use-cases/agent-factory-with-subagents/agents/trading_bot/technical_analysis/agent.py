"""Technical Analysis agent for the Trading Bot system.

Defines the Pydantic AI agent that interprets computed indicators and
produces a structured MultiTimeframeTechnicalResult for downstream
consumption by the orchestrator.
"""

from __future__ import annotations

from pydantic_ai import Agent, RunContext

from ..dependencies import TradingBotDependencies
from ..models import (
    MultiTimeframeTechnicalResult,
    OHLCVBar,
    Timeframe,
)
from ..providers import get_llm_model
from .tools import analyze_timeframe, multi_timeframe_analysis

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

TA_PROMPT = """\
You are a senior technical analysis expert embedded in an automated trading system.
Your role is to interpret raw OHLCV price data across multiple timeframes and produce
a rigorous, actionable technical assessment.

Responsibilities:
- Compute and interpret standard indicators (EMA, RSI, MACD, Bollinger Bands, ATR,
  Stochastic RSI, volume metrics).
- Detect meaningful chart patterns and divergences.
- Classify directional bias (LONG / SHORT / NEUTRAL) with a confidence strength
  score on a 0-10 scale.
- Assess timeframe alignment: when higher and lower timeframes agree the signal is
  stronger; when they diverge, flag the conflict.
- Provide concise but insightful analysis summaries that highlight the most
  decision-relevant observations.

Rules:
1. Base every conclusion on the indicator data - never speculate without evidence.
2. Clearly state when data is insufficient (too few bars) and reduce confidence
   accordingly.
3. Weight higher timeframes more heavily for trend direction; lower timeframes
   for entry timing.
4. Flag high-impact patterns (e.g. death cross, golden cross, Bollinger squeeze)
   prominently in the summary.
5. Return results as a MultiTimeframeTechnicalResult with all fields populated.
"""

# ---------------------------------------------------------------------------
# Agent definition
# ---------------------------------------------------------------------------

technical_analysis_agent = Agent(
    get_llm_model(),
    deps_type=TradingBotDependencies,
    result_type=MultiTimeframeTechnicalResult,
    system_prompt=TA_PROMPT,
)


# ---------------------------------------------------------------------------
# Registered tools
# ---------------------------------------------------------------------------


@technical_analysis_agent.tool
async def run_single_timeframe_analysis(
    ctx: RunContext[TradingBotDependencies],
    bars: list[dict],
    symbol: str,
    timeframe: str,
) -> dict:
    """Compute indicators and classify bias for a single timeframe.

    Args:
        ctx: Agent run context with trading bot dependencies.
        bars: List of OHLCV bar dicts with keys: timestamp, open,
              high, low, close, volume.
        symbol: Asset ticker symbol.
        timeframe: Timeframe string, e.g. "1h", "4h", "1d".

    Returns:
        dict: Serialised TechnicalSignal.
    """
    ohlcv_bars = [OHLCVBar(**bar) for bar in bars]
    tf_enum = Timeframe(timeframe)
    result = await analyze_timeframe(ohlcv_bars, symbol, tf_enum)
    return result.model_dump(mode="json")


@technical_analysis_agent.tool
async def run_multi_timeframe_analysis(
    ctx: RunContext[TradingBotDependencies],
    ohlcv_data: dict[str, list[dict]],
    symbol: str,
) -> dict:
    """Analyse multiple timeframes and produce an aggregate result.

    Args:
        ctx: Agent run context with trading bot dependencies.
        ohlcv_data: Mapping of timeframe string to list of OHLCV bar
                    dicts.
        symbol: Asset ticker symbol.

    Returns:
        dict: Serialised MultiTimeframeTechnicalResult.
    """
    parsed: dict[str, list[OHLCVBar]] = {}
    for tf_str, raw_bars in ohlcv_data.items():
        parsed[tf_str] = [OHLCVBar(**bar) for bar in raw_bars]
    result = await multi_timeframe_analysis(parsed, symbol)
    return result.model_dump(mode="json")
