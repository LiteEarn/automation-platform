"""Application logging module.

Configures Loguru for structured logging throughout the application.
"""

from __future__ import annotations

import sys

from loguru import logger


def setup_logging(level: str = "INFO") -> None:
    """Configure the application logger.

    Removes the default handler and adds a custom one with formatting.

    Args:
        level: The log level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
    """
    logger.remove()
    logger.add(
        sys.stderr,
        level=level.upper(),
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        ),
        colorize=True,
    )


def get_logger():
    """Return the configured loguru logger instance."""
    return logger


# CLI compatibility alias
setup_logger = setup_logging
