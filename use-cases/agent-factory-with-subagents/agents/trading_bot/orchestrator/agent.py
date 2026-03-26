"""Orchestrator agent that combines sub-agent outputs into trade signals.

The orchestrator invokes sub-agents (data sourcing, technical analysis,
fundamental analysis), then synthesizes their outputs into actionable
trade scenarios with firm entry/exit levels and shortness ratings.
"""

from pydantic_ai import Agent, RunContext

from ..dependencies import TradingBotDependencies
from ..models import (
    AssetType,
    FundamentalSignal,
    MultiTimeframeTechnicalResult,
    PriceData,
    ShortnessRating,
    SignalDirection,
    TechnicalSignal,
    Timeframe,
    TradeScenario,
    TradingScanResult,
)
from ..providers import get_llm_model
from .scoring import (
    compute_entry_exit,
    compute_shortness_rating,
    compute_trade_direction,
)


ORCHESTRATOR_PROMPT = """You are the lead trading analyst orchestrating a team of specialized agents.
Your job is to combine technical analysis (TA) and fundamental analysis (FA) into actionable trade suggestions.

## Your Workflow
1. For each asset, call analyze_asset to get the combined analysis
2. Review the TA and FA signals together
3. Generate trade scenarios with FIRM entry/exit prices

## Signal Combination Rules
- If TA and FA agree on direction: HIGH confidence signal
- If they disagree: LOWER confidence, lean toward TA for short-term trades
- Neutral signals mean no clear edge — skip unless user wants all assets reported

## Entry/Exit Rules (FIRM numbers, no ranges)
- Entry: At or near current price
- Stop Loss: Based on ATR (1x ATR from entry)
- TP1: 2x ATR from entry (conservative target)
- TP2: 3.5x ATR from entry (standard target)
- TP3: 5x ATR from entry (aggressive, only for risk_tolerance > 6)

## Risk Tolerance Impact
- Risk 1-3: Only show trades with confidence > 70%, wider stops
- Risk 4-6: Standard trades, balanced R/R
- Risk 7-10: Include aggressive plays with tighter stops and TP3

## Shortness Rating
Rate SHORT opportunities on both dimensions:
1. Short-selling quality (bearish indicators, negative sentiment)
2. Short-term viability (high ATR = good volatility for quick trades)

Always provide clear reasoning for every trade suggestion."""


orchestrator_agent = Agent(
    get_llm_model(),
    deps_type=TradingBotDependencies,
    result_type=TradingScanResult,
    system_prompt=ORCHESTRATOR_PROMPT,
)


async def _fetch_price(deps: TradingBotDependencies, symbol: str) -> PriceData | None:
    """Fetch price data using the data sourcing tools.

    Args:
        deps: Trading bot dependencies with HTTP client.
        symbol: Asset symbol (e.g., "BTC").

    Returns:
        PriceData or None if fetch fails.
    """
    try:
        from ..data_sourcing.tools import fetch_crypto_price

        return await fetch_crypto_price(deps.http_client, symbol)
    except Exception:
        return None


async def _run_technical_analysis(
    deps: TradingBotDependencies, symbol: str
) -> MultiTimeframeTechnicalResult | None:
    """Run technical analysis across multiple timeframes.

    Args:
        deps: Trading bot dependencies.
        symbol: Asset symbol.

    Returns:
        MultiTimeframeTechnicalResult or None if analysis fails.
    """
    try:
        from ..data_sourcing.tools import fetch_crypto_ohlcv
        from ..technical_analysis.tools import multi_timeframe_analysis

        # Fetch OHLCV for each timeframe
        ohlcv_map = {}
        for tf in [Timeframe.ONE_HOUR, Timeframe.FOUR_HOUR, Timeframe.ONE_DAY]:
            try:
                ohlcv = await fetch_crypto_ohlcv(
                    deps.http_client, symbol, tf.value
                )
                if ohlcv and ohlcv.bars:
                    ohlcv_map[tf.value] = ohlcv.bars
            except Exception:
                continue

        if not ohlcv_map:
            return None

        return await multi_timeframe_analysis(ohlcv_map, symbol)
    except Exception:
        return None


async def _run_fundamental_analysis(
    deps: TradingBotDependencies, symbol: str
) -> FundamentalSignal | None:
    """Run fundamental analysis for an asset.

    Args:
        deps: Trading bot dependencies.
        symbol: Asset symbol.

    Returns:
        FundamentalSignal or None if analysis fails.
    """
    try:
        from ..fundamental_analysis.tools import build_fundamental_signal

        api_key = deps.settings.cryptopanic_api_key if deps.settings else None
        return await build_fundamental_signal(
            deps.http_client, symbol, AssetType.CRYPTO, api_key
        )
    except Exception:
        return None


