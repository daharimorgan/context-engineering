"""Dependencies for Trading Bot Multi-Agent System."""

from dataclasses import dataclass, field
from typing import Optional, Any

import httpx

from .settings import Settings, load_settings


@dataclass
class TradingBotDependencies:
    """Dependencies injected into agent contexts.

    Holds shared resources like HTTP client, database connection,
    and user-specific settings like risk tolerance.
    """

    settings: Optional[Settings] = None
    http_client: Optional[httpx.AsyncClient] = None
    db_connection: Optional[Any] = None  # aiosqlite.Connection
    risk_tolerance: int = 5
    watchlist_crypto: list[str] = field(default_factory=list)
    watchlist_stocks: list[str] = field(default_factory=list)

    async def initialize(self) -> None:
        """Initialize external connections and load settings.

        Creates the shared HTTP client and loads the watchlist
        from settings if not already provided.
        """
        if not self.settings:
            self.settings = load_settings()

        if not self.http_client:
            self.http_client = httpx.AsyncClient(
                timeout=httpx.Timeout(30.0),
                headers={"Accept": "application/json"},
            )

        if not self.watchlist_crypto:
            self.watchlist_crypto = self.settings.crypto_symbols

        if not self.watchlist_stocks:
            self.watchlist_stocks = self.settings.stock_symbols

        if self.risk_tolerance == 5 and self.settings.default_risk_tolerance != 5:
            self.risk_tolerance = self.settings.default_risk_tolerance

    async def cleanup(self) -> None:
        """Clean up external connections."""
        if self.http_client:
            await self.http_client.aclose()
            self.http_client = None
        if self.db_connection:
            await self.db_connection.close()
            self.db_connection = None
