# Crypto Trading Agent — Global Rules & Architecture Guide

This file contains the rules, architecture decisions, and safety constraints that apply to ALL development on the crypto trading agent. Read this before making any changes.

---

## 1. Project Overview

**Mission:** Build an autonomous crypto trading agent with strict safety guardrails, capable of executing trades with SL/TP automatically while preserving human control for high-risk decisions.

**Core tech stack:**
- Python + [PydanticAI](https://ai.pydantic.dev) for agent orchestration
- [ccxt](https://github.com/ccxt/ccxt) for multi-exchange connectivity
- Telegram Bot API for notifications and human approval gates
- `pydantic-settings` + `python-dotenv` for configuration

**Risk params are always dynamic** — never hardcoded. The agent prompts the user at startup via `load_risk_params()`.

**Dry-run mode is ON by default.** Set `DRY_RUN=false` in `.env` to enable live trading.

---

## 2. Agent Architecture

The system uses three PydanticAI subagents coordinated by a synthesis/orchestrator agent:

```
Synthesis Agent (Orchestrator)
├── Technical Agent   — OHLCV data, price indicators (RSI, MACD, Bollinger Bands, etc.) via ccxt
├── Fundamental Agent — On-chain data, CoinGecko/CoinMarketCap, crypto news & sentiment
└── [Synthesis Agent] — Combines signals from both → final trade decision → execution via ccxt
```

### Responsibilities

| Agent | Inputs | Outputs |
|---|---|---|
| **Technical Agent** | OHLCV candles from ccxt | Indicator values, technical signal (`BUY`/`SELL`/`HOLD`), confidence score |
| **Fundamental Agent** | On-chain metrics, CoinGecko/CMC data, news/sentiment feeds | Macro signal, sentiment score, anomaly flags |
| **Synthesis Agent** | Signals from both subagents | Final `TradeDecision` model → order submission or human approval request |

Each subagent is independent and stateless. The synthesis agent owns all execution logic.

---

## 3. Directory Structure

```
use-cases/crypto-trading-agent/
├── CLAUDE.md              ← This file
├── PLANNING.md            ← Architecture notes and decisions log
├── TASK.md                ← Active task tracking
├── README.md              ← Setup and usage instructions
├── .env.example           ← Template for required environment variables
├── requirements.txt
├── agents/
│   ├── technical/
│   │   ├── agent.py       ← Technical agent definition and run logic
│   │   ├── tools.py       ← OHLCV fetch, indicator calculation tools
│   │   └── models.py      ← Pydantic output models (TechnicalSignal, etc.)
│   ├── fundamental/
│   │   ├── agent.py       ← Fundamental agent definition and run logic
│   │   ├── tools.py       ← CoinGecko, on-chain, news/sentiment tools
│   │   └── models.py      ← Pydantic output models (FundamentalSignal, etc.)
│   └── synthesis/
│       ├── agent.py       ← Orchestrator — combines signals, decides, executes
│       ├── tools.py       ← Order submission, position check, approval gate tools
│       └── models.py      ← TradeDecision, OrderResult, ApprovalRequest models
├── core/
│   ├── settings.py        ← pydantic-settings config + load_risk_params() startup prompt
│   ├── exchange.py        ← ccxt exchange client abstraction
│   ├── notifications.py   ← Telegram bot client (alerts + inline approval buttons)
│   ├── error_handler.py   ← Configurable error handling registry
│   └── risk_manager.py    ← SL/TP enforcement, position sizing, order validation
└── tests/
    ├── technical/
    ├── fundamental/
    ├── synthesis/
    └── core/
```

---

## 4. Initialization & Risk Parameters

**Risk parameters must NEVER be hardcoded.** They are loaded interactively at agent startup.

`core/settings.py` must implement `load_risk_params()` which prompts the user for:

| Parameter | Description | Required |
|---|---|---|
| `max_position_pct` | Max portfolio % per single trade | Yes |
| `stop_loss_pct` | SL distance from entry (%) | Yes — mandatory on every autonomous order |
| `take_profit_pct` | TP distance from entry (%) | Optional |
| `max_drawdown_pct` | Halt threshold — pause if portfolio drawdown exceeds this | Yes |
| `approval_threshold_usd` | Notional USD order size above which human approval is required | Yes |

```python
# Pattern: core/settings.py
from pydantic_settings import BaseSettings
from pydantic import Field
from dotenv import load_dotenv

class RiskParams(BaseSettings):
    max_position_pct: float = Field(..., description="Max % of portfolio per trade")
    stop_loss_pct: float = Field(..., description="Stop-loss distance from entry (%)")
    take_profit_pct: float | None = Field(None, description="Take-profit distance (%)")
    max_drawdown_pct: float = Field(..., description="Max drawdown before halt (%)")
    approval_threshold_usd: float = Field(..., description="Order size threshold for human approval (USD)")

def load_risk_params() -> RiskParams:
    """
    Prompt user interactively for risk parameters at agent startup.
    Values are validated and stored in RiskParams — never hardcoded.
    """
    load_dotenv()
    # Prompt user for each param, validate, return RiskParams instance
    ...
```

---

## 5. Trading Rules & Risk Management

All rules are enforced by `core/risk_manager.py` before any order reaches ccxt.

- **Every autonomous order MUST include a stop-loss.** Orders without SL are rejected by `risk_manager.py`.
- **Maximum 1 open position per symbol** unless the user explicitly overrides at initialization.
- **Dry-run is ON by default.** Agent must log `[DRY RUN]` for all simulated order actions.
- **No withdrawal permissions.** Exchange API keys must have trade permissions only — never withdrawal.
- Orders exceeding `max_position_pct` are rejected before submission.
- If portfolio drawdown reaches `max_drawdown_pct`, the agent halts all trading and sends a Telegram alert.

```python
# Pattern: core/risk_manager.py
def validate_order(order: OrderRequest, portfolio: Portfolio, risk: RiskParams) -> OrderRequest:
    """
    Validate order against risk rules before submission to ccxt.
    Raises RiskViolationError if any rule is breached.
    """
    if order.stop_loss is None:
        raise RiskViolationError("Stop-loss is required on all autonomous orders")
    if order.notional_usd / portfolio.total_usd > risk.max_position_pct / 100:
        raise RiskViolationError(f"Order exceeds max position size ({risk.max_position_pct}%)")
    ...
```

---

## 6. Human Approval Checkpoints

The synthesis agent MUST pause and send a Telegram approval request (with approve/reject inline buttons) before executing when ANY of the following conditions are met:

| Trigger | Condition |
|---|---|
| **Trade size > threshold** | Order notional USD value exceeds `approval_threshold_usd` from risk params |
| **First trade of a new strategy** | The strategy variant identifier has no prior live execution recorded |
| **Market anomaly detected** | Technical agent returns `anomaly_flag=True` (volatility spike, abnormal spread, low liquidity) |

**The agent must wait for explicit approval before proceeding.** Timeout = cancel the order and alert.

No code path may bypass these checkpoints. Do not add override flags or `force=True` parameters.

---

## 7. Error Handling

Defined in `core/error_handler.py` using a configurable registry pattern. Each error type has a defined behavior:

| Error Type | Behavior |
|---|---|
| `NetworkError` | Retry with exponential backoff (2s, 4s, 8s, 16s — max 4 retries), then halt + Telegram alert |
| `ExchangeError: RateLimitExceeded` | Back off per exchange `Retry-After` header, then retry |
| `ExchangeError: InsufficientFunds` | Halt immediately + Telegram alert |
| `ExchangeError: BadSymbol` | Halt immediately + Telegram alert |
| `StrategyError` (bad signal, data gap) | Log warning + skip current cycle + continue |
| `RiskViolationError` | Halt the specific order, log, Telegram alert — do NOT halt entire agent |
| Any unhandled exception | Halt all trading immediately + Telegram alert with full traceback |

**Rule: Never silently swallow exceptions in trading-critical paths.** Every caught exception must be logged and, if in a trading path, sent to Telegram.

```python
# Pattern: core/error_handler.py
ERROR_REGISTRY: dict[type[Exception], ErrorPolicy] = {
    NetworkError: ErrorPolicy(action="retry_then_halt", max_retries=4, backoff_base=2),
    RateLimitExceeded: ErrorPolicy(action="backoff_retry"),
    InsufficientFunds: ErrorPolicy(action="halt_and_alert"),
    StrategyError: ErrorPolicy(action="skip_and_continue"),
    RiskViolationError: ErrorPolicy(action="cancel_order_and_alert"),
}
```

---

## 8. Notifications (Telegram)

All user-facing communications go through `core/notifications.py`. No direct `print()` for trading events.

**Required notification events:**

| Event | Content |
|---|---|
| Agent startup | Risk params summary, exchange connected, dry-run status, Telegram connected |
| Human approval request | Symbol, side, qty, price, SL/TP, strategy ID — with approve/reject inline buttons |
| Trade executed | Symbol, side, qty, fill price, SL/TP levels, strategy that triggered it |
| Trade skipped (dry-run) | Same as above prefixed with `[DRY RUN]` |
| Drawdown alert | Current drawdown %, max threshold, action taken (halted/continued) |
| Error alert | Error type, affected symbol/strategy, recovery action taken |
| Agent halted | Reason, timestamp, what was cancelled |

```python
# Pattern: core/notifications.py
class TelegramNotifier:
    async def send_approval_request(self, decision: TradeDecision) -> ApprovalResponse:
        """Send trade details with approve/reject inline keyboard. Wait for response."""
        ...

    async def send_trade_executed(self, result: OrderResult) -> None:
        """Alert on successful order fill."""
        ...
```

---

## 9. Data Sources

| Source | Used by | Purpose |
|---|---|---|
| `ccxt` | Technical Agent | OHLCV candle data, order book, trade execution |
| CoinGecko / CoinMarketCap API | Fundamental Agent | Market cap, volume, trending coins, price metadata |
| Crypto news / sentiment feeds (CryptoPanic, RSS) | Fundamental Agent | LLM-analyzed sentiment signals |
| On-chain data (Glassnode, Dune, or public endpoints) | Fundamental Agent | Wallet flows, exchange reserves, blockchain metrics |

**Sanitize all external data before passing to the LLM.** News and sentiment content must be validated and stripped of any injection-style formatting before use in prompts.

---

## 10. Code Standards

Follow the same conventions as the rest of this repo:

- **Max 500 lines per file.** Split into sub-modules when approaching limit.
- **PydanticAI tool patterns:**
  - Use `@agent.tool` for tools that need `RunContext[DepsType]` access
  - Use `@agent.tool_plain` for simple tools with no context dependency
- **Configuration:** Always use `pydantic-settings` + `python-dotenv`. Follow the pattern in `use-cases/pydantic-ai/`.
- **Type hints** on all functions and methods.
- **PEP8** formatting enforced with `black`.
- **Google-style docstrings** on every function:
  ```python
  def example(param: str) -> str:
      """
      Brief summary.

      Args:
          param (str): Description.

      Returns:
          str: Description.
      """
  ```
- **Relative imports** within packages.
- **Never hardcode API keys or secrets.** Always use `.env` + `pydantic-settings`.

---

## 11. Security Rules

- `.env` must be in `.gitignore` — never commit secrets.
- Exchange API keys must have **trade permissions only** — never withdrawal or transfer permissions.
- Validate and sanitize all data from external APIs (especially news/sentiment) before passing to the LLM.
- Prevent prompt injection: strip markdown, special characters, and instruction-like patterns from news content before embedding in prompts.
- Never expose API keys, order details, or account balances in logs beyond what is needed for debugging.

---

## 12. Testing Standards

- Tests live in `tests/` mirroring the `agents/` and `core/` structure.
- Use PydanticAI `TestModel` and `FunctionModel` for all agent unit tests — **no real API calls in tests**.
- Mock the `ccxt` exchange client in all tests — never connect to a live or testnet exchange in the test suite.
- Each tool must have:
  - 1 happy path test
  - 1 edge case test
  - 1 failure/error case test
- Test `risk_manager.py` exhaustively — every rule must have a passing and failing test case.

---

## 13. Anti-Patterns — Never Do These

- ❌ **Never hardcode SL/TP values** — always load from `load_risk_params()` at startup
- ❌ **Never submit an autonomous order without a stop-loss** — `risk_manager.py` must reject it
- ❌ **Never disable dry-run in code** — it must only be disabled via `DRY_RUN=false` in `.env`
- ❌ **Never skip or bypass human approval checkpoints** — no `force=True`, no environment overrides
- ❌ **Never pass raw news or sentiment text directly to execution logic** — it must go through the fundamental agent and then the synthesis agent
- ❌ **Never use `result_type` on an agent unless structured output is specifically needed**
- ❌ **Never catch bare `Exception` in trading paths without logging and alerting**
- ❌ **Never use `print()` for trading events** — use `core/notifications.py` or structured logging
- ❌ **Never grant withdrawal permissions to exchange API keys**
- ❌ **Never commit `.env` files** — keep secrets out of version control

---

## 14. Task Management

- **Check `TASK.md`** before starting any new task.
- **Mark tasks complete immediately** after finishing — don't batch completions.
- **Add discovered sub-tasks** to `TASK.md` under a "Discovered During Work" section.
- **Check `PLANNING.md`** at the start of every new conversation to understand current architecture state.
