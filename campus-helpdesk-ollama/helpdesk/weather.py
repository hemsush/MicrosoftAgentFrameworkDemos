"""External API: Open-Meteo. No key and no sign-up for non-commercial use."""

import os

import httpx

GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"


async def repair_outlook(city: str, transport: httpx.AsyncBaseTransport | None = None) -> str:
    if os.getenv("WEATHER_MODE") == "sample":
        return verdict(city, rain=70, wind=18) + " [sample data, not a real forecast]"
    try:
        async with httpx.AsyncClient(timeout=8, transport=transport) as http:
            found = await http.get(GEOCODE, params={"name": city, "count": 1})
            found.raise_for_status()
            places = found.json().get("results")
            if not places:
                return f"I could not find a city called {city!r}. Ask the user to check the spelling."
            reply = await http.get(
                FORECAST,
                params={
                    "latitude": places[0]["latitude"],
                    "longitude": places[0]["longitude"],
                    "daily": "precipitation_probability_max,wind_speed_10m_max",
                    "timezone": "auto",
                    "forecast_days": 2,
                },
            )
            reply.raise_for_status()
            daily = reply.json()["daily"]
            return verdict(
                places[0]["name"], daily["precipitation_probability_max"][1], daily["wind_speed_10m_max"][1]
            )
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as error:
        # Return the failure as text, so that the agent can explain it instead of crashing.
        return f"Weather service unavailable ({type(error).__name__}). Do not guess the forecast."


def verdict(city: str, rain: float, wind: float) -> str:
    safe = rain < 40 and wind < 40
    advice = "suitable for outdoor repair" if safe else "NOT suitable for outdoor repair"
    return f"Tomorrow in {city}: {rain:.0f}% chance of rain, wind up to {wind:.0f} km/h, {advice}."
