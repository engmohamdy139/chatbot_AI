from __future__ import annotations

import atexit
import logging
from typing import Optional

from langfuse import Langfuse

from app.core.config import settings

logger = logging.getLogger(__name__)

_client: Optional[Langfuse] = None
_enabled: bool = False
_initialized: bool = False


def _initialize() -> None:
    global _client, _enabled, _initialized

    if _initialized:
        return

    pk = settings.langfuse_public_key.strip()
    sk = settings.langfuse_secret_key.strip()

    if not pk or not sk:
        logger.info("Langfuse disabled (credentials not configured).")
        _client = None
        _enabled = False
        _initialized = True
        return

    _client = Langfuse(
        public_key=pk,
        secret_key=sk,
        host=settings.langfuse_host,
    )
    _enabled = True
    _initialized = True
    logger.info("Langfuse initialized successfully.")


def get_client() -> Optional[Langfuse]:
    if not _initialized:
        _initialize()
    return _client


def is_enabled() -> bool:
    if not _initialized:
        _initialize()
    return _enabled


def flush() -> None:
    if _client is not None:
        try:
            _client.flush()
        except Exception:
            logger.warning("Langfuse flush failed.", exc_info=True)


def shutdown() -> None:
    if _client is not None:
        try:
            _client.flush()
        except Exception:
            logger.warning("Langfuse shutdown flush failed.", exc_info=True)


_initialize()
atexit.register(shutdown)


def _reset() -> None:
    """Reset internal state — for testing only."""
    global _client, _enabled, _initialized
    _client = None
    _enabled = False
    _initialized = False

