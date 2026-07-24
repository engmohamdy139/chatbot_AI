from __future__ import annotations

import logging
from datetime import datetime
from threading import Lock
from typing import Dict, Optional

from app.memory.business_context.business_context_state import BusinessContextState

logger = logging.getLogger(__name__)


class BusinessContextMemory:
    def __init__(self) -> None:
        self._store: Dict[str, BusinessContextState] = {}
        self._lock = Lock()

    def create(self, session_id: str) -> BusinessContextState:
        state = BusinessContextState(
            session_id=session_id,
            updated_at=datetime.now(),
        )
        with self._lock:
            self._store[session_id] = state

        logger.info(
            "\n%s\nBusiness Context Memory\n%s\n\nSession: %s\nAction: Created\n%s",
            "=" * 50, "=" * 50, session_id, "=" * 50,
        )
        return state

    def get(self, session_id: str) -> BusinessContextState:
        with self._lock:
            state = self._store.get(session_id)

        if state is not None:
            logger.info(
                "\n%s\nBusiness Context Memory\n%s\n\nSession: %s\nAction: Loaded\n%s",
                "=" * 50, "=" * 50, session_id, "=" * 50,
            )
            return state

        return BusinessContextState(session_id=session_id)

    def update(self, session_id: str, state: BusinessContextState) -> BusinessContextState:
        state.updated_at = datetime.now()
        with self._lock:
            self._store[session_id] = state

        logger.info(
            "\n%s\nBusiness Context Memory\n%s\n\nSession: %s\nAction: Updated\n%s",
            "=" * 50, "=" * 50, session_id, "=" * 50,
        )
        return state

    def exists(self, session_id: str) -> bool:
        with self._lock:
            return session_id in self._store

    def clear(self, session_id: str) -> None:
        with self._lock:
            self._store.pop(session_id, None)

        logger.info(
            "\n%s\nBusiness Context Memory\n%s\n\nSession: %s\nAction: Cleared\n%s",
            "=" * 50, "=" * 50, session_id, "=" * 50,
        )

    def clear_all(self) -> None:
        with self._lock:
            self._store.clear()

        logger.info(
            "\n%s\nBusiness Context Memory\n%s\n\nSession: All\nAction: Cleared\n%s",
            "=" * 50, "=" * 50, "=" * 50,
        )


business_context_memory = BusinessContextMemory()
