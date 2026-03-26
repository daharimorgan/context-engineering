"""Periodic scan scheduler for the trading bot.

Uses APScheduler to run market scans at configurable intervals
and deliver results via Telegram.
"""

import logging
from typing import Callable, Awaitable, Optional

logger = logging.getLogger(__name__)

# Reason: try-import to allow CLI-only usage without APScheduler
try:
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.interval import IntervalTrigger

    SCHEDULER_AVAILABLE = True
except ImportError:
    SCHEDULER_AVAILABLE = False


async def scheduled_scan(
    scan_fn: Callable[[], Awaitable],
    alert_fn: Optional[Callable] = None,
) -> None:
    """Execute a scheduled scan and optionally send alerts.

    Args:
        scan_fn: Async function that runs the scan and returns TradingScanResult.
        alert_fn: Optional async function to send the result (e.g., Telegram alert).
    """
    try:
        logger.info("Running scheduled scan...")
        result = await scan_fn()
        logger.info(
            f"Scan complete: {result.assets_scanned} assets, "
            f"{len(result.scenarios)} signals"
        )
        if alert_fn and result.scenarios:
            await alert_fn(result)
    except Exception as e:
        logger.error(f"Scheduled scan failed: {e}")


def setup_scheduler(
    scan_fn: Callable[[], Awaitable],
    alert_fn: Optional[Callable] = None,
    interval_minutes: int = 60,
) -> "AsyncIOScheduler":
    """Configure the periodic scan scheduler.

    Args:
        scan_fn: Async function that runs the scan.
        alert_fn: Optional async function to send results.
        interval_minutes: Minutes between scans.

    Returns:
        AsyncIOScheduler: Configured but not started scheduler.

    Raises:
        ImportError: If APScheduler is not installed.
    """
    if not SCHEDULER_AVAILABLE:
        raise ImportError(
            "apscheduler is required. Install with: pip install apscheduler"
        )

    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        scheduled_scan,
        trigger=IntervalTrigger(minutes=interval_minutes),
        args=[scan_fn, alert_fn],
        id="watchlist_scan",
        replace_existing=True,
        name=f"Watchlist scan every {interval_minutes}m",
    )

    logger.info(f"Scheduler configured: scan every {interval_minutes} minutes")
    return scheduler
