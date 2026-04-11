# CLAUDE.md — Trade Not Project

> This file provides Claude with the full context, architecture, conventions, and rules for the **Trade Not** project. Read this file at the start of every session before making any changes.

---

## 🗂️ Project Overview

**Trade Not** is a ticker-based trade intelligence platform focused primarily on crypto, but designed to support any financial ticker. It provides AI-powered trade suggestions with ratings, confidence levels, and long/short scenarios based on technical and fundamental indicators.

**Core capabilities:**
- Trade suggestion engine (AI-rated signals per ticker)
- Long-term and short-term trade recommendations
- Rating system: 0–5 stars + confidence % + Strong Buy/Sell signal + Long/Short scenario
- Real-time and scheduled notifications/alerts
- Trade execution and order tracking
- Market data ingestion from multiple sources

---

## 🧱 Architecture & Stack

### Backend
- **Language:** Python 3.11+
- **Framework:** FastAPI
- **Package manager:** pip + `requirements.txt` (use `venv` for local dev)
- **DB client:** Supabase Python SDK (`supabase-py`)
- **Validation:** Pydantic v2
- **Formatting:** black + isort
- **Linting:** ruff

### Database & Auth
- **Database:** Supabase (PostgreSQL under the hood)
- **Auth:** Supabase Auth (email, OAuth, magic link)
- **Realtime:** Supabase Realtime for live notifications/alerts

### AI / LLM Layer
- **Orchestration:** LangChain agents
- **LLM routing:** OpenRouter — model selected dynamically based on task complexity
  - Fast/cheap model (e.g., `mistral-7b`) → data extraction, formatting tasks
  - Powerful model (e.g., `anthropic/claude-3-5-sonnet`) → final signal reasoning
- **MCP (Model Context Protocol):** Use MCP servers where they provide the best leverage:
  - Market data retrieval
  - Supabase MCP server for DB access within agent context
  - External API connections (CoinGecko, Polygon, etc.)
- Store all model names and MCP configs in `config.py`, never hardcoded

### External Data Sources
| Source | Use Case |
|---|---|
| CoinGecko / CoinMarketCap | Crypto prices, market cap, volume, trending tickers |
| Alpha Vantage / Polygon.io | OHLCV data, technical indicators, fundamentals |

### Deployment
- **Platform:** Railway
- **Containerization:** Docker (`Dockerfile` required at project root)
- **Env management:** `.env` locally, Railway environment variables in production
- **CI/CD:** Railway auto-deploy on push to `main`

---

## 📁 Project Structure

```
trade-not/
├── app/
│   ├── main.py                   # FastAPI app entrypoint
│   ├── config.py                 # Settings via pydantic-settings + python-dotenv
│   ├── dependencies.py           # Shared FastAPI dependencies (DB client, auth, etc.)
│   │
│   ├── auth/
│   │   ├── router.py             # Auth endpoints (login, register, refresh)
│   │   └── service.py            # Supabase Auth integration
│   │
│   ├── tickers/
│   │   ├── router.py             # Ticker search and lookup endpoints
│   │   ├── service.py            # Ticker data fetching and normalization
│   │   └── schemas.py            # Pydantic models for ticker data
│   │
│   ├── signals/
│   │   ├── router.py             # Trade signal endpoints
│   │   ├── service.py            # Signal generation orchestration
│   │   ├── agent.py              # LangChain agent — reasoning and signal generation
│   │   ├── tools.py              # Agent tools (fetch price, indicators, news, etc.)
│   │   ├── prompts.py            # All system/user prompts (never inline)
│   │   └── schemas.py            # Pydantic models for signals and ratings
│   │
│   ├── orders/
│   │   ├── router.py             # Trade order endpoints (create, list, cancel)
│   │   ├── service.py            # Order lifecycle logic
│   │   └── schemas.py            # Pydantic models for orders
│   │
│   ├── notifications/
│   │   ├── router.py             # Notification preference endpoints
│   │   ├── service.py            # Alert dispatch and Supabase Realtime integration
│   │   └── schemas.py            # Pydantic models for alerts
│   │
│   └── market_data/
│       ├── coingecko.py          # CoinGecko API client
│       ├── coinmarketcap.py      # CoinMarketCap API client
│       ├── alphavantage.py       # Alpha Vantage API client
│       ├── polygon.py            # Polygon.io API client
│       └── aggregator.py         # Unified market data interface (single entry point)
│
├── tests/
│   ├── test_signals.py
│   ├── test_orders.py
│   ├── test_market_data.py
│   └── test_notifications.py
│
├── .env
├── .env.example
├── Dockerfile
├── requirements.txt
├── PLANNING.md
├── TASK.md
└── CLAUDE.md
```

