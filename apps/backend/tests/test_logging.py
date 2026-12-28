"""Protect actual Uvicorn access-log emission without changing request handling."""

from __future__ import annotations

import io
import logging
from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from uvicorn.config import LOGGING_CONFIG
from uvicorn.logging import AccessFormatter
from uvicorn.protocols.utils import get_path_with_query_string

from app.core import logging as application_logging

ACCESS_MESSAGE = '%s - "%s %s HTTP/%s" %d'


@pytest.fixture
def access_log(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[tuple[logging.Logger, io.StringIO, logging.Logger]]:
    """Match Uvicorn's handler-before-application setup without global logger edits."""
    stream = io.StringIO()
    access = logging.Logger("uvicorn.access", logging.INFO)
    application = logging.Logger("marketing_platform", logging.INFO)
    handler = logging.StreamHandler(stream)
    handler.setFormatter(
        AccessFormatter(fmt=LOGGING_CONFIG["formatters"]["access"]["fmt"], use_colors=False)
    )
    access.addHandler(handler)
    original_get_logger = logging.getLogger

    def selected_logger(name: str) -> logging.Logger:
        if name == "uvicorn.access":
            return access
        if name == "marketing_platform":
            return application
        return original_get_logger(name)

    facade = SimpleNamespace(**vars(logging))
    facade.getLogger = selected_logger
    monkeypatch.setattr(application_logging, "logging", facade)
    yield access, stream, application
    for logger in (access, application):
        for attached in logger.handlers:
            attached.close()


@pytest.mark.parametrize("status", [200, 401, 500])
def test_default_access_formatter_omits_query_for_every_response(
    access_log: tuple[logging.Logger, io.StringIO, logging.Logger], status: int
) -> None:
    access, stream, _ = access_log
    # Uvicorn >= 0.54 builds the access-log target from the decoded `path` key.
    scope = {
        "path": "/api/v1/integrations/oauth/callback/example",
        "raw_path": b"/api/v1/integrations/oauth/callback/example",
        "query_string": b"code=synthetic-code&state=synthetic-state&access_token=synthetic-token&extra=synthetic-extra",
    }
    original_scope = scope.copy()
    target = get_path_with_query_string(scope)
    application_logging.configure_logging()
    access.info(ACCESS_MESSAGE, "127.0.0.1:1234", "GET", target, "1.1", status)
    output = stream.getvalue()
    assert 'GET /api/v1/integrations/oauth/callback/example HTTP/1.1"' in output
    assert str(status) in output
    assert "synthetic-" not in output
    assert "?" not in output
    assert scope == original_scope


def test_normal_access_record_and_handler_remain_unchanged(
    access_log: tuple[logging.Logger, io.StringIO, logging.Logger],
) -> None:
    access, stream, _ = access_log
    handler = access.handlers[0]
    formatter = handler.formatter
    arguments = ("127.0.0.1:1234", "GET", "/health/ready", "1.1", 200)
    record = access.makeRecord(
        "uvicorn.access", logging.INFO, "server.py", 1, ACCESS_MESSAGE, arguments, None
    )
    application_logging.configure_logging()
    access.handle(record)
    assert record.args is arguments
    assert record.msg == ACCESS_MESSAGE
    assert access.handlers == [handler]
    assert handler.formatter is formatter
    assert not access.disabled
    assert '127.0.0.1:1234 - "GET /health/ready HTTP/1.1" 200 OK' in stream.getvalue()


@pytest.mark.parametrize("encoded", ["%3F", "%3f"])
def test_encoded_question_mark_in_path_is_preserved(
    access_log: tuple[logging.Logger, io.StringIO, logging.Logger], encoded: str
) -> None:
    access, stream, _ = access_log
    # ASGI carries the decoded path; Uvicorn re-encodes it, so an encoded question
    # mark survives as path data and is never mistaken for a query separator.
    scope = {
        "path": "/callback?path",
        "raw_path": ("/callback" + encoded + "path").encode(),
        "query_string": b"code=synthetic-code",
    }
    application_logging.configure_logging()
    access.info(
        ACCESS_MESSAGE, "127.0.0.1:1234", "GET", get_path_with_query_string(scope), "1.1", 200
    )
    assert ("/callback" + encoded + "path HTTP/1.1").lower() in stream.getvalue().lower()
    assert "synthetic-code" not in stream.getvalue()
    assert scope["query_string"] == b"code=synthetic-code"


@pytest.mark.parametrize(
    ("message", "arguments"),
    [
        ("unexpected synthetic-secret %s", ("synthetic-secret",)),
        ("unexpected synthetic-secret", ()),
        (
            ACCESS_MESSAGE,
            ("client", "GET", "/path?code=synthetic-secret", "1.1", "synthetic-secret"),
        ),
        (ACCESS_MESSAGE, ("client", "GET", None, "1.1", 200)),
        (ACCESS_MESSAGE, ("client", "GET", b"/path?code=synthetic-secret", "1.1", 200)),
        ("unexpected synthetic-secret %s %s %s %s %s", ("client", "GET", "/path", "1.1", 200)),
    ],
)
def test_unexpected_access_schema_emits_nothing_without_formatter_errors(
    access_log: tuple[logging.Logger, io.StringIO, logging.Logger],
    monkeypatch: pytest.MonkeyPatch,
    message: str,
    arguments: tuple[object, ...],
) -> None:
    access, stream, _ = access_log

    def fail_format(record: logging.LogRecord) -> None:
        pytest.fail("The access formatter raised on an unexpected log record.")

    monkeypatch.setattr(access.handlers[0], "handleError", fail_format)
    application_logging.configure_logging()
    access.info(message, *arguments)
    assert stream.getvalue() == ""


def test_repeated_configuration_has_one_filter_and_preserves_other_loggers(
    access_log: tuple[logging.Logger, io.StringIO, logging.Logger],
) -> None:
    access, _, application = access_log
    other = logging.Logger("unrelated.service")
    original_filters = other.filters.copy()
    record = other.makeRecord(
        "unrelated.service", logging.INFO, "service.py", 1, "diagnostic %s", ("unchanged",), None
    )
    for _ in range(3):
        assert application_logging.configure_logging() is application
    assert len(access.filters) == 1
    assert len(application.handlers) == 1
    assert other.filters == original_filters
    assert record.getMessage() == "diagnostic unchanged"


@pytest.mark.parametrize("extra_field", ["exc_info", "exc_text", "stack_info"])
def test_unexpected_trace_data_cannot_bypass_access_redaction(
    access_log: tuple[logging.Logger, io.StringIO, logging.Logger], extra_field: str
) -> None:
    access, stream, _ = access_log
    application_logging.configure_logging()
    record = access.makeRecord(
        "uvicorn.access",
        logging.INFO,
        "server.py",
        1,
        ACCESS_MESSAGE,
        ("client", "GET", "/path", "1.1", 500),
        None,
    )
    value = (
        (ValueError, ValueError("synthetic-secret"), None)
        if extra_field == "exc_info"
        else "synthetic-secret"
    )
    setattr(record, extra_field, value)
    access.handle(record)
    assert stream.getvalue() == ""
