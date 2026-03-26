"""Entry point for the Trading Bot Multi-Agent System.

Supports three modes:
- telegram: Start Telegram bot with periodic scheduler
- cli: Interactive CLI for development/testing
- scan: One-shot scan, print results, exit
"""

import argparse
import asyncio
import logging
import sys

from .dependencies import TradingBotDependencies
from .settings import load_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def run_telegram_mode(deps: TradingBotDependencies) -> None:
    """Start the Telegram bot with periodic scheduler.

    Args:
        deps: Initialized trading bot dependencies.
    """
    from .delivery.telegram_bot import TradingTelegramBot
    from .orchestrator.agent import run_scan
    from .scheduler import setup_scheduler

    settings = deps.settings
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        logger.error(
            "TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set in .env"
        )
        sys.exit(1)

    bot = TradingTelegramBot(
        token=settings.telegram_bot_token,
        chat_id=settings.telegram_chat_id,
        deps=deps,
    )

    # Setup scheduler
    async def scan_fn():
        return await run_scan(deps)

    scheduler = setup_scheduler(
        scan_fn=scan_fn,
        alert_fn=bot.send_alert,
        interval_minutes=settings.scan_interval_minutes,
    )
    scheduler.start()
    logger.info(
        f"Scheduler started: scanning every {settings.scan_interval_minutes}m"
    )

    # Start Telegram bot (blocking)
    await bot.start()


async def run_cli_mode(deps: TradingBotDependencies) -> None:
    """Start the interactive CLI.

    Args:
        deps: Initialized trading bot dependencies.
    """
    from .cli import interactive_loop

    await interactive_loop(deps)


async def run_scan_mode(deps: TradingBotDependencies) -> None:
    """Run a single scan and print results.

    Args:
        deps: Initialized trading bot dependencies.
    """
    from .delivery.formatter import format_scan_summary, format_trade_scenario
    from .orchestrator.agent import run_scan

    result = await run_scan(deps)
    print(format_scan_summary(result))
    print()
    for scenario in result.scenarios:
        if scenario.confidence > 0:
            print(format_trade_scenario(scenario))
            print()


async def async_main(mode: str) -> None:
    """Async main entry point.

    Args:
        mode: Execution mode (telegram, cli, scan).
    """
    settings = load_settings()
    deps = TradingBotDependencies(settings=settings)

    try:
        await deps.initialize()
        logger.info(
            f"Trading Bot starting in {mode} mode | "
            f"Watchlist: {deps.watchlist_crypto} | "
            f"Risk: {deps.risk_tolerance}/10"
        )

        if mode == "telegram":
            await run_telegram_mode(deps)
        elif mode == "cli":
            await run_cli_mode(deps)
        elif mode == "scan":
            await run_scan_mode(deps)
        else:
            logger.error(f"Unknown mode: {mode}")
            sys.exit(1)
    finally:
        await deps.cleanup()


def main() -> None:
    """Parse arguments and start the bot."""
    parser = argparse.ArgumentParser(
        description="Trading Bot Multi-Agent System"
    )
    parser.add_argument(
        "mode",
        choices=["telegram", "cli", "scan"],
        default="cli",
        nargs="?",
        help="Execution mode (default: cli)",
    )
    args = parser.parse_args()
    asyncio.run(async_main(args.mode))


if __name__ == "__main__":
    main()
