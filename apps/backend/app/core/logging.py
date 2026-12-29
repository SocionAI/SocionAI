"""
Structured Logging Infrastructure with Request Correlation IDs.
"""

import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime, timezone

# Context variable to hold request correlation ID across async coroutines
correlation_id_ctx: ContextVar[str] = ContextVar("correlation_id", default="")
_UVICORN_ACCESS_MESSAGE = '%s - "%s %s HTTP/%s" %d'


class AccessLogQueryFilter(logging.Filter):
    """Remove query data from Uvicorn emission without altering the ASGI request."""

    def filter(self, record: logging.LogRecord) -> bool:
        arguments = getattr(record, "args", None)
        if (
            getattr(record, "name", None) != "uvicorn.access"
            or getattr(record, "msg", None) != _UVICORN_ACCESS_MESSAGE
            or not isinstance(arguments, tuple)
            or len(arguments) != 5
            or getattr(record, "exc_info", None)
            or getattr(record, "exc_text", None)
            or getattr(record, "stack_info", None)
        ):
            return False
        client, method, target, version, status = arguments
        if (
            not all(isinstance(value, str) for value in (client, method, target, version))
            or not isinstance(status, int)
            or isinstance(status, bool)
        ):
            return False
        if "?" in target:
            record.args = (client, method, target.partition("?")[0], version, status)
        return True


class StructuredLogFormatter(logging.Formatter):
    """Formats log records with correlation IDs, timestamps, and secret redaction."""

    def __init__(self, *args, log_format: str = "text", **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.log_format = log_format.lower()

    def format(self, record: logging.LogRecord) -> str:
        correlation_id = correlation_id_ctx.get()
        record.correlation_id = correlation_id if correlation_id else "system"
        raw_message = record.getMessage()
        formatted = super().format(record)
        try:
            from app.modules.platform_ops.telemetry_collector import (
                record_log_entry,
                redact_sensitive_text,
            )

            formatted = redact_sensitive_text(formatted)
            raw_message = redact_sensitive_text(raw_message)
            name = getattr(record, "name", "marketing_platform")
            category = "APP"
            if "security" in name or "auth" in name:
                category = "SECURITY"
            elif "worker" in name or "celery" in name:
                category = "WORKER"
            elif "integrations" in name:
                category = "INTEGRATION"
            elif "middleware" in name:
                category = "API"
            record_log_entry(
                environment_key="DEV",
                log_category=category,
                severity=record.levelname,
                service_key=name,
                correlation_id=record.correlation_id,
                message=raw_message,
                context={"logger": name, "func": record.funcName, "line": record.lineno},
            )
        except Exception:
            pass
        if self.log_format == "json":
            payload: dict[str, object] = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "level": record.levelname,
                "correlation_id": record.correlation_id,
                "logger": getattr(record, "name", "marketing_platform"),
                "func": record.funcName,
                "line": record.lineno,
                "message": raw_message,
            }
            if record.exc_info:
                payload["exception"] = self.formatException(record.exc_info)
            return json.dumps(payload, ensure_ascii=False)
        return formatted


def configure_logging(log_level: str = "INFO", log_format: str = "text") -> logging.Logger:
    """Configure application correlation IDs and protected server access emission."""
    access_logger = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, AccessLogQueryFilter) for item in access_logger.filters):
        access_logger.addFilter(AccessLogQueryFilter())
    logger = logging.getLogger("marketing_platform")
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # Avoid duplicate handlers on reload
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(getattr(logging, log_level.upper(), logging.INFO))
        formatter = StructuredLogFormatter(
            fmt="%(asctime)s | %(levelname)-7s | [%(correlation_id)s] | %(name)s:%(funcName)s:%(lineno)d - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
            log_format=log_format,
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


def get_logger(name: str = "marketing_platform") -> logging.Logger:
    """Retrieves namespaced application logger."""
    return logging.getLogger(name)
