"""Fundamental Analysis agent for the Trading Bot.

Uses pydantic-ai to wrap an LLM that interprets news sentiment,
on-chain metrics, and market fear/greed data to produce a
:class:`FundamentalSignal`.
"""

from pydantic_ai import Agent, RunContext

from ..dependencies import TradingBotDependencies
from ..models import AssetType, FundamentalSignal
from ..prompts import FUNDAMENTAL_ANALYSIS_PROMPT
from ..providers import get_llm_model

fundamental_analysis_agent = Agent(
    get_llm_model(),
    deps_type=TradingBotDependencies,
    result_type=FundamentalSignal,
    system_prompt=FUNDAMENTAL_ANALYSIS_PROMPT,
)


@fundamental_analysis_agent.tool
async def get_fundamental_data(
    ctx: RunContext[TradingBotDependencies],
    symbol: str,
) -> str:
    """Fetch fundamental data for analysis.

    Retrieves news sentiment, on-chain metrics, and the Fear & Greed
    Index for the given symbol and returns the result as JSON so the
    LLM can interpret it.

    Args:
        ctx: Run context carrying shared dependencies.
        symbol: Crypto ticker symbol (e.g. "BTC").

    Returns:
        str: JSON-serialised :class:`FundamentalSignal`.
    """
    from .tools import build_fundamental_signal

    client = ctx.deps.http_client
    api_key = (
        ctx.deps.settings.cryptopanic_api_key if ctx.deps.settings else None
    )
    signal = await build_fundamental_signal(
        client, symbol, AssetType.CRYPTO, api_key
    )
    return signal.model_dump_json()
