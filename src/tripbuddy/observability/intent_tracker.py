"""ADK Observability Plugin capturing Intent vs. Outcome and OpenTelemetry spans."""

from __future__ import annotations

import time
from typing import Any

from tripbuddy.observability.logging import get_logger
from tripbuddy.observability.pii import PIIRedactor
from tripbuddy.observability.tracing import get_tracer

try:
    from google.adk.plugins.base_plugin import BasePlugin
except ImportError:  # pragma: no cover

    class BasePlugin:  # type: ignore[no-redef]
        def __init__(self, name: str) -> None:
            self.name = name


class ObservabilityPlugin(BasePlugin):
    """Records structured Intent vs. Outcome logs and linked OTel spans for every turn."""

    def __init__(
        self,
        name: str = "tripbuddy_observability",
        redactor: PIIRedactor | None = None,
    ) -> None:
        super().__init__(name=name)
        self._logger = get_logger("tripbuddy.observability")
        self._tracer = get_tracer("tripbuddy.observability")
        self._redactor = redactor or PIIRedactor(use_cloud_dlp=False)
        self._tool_starts: dict[str, float] = {}
        self.recorded_events: list[dict[str, Any]] = []

    def _emit(self, event: str, **fields: Any) -> dict[str, Any]:
        sanitized = self._redactor.redact_value(fields)
        record = {"event": event, **sanitized}
        self.recorded_events.append(record)
        self._logger.info(event, **sanitized)
        return record

    async def before_agent_callback(self, *, agent: Any, callback_context: Any) -> Any:
        agent_name = getattr(agent, "name", "unknown_agent")
        invocation_id = getattr(callback_context, "invocation_id", "unknown")
        with self._tracer.start_as_current_span(f"agent.intent.{agent_name}") as span:
            span.set_attribute("agent.name", agent_name)
            span.set_attribute("invocation.id", str(invocation_id))
            self._emit(
                "agent_intent",
                phase="intent",
                agent_name=agent_name,
                invocation_id=str(invocation_id),
            )
        return None

    async def after_agent_callback(self, *, agent: Any, callback_context: Any) -> Any:
        agent_name = getattr(agent, "name", "unknown_agent")
        invocation_id = getattr(callback_context, "invocation_id", "unknown")
        with self._tracer.start_as_current_span(f"agent.outcome.{agent_name}") as span:
            span.set_attribute("agent.name", agent_name)
            span.set_attribute("invocation.id", str(invocation_id))
            self._emit(
                "agent_outcome",
                phase="outcome",
                agent_name=agent_name,
                invocation_id=str(invocation_id),
                status="completed",
            )
        return None

    async def before_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
    ) -> Any:
        """Log the agent's *intended* tool call and sanitized arguments before execution."""
        tool_name = getattr(tool, "name", str(tool))
        agent_name = getattr(tool_context, "agent_name", "unknown_agent")
        key = f"{agent_name}:{tool_name}"
        self._tool_starts[key] = time.perf_counter()

        with self._tracer.start_as_current_span(f"tool.intent.{tool_name}") as span:
            span.set_attribute("tool.name", tool_name)
            span.set_attribute("agent.name", agent_name)
            self._emit(
                "tool_intent",
                phase="intent",
                agent_name=agent_name,
                tool_name=tool_name,
                intended_args=tool_args,
            )
        return None

    async def after_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
        result: dict[str, Any],
    ) -> Any:
        """Log the *actual* tool outcome, latency, and recovery metadata after execution."""
        tool_name = getattr(tool, "name", str(tool))
        agent_name = getattr(tool_context, "agent_name", "unknown_agent")
        key = f"{agent_name}:{tool_name}"
        started = self._tool_starts.pop(key, None)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2) if started else 0.0

        status = result.get("status", "ok") if isinstance(result, dict) else "ok"
        error_code = result.get("error_code") if isinstance(result, dict) else None

        with self._tracer.start_as_current_span(f"tool.outcome.{tool_name}") as span:
            span.set_attribute("tool.name", tool_name)
            span.set_attribute("tool.status", str(status))
            span.set_attribute("tool.latency_ms", latency_ms)
            self._emit(
                "tool_outcome",
                phase="outcome",
                agent_name=agent_name,
                tool_name=tool_name,
                status=status,
                error_code=error_code,
                latency_ms=latency_ms,
                outcome_summary=result,
            )
        return None
