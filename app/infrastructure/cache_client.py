from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, Dict, Optional
from app.core.config import settings
logger = logging.getLogger(__name__)

try:
    import redis as redis_lib

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False


class CacheClient:
    def __init__(self, redis_url: Optional[str] = None) -> None:
        self._redis_url = redis_url
        self._redis: Optional[redis_lib.Redis] = None
        self._in_memory: Dict[str, Any] = {}

        self._connect()

    def _connect(self) -> None:
        if REDIS_AVAILABLE and self._redis_url:
            try:
                self._redis = redis_lib.from_url(
                    self._redis_url,
                    decode_responses=True,
                )

                self._redis.ping()

                logger.info(
                    "Connected to Redis at %s",
                    self._redis_url,
                )

                return

            except Exception as e:
                logger.warning(
                    "Redis connection failed, using in-memory fallback: %s",
                    e,
                )

        logger.info("Redis not available, using in-memory cache")

    @property
    def is_redis_connected(self) -> bool:
        if self._redis is None:
            return False

        try:
            return self._redis.ping()

        except Exception:
            return False

    def get(self, key: str) -> Optional[str]:
        if self.is_redis_connected:
            try:
                value = self._redis.get(key)

                logger.debug(
                    "Redis GET: %s",
                    key,
                )

                return value

            except Exception as e:
                logger.warning(
                    "Redis get failed, falling back to memory: %s",
                    e,
                )

        logger.debug(
            "Memory GET: %s",
            key,
        )

        return self._in_memory.get(key)

    def set(
        self,
        key: str,
        value: str,
        ttl_seconds: int = 3600,
    ) -> bool:

        if self.is_redis_connected:
            try:
                self._redis.setex(
                    key,
                    timedelta(seconds=ttl_seconds),
                    value,
                )

                logger.debug(
                    "Redis SET: %s (TTL=%ds)",
                    key,
                    ttl_seconds,
                )

                return True

            except Exception as e:
                logger.warning(
                    "Redis set failed, falling back to memory: %s",
                    e,
                )

        self._in_memory[key] = value

        logger.debug(
            "Memory SET: %s",
            key,
        )

        return True

    def delete(self, key: str) -> bool:
        if self.is_redis_connected:
            try:
                deleted = self._redis.delete(key)

                logger.debug(
                    "Redis DELETE: %s (%d)",
                    key,
                    deleted,
                )

                return True

            except Exception as e:
                logger.warning(
                    "Redis delete failed, falling back to memory: %s",
                    e,
                )

        self._in_memory.pop(key, None)

        logger.debug(
            "Memory DELETE: %s",
            key,
        )

        return True

    def exists(self, key: str) -> bool:
        if self.is_redis_connected:
            try:
                exists = bool(self._redis.exists(key))

                logger.debug(
                    "Redis EXISTS %s -> %s",
                    key,
                    exists,
                )

                return exists

            except Exception as e:
                logger.warning(
                    "Redis exists failed, falling back to memory: %s",
                    e,
                )

        exists = key in self._in_memory

        logger.debug(
            "Memory EXISTS %s -> %s",
            key,
            exists,
        )

        return exists

    def keys(self, pattern: str = "*") -> list[str]:
        if self.is_redis_connected:
            try:
                logger.debug(
                    "Redis KEYS: %s",
                    pattern,
                )

                return [
                    key
                    for key in self._redis.scan_iter(match=pattern)
                ]

            except Exception as e:
                logger.warning(
                    "Redis keys failed, falling back to memory: %s",
                    e,
                )

        logger.debug(
            "Memory KEYS: %s",
            pattern,
        )

        if pattern == "*":
            return list(self._in_memory.keys())

        prefix = pattern.replace("*", "")

        return [
            key
            for key in self._in_memory.keys()
            if key.startswith(prefix)
        ]


cache = CacheClient(
    redis_url=settings.redis_url,
)