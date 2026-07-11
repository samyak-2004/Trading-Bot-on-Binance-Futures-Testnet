"""
Order placement logic — ``OrderManager``.

Responsibilities
----------------
* Construct and dispatch MARKET and LIMIT orders to the Binance Futures
  Testnet via the ``BinanceClientWrapper``.
* Translate exchange responses into a typed ``OrderResult`` dataclass for
  downstream consumers (CLI rendering, logging).
* Catch and re-raise exchange-level errors with context so the CLI can
  present actionable feedback.

Design decisions
----------------
* ``OrderManager`` depends on ``BinanceClientWrapper`` via constructor
  injection (Dependency Inversion Principle).
* LIMIT orders are sent as GTC (Good-Til-Cancelled) by default — the
  most common production behaviour for limit orders on Futures.
* The ``OrderResult`` dataclass is a thin, immutable view of the API
  response, decoupling domain logic from the raw JSON schema.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from binance.exceptions import BinanceAPIException  # type: ignore[import-untyped]

from bot.client import BinanceClientWrapper

logger: logging.Logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data transfer object for order responses
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class OrderResult:
    """Immutable snapshot of a placed order's key attributes."""

    order_id: int
    symbol: str
    side: str
    order_type: str
    quantity: str
    price: str | None
    status: str
    time_in_force: str | None
    raw_response: dict[str, Any] = field(repr=False)


# ---------------------------------------------------------------------------
# Custom exception for order-level failures
# ---------------------------------------------------------------------------
class OrderExecutionError(Exception):
    """Raised when an order cannot be placed on the exchange.

    Attributes
    ----------
    api_code:
        The Binance error code (``-xxxx``), if available.
    api_message:
        The human-readable Binance error message, if available.
    """

    def __init__(
        self,
        message: str,
        *,
        api_code: int | None = None,
        api_message: str | None = None,
    ) -> None:
        super().__init__(message)
        self.api_code: int | None = api_code
        self.api_message: str | None = api_message


# ---------------------------------------------------------------------------
# Order manager
# ---------------------------------------------------------------------------
class OrderManager:
    """Facade for placing Futures orders on the Binance testnet.

    Parameters
    ----------
    client_wrapper:
        An initialised ``BinanceClientWrapper`` instance.
    """

    # Default time-in-force for LIMIT orders.
    _DEFAULT_TIF: str = "GTC"

    def __init__(self, client_wrapper: BinanceClientWrapper) -> None:
        self._client_wrapper: BinanceClientWrapper = client_wrapper

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def place_order(
        self,
        *,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str,
        price: str | None = None,
    ) -> OrderResult:
        """Place a Futures order and return a typed result.

        Parameters
        ----------
        symbol:
            Trading pair (e.g. ``BTCUSDT``).
        side:
            ``BUY`` or ``SELL``.
        order_type:
            ``MARKET`` or ``LIMIT``.
        quantity:
            Order size as a decimal string.
        price:
            Limit price (required for ``LIMIT``, ignored for ``MARKET``).

        Returns
        -------
        OrderResult
            Immutable snapshot of the placed order.

        Raises
        ------
        OrderExecutionError
            On any exchange-level rejection (insufficient margin, bad
            symbol, rate limits, etc.).
        ConnectionError
            On network-level failures (timeout, DNS, TLS).
        """
        params: dict[str, Any] = self._build_params(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
        )

        logger.info(
            "Placing %s %s order — symbol=%s qty=%s price=%s",
            side,
            order_type,
            symbol,
            quantity,
            price or "MARKET",
        )
        logger.debug("Order params: %s", params)

        try:
            response: dict[str, Any] = (
                self._client_wrapper.futures_client.futures_create_order(
                    **params
                )
            )
        except BinanceAPIException as exc:
            logger.error(
                "Binance API error [%s]: %s", exc.code, exc.message
            )
            raise OrderExecutionError(
                f"Binance rejected the order: {exc.message} "
                f"(code {exc.code})",
                api_code=exc.code,
                api_message=exc.message,
            ) from exc
        except Exception as exc:
            # Catch-all for network errors (requests.ConnectionError,
            # socket.timeout, etc.)
            logger.error("Network / unexpected error: %s", exc)
            raise ConnectionError(
                f"Failed to reach the Binance testnet: {exc}"
            ) from exc

        logger.info("Order placed successfully — response: %s", response)

        return self._parse_response(response)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @classmethod
    def _build_params(
        cls,
        *,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str,
        price: str | None,
    ) -> dict[str, Any]:
        """Assemble the keyword arguments for ``futures_create_order``."""
        params: dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }

        if order_type == "LIMIT":
            params["timeInForce"] = cls._DEFAULT_TIF
            params["price"] = price

        return params

    @staticmethod
    def _parse_response(response: dict[str, Any]) -> OrderResult:
        """Map the raw JSON response to an ``OrderResult``."""
        return OrderResult(
            order_id=int(response.get("orderId", 0)),
            symbol=str(response.get("symbol", "")),
            side=str(response.get("side", "")),
            order_type=str(response.get("type", "")),
            quantity=str(response.get("origQty", "")),
            price=response.get("price"),
            status=str(response.get("status", "")),
            time_in_force=response.get("timeInForce"),
            raw_response=response,
        )
