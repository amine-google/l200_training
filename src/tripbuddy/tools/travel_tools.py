"""Domain tools for TripBuddy with strict schemas, guided errors, and HITL confirmation."""

from __future__ import annotations

import hashlib
from typing import Any

from pydantic import ValidationError

from tripbuddy.config import get_settings
from tripbuddy.memory.store import get_default_memory_store
from tripbuddy.tools.catalog import (
    DESTINATION_CATALOG,
    SUPPORTED_CITIES,
    SUPPORTED_SEASONS,
    SUPPORTED_TIERS,
)
from tripbuddy.tools.schemas import (
    BudgetEstimateInput,
    BudgetEstimateOutput,
    DestinationSearchInput,
    DestinationSearchOutput,
    GuidedToolError,
    HighlightItem,
    HotelReservationInput,
    HotelReservationOutput,
    HotelSummary,
    TravelerPreferenceOutput,
    WeatherAdvisoryInput,
    WeatherAdvisoryOutput,
)


def _validation_error_payload(
    exc: ValidationError, valid_options: list[str] | None = None
) -> dict[str, Any]:
    """Convert a Pydantic ValidationError into a guided recovery payload for the LLM."""
    details = "; ".join(
        f"{'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}" for err in exc.errors()
    )
    return GuidedToolError(
        error_code="INVALID_TOOL_ARGUMENTS",
        message=f"Tool arguments failed schema validation: {details}",
        recovery_instructions=(
            "Review the parameter constraints in the tool docstring, correct the invalid "
            "fields, and retry the tool call with valid values."
        ),
        valid_options=valid_options or [],
    ).model_dump()


def search_destination_highlights(city: str, interest: str = "all") -> dict[str, Any]:
    """Search curated synthetic highlights and hotels for a supported travel destination.

    Use this tool during the destination research phase to discover local activities,
    estimated activity prices, and hotel options before building a day-by-day itinerary.

    Args:
        city: Destination city name (case-insensitive). Supported cities are
            ``lisbon``, ``kyoto``, ``banff``, and ``marrakech``.
        interest: Optional activity interest filter. Must be one of ``all``,
            ``culture``, ``food``, ``nature``, ``nightlife``, or ``relaxation``.

    Returns:
        A dictionary matching ``DestinationSearchOutput`` on success, or
        ``GuidedToolError`` with recovery instructions and valid options on failure.
    """
    try:
        parsed = DestinationSearchInput(city=city.strip(), interest=interest.strip().lower())  # type: ignore[arg-type]
    except ValidationError as exc:
        return _validation_error_payload(
            exc,
            valid_options=["all", "culture", "food", "nature", "nightlife", "relaxation"],
        )

    record = DESTINATION_CATALOG.get(parsed.city.lower())
    if record is None:
        return GuidedToolError(
            error_code="UNSUPPORTED_DESTINATION",
            message=f"Destination '{parsed.city}' is not in the synthetic TripBuddy catalog.",
            recovery_instructions=(
                "Inform the traveler that TripBuddy currently covers the supported synthetic "
                "destinations listed in valid_options, and ask which one they would like to explore."
            ),
            valid_options=list(SUPPORTED_CITIES),
        ).model_dump()

    highlights = [
        HighlightItem(**item)
        for item in record["highlights"]
        if parsed.interest == "all" or item["interest"] == parsed.interest
    ]
    if not highlights:
        # Gracefully broaden to all highlights while keeping output schema valid.
        highlights = [HighlightItem(**item) for item in record["highlights"]]

    hotels = [HotelSummary(**hotel) for hotel in record["hotels"]]
    return DestinationSearchOutput(
        city=record["city"],
        country=record["country"],
        region=record["region"],
        highlights=highlights,
        recommended_hotels=hotels,
    ).model_dump()


