from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Dict

from app.infrastructure.cache_client import cache

logger = logging.getLogger(__name__)

USER_PROFILE_PREFIX = "user:profile:"
USER_PROFILE_TTL = 86400


@dataclass
class UserProfile:
    user_id: str
    timezone: str = "Africa/Cairo"
    city: str = "Cairo"
    chart_preference: str = "bar"
    theme: str = "light"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "timezone": self.timezone,
            "city": self.city,
            "chart_preference": self.chart_preference,
            "theme": self.theme,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UserProfile":
        return cls(
            user_id=data.get("user_id", ""),
            timezone=data.get("timezone", "Africa/Cairo"),
            city=data.get("city", "Cairo"),
            chart_preference=data.get("chart_preference", "bar"),
            theme=data.get("theme", "light"),
        )


class UserProfileStore:
    def get_profile(self, user_id: str) -> UserProfile:
        key = f"{USER_PROFILE_PREFIX}{user_id}"

        cached = cache.get(key)

        if cached:
            try:
                data = json.loads(cached)

                profile = UserProfile.from_dict(data)

                logger.info(
                    "Loaded profile for user '%s'",
                    user_id,
                )

                return profile

            except (json.JSONDecodeError, TypeError) as e:
                logger.warning(
                    "Failed to decode user profile: %s",
                    e,
                )

        logger.info(
            "No profile found for user '%s'. Creating default profile.",
            user_id,
        )

        return UserProfile(user_id=user_id)

    def save_profile(self, profile: UserProfile) -> None:
        key = f"{USER_PROFILE_PREFIX}{profile.user_id}"

        try:
            cache.set(
                key,
                json.dumps(profile.to_dict()),
                ttl_seconds=USER_PROFILE_TTL,
            )

            logger.info(
                "Saved profile for user '%s'",
                profile.user_id,
            )

        except Exception as e:
            logger.warning(
                "Failed to save user profile: %s",
                e,
            )

    def update_profile(
        self,
        user_id: str,
        updates: Dict[str, Any],
    ) -> UserProfile:

        profile = self.get_profile(user_id)

        logger.info(
            "Updating profile for user '%s': %s",
            user_id,
            list(updates.keys()),
        )

        for key, value in updates.items():

            if not hasattr(profile, key):
                logger.warning(
                    "Ignoring unknown profile field '%s'",
                    key,
                )
                continue

            setattr(profile, key, value)

        self.save_profile(profile)

        return profile

    def exists(self, user_id: str) -> bool:
        return cache.exists(f"{USER_PROFILE_PREFIX}{user_id}")

    def delete_profile(self, user_id: str) -> None:
        cache.delete(f"{USER_PROFILE_PREFIX}{user_id}")

        logger.info(
            "Deleted profile for user '%s'",
            user_id,
        )


user_profile_store = UserProfileStore()