"""Structured JSON logging with automatic PII redaction and trace correlation."""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

from tripbuddy.observability.pii import PIIRedactor

try:
    import structlog
except ImportError:  # pragma: no cover - fallback when optional runtime isn't installed
    structlog = None  # type: ignore[assignment]

try:
    from opentelemetry import trace as otel_trace
except ImportError:  # pragma: no cover
    otel_trace = None  # type: ignore[assignment]


def _get_trace_context() -> dict[str, str]:
    """Extract active OpenTelemetry trace_id and span_id if present."""
    if otel_trace is None:
        return {}
    span = otel_trace.get_current_span()
    if span is None:
        return {}
    ctx = span.get_span_context()
    if not ctx or not ctx.is_valid:
        return {}
    return {
        "trace_id": f"{ctx.trace_id:032x}",
        "span_id": f"{ctx.span_id:016x}",
    }


def _make_pii_processor(redactor: PIIRedactor):
    """Build a structlog processor that scrubs PII from every log event."""

    def _processor(_logger: Any, _method_name: str, event_dict: dict[str, Any]) -> dict[str, Any]:
        return redactor.redact_value(event_dict)

    return _processor


def _inject_trace_processor(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    event_dict.update(_get_trace_context())
    return event_dict


class _JsonStdlibFormatter(logging.Formatter):
    """JSON log formatter for stdlib logging when structlog is unavailable."""

    def __init__(self, redactor: PIIRedactor) -> None:
        super().__init__()
        self._redactor = redactor

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "severity": record.levelname,
            "logger": record.name,
            "event": self._redactor.redact_text(record.getMessage()),
            **_get_trace_context(),
        }
        extra_fields = getattr(record, "structured_fields", None)
        if isinstance(extra_fields, dict):
            payload.update(self._redactor.redact_value(extra_fields))
        return json.dumps(payload, default=str)


class _FallbackStructuredLogger:
    """Thin wrapper giving stdlib loggers the same keyword-argument API as structlog."""

    def __init__(self, name: str) -> None:
        self._logger = logging.getLogger(name)

    def _log(self, level: int, event: str, **kwargs: Any) -> None:
        self._logger.log(level, event, extra={"structured_fields": kwargs})

    def info(self, event: str, **kwargs: Any) -> None:
        self._log(logging.INFO, event, **kwargs)

    def warning(self, event: str, **kwargs: Any) -> None:
        self._log(logging.WARNING, event, **kwargs)

    def error(self, event: str, **kwargs: Any) -> None:
        self._log(logging.ERROR, event, **kwargs)

    def debug(self, event: str, **kwargs: Any) -> None:
        self._log(logging.DEBUG, event, **kwargs)


def configure_logging(
    level: str = "INFO",
    use_cloud_dlp: bool = False,
    project_id: str | None = None,
) -> PIIRedactor:
    """Configure Cloud-Logging-friendly structured JSON logging with PII scrubbing."""
    redactor = PIIRedactor(use_cloud_dlp=use_cloud_dlp, project_id=project_id)
    log_level = getattr(logging, level.upper(), logging.INFO)

    root = logging.getLogger()
    root.setLevel(log_level)
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(log_level)

    if structlog is not None:
        handler.setFormatter(logging.Formatter("%(message)s"))
        root.handlers = [handler]
        structlog.configure(
            processors=[
                structlog.contextvars.merge_contextvars,
                structlog.processors.add_log_level,
                structlog.processors.TimeStamper(fmt="iso", utc=True),
                _inject_trace_processor,
                _make_pii_processor(redactor),
                structlog.processors.JSONRenderer(),
            ],
            wrapper_class=structlog.make_filtering_bound_logger(log_level),
            logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
            cache_logger_on_first_use=False,
        )
    else:
        handler.setFormatter(_JsonStdlibFormatter(redactor))
        root.handlers = [handler]

    return redactor


def get_logger(name: str = "tripbuddy") -> Any:
    """Return a structured JSON logger."""
    if structlog is not None:
        return structlog.get_logger(name)
    return _FallbackStructuredLogger(name)