---

## 🔢 Trade Rating System

Every trade suggestion must include all of the following fields. This schema is the single source of truth — never deviate from it.

| Field | Type | Values | Description |
|---|---|---|---|
| `stars` | `float` | 0.0 – 5.0 | Overall signal strength (0 = avoid, 5 = highest conviction) |
| `confidence` | `float` | 0.0 – 100.0 | Percentage confidence in the signal |
| `signal` | `enum` | See below | Qualitative trade label |
| `direction` | `enum` | `LONG`, `SHORT`, `NEUTRAL` | Suggested trade direction |
| `timeframe` | `enum` | `SHORT_TERM`, `LONG_TERM` | Signal horizon |
| `reasoning` | `str` | — | Human-readable explanation of the signal |
| `indicators_used` | `list[str]` | — | TA/FA indicators that informed the rating |
| `generated_at` | `datetime` | — | UTC timestamp of signal generation |

**Signal enum values:** `STRONG_BUY`, `BUY`, `NEUTRAL`, `SELL`, `STRONG_SELL`

**Pydantic schema:**
```python
from enum import Enum
from datetime import datetime
from pydantic import BaseModel, Field

class SignalLabel(str, Enum):
    STRONG_BUY = "STRONG_BUY"
    BUY = "BUY"
    NEUTRAL = "NEUTRAL"
    SELL = "SELL"
    STRONG_SELL = "STRONG_SELL"

class Direction(str, Enum):
    LONG = "LONG"
    SHORT = "SHORT"
    NEUTRAL = "NEUTRAL"

class Timeframe(str, Enum):
    SHORT_TERM = "SHORT_TERM"
    LONG_TERM = "LONG_TERM"

class TradeSignal(BaseModel):
    ticker: str
    stars: float = Field(..., ge=0.0, le=5.0)
    confidence: float = Field(..., ge=0.0, le=100.0)
    signal: SignalLabel
    direction: Direction
    timeframe: Timeframe
    reasoning: str
    indicators_used: list[str]
    generated_at: datetime
```

---

## 🤖 AI Agent Rules

### LangChain Agent (`app/signals/agent.py`)
- All trade signal reasoning runs through a LangChain agent
- The agent must call the appropriate tools (price fetch, indicator fetch, news) **before** producing a signal
- System prompts must live in `app/signals/prompts.py` — never hardcode prompts inline in agent logic
- The agent output must be parsed into a `TradeSignal` Pydantic model before returning to the API layer

### OpenRouter LLM Routing
- Use LangChain's `ChatOpenAI` with a custom `base_url` pointed at OpenRouter
- Model selection is situation-based:
  - **Extraction/formatting tasks** → fast, cheap model
  - **Final trade reasoning** → high-capability model
- All model IDs must be stored in `config.py`, not hardcoded in agent or tool files

### MCP Usage
- Document every MCP server used in `PLANNING.md` with its purpose
- Prefer MCP servers for: market data retrieval, Supabase DB access within agents, external API integrations
- MCP tool definitions live in `tools.py` under the relevant module

---

## 🧪 Testing

