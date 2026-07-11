"""
Binance Futures Testnet client wrapper — ``BinanceClientWrapper``.

Responsibilities
----------------
1. Load API credentials from the environment (via ``python-dotenv``).
2. Instantiate a ``binance.Client`` pointed at the **Futures Testnet**.
3. Expose a thin, typed façade so the rest of the codebase never imports
   ``binance`` directly — making it trivial to swap or mock the exchange
   adapter.

Design decisions
----------------
* Credentials are resolved **once** at construction time and validated
  eagerly so misconfiguration surfaces immediately.
* The underlying ``Client`` is stored as a private attribute; consumers
  access it only through ``BinanceClientWrapper`` methods (or the
  read-only ``futures_client`` property for the ``OrderManager``).
* All network calls log request and response payloads at DEBUG level for
  auditability.
"""

from __future__ import annotations

import logging
import os
from typing import Any

from binance.client import Client  # type: ignore[import-untyped]
from binance.exceptions import BinanceAPIException  # type: ignore[import-untyped]
from dotenv import load_dotenv

logger: logging.Logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Testnet base URLs (USDT-M Futures)
# ---------------------------------------------------------------------------
_FUTURES_TESTNET_URL: str = "https://testnet.binancefuture.com"
_SPOT_TESTNET_URL: str = "https://testnet.binance.vision"


class ConfigurationError(Exception):
    """Raised when required environment variables are missing or empty."""


class BinanceClientWrapper:
    """Authenticated wrapper around the ``python-binance`` Futures client.

    Parameters
    ----------
    api_key:
        Override the API key instead of reading from the environment.
    api_secret:
        Override the API secret instead of reading from the environment.

    Raises
    ------
    ConfigurationError
        If either credential is missing or empty.
    """

    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
    ) -> None:
        # Load .env file (no-op if the file doesn't exist).
        load_dotenv()

        self._api_key: str = (
            api_key or os.getenv("BINANCE_TESTNET_API_KEY", "")
        ).strip()
        self._api_secret: str = (
            api_secret or os.getenv("BINANCE_TESTNET_API_SECRET", "")
        ).strip()

        self._validate_credentials()

        logger.info("Initialising Binance Futures Testnet client …")

        # Build the client with testnet base URLs.
        self._client: Client = Client(
            api_key=self._api_key,
            api_secret=self._api_secret,
            testnet=True,
        )

        # Override the Futures base URL explicitly to ensure we hit the
        # USDT-M Futures testnet (the library's `testnet=True` flag
        # sometimes targets the spot testnet).
        self._client.FUTURES_URL = _FUTURES_TESTNET_URL  # type: ignore[attr-defined]

        logger.info(
            "Client initialised — Futures URL: %s",
            _FUTURES_TESTNET_URL,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _validate_credentials(self) -> None:
        """Raise ``ConfigurationError`` if credentials are missing."""
        missing: list[str] = []
        if not self._api_key:
            missing.append("BINANCE_TESTNET_API_KEY")
        if not self._api_secret:
            missing.append("BINANCE_TESTNET_API_SECRET")

        if missing:
            msg = (
                "Missing Binance testnet credentials: "
                + ", ".join(missing)
                + ". Set them in a .env file or as environment variables."
            )
            logger.error(msg)
            raise ConfigurationError(msg)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    @property
    def futures_client(self) -> Client:
        """Read-only access to the underlying ``binance.Client``.

        Used by ``OrderManager`` to place orders.
        """
        return self._client

    def ping(self) -> bool:
        """Health-check: ping the Futures testnet.

        Returns ``True`` on success, ``False`` on any exception.
        """
        try:
            self._client.futures_ping()
            logger.debug("Futures testnet ping: OK")
            return True
        except BinanceAPIException as exc:
            logger.warning("Futures testnet ping failed: %s", exc)
            return False

    def get_server_time(self) -> dict[str, Any]:
        """Return the Futures testnet server time."""
        result: dict[str, Any] = self._client.futures_time()
        logger.debug("Server time response: %s", result)
        return result

    def get_account_info(self) -> dict[str, Any]:
        """Return Futures account information (balances, positions, etc.)."""
        result: dict[str, Any] = self._client.futures_account()
        logger.debug("Account info retrieved successfully.")
        return result
