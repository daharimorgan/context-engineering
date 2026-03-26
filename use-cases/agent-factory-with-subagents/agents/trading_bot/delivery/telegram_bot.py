"""Telegram bot for delivering trade signals and handling commands.

Provides /scan, /watchlist, /add, /remove, /risk commands
for interacting with the trading bot via Telegram.
"""

import logging
from typing import Optional

from ..dependencies import TradingBotDependencies
from ..models import TradingScanResult, UserProfile
from .formatter import format_scan_summary, format_trade_scenario

logger = logging.getLogger(__name__)

# Reason: we try-import telegram to allow the rest of the codebase
# to work without python-telegram-bot installed (e.g., CLI-only mode)
try:
    from telegram import Update
    from telegram.ext import (
        Application,
        CommandHandler,
        ContextTypes,
        MessageHandler,
        filters,
    )

    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False


class TradingTelegramBot:
    """Telegram bot interface for the trading assistant.

    Handles user commands and delivers trade alerts.

    Args:
        token: Telegram bot API token.
        chat_id: Default chat ID for sending alerts.
        deps: Trading bot dependencies.
    """

    def __init__(
        self,
        token: str,
        chat_id: str,
        deps: TradingBotDependencies,
    ):
        if not TELEGRAM_AVAILABLE:
            raise ImportError(
                "python-telegram-bot is required. Install with: "
                "pip install python-telegram-bot"
            )
        self.token = token
        self.chat_id = chat_id
        self.deps = deps
        self.app: Optional[Application] = None

    def _build_app(self) -> "Application":
        """Build the Telegram application with command handlers.

        Returns:
            Application: Configured Telegram bot application.
        """
        app = Application.builder().token(self.token).build()

        app.add_handler(CommandHandler("start", self._cmd_start))
        app.add_handler(CommandHandler("scan", self._cmd_scan))
        app.add_handler(CommandHandler("watchlist", self._cmd_watchlist))
        app.add_handler(CommandHandler("add", self._cmd_add))
        app.add_handler(CommandHandler("remove", self._cmd_remove))
        app.add_handler(CommandHandler("risk", self._cmd_risk))
        app.add_handler(CommandHandler("help", self._cmd_help))

        return app

    async def _cmd_start(
        self, update: "Update", context: "ContextTypes.DEFAULT_TYPE"
    ) -> None:
        """Handle /start command — welcome message and risk setup.

        Args:
            update: Telegram update object.
            context: Callback context.
        """
        welcome = (
            "🤖 Trading Bot Assistant\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Welcome! I analyze crypto markets and deliver trade signals.\n\n"
            "What's your risk tolerance? (1-10)\n"
            "  1-3: Conservative (high-confidence only)\n"
            "  4-6: Moderate (balanced R/R)\n"
            "  7-10: Aggressive (includes leveraged plays)\n\n"
            "Set it with: /risk <number>\n\n"
            "Commands:\n"
            "/scan — Run market analysis now\n"
            "/watchlist — View your watchlist\n"
            "/add <symbol> — Add to watchlist\n"
            "/remove <symbol> — Remove from watchlist\n"
            "/risk <1-10> — Set risk tolerance\n"
            "/help — Show this message"
        )
        await update.message.reply_text(welcome)

    async def _cmd_scan(
        self, update: "Update", context: "ContextTypes.DEFAULT_TYPE"
    ) -> None:
        """Handle /scan command — run analysis and send results.

        Args:
            update: Telegram update object.
            context: Callback context.
        """
        await update.message.reply_text("🔍 Scanning markets... This may take a moment.")

        try:
            from ..orchestrator.agent import run_scan

            result = await run_scan(self.deps)
            summary = format_scan_summary(result)
            await update.message.reply_text(summary)

            # Send detailed signals for top trades
            for scenario in result.scenarios[:3]:
                if scenario.confidence > 0:
                    detail = format_trade_scenario(scenario)
                    await update.message.reply_text(detail)

        except Exception as e:
            logger.error(f"Scan failed: {e}")
            await update.message.reply_text(f"❌ Scan failed: {str(e)[:200]}")

    async def _cmd_watchlist(
        self, update: "Update", context: "ContextTypes.DEFAULT_TYPE"
    ) -> None:
        """Handle /watchlist command — show current watchlist.

        Args:
            update: Telegram update object.
            context: Callback context.
        """
        crypto = self.deps.watchlist_crypto or []
        stocks = self.deps.watchlist_stocks or []
        msg = "📋 Your Watchlist\n━━━━━━━━━━━━━━━━━━━━\n"
        if crypto:
            msg += f"🪙 Crypto: {', '.join(crypto)}\n"
        if stocks:
            msg += f"📈 Stocks: {', '.join(stocks)}\n"
        if not crypto and not stocks:
            msg += "Empty! Use /add <symbol> to add assets."
        msg += f"\n⚡ Risk: {self.deps.risk_tolerance}/10"
        await update.message.reply_text(msg)

    async def _cmd_add(
        self, update: "Update", context: "ContextTypes.DEFAULT_TYPE"
    ) -> None:
        """Handle /add <symbol> command.

        Args:
            update: Telegram update object.
            context: Callback context.
        """
        if not context.args:
            await update.message.reply_text("Usage: /add <symbol> (e.g., /add AVAX)")
            return

        symbol = context.args[0].upper()
        if symbol not in self.deps.watchlist_crypto:
            self.deps.watchlist_crypto.append(symbol)
            await update.message.reply_text(f"✅ Added {symbol} to watchlist")
        else:
            await update.message.reply_text(f"{symbol} is already in your watchlist")

    async def _cmd_remove(
        self, update: "Update", context: "ContextTypes.DEFAULT_TYPE"
    ) -> None:
        """Handle /remove <symbol> command.

        Args:
            update: Telegram update object.
            context: Callback context.
        """
        if not context.args:
            await update.message.reply_text("Usage: /remove <symbol>")
            return

        symbol = context.args[0].upper()
        if symbol in self.deps.watchlist_crypto:
            self.deps.watchlist_crypto.remove(symbol)
            await update.message.reply_text(f"✅ Removed {symbol} from watchlist")
        else:
            await update.message.reply_text(f"{symbol} is not in your watchlist")

    async def _cmd_risk(
        self, update: "Update", context: "ContextTypes.DEFAULT_TYPE"
    ) -> None:
        """Handle /risk <1-10> command.

        Args:
            update: Telegram update object.
            context: Callback context.
        """
        if not context.args:
            await update.message.reply_text(
                f"Current risk: {self.deps.risk_tolerance}/10\n"
                "Usage: /risk <1-10>"
            )
            return

        try:
            level = int(context.args[0])
            if not 1 <= level <= 10:
                raise ValueError("Out of range")
            self.deps.risk_tolerance = level
            labels = {
                range(1, 4): "Conservative",
                range(4, 7): "Moderate",
                range(7, 11): "Aggressive",
            }
            label = next(
                v for k, v in labels.items() if level in k
            )
            await update.message.reply_text(
                f"✅ Risk tolerance set to {level}/10 ({label})"
            )
        except (ValueError, StopIteration):
            await update.message.reply_text("❌ Please provide a number between 1 and 10")

    async def _cmd_help(
        self, update: "Update", context: "ContextTypes.DEFAULT_TYPE"
    ) -> None:
        """Handle /help command.

        Args:
            update: Telegram update object.
            context: Callback context.
        """
        await self._cmd_start(update, context)

    async def send_alert(self, result: TradingScanResult) -> None:
        """Send a scan result alert to the configured chat.

        Used by the scheduler for periodic alerts.

        Args:
            result: Scan result to send.
        """
        if not self.app:
            self.app = self._build_app()
            await self.app.initialize()

        summary = format_scan_summary(result)
        await self.app.bot.send_message(
            chat_id=self.chat_id, text=summary
        )

        for scenario in result.scenarios[:3]:
            if scenario.confidence > 0:
                detail = format_trade_scenario(scenario)
                await self.app.bot.send_message(
                    chat_id=self.chat_id, text=detail
                )

    async def start(self) -> None:
        """Start the Telegram bot (blocking).

        Initializes the application and starts polling for updates.
        """
        self.app = self._build_app()
        logger.info("Starting Telegram bot...")
        await self.app.run_polling()
