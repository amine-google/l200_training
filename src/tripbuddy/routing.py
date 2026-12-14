"""Strategic model routing between fast Flash models and Pro reasoning models."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from tripbuddy.config import get_settings

TaskComplexity = Literal["simple", "complex"]


@dataclass(frozen=True)
class RoutingDecision:
    """Explicit routing record indicating selected model and rationale."""

    model: str
    tier: Literal["fast", "reasoning"]
    reason: str


_COMPLEX_CUES = (
    "itinerary",
    "multi-day",
    "compare",
    "optimize",
    "budget breakdown",
    "plan a trip",
    "day-by-day",
    "trade-off",
)


class ModelRouter:
    """Routes tasks and specialist agents to the most cost/latency-appropriate Gemini model."""

    def __init__(
        self,
        fast_model: str | None = None,
        reasoning_model: str | None = None,
    ) -> None:
        settings = get_settings()
        self.fast_model = fast_model or settings.fast_model
        self.reasoning_model = reasoning_model or settings.reasoning_model

    def model_for_role(self, role: str) -> RoutingDecision:
        """Select the optimal model for a specialist ADK agent role."""
        normalized = role.strip().lower()
        if normalized in {"researcher", "destination_researcher", "booking_executor", "triage"}:
            return RoutingDecision(
                model=self.fast_model,
                tier="fast",
                reason=f"Role '{role}' performs structured tool lookup/formatting; routed to Flash.",
            )
        return RoutingDecision(
            model=self.reasoning_model,
            tier="reasoning",
            reason=f"Role '{role}' performs multi-step planning/orchestration; routed to Pro.",
        )

    def route_request(self, user_prompt: str) -> RoutingDecision:
        """Classify an incoming prompt and route to Flash (fast) or Pro (reasoning)."""
        lowered = user_prompt.lower()
        word_count = len(lowered.split())
        if word_count >= 25 or any(cue in lowered for cue in _COMPLEX_CUES):
            return RoutingDecision(
                model=self.reasoning_model,
                tier="reasoning",
                reason="Multi-step itinerary/budget reasoning detected; routed to Pro.",
            )
        return RoutingDecision(
            model=self.fast_model,
            tier="fast",
            reason="Short single-step lookup detected; routed to Flash.",
        )
