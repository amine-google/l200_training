"""Synthetic destination, hotel, and seasonal weather catalog for TripBuddy.

All data in this module is 100% synthetic and created solely for educational
and demonstration purposes.
"""

from __future__ import annotations

from typing import Any

DESTINATION_CATALOG: dict[str, dict[str, Any]] = {
    "lisbon": {
        "city": "Lisbon",
        "country": "Portugal",
        "region": "Europe",
        "avg_daily_cost_usd": {"budget": 110.0, "moderate": 220.0, "luxury": 460.0},
        "highlights": [
            {"name": "Alfama Historic Tram Walk", "interest": "culture", "cost_usd": 15.0},
            {"name": "Belém Pastry & Riverfront Tour", "interest": "food", "cost_usd": 35.0},
            {"name": "Sintra Palaces Day Excursion", "interest": "nature", "cost_usd": 65.0},
            {"name": "LX Factory Sunset Rooftop", "interest": "nightlife", "cost_usd": 40.0},
        ],
        "hotels": [
            {
                "hotel_id": "LIS-HTL-01",
                "name": "Baixa Sun Boutique",
                "nightly_usd": 145.0,
                "tier": "moderate",
            },
            {
                "hotel_id": "LIS-HTL-02",
                "name": "Tagus Harbor Suites",
                "nightly_usd": 310.0,
                "tier": "luxury",
            },
            {
                "hotel_id": "LIS-HTL-03",
                "name": "Chiado Traveler Inn",
                "nightly_usd": 85.0,
                "tier": "budget",
            },
        ],
        "weather": {
            "spring": {
                "avg_temp_c": 19,
                "rain_risk": "low",
                "advisory": "Mild and sunny; pack a light jacket.",
            },
            "summer": {
                "avg_temp_c": 27,
                "rain_risk": "very_low",
                "advisory": "Warm coastal breeze; bring sun protection.",
            },
            "autumn": {
                "avg_temp_c": 21,
                "rain_risk": "moderate",
                "advisory": "Pleasant days with occasional Atlantic showers.",
            },
            "winter": {
                "avg_temp_c": 14,
                "rain_risk": "high",
                "advisory": "Cool and rainy; waterproof shoes recommended.",
            },
        },
    },
    "kyoto": {
        "city": "Kyoto",
        "country": "Japan",
        "region": "Asia",
        "avg_daily_cost_usd": {"budget": 125.0, "moderate": 250.0, "luxury": 540.0},
        "highlights": [
            {"name": "Fushimi Inari Sunrise Hike", "interest": "nature", "cost_usd": 0.0},
            {"name": "Nishiki Market Tasting Walk", "interest": "food", "cost_usd": 45.0},
            {"name": "Gion Tea Ceremony Experience", "interest": "culture", "cost_usd": 60.0},
            {
                "name": "Arashiyama Bamboo Grove & River Boat",
                "interest": "nature",
                "cost_usd": 30.0,
            },
        ],
        "hotels": [
            {
                "hotel_id": "KYO-HTL-01",
                "name": "Kamogawa Ryokan",
                "nightly_usd": 190.0,
                "tier": "moderate",
            },
            {
                "hotel_id": "KYO-HTL-02",
                "name": "Higashiyama Sanctuary",
                "nightly_usd": 380.0,
                "tier": "luxury",
            },
            {
                "hotel_id": "KYO-HTL-03",
                "name": "Station Capsule & Loft",
                "nightly_usd": 90.0,
                "tier": "budget",
            },
        ],
        "weather": {
            "spring": {
                "avg_temp_c": 17,
                "rain_risk": "moderate",
                "advisory": "Cherry blossom season; book attractions early.",
            },
            "summer": {
                "avg_temp_c": 31,
                "rain_risk": "high",
                "advisory": "Hot and humid; plan indoor museum breaks.",
            },
            "autumn": {
                "avg_temp_c": 18,
                "rain_risk": "low",
                "advisory": "Crisp foliage season; ideal walking weather.",
            },
            "winter": {
                "avg_temp_c": 6,
                "rain_risk": "low",
                "advisory": "Chilly mornings; warm layers required.",
            },
        },
    },
    "banff": {
        "city": "Banff",
        "country": "Canada",
        "region": "North America",
        "avg_daily_cost_usd": {"budget": 140.0, "moderate": 270.0, "luxury": 520.0},
        "highlights": [
            {"name": "Lake Louise Alpine Trail", "interest": "nature", "cost_usd": 20.0},
            {"name": "Banff Upper Hot Springs Soak", "interest": "relaxation", "cost_usd": 25.0},
            {"name": "Rocky Mountain Bistro Tasting", "interest": "food", "cost_usd": 55.0},
            {
                "name": "Whyte Museum of the Canadian Rockies",
                "interest": "culture",
                "cost_usd": 18.0,
            },
        ],
        "hotels": [
            {
                "hotel_id": "BNF-HTL-01",
                "name": "Bow Valley Timber Lodge",
                "nightly_usd": 210.0,
                "tier": "moderate",
            },
            {
                "hotel_id": "BNF-HTL-02",
                "name": "Glacier Peak Grand",
                "nightly_usd": 420.0,
                "tier": "luxury",
            },
            {
                "hotel_id": "BNF-HTL-03",
                "name": "Pinecrest Basecamp Hostel",
                "nightly_usd": 95.0,
                "tier": "budget",
            },
        ],
        "weather": {
            "spring": {
                "avg_temp_c": 8,
                "rain_risk": "moderate",
                "advisory": "Melting snow on higher trails; layered gear needed.",
            },
            "summer": {
                "avg_temp_c": 21,
                "rain_risk": "low",
                "advisory": "Peak hiking season with long daylight hours.",
            },
            "autumn": {
                "avg_temp_c": 9,
                "rain_risk": "moderate",
                "advisory": "Golden larch season; crisp evenings.",
            },
            "winter": {
                "avg_temp_c": -9,
                "rain_risk": "high",
                "advisory": "Snowy ski conditions; winter tires and thermal gear essential.",
            },
        },
    },
    "marrakech": {
        "city": "Marrakech",
        "country": "Morocco",
        "region": "Africa",
        "avg_daily_cost_usd": {"budget": 95.0, "moderate": 195.0, "luxury": 430.0},
        "highlights": [
            {"name": "Medina Artisan Souk Guided Walk", "interest": "culture", "cost_usd": 30.0},
            {"name": "Moroccan Tagine Cooking Class", "interest": "food", "cost_usd": 50.0},
            {"name": "Atlas Mountains Valley Day Trip", "interest": "nature", "cost_usd": 70.0},
            {
                "name": "Traditional Hammam & Spa Afternoon",
                "interest": "relaxation",
                "cost_usd": 65.0,
            },
        ],
        "hotels": [
            {
                "hotel_id": "MRK-HTL-01",
                "name": "Riad Atlas Courtyard",
                "nightly_usd": 135.0,
                "tier": "moderate",
            },
            {
                "hotel_id": "MRK-HTL-02",
                "name": "Palmeraie Oasis Resort",
                "nightly_usd": 340.0,
                "tier": "luxury",
            },
            {
                "hotel_id": "MRK-HTL-03",
                "name": "Koutoubia Boutique Stay",
                "nightly_usd": 75.0,
                "tier": "budget",
            },
        ],
        "weather": {
            "spring": {
                "avg_temp_c": 24,
                "rain_risk": "low",
                "advisory": "Warm and pleasant; ideal for courtyard dining.",
            },
            "summer": {
                "avg_temp_c": 37,
                "rain_risk": "very_low",
                "advisory": "Very hot midday; schedule tours in early morning.",
            },
            "autumn": {
                "avg_temp_c": 26,
                "rain_risk": "low",
                "advisory": "Comfortable temperatures and clear skies.",
            },
            "winter": {
                "avg_temp_c": 18,
                "rain_risk": "low",
                "advisory": "Sunny days and cool desert evenings.",
            },
        },
    },
}

SUPPORTED_CITIES: tuple[str, ...] = tuple(sorted(DESTINATION_CATALOG.keys()))
SUPPORTED_SEASONS: tuple[str, ...] = ("spring", "summer", "autumn", "winter")
SUPPORTED_TIERS: tuple[str, ...] = ("budget", "moderate", "luxury")
