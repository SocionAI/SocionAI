"""
Structured Logging Infrastructure with Request Correlation IDs.
"""

import logging
import sys
from contextvars import ContextVar

# Context variable to hold request correlation ID across async coroutines
correlation_id_ctx: ContextVar[str] = ContextVar("correlation_id", default="")


class StructuredLogFormatter(logging.Formatter):
    """Formats log records with correlation IDs and timestamps."""

    def format(self, record: logging.LogRecord) -> str:
        correlation_id = correlation_id_ctx.get()
        record.correlation_id = correlation_id if correlation_id else "system"
        return super().format(record)


def configure_logging(log_level: str = "INFO") -> logging.Logger:
    """Configures root application logger with correlation ID support."""
    logger = logging.getLogger("marketing_platform")
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # Avoid duplicate handlers on reload
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(getattr(logging, log_level.upper(), logging.INFO))
        formatter = StructuredLogFormatter(
            fmt="%(asctime)s | %(levelname)-7s | [%(correlation_id)s] | %(name)s:%(funcName)s:%(lineno)d - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


def get_logger(name: str = "marketing_platform") -> logging.Logger:
    """Retrieves namespaced application logger."""
    return logging.getLogger(name)