def estimate_trip_budget(
    city: str,
    nights: int,
    travelers: int = 1,
    tier: str = "moderate",
) -> dict[str, Any]:
    """Calculate an itemized USD budget estimate for a trip.

    Use this tool when planning an itinerary to verify total expected spend against
    the traveler's budget and TripBuddy's policy ceiling before recommending bookings.

    Args:
        city: Destination city name (``lisbon``, ``kyoto``, ``banff``, or ``marrakech``).
        nights: Number of overnight stays (integer between 1 and 30).
        travelers: Total number of travelers (integer between 1 and 12).
        tier: Comfort tier — one of ``budget``, ``moderate``, or ``luxury``.

    Returns:
        A dictionary matching ``BudgetEstimateOutput`` on success, or
        ``GuidedToolError`` explaining how to correct out-of-range inputs.
    """
    try:
        parsed = BudgetEstimateInput(
            city=city.strip(),
            nights=nights,
            travelers=travelers,
            tier=tier.strip().lower(),  # type: ignore[arg-type]
        )
    except ValidationError as exc:
        return _validation_error_payload(exc, valid_options=list(SUPPORTED_TIERS))

    record = DESTINATION_CATALOG.get(parsed.city.lower())
    if record is None:
        return GuidedToolError(
            error_code="UNSUPPORTED_DESTINATION",
            message=f"Cannot estimate budget for unsupported city '{parsed.city}'.",
            recovery_instructions="Retry with one of the supported destinations in valid_options.",
            valid_options=list(SUPPORTED_CITIES),
        ).model_dump()

    daily_rate = float(record["avg_daily_cost_usd"][parsed.tier])
    lodging_and_daily = round(daily_rate * parsed.nights * parsed.travelers, 2)
    activities = round(
        sum(float(item["cost_usd"]) for item in record["highlights"]) * parsed.travelers, 2
    )
    subtotal = lodging_and_daily + activities
    contingency = round(subtotal * 0.10, 2)
    total = round(subtotal + contingency, 2)

    settings = get_settings()
    if total > settings.max_trip_budget_usd:
        return GuidedToolError(
            error_code="BUDGET_POLICY_EXCEEDED",
            message=(
                f"Estimated trip total (${total:,.2f}) exceeds the maximum policy ceiling "
                f"of ${settings.max_trip_budget_usd:,.2f}."
            ),
            recovery_instructions=(
                "Lower the comfort tier (e.g., from luxury to moderate), reduce nights, "
                "or split the itinerary, then re-run estimate_trip_budget."
            ),
            valid_options=list(SUPPORTED_TIERS),
        ).model_dump()

    return BudgetEstimateOutput(
        city=record["city"],
        nights=parsed.nights,
        travelers=parsed.travelers,
        tier=parsed.tier,
        daily_cost_per_person_usd=daily_rate,
        lodging_and_daily_usd=lodging_and_daily,
        estimated_activities_usd=activities,
        contingency_10pct_usd=contingency,
        total_estimated_usd=total,
    ).model_dump()


def check_seasonal_weather_advisory(city: str, season: str) -> dict[str, Any]:
    """Retrieve seasonal temperature, rain risk, and packing advice for a destination.

    Use this tool to tailor daily outdoor vs. indoor activities and packing tips
    to the traveler's intended travel season.

    Args:
        city: Destination city name (``lisbon``, ``kyoto``, ``banff``, or ``marrakech``).
        season: Target travel season — one of ``spring``, ``summer``, ``autumn``, or ``winter``.

    Returns:
        A dictionary matching ``WeatherAdvisoryOutput`` on success, or
        ``GuidedToolError`` with valid city/season options on failure.
    """
    try:
        parsed = WeatherAdvisoryInput(city=city.strip(), season=season.strip().lower())  # type: ignore[arg-type]
    except ValidationError as exc:
        return _validation_error_payload(exc, valid_options=list(SUPPORTED_SEASONS))

    record = DESTINATION_CATALOG.get(parsed.city.lower())
    if record is None:
        return GuidedToolError(
            error_code="UNSUPPORTED_DESTINATION",
            message=f"Weather data unavailable for unsupported city '{parsed.city}'.",
            recovery_instructions="Choose a supported city from valid_options and retry.",
            valid_options=list(SUPPORTED_CITIES),
        ).model_dump()

    weather = record["weather"][parsed.season]
    return WeatherAdvisoryOutput(
        city=record["city"],
        season=parsed.season,
        avg_temp_c=int(weather["avg_temp_c"]),
        rain_risk=str(weather["rain_risk"]),
        advisory=str(weather["advisory"]),
    ).model_dump()


def _find_hotel_by_id(hotel_id: str) -> tuple[str, dict[str, Any]] | None:
    target = hotel_id.strip().upper()
    for city_record in DESTINATION_CATALOG.values():
        for hotel in city_record["hotels"]:
            if hotel["hotel_id"] == target:
                return city_record["city"], hotel
    return None


