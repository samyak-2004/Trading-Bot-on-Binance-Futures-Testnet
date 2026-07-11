"""
Input validation layer — ``InputValidator``.

All user-supplied values are validated **before** they reach the Binance API,
providing fast feedback and avoiding unnecessary network round-trips.

Design decisions
----------------
* Pure functions wrapped in a stateless class so the validator can be
  dependency-injected or mocked trivially.
* Each method raises ``ValueError`` with a human-readable message; the CLI
  layer catches these and renders a Rich error panel.
* Validation is intentionally strict: we white-list known sides and order
  types rather than forwarding arbitrary strings to the exchange.
"""

from __future__ import annotations

import logging
import re
from decimal import Decimal, InvalidOperation
from typing import Final

logger: logging.Logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Allowed enum values (Binance Futures USDT-M)
# ---------------------------------------------------------------------------
VALID_SIDES: Final[frozenset[str]] = frozenset({"BUY", "SELL"})
VALID_ORDER_TYPES: Final[frozenset[str]] = frozenset({"MARKET", "LIMIT"})

# Symbol pattern: 3-10 uppercase letters (covers BTCUSDT, ETHUSDT, etc.)
_SYMBOL_PATTERN: Final[re.Pattern[str]] = re.compile(r"^[A-Z]{2,20}$")


class InputValidator:
    """Stateless validator for trading-bot CLI inputs.

    Every public method either returns a sanitised value or raises
    ``ValueError`` with a descriptive message.
    """

    # ------------------------------------------------------------------
    # Symbol
    # ------------------------------------------------------------------
    @staticmethod
    def validate_symbol(symbol: str) -> str:
        """Return the upper-cased symbol if it matches the expected format.

        Raises
        ------
        ValueError
            If *symbol* is empty or contains non-alpha characters.
        """
        normalised: str = symbol.strip().upper()

        if not normalised:
            raise ValueError("Symbol must not be empty.")

        if not _SYMBOL_PATTERN.match(normalised):
            raise ValueError(
                f"Invalid symbol '{symbol}'. "
                "Expected 2-20 uppercase letters (e.g. BTCUSDT)."
            )

        logger.debug("Symbol validated: %s", normalised)
        return normalised

    # ------------------------------------------------------------------
    # Side (BUY / SELL)
    # ------------------------------------------------------------------
    @staticmethod
    def validate_side(side: str) -> str:
        """Return the canonical side string.

        Raises
        ------
        ValueError
            If *side* is not ``BUY`` or ``SELL``.
        """
        normalised: str = side.strip().upper()

        if normalised not in VALID_SIDES:
            raise ValueError(
                f"Invalid side '{side}'. Must be one of: "
                f"{', '.join(sorted(VALID_SIDES))}."
            )

        logger.debug("Side validated: %s", normalised)
        return normalised

    # ------------------------------------------------------------------
    # Order type (MARKET / LIMIT)
    # ------------------------------------------------------------------
    @staticmethod
    def validate_order_type(order_type: str) -> str:
        """Return the canonical order-type string.

        Raises
        ------
        ValueError
            If *order_type* is not ``MARKET`` or ``LIMIT``.
        """
        normalised: str = order_type.strip().upper()

        if normalised not in VALID_ORDER_TYPES:
            raise ValueError(
                f"Invalid order type '{order_type}'. Must be one of: "
                f"{', '.join(sorted(VALID_ORDER_TYPES))}."
            )

        logger.debug("Order type validated: %s", normalised)
        return normalised

    # ------------------------------------------------------------------
    # Quantity (positive decimal)
    # ------------------------------------------------------------------
    @staticmethod
    def validate_quantity(quantity: str | float) -> str:
        """Return a string representation of a valid, positive quantity.

        The value is parsed via ``Decimal`` for precision and returned as
        a normalised string suitable for the Binance API.

        Raises
        ------
        ValueError
            If *quantity* is not a positive number.
        """
        try:
            qty: Decimal = Decimal(str(quantity))
        except InvalidOperation as exc:
            raise ValueError(
                f"Invalid quantity '{quantity}'. Must be a number."
            ) from exc

        if qty <= 0:
            raise ValueError(
                f"Quantity must be positive, got {quantity}."
            )

        normalised: str = f"{qty:f}"  # avoid scientific notation
        logger.debug("Quantity validated: %s", normalised)
        return normalised

    # ------------------------------------------------------------------
    # Price (positive decimal, required only for LIMIT orders)
    # ------------------------------------------------------------------
    @staticmethod
    def validate_price(price: str | float | None, order_type: str) -> str | None:
        """Validate the limit price.

        * For ``LIMIT`` orders the price is **required** and must be
          positive.
        * For ``MARKET`` orders the price is ignored (returns ``None``).

        Raises
        ------
        ValueError
            If a ``LIMIT`` order has no price, or the price is not a
            positive number.
        """
        if order_type == "MARKET":
            if price is not None:
                logger.info(
                    "Price argument ignored for MARKET order."
                )
            return None

        # --- LIMIT order — price is mandatory ----------------------------
        if price is None:
            raise ValueError("Price is required for LIMIT orders.")

        try:
            px: Decimal = Decimal(str(price))
        except InvalidOperation as exc:
            raise ValueError(
                f"Invalid price '{price}'. Must be a number."
            ) from exc

        if px <= 0:
            raise ValueError(
                f"Price must be positive, got {price}."
            )

        normalised: str = f"{px:f}"
        logger.debug("Price validated: %s", normalised)
        return normalised
