"""
Logging configuration for the trading bot.

Design decisions
----------------
* **File handler** — rotating log at ``trading_bot.log`` captures everything
  at DEBUG level for post-mortem analysis.
* **Console handler** — only WARNING+ to keep the terminal clean (Rich owns
  the primary UX).
* Timestamps use ISO-8601 for unambiguous sorting / grep-ability.
* A dedicated ``setup_logging`` function is called once at application
  startup so every module that does ``logging.getLogger(__name__)`` inherits
  the configuration automatically.
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
_LOG_FILE: str = "trading_bot.log"
_MAX_BYTES: int = 5 * 1024 * 1024  # 5 MB per log file
_BACKUP_COUNT: int = 3              # keep 3 rotated archives
_LOG_FORMAT: str = (
    "%(asctime)s | %(levelname)-8s | %(name)-28s | %(message)s"
)
_DATE_FORMAT: str = "%Y-%m-%dT%H:%M:%S%z"


def setup_logging(
    *,
    log_dir: Path | None = None,
    console_level: int = logging.WARNING,
    file_level: int = logging.DEBUG,
) -> None:
    """Bootstrap the root logger with file + console handlers.

    Parameters
    ----------
    log_dir:
        Directory for the log file.  Defaults to the current working
        directory.
    console_level:
        Minimum severity printed to *stderr*.  Defaults to WARNING so
        the Rich CLI output stays clean.
    file_level:
        Minimum severity written to the rotating log file.  Defaults to
        DEBUG for full traceability.
    """
    log_path: Path = (log_dir or Path.cwd()) / _LOG_FILE

    # Ensure the target directory exists (no-op if it already does).
    log_path.parent.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(fmt=_LOG_FORMAT, datefmt=_DATE_FORMAT)

    # --- Rotating file handler (detailed) --------------------------------
    file_handler = RotatingFileHandler(
        filename=str(log_path),
        maxBytes=_MAX_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setLevel(file_level)
    file_handler.setFormatter(formatter)

    # --- Console handler (terse) -----------------------------------------
    console_handler = logging.StreamHandler(stream=sys.stderr)
    console_handler.setLevel(console_level)
    console_handler.setFormatter(formatter)

    # --- Root logger -----------------------------------------------------
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)  # delegate filtering to handlers

    # Prevent duplicate handlers on repeated calls (e.g. tests).
    if not root_logger.handlers:
        root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler)
