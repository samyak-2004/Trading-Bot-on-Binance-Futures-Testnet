"""
Binance Futures Testnet Trading Bot — core package.

Exposes the public API surface for the bot:
  • BinanceClientWrapper  — authenticated client for the Futures testnet
  • OrderManager          — order placement & lifecycle
  • InputValidator        — pre-flight validation of user inputs
  • setup_logging         — one-call logging bootstrap
"""

from bot.client import BinanceClientWrapper
from bot.orders import OrderManager
from bot.validators import InputValidator
from bot.logging_config import setup_logging

__all__: list[str] = [
    "BinanceClientWrapper",
    "OrderManager",
    "InputValidator",
    "setup_logging",
]
