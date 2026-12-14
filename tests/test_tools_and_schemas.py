"""Tests for tool schemas, docstrings, guided error handling, and HITL confirmation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from tripbuddy.tools.travel_tools import (
    check_seasonal_weather_advisory,
    estimate_trip_budget,
    reserve_hotel_booking_with_confirmation,
    retrieve_traveler_preferences,
    search_destination_highlights,
)


@dataclass
class FakeToolConfirmation:
    confirmed: bool


@dataclass
class FakeToolContext:
    tool_confirmation: FakeToolConfirmation | None = None
    confirmation_requests: list[dict[str, Any]] = field(default_factory=list)

    def request_confirmation(self, *, hint: str, payload: dict[str, Any]) -> None:
        self.confirmation_requests.append({"hint": hint, "payload": payload})


def test_all_tools_have_comprehensive_docstrings() -> None:
    tools = [
        search_destination_highlights,
        estimate_trip_budget,
        check_seasonal_weather_advisory,
        reserve_hotel_booking_with_confirmation,
        retrieve_traveler_preferences,
    ]
    for fn in tools:
        doc = fn.__doc__ or ""
        assert len(doc) >= 120, f"{fn.__name__} docstring is too short"
        assert "Args:" in doc and "Returns:" in doc


def test_search_destination_highlights_success_and_guided_error() -> None:
    ok = search_destination_highlights("Lisbon", interest="food")
    assert ok["status"] == "ok"
    assert ok["city"] == "Lisbon"
    assert len(ok["highlights"]) >= 1
    assert len(ok["recommended_hotels"]) >= 1

    err = search_destination_highlights("Atlantis")
    assert err["status"] == "error"
    assert err["error_code"] == "UNSUPPORTED_DESTINATION"
    assert "recovery_instructions" in err and err["recovery_instructions"]
    assert "lisbon" in err["valid_options"]


def test_estimate_trip_budget_validation_and_policy_ceiling() -> None:
    ok = estimate_trip_budget("kyoto", nights=3, travelers=2, tier="moderate")
    assert ok["status"] == "ok"
    assert ok["total_estimated_usd"] > 0

    invalid = estimate_trip_budget("kyoto", nights=0, travelers=2, tier="moderate")
    assert invalid["status"] == "error"
    assert invalid["error_code"] == "INVALID_TOOL_ARGUMENTS"
    assert invalid["recovery_instructions"]

    exceeded = estimate_trip_budget("kyoto", nights=30, travelers=10, tier="luxury")
    assert exceeded["status"] == "error"
    assert exceeded["error_code"] == "BUDGET_POLICY_EXCEEDED"


def test_weather_advisory_success_and_invalid_season() -> None:
    ok = check_seasonal_weather_advisory("banff", "winter")
    assert ok["status"] == "ok"
    assert ok["avg_temp_c"] < 0

    bad = check_seasonal_weather_advisory("banff", "monsoon")
    assert bad["status"] == "error"
    assert bad["error_code"] == "INVALID_TOOL_ARGUMENTS"
    assert "winter" in bad["valid_options"]


def test_hitl_confirmation_pause_approve_and_decline() -> None:
    # High-stakes booking ($380 * 2 = $760 >= $250 threshold) must pause for HITL.
    ctx_pending = FakeToolContext(tool_confirmation=None)
    pending = reserve_hotel_booking_with_confirmation(
        hotel_id="KYO-HTL-02",
        nights=2,
        guests=2,
        guest_display_name="Sam",
        tool_context=ctx_pending,
    )
    assert pending["status"] == "pending_human_confirmation"
    assert pending["confirmation_code"] is None
    assert len(ctx_pending.confirmation_requests) == 1

    # When human approves, booking confirms with a deterministic synthetic code.
    ctx_approved = FakeToolContext(tool_confirmation=FakeToolConfirmation(confirmed=True))
    approved = reserve_hotel_booking_with_confirmation(
        hotel_id="KYO-HTL-02",
        nights=2,
        guests=2,
        guest_display_name="Sam",
        tool_context=ctx_approved,
    )
    assert approved["status"] == "confirmed"
    assert approved["confirmation_code"].startswith("TB-")

    # When human declines, booking is cancelled cleanly.
    ctx_declined = FakeToolContext(tool_confirmation=FakeToolConfirmation(confirmed=False))
    declined = reserve_hotel_booking_with_confirmation(
        hotel_id="KYO-HTL-02",
        nights=2,
        guests=2,
        guest_display_name="Sam",
        tool_context=ctx_declined,
    )
    assert declined["status"] == "declined"
    assert declined["confirmation_code"] is None


def test_low_cost_booking_below_threshold_auto_confirms() -> None:
    # $75 * 1 night = $75 < $250 HITL threshold
    res = reserve_hotel_booking_with_confirmation(
        hotel_id="MRK-HTL-03",
        nights=1,
        guests=1,
        guest_display_name="Sam",
    )
    assert res["status"] == "confirmed"
    assert res["total_cost_usd"] == 75.0
