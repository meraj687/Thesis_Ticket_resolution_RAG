"""
Application logging.

Retrieval internals (per-candidate score breakdowns, query text) are logged at
DEBUG level rather than printed. They are genuinely useful when tuning the
hybrid weights, but printing them on every request pollutes the uvicorn log
during an evaluation run and writes user ticket text to stdout.

Set the level with the MDG_LOG_LEVEL environment variable:

    MDG_LOG_LEVEL=DEBUG python run.py
"""

from __future__ import annotations

import logging
import os
import sys

LEVEL = os.getenv("MDG_LOG_LEVEL", "INFO").upper()

_FORMAT = "%(asctime)s  %(levelname)-7s %(name)-22s %(message)s"
_DATEFMT = "%H:%M:%S"

_configured = False


def _configure() -> None:
    global _configured
    if _configured:
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(_FORMAT, datefmt=_DATEFMT))

    root = logging.getLogger("mdg")
    root.setLevel(getattr(logging, LEVEL, logging.INFO))
    root.handlers.clear()
    root.addHandler(handler)
    root.propagate = False

    _configured = True


def get_logger(name: str) -> logging.Logger:
    """Return a namespaced logger, configuring the handler on first use."""
    _configure()
    return logging.getLogger(f"mdg.{name}")
