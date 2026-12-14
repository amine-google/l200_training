"""OpenTelemetry distributed tracing setup for TripBuddy."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

try:
    from opentelemetry import trace
    from opentelemetry.sdk.resources import SERVICE_NAME, Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import (
        BatchSpanProcessor,
        ConsoleSpanExporter,
        SimpleSpanProcessor,
    )
except ImportError:  # pragma: no cover
    trace = None  # type: ignore[assignment]
    TracerProvider = None  # type: ignore[assignment]


class _NoOpSpan:
    def set_attribute(self, _key: str, _value: Any) -> None:
        return None

    def record_exception(self, _exc: BaseException) -> None:
        return None


class _NoOpTracer:
    @contextmanager
    def start_as_current_span(self, _name: str, **_kwargs: Any) -> Iterator[_NoOpSpan]:
        yield _NoOpSpan()


def configure_tracing(
    service_name: str = "tripbuddy-agent",
    exporter: str = "console",
    otlp_endpoint: str | None = None,
    project_id: str | None = None,
) -> Any:
    """Initialize OpenTelemetry TracerProvider with the configured exporter.

    Args:
        service_name: Logical service name recorded on spans.
        exporter: One of ``console``, ``otlp``, ``gcp``, or ``none``.
        otlp_endpoint: Collector URL when ``exporter == "otlp"``.
        project_id: GCP project ID when ``exporter == "gcp"``.

    Returns:
        Configured OpenTelemetry tracer instance.
    """
    if trace is None or TracerProvider is None:
        return _NoOpTracer()

    resource = Resource.create({SERVICE_NAME: service_name})
    provider = TracerProvider(resource=resource)

    if exporter == "gcp" and project_id:
        try:
            from opentelemetry.exporter.cloud_trace import (  # type: ignore[import-untyped]
                CloudTraceSpanExporter,
            )

            provider.add_span_processor(
                BatchSpanProcessor(CloudTraceSpanExporter(project_id=project_id))
            )
        except ImportError:
            provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    elif exporter == "otlp":
        try:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                OTLPSpanExporter,
            )

            otlp = OTLPSpanExporter(endpoint=otlp_endpoint) if otlp_endpoint else OTLPSpanExporter()
            provider.add_span_processor(BatchSpanProcessor(otlp))
        except ImportError:
            provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    elif exporter == "console":
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))

    trace.set_tracer_provider(provider)
    return trace.get_tracer(service_name)


def get_tracer(name: str = "tripbuddy") -> Any:
    """Return an OpenTelemetry tracer (or safe no-op tracer if SDK is unavailable)."""
    if trace is None:
        return _NoOpTracer()
    return trace.get_tracer(name)
