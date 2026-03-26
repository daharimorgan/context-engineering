"""Message formatting for trade signals and scan results.

Produces Telegram-compatible messages with trade alerts,
scan summaries, and shortness ratings.
"""

from ..models import (
    SignalDirection,
    ShortnessRating,
    TradeScenario,
    TradingScanResult,
)


def _direction_emoji(direction: SignalDirection) -> str:
    """Get emoji for trade direction.

    Args:
        direction: Trade signal direction.

    Returns:
        str: Colored circle emoji.
    """
    if direction == SignalDirection.SHORT:
        return "🔴"
    elif direction == SignalDirection.LONG:
        return "🟢"
    return "⚪"


def _format_price(price: float | None) -> str:
    """Format a price value with appropriate precision.

    Args:
        price: Price to format, or None.

    Returns:
        str: Formatted price string.
    """
    if price is None:
        return "N/A"
    if price >= 1000:
        return f"${price:,.2f}"
    elif price >= 1:
        return f"${price:.2f}"
    elif price >= 0.01:
        return f"${price:.4f}"
    return f"${price:.6f}"


def _pct_change(entry: float, target: float) -> str:
    """Calculate percentage change from entry to target.

    Args:
        entry: Entry price.
        target: Target price.

    Returns:
        str: Formatted percentage string (e.g., "+4.7%" or "-2.3%").
    """
    if entry == 0:
        return "0%"
    pct = ((target - entry) / entry) * 100
    sign = "+" if pct >= 0 else ""
    return f"{sign}{pct:.1f}%"


def format_trade_scenario(scenario: TradeScenario) -> str:
    """Format a single trade scenario as a Telegram message.

    Args:
        scenario: TradeScenario to format.

    Returns:
        str: Formatted message string.
    """
    emoji = _direction_emoji(scenario.direction)
    direction_label = scenario.direction.value.upper()
    pair = f"{scenario.symbol}/USDT"

    # Header
    lines = [
        f"{emoji} {direction_label} Signal: {pair}",
        "━━━━━━━━━━━━━━━━━━━━",
    ]

    # Score line
    if scenario.direction == SignalDirection.SHORT and scenario.shortness_rating:
        score_str = f"Shortness: {scenario.shortness_rating.score}/10 ({scenario.shortness_rating.grade})"
    else:
        score_str = f"Score: {scenario.score}/10"
    lines.append(f"📊 {score_str} | Confidence: {scenario.confidence:.0f}%")
    lines.append(f"⏱ Timeframe: {scenario.timeframe}")

    # Entry/Exit levels
    lines.append("")
    lines.append(
        f"💰 Entry: {_format_price(scenario.entry_price)}"
    )
    stop_pct = _pct_change(scenario.entry_price, scenario.stop_loss)
    lines.append(
        f"🛑 Stop Loss: {_format_price(scenario.stop_loss)} ({stop_pct})"
    )
    tp1_pct = _pct_change(scenario.entry_price, scenario.take_profit_1)
    lines.append(
        f"🎯 TP1: {_format_price(scenario.take_profit_1)} ({tp1_pct})"
    )
    if scenario.take_profit_2:
        tp2_pct = _pct_change(scenario.entry_price, scenario.take_profit_2)
        lines.append(
            f"🎯 TP2: {_format_price(scenario.take_profit_2)} ({tp2_pct})"
        )
    lines.append(f"📈 R/R: {scenario.risk_reward_ratio}:1")

    # Analysis summaries
    if scenario.technical_summary:
        lines.append(f"\n📐 Technical: {scenario.technical_summary}")
    if scenario.fundamental_summary:
        lines.append(f"📰 Fundamental: {scenario.fundamental_summary}")
    if scenario.reasoning:
        lines.append(f"💡 {scenario.reasoning}")

    # Aggressive play (for high-risk users)
    if scenario.aggressive_entry:
        lines.append("")
        lines.append("⚡ Aggressive Play:")
        lines.append(f"💰 Entry: {_format_price(scenario.entry_price)} ({scenario.aggressive_entry})")
        if scenario.aggressive_stop:
            agg_stop_pct = _pct_change(scenario.entry_price, scenario.aggressive_stop)
            lines.append(f"🛑 Tight Stop: {_format_price(scenario.aggressive_stop)} ({agg_stop_pct})")
        if scenario.aggressive_target:
            agg_tp_pct = _pct_change(scenario.entry_price, scenario.aggressive_target)
            lines.append(f"🎯 TP3: {_format_price(scenario.aggressive_target)} ({agg_tp_pct})")
        lines.append("⚠️ Higher risk — only with proper position sizing")

    return "\n".join(lines)


def format_scan_summary(result: TradingScanResult) -> str:
    """Format a complete scan result as a Telegram message.

    Args:
        result: TradingScanResult to format.

    Returns:
        str: Formatted scan summary message.
    """
    lines = [
        f"📋 Watchlist Scan (Risk: {result.risk_tolerance}/10)",
        "━━━━━━━━━━━━━━━━━━━━",
    ]

    if not result.scenarios:
        lines.append("No trade signals found.")
    else:
        for scenario in result.scenarios:
            emoji = _direction_emoji(scenario.direction)
            direction_label = scenario.direction.value.upper()
            if scenario.direction == SignalDirection.NEUTRAL:
                lines.append(f"{emoji} {scenario.symbol}: NEUTRAL — No clear setup")
            else:
                score_str = f"{scenario.score}/10"
                entry_str = _format_price(scenario.entry_price)
                tp_str = _format_price(scenario.take_profit_1)
                lines.append(
                    f"{emoji} {scenario.symbol}: {direction_label} {score_str} — "
                    f"Entry {entry_str} → TP {tp_str}"
                )

    lines.append("")
    if result.best_trade:
        best_dir = result.best_trade.direction.value.upper()
        lines.append(
            f"🏆 Best Trade: {result.best_trade.symbol} {best_dir} "
            f"({result.best_trade.score}/10)"
        )
    lines.append(f"📊 {result.assets_scanned} assets scanned")

    return "\n".join(lines)


def format_shortness_rating(rating: ShortnessRating) -> str:
    """Format a shortness rating breakdown.

    Args:
        rating: ShortnessRating to format.

    Returns:
        str: Formatted rating breakdown.
    """
    bar_filled = int(rating.score)
    bar_empty = 10 - bar_filled
    bar = "█" * bar_filled + "░" * bar_empty

    lines = [
        f"📊 Shortness Rating: {rating.score}/10 ({rating.grade})",
        f"   {bar}",
        "",
        "Components:",
    ]

    for name, value in sorted(
        rating.components.items(), key=lambda x: x[1], reverse=True
    ):
        readable = name.replace("_", " ").title()
        lines.append(f"  • {readable}: {value:.1f}/10")

    if rating.reasoning:
        lines.append(f"\n💡 {rating.reasoning}")

    return "\n".join(lines)
