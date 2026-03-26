"""Settings configuration for Trading Bot Multi-Agent System."""

from pydantic_settings import BaseSettings
from pydantic import Field, ConfigDict
from dotenv import load_dotenv
from typing import Optional

load_dotenv()


class Settings(BaseSettings):
    """Application settings with environment variable support.

    All configuration is loaded from environment variables or a .env file.
    See .env.example for required and optional variables.
    """

    model_config = ConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # LLM Configuration
    llm_provider: str = Field(
        default="openai",
        description="LLM provider (openai, anthropic, gemini, ollama, etc.)",
    )
    llm_api_key: str = Field(
        ...,
        description="API key for the LLM provider",
    )
    llm_model: str = Field(
        default="gpt-4o-mini",
        description="Model to use for agent reasoning",
    )
    llm_base_url: Optional[str] = Field(
        default="https://api.openai.com/v1",
        description="Base URL for the LLM API (for OpenAI-compatible providers)",
    )

    # Crypto API Configuration
    coingecko_api_key: Optional[str] = Field(
        default=None,
        description="CoinGecko API key (optional, free tier works without)",
    )
    cryptopanic_api_key: Optional[str] = Field(
        default=None,
        description="CryptoPanic API key for crypto news sentiment",
    )

    # Stock API Configuration (for future use)
    alpha_vantage_api_key: Optional[str] = Field(
        default=None,
        description="Alpha Vantage API key for stock data fallback",
    )
    newsapi_key: Optional[str] = Field(
        default=None,
        description="NewsAPI key for stock news sentiment",
    )

    # Telegram Configuration
    telegram_bot_token: Optional[str] = Field(
        default=None,
        description="Telegram Bot API token from @BotFather",
    )
    telegram_chat_id: Optional[str] = Field(
        default=None,
        description="Telegram chat ID to send alerts to",
    )

    # Watchlist Configuration
    watchlist_crypto: str = Field(
        default="BTC,ETH,SOL",
        description="Comma-separated list of crypto symbols to watch",
    )
    watchlist_stocks: str = Field(
        default="",
        description="Comma-separated list of stock symbols to watch",
    )

    # Scheduler Configuration
    scan_interval_minutes: int = Field(
        default=60,
        description="Minutes between automatic scans",
    )

    # Risk Configuration
    default_risk_tolerance: int = Field(
        default=5,
        description="Default risk tolerance (1-10), adjustable per user",
    )

    # Storage Configuration
    database_path: str = Field(
        default="trading_bot.db",
        description="Path to SQLite database file",
    )

    @property
    def crypto_symbols(self) -> list[str]:
        """Parse watchlist_crypto into a list of symbols.

        Returns:
            list[str]: List of uppercase crypto symbols.
        """
        if not self.watchlist_crypto:
            return []
        return [s.strip().upper() for s in self.watchlist_crypto.split(",") if s.strip()]

    @property
    def stock_symbols(self) -> list[str]:
        """Parse watchlist_stocks into a list of symbols.

        Returns:
            list[str]: List of uppercase stock symbols.
        """
        if not self.watchlist_stocks:
            return []
        return [s.strip().upper() for s in self.watchlist_stocks.split(",") if s.strip()]


def load_settings() -> Settings:
    """Load settings with proper error handling.

    Returns:
        Settings: Validated application settings.

    Raises:
        ValueError: If required settings are missing or invalid.
    """
    try:
        return Settings()
    except Exception as e:
        error_msg = f"Failed to load settings: {e}"
        if "llm_api_key" in str(e).lower():
            error_msg += "\nMake sure to set LLM_API_KEY in your .env file"
        raise ValueError(error_msg) from e
