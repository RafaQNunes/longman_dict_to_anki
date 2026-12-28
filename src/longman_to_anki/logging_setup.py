"""
Centralized logging configuration for the Longman-to-Anki package.

Configures console logging to standard error and optional UTF-8 rotating file
handlers for CLI execution and scraping diagnostics.

"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path


def setup_logging(
    level: int = logging.INFO,
    log_file: Path | None = None,
) -> None:
    """
    Configure the root logger with console output and an optional rotating file.

    Args:
        level: Logging level threshold (for example, ``logging.INFO`` or ``logging.DEBUG``).
        log_file: Optional path to a rotating UTF-8 log file. Parent directories
            are created automatically when provided.

    """

    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stderr)]
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(
            RotatingFileHandler(
                log_file,
                maxBytes=5_000_000,
                backupCount=3,
                encoding="utf-8",
            )
        )
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
        force=True,
    )
