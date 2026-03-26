"""SQLite storage for Trading Bot.

Provides async helpers built on :mod:`aiosqlite` for persisting trade
signals, price snapshots, and user profiles.
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiosqlite

from ..models import AssetType, PriceData, TradeScenario, UserProfile

logger = logging.getLogger(__name__)

_SCHEMA_PATH = Path(__file__).parent / "schema.sql"


async def init_db(db_path: str) -> aiosqlite.Connection:
    """Open a database connection and apply the schema.

    Args:
        db_path: Filesystem path for the SQLite database file.

    Returns:
        aiosqlite.Connection: An open, ready-to-use connection.
    """
    conn = await aiosqlite.connect(db_path)
    conn.row_factory = aiosqlite.Row

    schema_sql = _SCHEMA_PATH.read_text(encoding="utf-8")
    await conn.executescript(schema_sql)
    await conn.commit()

    logger.info("Database initialised at %s", db_path)
    return conn


async def store_signal(conn: aiosqlite.Connection, signal: TradeScenario) -> None:
    """Insert a trade signal into the database.

    Args:
        conn: Active database connection.
        signal: The trade scenario to persist.
    """
    shortness_score = (
        signal.shortness_rating.score if signal.shortness_rating else None
    )

    await conn.execute(
        """
        INSERT INTO trade_signals (
            symbol, asset_type, direction,
            entry_price, stop_loss, take_profit_1, take_profit_2, take_profit_3,
            risk_reward_ratio, score, shortness_score, confidence,
            technical_summary, fundamental_summary, reasoning
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            signal.symbol,
            signal.asset_type.value,
            signal.direction.value,
            signal.entry_price,
            signal.stop_loss,
            signal.take_profit_1,
            signal.take_profit_2,
            signal.take_profit_3,
            signal.risk_reward_ratio,
            signal.score,
            shortness_score,
            signal.confidence,
            signal.technical_summary,
            signal.fundamental_summary,
            signal.reasoning,
        ),
    )
    await conn.commit()
    logger.debug("Stored signal for %s", signal.symbol)


async def get_recent_signals(
    conn: aiosqlite.Connection,
    symbol: Optional[str] = None,
    limit: int = 10,
) -> list[dict]:
    """Query the most recent trade signals, optionally filtered by symbol.

    Args:
        conn: Active database connection.
        symbol: If provided, filter signals to this symbol only.
        limit: Maximum number of rows to return.

    Returns:
        list[dict]: Signal rows as dictionaries, newest first.
    """
    if symbol:
        cursor = await conn.execute(
            "SELECT * FROM trade_signals WHERE symbol = ? "
            "ORDER BY created_at DESC LIMIT ?",
            (symbol.upper(), limit),
        )
    else:
        cursor = await conn.execute(
            "SELECT * FROM trade_signals ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )

    rows = await cursor.fetchall()
    return [dict(row) for row in rows]


async def store_price_snapshot(
    conn: aiosqlite.Connection,
    price: PriceData,
) -> None:
    """Insert a price snapshot into the database.

    Args:
        conn: Active database connection.
        price: Price data to persist.
    """
    await conn.execute(
        """
        INSERT INTO price_snapshots (symbol, asset_type, price, volume_24h, market_cap)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            price.symbol,
            price.asset_type.value,
            price.current_price,
            price.volume_24h,
            price.market_cap,
        ),
    )
    await conn.commit()
    logger.debug("Stored price snapshot for %s: %.2f", price.symbol, price.current_price)


async def get_user_profile(
    conn: aiosqlite.Connection,
    chat_id: str,
) -> Optional[UserProfile]:
    """Retrieve a user profile by chat ID.

    Args:
        conn: Active database connection.
        chat_id: Unique chat identifier for the user.

    Returns:
        UserProfile | None: The profile if found, otherwise ``None``.
    """
    cursor = await conn.execute(
        "SELECT * FROM user_profiles WHERE chat_id = ?",
        (chat_id,),
    )
    row = await cursor.fetchone()
    if not row:
        return None

    row_dict = dict(row)
    # Reason: watchlist columns are stored as comma-separated strings in
    # SQLite but the Pydantic model expects lists.
    crypto_raw = row_dict.get("watchlist_crypto", "BTC,ETH,SOL")
    stocks_raw = row_dict.get("watchlist_stocks", "")

    return UserProfile(
        chat_id=row_dict["chat_id"],
        risk_tolerance=row_dict.get("risk_tolerance", 5),
        watchlist_crypto=[s.strip() for s in crypto_raw.split(",") if s.strip()],
        watchlist_stocks=[s.strip() for s in stocks_raw.split(",") if s.strip()],
        created_at=row_dict.get("created_at", datetime.utcnow()),
        updated_at=row_dict.get("updated_at", datetime.utcnow()),
    )


async def upsert_user_profile(
    conn: aiosqlite.Connection,
    profile: UserProfile,
) -> None:
    """Insert or update a user profile.

    Args:
        conn: Active database connection.
        profile: User profile to persist.
    """
    crypto_str = ",".join(profile.watchlist_crypto)
    stocks_str = ",".join(profile.watchlist_stocks)

    await conn.execute(
        """
        INSERT INTO user_profiles (chat_id, risk_tolerance, watchlist_crypto,
                                   watchlist_stocks, updated_at)
        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(chat_id) DO UPDATE SET
            risk_tolerance = excluded.risk_tolerance,
            watchlist_crypto = excluded.watchlist_crypto,
            watchlist_stocks = excluded.watchlist_stocks,
            updated_at = CURRENT_TIMESTAMP
        """,
        (
            profile.chat_id,
            profile.risk_tolerance,
            crypto_str,
            stocks_str,
        ),
    )
    await conn.commit()
    logger.debug("Upserted profile for chat_id %s", profile.chat_id)