def reserve_hotel_booking_with_confirmation(
    hotel_id: str,
    nights: int,
    guests: int,
    guest_display_name: str,
    tool_context: Any = None,
) -> dict[str, Any]:
    """Reserve a synthetic hotel room with an explicit Human-in-the-Loop approval gate.

    Because hotel reservations commit funds (a high-stakes action), any reservation
    at or above ``TRIPBUDDY_HITL_CONFIRMATION_THRESHOLD_USD`` pauses execution and
    requests explicit human confirmation via ADK ``tool_context.request_confirmation``
    before issuing a confirmation code.

    Args:
        hotel_id: Catalog hotel identifier (for example ``LIS-HTL-01`` or ``KYO-HTL-01``).
        nights: Number of nights to reserve (integer between 1 and 30).
        guests: Number of guests staying in the room (integer between 1 and 8).
        guest_display_name: Traveler first name or display alias (do not pass SSNs or cards).
        tool_context: ADK ``ToolContext`` automatically injected by the runtime for HITL.

    Returns:
        A dictionary matching ``HotelReservationOutput`` (``confirmed``,
        ``pending_human_confirmation``, or ``declined``) or ``GuidedToolError``.
    """
    try:
        parsed = HotelReservationInput(
            hotel_id=hotel_id.strip().upper(),
            nights=nights,
            guests=guests,
            guest_display_name=guest_display_name.strip(),
        )
    except ValidationError as exc:
        all_hotel_ids = [h["hotel_id"] for c in DESTINATION_CATALOG.values() for h in c["hotels"]]
        return _validation_error_payload(exc, valid_options=all_hotel_ids)

    match = _find_hotel_by_id(parsed.hotel_id)
    if match is None:
        all_hotel_ids = [h["hotel_id"] for c in DESTINATION_CATALOG.values() for h in c["hotels"]]
        return GuidedToolError(
            error_code="HOTEL_NOT_FOUND",
            message=f"Hotel ID '{parsed.hotel_id}' does not exist in the synthetic catalog.",
            recovery_instructions=(
                "Call search_destination_highlights first to obtain a valid hotel_id "
                "from valid_options, then retry the reservation."
            ),
            valid_options=all_hotel_ids,
        ).model_dump()

    city_name, hotel = match
    total_cost = round(float(hotel["nightly_usd"]) * parsed.nights, 2)
    settings = get_settings()

    # Human-in-the-Loop (HITL) gate for high-stakes bookings.
    requires_human_approval = total_cost >= settings.hitl_confirmation_threshold_usd
    if requires_human_approval:
        tool_confirmation = getattr(tool_context, "tool_confirmation", None)
        if tool_confirmation is None:
            if tool_context is not None and hasattr(tool_context, "request_confirmation"):
                tool_context.request_confirmation(
                    hint=(
                        f"Approve synthetic hotel booking at {hotel['name']} ({city_name}) "
                        f"for {parsed.nights} night(s), {parsed.guests} guest(s), "
                        f"totaling ${total_cost:,.2f} USD?"
                    ),
                    payload={
                        "hotel_id": parsed.hotel_id,
                        "hotel_name": hotel["name"],
                        "city": city_name,
                        "nights": parsed.nights,
                        "guests": parsed.guests,
                        "total_cost_usd": total_cost,
                    },
                )
            return HotelReservationOutput(
                status="pending_human_confirmation",
                hotel_id=parsed.hotel_id,
                hotel_name=hotel["name"],
                city=city_name,
                nights=parsed.nights,
                guests=parsed.guests,
                total_cost_usd=total_cost,
                confirmation_code=None,
                message=(
                    f"Human confirmation required before booking {hotel['name']} "
                    f"for ${total_cost:,.2f} USD (exceeds ${settings.hitl_confirmation_threshold_usd:,.2f} threshold)."
                ),
            ).model_dump()

        if not getattr(tool_confirmation, "confirmed", False):
            return HotelReservationOutput(
                status="declined",
                hotel_id=parsed.hotel_id,
                hotel_name=hotel["name"],
                city=city_name,
                nights=parsed.nights,
                guests=parsed.guests,
                total_cost_usd=total_cost,
                confirmation_code=None,
                message="Reservation cancelled because human confirmation was declined.",
            ).model_dump()

    digest = (
        hashlib.sha256(
            f"{parsed.hotel_id}:{parsed.nights}:{parsed.guests}:{parsed.guest_display_name}".encode()
        )
        .hexdigest()[:8]
        .upper()
    )
    return HotelReservationOutput(
        status="confirmed",
        hotel_id=parsed.hotel_id,
        hotel_name=hotel["name"],
        city=city_name,
        nights=parsed.nights,
        guests=parsed.guests,
        total_cost_usd=total_cost,
        confirmation_code=f"TB-{digest}",
        message=f"Synthetic reservation confirmed at {hotel['name']} in {city_name}.",
    ).model_dump()


def retrieve_traveler_preferences(user_id: str, query: str = "") -> dict[str, Any]:
    """Retrieve persisted traveler preferences from the long-term memory store.

    Use this tool at the start of a planning session to personalize recommendations
    based on previously saved dietary, pace, or comfort preferences.

    Args:
        user_id: Stable synthetic user identifier (for example ``traveler_demo``).
        query: Optional search phrase to prioritize matching memories.

    Returns:
        A dictionary matching ``TravelerPreferenceOutput`` with redacted preferences,
        or ``GuidedToolError`` if ``user_id`` is empty.
    """
    clean_user = user_id.strip()
    if not clean_user:
        return GuidedToolError(
            error_code="MISSING_USER_ID",
            message="user_id must be a non-empty string.",
            recovery_instructions="Pass the active session's user_id (e.g., 'traveler_demo') and retry.",
            valid_options=["traveler_demo"],
        ).model_dump()

    store = get_default_memory_store()
    matches = store.search_memories(user_id=clean_user, query=query.strip(), limit=5)
    return TravelerPreferenceOutput(
        user_id=clean_user,
        preferences=[entry["content"] for entry in matches],
    ).model_dump()
