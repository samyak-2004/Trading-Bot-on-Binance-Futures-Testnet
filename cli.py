#!/usr/bin/env python3
"""
CLI entry-point for the Binance Futures Testnet Trading Bot.

Uses **Typer** for argument parsing and **Rich** for a polished terminal
UX — colour-coded panels, tables for order summaries, and clear error
reporting.

Usage examples
--------------
  # Market buy
  python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

  # Limit sell
  python cli.py order --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.05 --price 4500.00

  # Health check
  python cli.py ping
"""

from __future__ import annotations

import sys
from typing import Optional

import typer
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from bot.client import BinanceClientWrapper, ConfigurationError
from bot.logging_config import setup_logging
from bot.orders import OrderExecutionError, OrderManager, OrderResult
from bot.validators import InputValidator

# ---------------------------------------------------------------------------
# Bootstrap logging before anything else
# ---------------------------------------------------------------------------
setup_logging()

# ---------------------------------------------------------------------------
# Typer application
# ---------------------------------------------------------------------------
app = typer.Typer(
    name="trading-bot",
    help=(
        "🤖 Binance Futures Testnet Trading Bot — "
        "place MARKET and LIMIT orders from the command line."
    ),
    add_completion=False,
    rich_markup_mode="rich",
)

console = Console()
err_console = Console(stderr=True)

# Shared instances (lazy-initialised on first command that needs them).
_validator = InputValidator()


# ===================================================================
# Helper: Rich rendering
# ===================================================================

def _render_request_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None,
) -> None:
    """Print a Rich table summarising the order about to be placed."""
    table = Table(
        title="📋 Order Request Summary",
        box=box.ROUNDED,
        title_style="bold cyan",
        header_style="bold magenta",
        border_style="bright_blue",
        show_lines=True,
    )
    table.add_column("Parameter", style="bold white", min_width=14)
    table.add_column("Value", style="bright_yellow", min_width=20)

    side_color = "green" if side == "BUY" else "red"

    table.add_row("Symbol", symbol)
    table.add_row("Side", f"[bold {side_color}]{side}[/bold {side_color}]")
    table.add_row("Type", order_type)
    table.add_row("Quantity", quantity)
    table.add_row("Price", price if price else "— (Market)")
    if order_type == "LIMIT":
        table.add_row("Time-in-Force", "GTC")

    console.print()
    console.print(table)


def _render_order_result(result: OrderResult) -> None:
    """Print a Rich table with the exchange response details."""
    table = Table(
        title="✅ Order Executed Successfully",
        box=box.HEAVY,
        title_style="bold green",
        header_style="bold white",
        border_style="green",
        show_lines=True,
    )
    table.add_column("Field", style="bold white", min_width=16)
    table.add_column("Value", style="bright_cyan", min_width=24)

    side_color = "green" if result.side == "BUY" else "red"

    table.add_row("Order ID", str(result.order_id))
    table.add_row("Symbol", result.symbol)
    table.add_row(
        "Side",
        f"[bold {side_color}]{result.side}[/bold {side_color}]",
    )
    table.add_row("Type", result.order_type)
    table.add_row("Quantity", result.quantity)
    table.add_row(
        "Price",
        result.price if result.price else "— (Market)",
    )
    table.add_row("Status", f"[bold bright_green]{result.status}[/bold bright_green]")
    if result.time_in_force:
        table.add_row("Time-in-Force", result.time_in_force)

    console.print()
    console.print(table)


def _render_error(title: str, message: str) -> None:
    """Render a red error panel."""
    panel = Panel(
        Text(message, style="bold white"),
        title=f"❌ {title}",
        border_style="red",
        box=box.HEAVY,
        padding=(1, 2),
    )
    console.print()
    err_console.print(panel)


def _render_success(message: str) -> None:
    """Render a green success panel."""
    panel = Panel(
        Text(message, style="bold white"),
        title="✅ Success",
        border_style="green",
        box=box.ROUNDED,
        padding=(1, 2),
    )
    console.print()
    console.print(panel)


# ===================================================================
# Commands
# ===================================================================

