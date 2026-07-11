# 🤖 Binance Futures Testnet Trading Bot CLI

A **production-grade**, fully-typed CLI trading bot for the [Binance Futures Testnet](https://testnet.binancefuture.com) (USDT-M).  
Built with **Python 3.10+**, **Typer**, and **Rich** for a beautiful command-line experience.

---

## 📐 Architecture

```
trading_bot/
├── bot/
│   ├── __init__.py          # Public API re-exports
│   ├── client.py            # Binance client wrapper (auth, ping, account)
│   ├── orders.py            # Order placement logic & OrderResult DTO
│   ├── validators.py        # Input validation (symbol, side, type, qty, price)
│   └── logging_config.py    # Rotating file + console logging bootstrap
├── cli.py                   # Typer CLI entry-point (order, ping, account)
├── requirements.txt
├── .env.example             # Template for API credentials
└── README.md
```

### Design Principles

| Principle | Implementation |
|---|---|
| **Single Responsibility** | Each module owns exactly one concern (validation, client lifecycle, order placement, logging, CLI rendering). |
| **Open / Closed** | New order types or exchanges can be added by extending `OrderManager` without modifying existing code. |
| **Dependency Inversion** | `OrderManager` depends on the `BinanceClientWrapper` abstraction, injected via constructor. |
| **Separation of Concerns** | Validation runs *before* any network call; rendering is isolated in `cli.py`. |
| **Fail Fast** | Missing credentials and invalid inputs are caught eagerly with descriptive errors. |

---

## ⚙️ Setup

### Prerequisites

- **Python 3.10+** (f-string syntax, `X | Y` union types, `slots=True` dataclasses)
- A **Binance Futures Testnet** account and API key pair  
  → Generate at: <https://testnet.binancefuture.com>

### 1. Clone & Create a Virtual Environment

```bash
# Clone or copy the project
cd trading_bot

# Create and activate a virtual environment
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure API Credentials

```bash
# Copy the template
cp .env.example .env
```

Open `.env` in your editor and paste your **testnet** keys:

```dotenv
BINANCE_TESTNET_API_KEY=your_testnet_api_key_here
BINANCE_TESTNET_API_SECRET=your_testnet_api_secret_here
```

> **⚠️ Important:** Never commit `.env` to version control. Add it to `.gitignore`.

---

## 🚀 Usage

### Health Check — `ping`

Verify connectivity to the Binance Futures Testnet:

```bash
python cli.py ping
```

### Account Info — `account`

Display non-zero asset balances on your testnet account:

```bash
python cli.py account
```

### Place an Order — `order`

#### Market Buy

```bash
python cli.py order \
  --symbol BTCUSDT \
  --side BUY \
  --type MARKET \
  --quantity 0.001
```

#### Market Sell

```bash
python cli.py order \
  --symbol ETHUSDT \
  --side SELL \
  --type MARKET \
  --quantity 0.01
```

#### Limit Buy

```bash
python cli.py order \
  --symbol BTCUSDT \
  --side BUY \
  --type LIMIT \
  --quantity 0.001 \
  --price 50000.00
```

#### Limit Sell

```bash
python cli.py order \
  --symbol ETHUSDT \
  --side SELL \
  --type LIMIT \
  --quantity 0.05 \
  --price 4500.00
```

### CLI Help

```bash
python cli.py --help
python cli.py order --help
```

---

## 📋 CLI Output Examples

### Order Request Summary (pre-flight)

```
┌──────────────────────────────────┐
│      📋 Order Request Summary    │
├────────────────┬─────────────────┤
│ Parameter      │ Value           │
├────────────────┼─────────────────┤
│ Symbol         │ BTCUSDT         │
│ Side           │ BUY             │
│ Type           │ MARKET          │
│ Quantity       │ 0.001           │
│ Price          │ — (Market)      │
└────────────────┴─────────────────┘
```

### Successful Order Response

```
┌──────────────────────────────────────┐
│    ✅ Order Executed Successfully    │
├──────────────────┬───────────────────┤
│ Field            │ Value             │
├──────────────────┼───────────────────┤
│ Order ID         │ 123456789         │
│ Symbol           │ BTCUSDT           │
│ Side             │ BUY               │
│ Type             │ MARKET            │
│ Quantity         │ 0.001             │
│ Price            │ — (Market)        │
│ Status           │ FILLED            │
└──────────────────┴───────────────────┘
```

### Error Output

```
╔══════════════════════════════════════╗
║      ❌ Validation Error             ║
║                                      ║
║  Invalid side 'HOLD'. Must be one    ║
║  of: BUY, SELL.                      ║
╚══════════════════════════════════════╝
```

---

## 📝 Logging

All API requests, responses, and errors are logged to **`trading_bot.log`** in the project root.

| Feature | Detail |
|---|---|
| **Format** | ISO-8601 timestamps, log level, module name, message |
| **File handler** | `DEBUG`-level — captures everything for post-mortem analysis |
| **Console handler** | `WARNING`-level — keeps the terminal clean (Rich owns the UX) |
| **Rotation** | 5 MB per file, 3 backup archives retained |

Example log entry:

```
2026-07-11T15:30:00+0530 | INFO     | bot.orders                   | Placing BUY MARKET order — symbol=BTCUSDT qty=0.001 price=MARKET
2026-07-11T15:30:01+0530 | INFO     | bot.orders                   | Order placed successfully — response: {...}
```

---

## 🛡️ Error Handling Strategy

| Layer | Error Type | Handling |
|---|---|---|
| **Validation** (`validators.py`) | `ValueError` | Raised before any network call with a human-readable message. CLI renders a red error panel. |
| **Configuration** (`client.py`) | `ConfigurationError` | Missing/empty API keys detected at client construction time. |
| **Exchange** (`orders.py`) | `OrderExecutionError` | Wraps `BinanceAPIException` with the error code and message for actionable feedback. |
| **Network** (`orders.py`) | `ConnectionError` | Catches `requests` exceptions (timeout, DNS, TLS) and re-raises with context. |

---

## 🏗️ Assumptions & Trade-offs

1. **Testnet only** — The bot is hard-coded to target `https://testnet.binancefuture.com`. There is no production mode toggle to prevent accidental real-money trades.

2. **USDT-M Futures** — Only USDT-margined Futures are supported. Coin-margined (COIN-M) contracts are out of scope.

3. **Order types** — Only `MARKET` and `LIMIT` are supported. More exotic types (STOP, TAKE_PROFIT, TRAILING_STOP_MARKET) can be added by extending the validator whitelist and `OrderManager`.

4. **LIMIT time-in-force** — Defaults to `GTC` (Good-Til-Cancelled), the most common choice for limit orders. This could be made configurable as a future enhancement.

5. **No position management** — The bot places single orders. It does not implement position sizing, stop-loss chains, or portfolio management.

6. **Symbol validation is syntactic** — The validator checks that the symbol matches `[A-Z]{2,20}` but does not verify it exists on the exchange. Invalid symbols will be caught by the Binance API and surfaced as an `OrderExecutionError`.

7. **No interactive confirmation** — Orders are placed immediately after validation without a "Are you sure?" prompt. This is intentional for testnet usage and scriptability.

8. **Credentials via environment** — API keys are loaded from a `.env` file or environment variables. No keyring or vault integration.

---

## 🧪 Testing (Recommended Extensions)

While tests are not included in this assessment deliverable, the architecture is designed for testability:

```python
# Example: unit-test validation in isolation
from bot.validators import InputValidator

def test_validate_symbol_normalises_case():
    assert InputValidator.validate_symbol("btcusdt") == "BTCUSDT"

def test_validate_side_rejects_invalid():
    import pytest
    with pytest.raises(ValueError, match="HOLD"):
        InputValidator.validate_side("HOLD")

# Example: mock the client for order tests
from unittest.mock import MagicMock
from bot.orders import OrderManager

def test_place_market_order(mock_wrapper):
    mock_wrapper.futures_client.futures_create_order.return_value = {
        "orderId": 1, "symbol": "BTCUSDT", "side": "BUY",
        "type": "MARKET", "origQty": "0.001", "status": "FILLED",
    }
    manager = OrderManager(client_wrapper=mock_wrapper)
    result = manager.place_order(
        symbol="BTCUSDT", side="BUY", order_type="MARKET",
        quantity="0.001",
    )
    assert result.status == "FILLED"
```

---

## 📜 License

This project is provided as a coding assessment submission. All rights reserved.
