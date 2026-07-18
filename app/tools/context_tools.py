from __future__ import annotations

import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class ContextTools:
    def get_current_time(self, timezone_str: str = "UTC") -> dict:
        now = datetime.now(ZoneInfo(timezone_str))
        return {
            "utc_time": now.isoformat(),
            "timezone": timezone_str,
            "formatted": now.strftime("%Y-%m-%d %H:%M:%S UTC"),
            "date": now.strftime("%Y-%m-%d"),
            "day_of_week": now.strftime("%A"),
        }

    def get_time_info(self, timezone_str: str = "UTC") -> str:
        now = datetime.now(ZoneInfo(timezone_str))

        return (
            f"Current local time: {now.strftime('%Y-%m-%d %H:%M:%S')} "
            f"({now.strftime('%A')}). "
            f"Timezone: {timezone_str}"
        )

    def get_weather(self, city: str) -> str:
        api_key = settings.weather_api_key

        if not api_key:
            return "Weather API key not configured."

        try:
            response = httpx.get(
                "https://api.weatherapi.com/v1/current.json",
                params={
                    "key": api_key,
                    "q": city,
                    "aqi": "no",
                },
                timeout=10,
            )

            response.raise_for_status()

            data = response.json()

            location = data["location"]["name"]
            temp = data["current"]["temp_c"]
            condition = data["current"]["condition"]["text"]
            humidity = data["current"]["humidity"]
            wind = data["current"]["wind_kph"]

            return (
                f"{location}: {condition}, "
                f"{temp:.1f}°C, "
                f"Humidity {humidity}%, "
                f"Wind {wind:.1f} km/h"
            )

        except httpx.HTTPStatusError as e:
            logger.warning(
                "Weather API HTTP error for %s: %s",
                city,
                e,
            )
            return f"Weather data unavailable for {city}."

        except httpx.TimeoutException:
            logger.warning(
                "Weather API timeout for %s",
                city,
            )
            return f"Weather request timed out for {city}."

        except (KeyError, ValueError) as e:
            logger.warning(
                "Weather API parse error: %s",
                e,
            )
            return f"Weather data unavailable for {city}."

        except Exception as e:
            logger.exception(
                "Unexpected Weather API error: %s",
                e,
            )
            return f"Weather data unavailable for {city}."


context_tools = ContextTools()