@app.command()
def order(
    symbol: str = typer.Option(
        ...,
        "--symbol", "-s",
        help="Trading pair symbol, e.g. BTCUSDT.",
    ),
    side: str = typer.Option(
        ...,
        "--side",
        help="Order side: BUY or SELL.",
    ),
    order_type: str = typer.Option(
        ...,
        "--type", "-t",
        help="Order type: MARKET or LIMIT.",
    ),
    quantity: str = typer.Option(
        ...,
        "--quantity", "-q",
        help="Order quantity (e.g. 0.001).",
    ),
    price: Optional[str] = typer.Option(
        None,
        "--price", "-p",
        help="Limit price (required for LIMIT orders).",
    ),
) -> None:
    """Place a Futures order on the Binance testnet."""
    # ---------------------------------------------------------------
    # 1. Validate inputs
    # ---------------------------------------------------------------
    try:
        v_symbol: str = _validator.validate_symbol(symbol)
        v_side: str = _validator.validate_side(side)
        v_type: str = _validator.validate_order_type(order_type)
        v_qty: str = _validator.validate_quantity(quantity)
        v_price: str | None = _validator.validate_price(price, v_type)
    except ValueError as exc:
        _render_error("Validation Error", str(exc))
        raise typer.Exit(code=1) from exc

    # ---------------------------------------------------------------
    # 2. Show the request summary
    # ---------------------------------------------------------------
    _render_request_summary(v_symbol, v_side, v_type, v_qty, v_price)

    # ---------------------------------------------------------------
    # 3. Initialise the Binance client
    # ---------------------------------------------------------------
    try:
        wrapper = BinanceClientWrapper()
    except ConfigurationError as exc:
        _render_error("Configuration Error", str(exc))
        raise typer.Exit(code=1) from exc

    # ---------------------------------------------------------------
    # 4. Place the order
    # ---------------------------------------------------------------
    manager = OrderManager(client_wrapper=wrapper)

    try:
        result: OrderResult = manager.place_order(
            symbol=v_symbol,
            side=v_side,
            order_type=v_type,
            quantity=v_qty,
            price=v_price,
        )
    except OrderExecutionError as exc:
        detail = str(exc)
        if exc.api_code:
            detail += f"\n\n🔢 Binance error code: {exc.api_code}"
        if exc.api_message:
            detail += f"\n💬 Binance message:    {exc.api_message}"
        _render_error("Order Rejected", detail)
        raise typer.Exit(code=1) from exc
    except ConnectionError as exc:
        _render_error("Network Error", str(exc))
        raise typer.Exit(code=1) from exc

    # ---------------------------------------------------------------
    # 5. Render the successful result
    # ---------------------------------------------------------------
    _render_order_result(result)


@app.command()
def ping() -> None:
    """Health-check: ping the Binance Futures testnet."""
    try:
        wrapper = BinanceClientWrapper()
    except ConfigurationError as exc:
        _render_error("Configuration Error", str(exc))
        raise typer.Exit(code=1) from exc

    if wrapper.ping():
        _render_success("Binance Futures Testnet is reachable. 🟢")
    else:
        _render_error(
            "Ping Failed",
            "Could not reach the Binance Futures Testnet. 🔴\n"
            "Check your network connection or API credentials.",
        )
        raise typer.Exit(code=1)


@app.command()
def account() -> None:
    """Retrieve Futures account information from the testnet."""
    try:
        wrapper = BinanceClientWrapper()
    except ConfigurationError as exc:
        _render_error("Configuration Error", str(exc))
        raise typer.Exit(code=1) from exc

    try:
        info = wrapper.get_account_info()
    except Exception as exc:
        _render_error("Account Fetch Error", str(exc))
        raise typer.Exit(code=1) from exc

    # Show key balances in a table.
    table = Table(
        title="💰 Futures Testnet Account — Asset Balances",
        box=box.ROUNDED,
        title_style="bold cyan",
        header_style="bold magenta",
        border_style="bright_blue",
        show_lines=True,
    )
    table.add_column("Asset", style="bold white", min_width=8)
    table.add_column("Wallet Balance", style="bright_yellow", min_width=16)
    table.add_column("Available Balance", style="bright_green", min_width=16)

    for asset in info.get("assets", []):
        wallet_bal = asset.get("walletBalance", "0")
        avail_bal = asset.get("availableBalance", "0")
        # Only show non-zero balances.
        if float(wallet_bal) != 0.0 or float(avail_bal) != 0.0:
            table.add_row(
                asset.get("asset", "?"),
                wallet_bal,
                avail_bal,
            )

    console.print()
    console.print(table)


# ===================================================================
# Entry-point
# ===================================================================

if __name__ == "__main__":
    app()
