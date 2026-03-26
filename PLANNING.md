# Project Planning

## Architecture

This repository is a **Context Engineering Template** demonstrating best practices for AI-assisted development using PRPs (Product Requirements Prompts).

### Use Cases
- `agent-factory-with-subagents/` — Multi-agent orchestration framework
- `pydantic-ai/` — Pydantic AI agent templates
- `mcp-server/` — MCP server on Cloudflare Workers
- `template-generator/` — Meta-template generator

### Active Development: Trading Bot Multi-Agent System
Located at: `use-cases/agent-factory-with-subagents/agents/trading_bot/`

A personal trading assistant using 4 specialized AI agents:
1. **Data Sourcing Agent** — Fetches live crypto/stock data (CoinGecko, Binance)
2. **Technical Analysis Agent** — EMA, RSI, MACD, Bollinger, Volume, ATR analysis
3. **Fundamental Analysis Agent** — News sentiment, on-chain metrics, Fear & Greed
4. **Orchestrator Agent** — Combines signals, rates shortness, generates trade suggestions

**Delivery**: Telegram bot + CLI
**Trigger**: Periodic (APScheduler) + on-demand (/scan)
**Storage**: SQLite via aiosqlite

## Style & Patterns
- Python 3.11+, PEP8, Black formatting, type hints
- Pydantic for data validation, pydantic-settings for config
- Google-style docstrings
- Files < 500 lines
- pytest with conftest fixtures

## Goals
- Crypto-first market analysis with all trade directions (long/short/neutral)
- Risk-tolerance-aware suggestions (1-10 scale)
- Firm entry/exit levels on every trade (no vague ranges)
- Multi-timeframe technical analysis (1h, 4h, 1d)
- Shortness rating combining short-selling quality + short-term viability
