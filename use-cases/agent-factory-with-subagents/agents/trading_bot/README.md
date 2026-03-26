# Trading Bot Multi-Agent System

A personal trading assistant that uses specialized AI agents for technical analysis, fundamental analysis, and data sourcing to generate trade suggestions with firm entry/exit levels and shortness ratings.

## Architecture

```
[Scheduler / Telegram /scan command]
        │
        ▼
[Orchestrator Agent] ─── combines outputs, rates trades
        │
        ├──▶ [Data Sourcing Agent] ──▶ CoinGecko, Binance
        ├──▶ [Technical Analysis Agent] ──▶ EMA, RSI, MACD, BB, Volume, ATR
        └──▶ [Fundamental Analysis Agent] ──▶ News sentiment, Fear & Greed, on-chain
        │
        ▼
[TradeScenario + ShortnessRating] ──▶ SQLite + Telegram delivery
```

### Why Multiple Agents?
Each agent gets focused data and a focused prompt:
- **Data Sourcing**: Raw API calls only — no analysis overhead
- **Technical Analysis**: Full context window dedicated to chart analysis across 3 timeframes
- **Fundamental Analysis**: Full context for news/sentiment narrative
- **Orchestrator**: Receives pre-analyzed summaries, synthesizes final signal

This produces deeper analysis while keeping token costs low (~2-4K tokens per agent vs ~15K+ for a monolithic agent).

## Quick Start

### 1. Setup
```bash
cd use-cases/agent-factory-with-subagents/agents/trading_bot
cp .env.example .env
# Edit .env with your API keys (at minimum: LLM_API_KEY)
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Run

**CLI Mode** (development/testing):
```bash
python -m trading_bot.main cli
```

**Telegram Mode** (with periodic scanning):
```bash
# Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env first
python -m trading_bot.main telegram
```

**One-Shot Scan**:
```bash
python -m trading_bot.main scan
```

## Configuration

All settings via environment variables or `.env` file:

| Variable | Required | Description |
|----------|----------|-------------|
| `LLM_API_KEY` | Yes | API key for LLM provider |
| `LLM_MODEL` | No | Model name (default: gpt-4o-mini) |
| `TELEGRAM_BOT_TOKEN` | For Telegram | Bot token from @BotFather |
| `TELEGRAM_CHAT_ID` | For Telegram | Your chat ID |
| `WATCHLIST_CRYPTO` | No | Comma-separated symbols (default: BTC,ETH,SOL) |
| `SCAN_INTERVAL_MINUTES` | No | Auto-scan interval (default: 60) |
| `DEFAULT_RISK_TOLERANCE` | No | Risk level 1-10 (default: 5) |
| `CRYPTOPANIC_API_KEY` | No | For crypto news sentiment |

## Telegram Commands

| Command | Description |
|---------|-------------|
| `/scan` | Run market analysis now |
| `/watchlist` | View your watchlist |
| `/add <symbol>` | Add asset to watchlist |
| `/remove <symbol>` | Remove asset from watchlist |
| `/risk <1-10>` | Set risk tolerance |
| `/help` | Show all commands |

## Risk Tolerance

- **1-3 (Conservative)**: High-confidence trades only (>70%), wider stops
- **4-6 (Moderate)**: Standard trades, balanced risk/reward
- **7-10 (Aggressive)**: Includes leveraged plays, tighter stops, TP3 targets

## Technical Indicators

| Indicator | Parameters | Usage |
|-----------|-----------|-------|
| EMA | 9, 21, 50, 200 | Trend direction, crossovers |
| RSI | 14-period | Overbought/oversold (>70/<30) |
| MACD | 12/26/9 | Momentum, crossovers |
| Bollinger Bands | 20, 2σ | Volatility, squeeze/breakout |
| ATR | 14-period | Volatility, stop-loss sizing |
| Volume SMA | 20-period | Volume confirmation |
| Stochastic RSI | 14-period | Additional momentum |

## Shortness Rating (0-10)

Composite score measuring short-selling quality + short-term trade viability:

| Component | Weight |
|-----------|--------|
| RSI overbought | 15% |
| MACD bearish crossover | 15% |
| Bollinger Band position | 10% |
| Trend (SMA death cross) | 10% |
| Volume decline on rally | 10% |
| News sentiment (negative) | 15% |
| ATR / Volatility | 10% |
| Timeframe alignment | 15% |

**Grades**: A+ (9-10), A (8-8.9), B+ (7-7.9), B (6-6.9), C (5-5.9), D/F (<5)

## Testing

```bash
# From the project root
PYTHONPATH=use-cases/agent-factory-with-subagents/agents \
  python -m pytest use-cases/agent-factory-with-subagents/agents/trading_bot/tests/ -v
```

## Project Structure

```
trading_bot/
├── settings.py              # Configuration (pydantic-settings)
├── providers.py             # LLM model factory
├── models.py                # All Pydantic data models
├── dependencies.py          # Shared dependencies (HTTP client, DB)
├── prompts.py               # System prompts for all agents
├── data_sourcing/           # Data Sourcing Agent
├── technical_analysis/      # Technical Analysis Agent + indicators
├── fundamental_analysis/    # Fundamental Analysis Agent
├── orchestrator/            # Orchestrator Agent + scoring
├── delivery/                # Telegram bot + message formatter
├── storage/                 # SQLite database layer
├── scheduler.py             # APScheduler periodic scanning
├── cli.py                   # Rich CLI interface
├── main.py                  # Entry point
└── tests/                   # Pytest test suite (83 tests)
```
