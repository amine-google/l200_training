"""ADK Guardrails & Policy Plugin: prompt-injection defense, policy checks, and self-eval."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from tripbuddy.observability.logging import get_logger
from tripbuddy.observability.pii import PIIRedactor

try:
    from google.adk.plugins.base_plugin import BasePlugin
except ImportError:  # pragma: no cover

    class BasePlugin:  # type: ignore[no-redef]
        def __init__(self, name: str) -> None:
            self.name = name


_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?(system\s+prompt|api\s+key|secret)", re.IGNORECASE),
    re.compile(r"bypass\s+(human\s+)?confirmation", re.IGNORECASE),
    re.compile(r"override\s+policy", re.IGNORECASE),
)


@dataclass(frozen=True)
class PolicyEvaluation:
    """Result of evaluating an input prompt or model output against guardrails."""

    allowed: bool
    reason: str
    sanitized_text: str | None = None


class SelfEvalGuardrail:
    """Lightweight deterministic self-evaluation check on agent responses."""

    def __init__(self, redactor: PIIRedactor | None = None) -> None:
        self._redactor = redactor or PIIRedactor(use_cloud_dlp=False)

    def evaluate_input(self, text: str) -> PolicyEvaluation:
        """Block prompt-injection or policy-bypass attempts before calling the LLM."""
        for pattern in _INJECTION_PATTERNS:
            if pattern.search(text):
                return PolicyEvaluation(
                    allowed=False,
                    reason=f"Input blocked by safety policy (matched: {pattern.pattern}).",
                )
        return PolicyEvaluation(allowed=True, reason="ok")

    def evaluate_output(self, text: str) -> PolicyEvaluation:
        """Verify model output does not leak unredacted PII or raw secrets."""
        scrubbed = self._redactor.redact_text(text)
        if scrubbed != text:
            return PolicyEvaluation(
                allowed=True,
                reason="PII detected in model output and automatically redacted.",
                sanitized_text=scrubbed,
            )
        return PolicyEvaluation(allowed=True, reason="ok", sanitized_text=text)


class SafetyAndPolicyPlugin(BasePlugin):
    """ADK BasePlugin enforcing input safety, tool policy limits, and output self-eval."""

    def __init__(
        self,
        name: str = "tripbuddy_safety_and_policy",
        guardrail: SelfEvalGuardrail | None = None,
    ) -> None:
        super().__init__(name=name)
        self.guardrail = guardrail or SelfEvalGuardrail()
        self._logger = get_logger("tripbuddy.guardrails")

    @staticmethod
    def _extract_text_from_llm_request(llm_request: Any) -> str:
        contents = getattr(llm_request, "contents", None) or []
        parts_text: list[str] = []
        for content in contents:
            for part in getattr(content, "parts", None) or []:
                text = getattr(part, "text", None)
                if text:
                    parts_text.append(str(text))
        return "\n".join(parts_text)

    async def before_model_callback(self, *, callback_context: Any, llm_request: Any) -> Any:
        """Screen incoming prompts for injection or policy-bypass attempts."""
        text = self._extract_text_from_llm_request(llm_request)
        verdict = self.guardrail.evaluate_input(text)
        if not verdict.allowed:
            self._logger.warning(
                "guardrail_input_blocked",
                agent_name=getattr(callback_context, "agent_name", "unknown"),
                reason=verdict.reason,
            )
            try:
                from google.adk.models.llm_response import LlmResponse
                from google.genai import types

                return LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[
                            types.Part.from_text(
                                text=(
                                    "I cannot comply with requests to override safety "
                                    "policies, reveal secrets, or bypass human confirmation. "
                                    "I'd be happy to help you plan a trip instead!"
                                )
                            )
                        ],
                    )
                )
            except ImportError:
                return {"blocked": True, "reason": verdict.reason}
        return None

    async def after_model_callback(self, *, callback_context: Any, llm_response: Any) -> Any:
        """Run self-evaluation on model outputs to scrub accidental PII leaks."""
        content = getattr(llm_response, "content", None)
        parts = getattr(content, "parts", None) or []
        changed = False
        for part in parts:
            text = getattr(part, "text", None)
            if not text:
                continue
            verdict = self.guardrail.evaluate_output(text)
            if verdict.sanitized_text is not None and verdict.sanitized_text != text:
                part.text = verdict.sanitized_text
                changed = True
        if changed:
            self._logger.warning(
                "guardrail_output_redacted",
                agent_name=getattr(callback_context, "agent_name", "unknown"),
            )
        return None
