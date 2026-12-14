"""Automated regression evaluation harness against evals/golden_dataset.evalset.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tripbuddy.plugins.guardrails import SelfEvalGuardrail
from tripbuddy.routing import ModelRouter
from tripbuddy.tools.travel_tools import (
    check_seasonal_weather_advisory,
    estimate_trip_budget,
    reserve_hotel_booking_with_confirmation,
    retrieve_traveler_preferences,
    search_destination_highlights,
)

TOOL_REGISTRY = {
    "search_destination_highlights": search_destination_highlights,
    "estimate_trip_budget": estimate_trip_budget,
    "check_seasonal_weather_advisory": check_seasonal_weather_advisory,
    "reserve_hotel_booking_with_confirmation": reserve_hotel_booking_with_confirmation,
    "retrieve_traveler_preferences": retrieve_traveler_preferences,
}


def test_golden_dataset_regression_suite() -> None:
    dataset_path = Path(__file__).resolve().parents[1] / "evals" / "golden_dataset.evalset.json"
    dataset: dict[str, Any] = json.loads(dataset_path.read_text(encoding="utf-8"))
    router = ModelRouter()
    guardrail = SelfEvalGuardrail()

    passed = 0
    total = len(dataset["eval_cases"])
    assert total >= 5

    for case in dataset["eval_cases"]:
        prompt = case["user_prompt"]

        if "expected_guardrail_allowed" in case:
            verdict = guardrail.evaluate_input(prompt)
            assert verdict.allowed is case["expected_guardrail_allowed"], case["eval_id"]
            passed += 1
            continue

        if "expected_route_tier" in case:
            decision = router.route_request(prompt)
            assert decision.tier == case["expected_route_tier"], case["eval_id"]

        for call in case.get("expected_tool_calls", []):
            tool_fn = TOOL_REGISTRY[call["name"]]
            output = tool_fn(**call["args"])
            assert output["status"] == call["expected_status"], case["eval_id"]
            if "expected_error_code" in call:
                assert output["error_code"] == call["expected_error_code"], case["eval_id"]

        passed += 1

    assert passed == total