- All tests use **pytest**
- Tests live in `/tests/`, mirroring the `app/` structure
- Run tests with: `pytest tests/ -v`
- **Mock all external API calls** — never make real HTTP calls in unit tests (use `pytest-mock`)
- Every module must have at minimum:
  - 1 test for expected/happy-path behavior
  - 1 edge case test
  - 1 failure/error case test

---

## ⚙️ Environment Variables

All secrets go in `.env` locally and Railway environment variables in production. Keep `.env.example` in sync with every new variable added.

```env
# Supabase
SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=

# OpenRouter
OPENROUTER_API_KEY=
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1

# LLM Model IDs (set in config.py, sourced from env)
LLM_FAST_MODEL=mistralai/mistral-7b-instruct
LLM_REASONING_MODEL=anthropic/claude-3-5-sonnet

# Market Data
COINGECKO_API_KEY=
COINMARKETCAP_API_KEY=
ALPHA_VANTAGE_API_KEY=
POLYGON_API_KEY=

# App
APP_ENV=development   # development | production
LOG_LEVEL=INFO
```

Load env vars using `pydantic-settings`:
```python
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()

class Settings(BaseSettings):
    supabase_url: str
    supabase_anon_key: str
    openrouter_api_key: str
    ...
```

---

## 🔄 Project Awareness & Context

- **Always read `PLANNING.md`** at the start of a new conversation to understand architecture, goals, and constraints.
- **Check `TASK.md`** before starting any task. If the task isn't listed, add it with a brief description and today's date.
- **Mark completed tasks in `TASK.md`** immediately after finishing them.
- Add newly discovered sub-tasks or TODOs to `TASK.md` under a "Discovered During Work" section.

---

## 🧱 Code Structure & Modularity

- **Never create a file longer than 500 lines.** Refactor into modules if approaching this limit.
- **Agent modules always follow this structure:**
  - `agent.py` — LangChain agent definition and `run()` logic
  - `tools.py` — Tool functions the agent calls
  - `prompts.py` — All system and user prompts
- **Use relative imports** within packages.
- **Never use `print()`** — use Python's `logging` module.

---

## 📎 Style & Conventions

- **Language:** Python 3.11+
- **Style:** PEP8, enforced with `black` and `isort`
- **Type hints:** Required on all function signatures
- **Docstrings:** Google style on every function:

```python
def get_signal(ticker: str, timeframe: str) -> TradeSignal:
    """
    Generate a trade signal for a given ticker and timeframe.

    Args:
        ticker (str): Asset ticker symbol (e.g., 'BTC', 'ETH', 'AAPL').
        timeframe (str): 'SHORT_TERM' or 'LONG_TERM'.

    Returns:
        TradeSignal: Pydantic model with full signal rating and reasoning.
    """
```

- **Non-obvious logic** must include an inline `# Reason:` comment explaining the why.
- **API routes** use `snake_case` paths: `/trade_signals/{ticker}`

---

## 📚 Documentation

- **Update `README.md`** when new features are added, dependencies change, or setup steps are modified.
- Keep `.env.example` in sync with every new environment variable.
- Document all Supabase table schema changes in `PLANNING.md`.

---

## 🧠 AI Behavior Rules

- **Never assume missing context.** Ask clarifying questions if uncertain.
- **Never hallucinate libraries or functions.** Only use known, verified packages.
- **Always confirm file paths and module names** exist before referencing them in code or tests.
- **Never delete or overwrite existing code** unless explicitly instructed or listed in `TASK.md`.
- **Do not add unrequested features**, extra error handling for impossible scenarios, or speculative abstractions.
- **Validate only at system boundaries** (user input, external API responses) — trust internal code.

---

## 🚀 Deployment Checklist (Railway)

Before every deploy:
- [ ] All secrets set in Railway environment variables
- [ ] `Dockerfile` builds successfully locally (`docker build .`)
- [ ] `pytest tests/ -v` passes with zero failures
- [ ] `PLANNING.md` and `TASK.md` are up to date
- [ ] `.env.example` reflects all required variables
- [ ] Supabase migrations applied if schema changed
