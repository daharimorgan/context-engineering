"""Rich CLI interface for the trading bot (development/testing).

Provides an interactive command-line interface for running scans,
analyzing individual assets, and managing the watchlist without
needing Telegram.
"""

import asyncio
import sys

from .dependencies import TradingBotDependencies
from .delivery.formatter import (
    format_scan_summary,
    format_trade_scenario,
    format_shortness_rating,
)

# Reason: try-import Rich for pretty output, fall back to plain print
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.prompt import Prompt

    console = Console()
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


def _print(text: str, style: str = "") -> None:
    """Print with Rich styling if available, else plain print.

    Args:
        text: Text to print.
        style: Rich style string (ignored if Rich not available).
    """
    if RICH_AVAILABLE:
        console.print(text, style=style)
    else:
        print(text)


def _input(prompt: str) -> str:
    """Get input with Rich prompt if available.

    Args:
        prompt: Prompt text.

    Returns:
        str: User input.
    """
    if RICH_AVAILABLE:
        return Prompt.ask(prompt)
    return input(f"{prompt}: ")


async def handle_scan(deps: TradingBotDependencies) -> None:
    """Run a full watchlist scan and display results.

    Args:
        deps: Initialized trading bot dependencies.
    """
    from .orchestrator.agent import run_scan

    _print("🔍 Scanning markets...", style="bold yellow")
    result = await run_scan(deps)
    summary = format_scan_summary(result)
    _print(summary)

    for scenario in result.scenarios:
        if scenario.confidence > 0:
            detail = format_trade_scenario(scenario)
            _print("")
            if RICH_AVAILABLE:
                console.print(Panel(detail, title=f"{scenario.symbol}"))
            else:
                _print(detail)

            if scenario.shortness_rating:
                rating_text = format_shortness_rating(scenario.shortness_rating)
                _print(rating_text)


async def handle_analyze(deps: TradingBotDependencies, symbol: str) -> None:
    """Analyze a single asset and display results.

    Args:
        deps: Initialized trading bot dependencies.
        symbol: Asset symbol to analyze.
    """
    from .orchestrator.agent import run_scan

    original_watchlist = deps.watchlist_crypto
    deps.watchlist_crypto = [symbol.upper()]

    _print(f"🔍 Analyzing {symbol.upper()}...", style="bold yellow")
    result = await run_scan(deps)

    deps.watchlist_crypto = original_watchlist

    if result.scenarios:
        detail = format_trade_scenario(result.scenarios[0])
        _print(detail)
        if result.scenarios[0].shortness_rating:
            _print("")
            _print(format_shortness_rating(result.scenarios[0].shortness_rating))
    else:
        _print(f"No signals generated for {symbol.upper()}")


async def interactive_loop(deps: TradingBotDependencies) -> None:
    """Run the interactive CLI loop.

    Args:
        deps: Initialized trading bot dependencies.
    """
    _print("🤖 Trading Bot CLI", style="bold green")
    _print("━━━━━━━━━━━━━━━━━━━━")
    _print(f"Watchlist: {', '.join(deps.watchlist_crypto)}")
    _print(f"Risk: {deps.risk_tolerance}/10")
    _print("Commands: scan, analyze <symbol>, watchlist, add <symbol>, "
           "remove <symbol>, risk <1-10>, quit")
    _print("")

    while True:
        try:
            cmd = _input("\n[trading_bot]").strip().lower()
        except (EOFError, KeyboardInterrupt):
            break

        if not cmd:
            continue

        parts = cmd.split()
        command = parts[0]
        args = parts[1:] if len(parts) > 1 else []

        if command in ("quit", "exit", "q"):
            _print("👋 Goodbye!", style="bold")
            break
        elif command == "scan":
            await handle_scan(deps)
        elif command == "analyze" and args:
            await handle_analyze(deps, args[0])
        elif command == "watchlist":
            crypto = deps.watchlist_crypto or []
            _print(f"🪙 Crypto: {', '.join(crypto)}")
            _print(f"⚡ Risk: {deps.risk_tolerance}/10")
        elif command == "add" and args:
            symbol = args[0].upper()
            if symbol not in deps.watchlist_crypto:
                deps.watchlist_crypto.append(symbol)
                _print(f"✅ Added {symbol}")
            else:
                _print(f"{symbol} already in watchlist")
        elif command == "remove" and args:
            symbol = args[0].upper()
            if symbol in deps.watchlist_crypto:
                deps.watchlist_crypto.remove(symbol)
                _print(f"✅ Removed {symbol}")
            else:
                _print(f"{symbol} not in watchlist")
        elif command == "risk" and args:
            try:
                level = int(args[0])
                if 1 <= level <= 10:
                    deps.risk_tolerance = level
                    _print(f"✅ Risk set to {level}/10")
                else:
                    _print("❌ Must be 1-10")
            except ValueError:
                _print("❌ Must be a number 1-10")
        else:
            _print("Unknown command. Try: scan, analyze <symbol>, watchlist, "
                   "add <symbol>, remove <symbol>, risk <1-10>, quit")


async def main() -> None:
    """CLI entry point."""
    deps = TradingBotDependencies()
    try:
        await deps.initialize()
        await interactive_loop(deps)
    finally:
        await deps.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