@orchestrator_agent.tool
async def analyze_asset(
    ctx: RunContext[TradingBotDependencies],
    symbol: str,
) -> str:
    """Run full analysis pipeline for a single asset.

    Fetches price data, runs TA and FA, computes scores, and
    generates a trade scenario with firm entry/exit levels.

    Args:
        ctx: Agent run context with dependencies.
        symbol: Asset symbol to analyze (e.g., "BTC").

    Returns:
        str: JSON representation of the TradeScenario.
    """
    deps = ctx.deps
    symbol = symbol.upper()

    # Fetch price data
    price_data = await _fetch_price(deps, symbol)
    if not price_data:
        return f'{{"error": "Could not fetch price data for {symbol}"}}'

    current_price = price_data.current_price

    # Run TA and FA
    ta_result = await _run_technical_analysis(deps, symbol)
    fa_result = await _run_fundamental_analysis(deps, symbol)

    if not ta_result or not fa_result:
        return f'{{"error": "Analysis incomplete for {symbol}"}}'

    # Determine trade direction and score
    direction, score, confidence = compute_trade_direction(ta_result, fa_result)

    # Compute entry/exit levels
    atr = None
    if ta_result.timeframe_results:
        atr = ta_result.timeframe_results[0].indicators.atr_14
    levels = compute_entry_exit(direction, current_price, atr, deps.risk_tolerance)

    # Compute shortness rating (for short signals)
    shortness = None
    if direction == SignalDirection.SHORT:
        shortness = compute_shortness_rating(ta_result, fa_result, current_price)

    # Compute R/R ratio
    risk = abs(levels["entry"] - levels["stop_loss"])
    reward = abs(levels["tp1"] - levels["entry"]) if levels["tp1"] else 0
    rr_ratio = round(reward / risk, 1) if risk > 0 else 0.0

    # Build aggressive play info
    aggressive_entry = None
    if deps.risk_tolerance > 6 and direction != SignalDirection.NEUTRAL:
        aggressive_entry = "3x leverage"

    scenario = TradeScenario(
        symbol=symbol,
        asset_type=AssetType.CRYPTO,
        direction=direction,
        timeframe="4h",
        entry_price=levels["entry"],
        stop_loss=levels["stop_loss"],
        take_profit_1=levels["tp1"],
        take_profit_2=levels["tp2"],
        take_profit_3=levels["tp3"],
        risk_reward_ratio=rr_ratio,
        score=score,
        shortness_rating=shortness,
        confidence=confidence,
        technical_summary=ta_result.combined_summary,
        fundamental_summary=fa_result.analysis_summary,
        reasoning=f"{direction.value.upper()} signal for {symbol}",
        aggressive_entry=aggressive_entry,
        aggressive_stop=levels["aggressive_stop"],
        aggressive_target=levels["aggressive_target"],
    )

    return scenario.model_dump_json()


@orchestrator_agent.tool
async def scan_watchlist(
    ctx: RunContext[TradingBotDependencies],
) -> str:
    """Scan all assets in the watchlist.

    Runs analyze_asset for each symbol in the crypto watchlist
    and returns a summary of all trade scenarios.

    Args:
        ctx: Agent run context with dependencies.

    Returns:
        str: JSON list of trade scenarios.
    """
    import asyncio
    import json

    deps = ctx.deps
    symbols = deps.watchlist_crypto or ["BTC", "ETH", "SOL"]

    results = []
    for symbol in symbols:
        result_json = await analyze_asset(ctx, symbol)
        try:
            results.append(json.loads(result_json))
        except json.JSONDecodeError:
            results.append({"symbol": symbol, "error": "Analysis failed"})

    return json.dumps(results, indent=2)


async def run_scan(deps: TradingBotDependencies) -> TradingScanResult:
    """Run a complete watchlist scan without LLM orchestration.

    This is a direct function call that bypasses the LLM agent
    for faster, deterministic scans. Used by the scheduler and
    Telegram bot for periodic/on-demand scans.

    Args:
        deps: Initialized trading bot dependencies.

    Returns:
        TradingScanResult: Complete scan result with all scenarios.
    """
    import json

    symbols = deps.watchlist_crypto or ["BTC", "ETH", "SOL"]
    scenarios = []

    for symbol in symbols:
        try:
            price_data = await _fetch_price(deps, symbol)
            if not price_data:
                continue

            ta_result = await _run_technical_analysis(deps, symbol)
            fa_result = await _run_fundamental_analysis(deps, symbol)

            if not ta_result or not fa_result:
                continue

            direction, score, confidence = compute_trade_direction(
                ta_result, fa_result
            )

            atr = None
            if ta_result.timeframe_results:
                atr = ta_result.timeframe_results[0].indicators.atr_14

            levels = compute_entry_exit(
                direction, price_data.current_price, atr, deps.risk_tolerance
            )

            shortness = None
            if direction == SignalDirection.SHORT:
                shortness = compute_shortness_rating(
                    ta_result, fa_result, price_data.current_price
                )

            risk = abs(levels["entry"] - levels["stop_loss"])
            reward = abs(levels["tp1"] - levels["entry"]) if levels["tp1"] else 0
            rr_ratio = round(reward / risk, 1) if risk > 0 else 0.0

            aggressive_entry = None
            if deps.risk_tolerance > 6 and direction != SignalDirection.NEUTRAL:
                aggressive_entry = "3x leverage"

            scenario = TradeScenario(
                symbol=symbol,
                asset_type=AssetType.CRYPTO,
                direction=direction,
                timeframe="4h",
                entry_price=levels["entry"],
                stop_loss=levels["stop_loss"],
                take_profit_1=levels["tp1"],
                take_profit_2=levels["tp2"],
                take_profit_3=levels["tp3"],
                risk_reward_ratio=rr_ratio,
                score=score,
                shortness_rating=shortness,
                confidence=confidence,
                technical_summary=ta_result.combined_summary,
                fundamental_summary=fa_result.analysis_summary,
                reasoning=f"{direction.value.upper()} signal for {symbol}",
                aggressive_entry=aggressive_entry,
                aggressive_stop=levels["aggressive_stop"],
                aggressive_target=levels["aggressive_target"],
            )
            scenarios.append(scenario)

        except Exception:
            continue

    # Sort by score descending, pick best trade
    scenarios.sort(key=lambda s: s.score, reverse=True)
    best_trade = scenarios[0] if scenarios else None

    return TradingScanResult(
        risk_tolerance=deps.risk_tolerance,
        scenarios=scenarios,
        market_overview=f"Scanned {len(symbols)} assets",
        best_trade=best_trade,
        assets_scanned=len(symbols),
    )
