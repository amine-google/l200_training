"""Strict Pydantic input/output JSON schemas for all TripBuddy tools."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class GuidedToolError(BaseModel):
    """Structured error payload giving the LLM actionable recovery instructions."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["error"] = "error"
    error_code: str = Field(..., description="Machine-readable error category.")
    message: str = Field(..., description="Human-readable description of what failed.")
    recovery_instructions: str = Field(
        ..., description="Step-by-step guidance telling the LLM how to recover."
    )
    valid_options: list[str] = Field(
        default_factory=list,
        description="Allowed values or options the LLM can choose from on retry.",
    )


class DestinationSearchInput(BaseModel):
    """Validated input schema for searching curated destination highlights."""

    model_config = ConfigDict(extra="forbid")

    city: str = Field(..., min_length=2, max_length=60, description="Destination city name.")
    interest: Literal["all", "culture", "food", "nature", "nightlife", "relaxation"] = Field(
        default="all",
        description="Optional interest filter for activities.",
    )


class HighlightItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    interest: str
    cost_usd: float = Field(..., ge=0.0)


class HotelSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hotel_id: str
    name: str
    nightly_usd: float = Field(..., gt=0.0)
    tier: Literal["budget", "moderate", "luxury"]


class DestinationSearchOutput(BaseModel):
    """Validated output schema returned by search_destination_highlights."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"
    city: str
    country: str
    region: str
    highlights: list[HighlightItem]
    recommended_hotels: list[HotelSummary]


class BudgetEstimateInput(BaseModel):
    """Validated input schema for estimating total trip cost."""

    model_config = ConfigDict(extra="forbid")

    city: str = Field(..., min_length=2, max_length=60)
    nights: int = Field(..., ge=1, le=30, description="Number of nights (1 to 30).")
    travelers: int = Field(..., ge=1, le=12, description="Number of travelers (1 to 12).")
    tier: Literal["budget", "moderate", "luxury"] = Field(
        default="moderate", description="Accommodation and dining comfort tier."
    )


class BudgetEstimateOutput(BaseModel):
    """Validated output schema returned by estimate_trip_budget."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"
    city: str
    nights: int
    travelers: int
    tier: str
    daily_cost_per_person_usd: float
    lodging_and_daily_usd: float
    estimated_activities_usd: float
    contingency_10pct_usd: float
    total_estimated_usd: float


class WeatherAdvisoryInput(BaseModel):
    """Validated input schema for checking seasonal weather advisories."""

    model_config = ConfigDict(extra="forbid")

    city: str = Field(..., min_length=2, max_length=60)
    season: Literal["spring", "summer", "autumn", "winter"]


class WeatherAdvisoryOutput(BaseModel):
    """Validated output schema returned by check_seasonal_weather_advisory."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"
    city: str
    season: str
    avg_temp_c: int
    rain_risk: str
    advisory: str


class HotelReservationInput(BaseModel):
    """Validated input schema for high-stakes hotel reservations."""

    model_config = ConfigDict(extra="forbid")

    hotel_id: str = Field(
        ..., min_length=5, max_length=24, description="Synthetic catalog hotel ID."
    )
    nights: int = Field(..., ge=1, le=30)
    guests: int = Field(..., ge=1, le=8)
    guest_display_name: str = Field(
        ..., min_length=2, max_length=80, description="Guest first name or display alias."
    )


class HotelReservationOutput(BaseModel):
    """Validated output schema returned by reserve_hotel_booking_with_confirmation."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["confirmed", "pending_human_confirmation", "declined"]
    hotel_id: str
    hotel_name: str
    city: str
    nights: int
    guests: int
    total_cost_usd: float
    confirmation_code: str | None = None
    message: str


class TravelerPreferenceOutput(BaseModel):
    """Validated output schema returned by retrieve_traveler_preferences."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"
    user_id: str
    preferences: list[str]
    source: str = "persistent_memory_store"
