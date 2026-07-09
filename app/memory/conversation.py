from __future__ import annotations

import logging
from collections import OrderedDict
from dataclasses import dataclass
from typing import Dict, List

logger = logging.getLogger(__name__)


@dataclass
class Turn:
    role: str
    content: str


class ConversationBuffer:
    def __init__(self, max_turns: int = 5) -> None:
        self._sessions: Dict[str, OrderedDict] = {}
        self.max_turns = max_turns

    def add_turn(self, session_id: str, role: str, content: str) -> None:
        if session_id not in self._sessions:
            self._sessions[session_id] = OrderedDict()

        session = self._sessions[session_id]

        turn_id = f"{role}_{len(session)}"
        session[turn_id] = Turn(
            role=role,
            content=content,
        )

        logger.debug(
            "Added %s message to session '%s'",
            role,
            session_id,
        )

        while len(session) > self.max_turns * 2:
            removed = session.popitem(last=False)

            logger.debug(
                "Removed oldest turn from session '%s': %s",
                session_id,
                removed[0],
            )

    def get_history(self, session_id: str) -> List[Turn]:
        session = self._sessions.get(session_id)

        if session is None:
            return []

        return list(session.values())

    def get_messages(self, session_id: str) -> List[Dict[str, str]]:
        turns = self.get_history(session_id)

        return [
            {
                "role": turn.role,
                "content": turn.content,
            }
            for turn in turns
        ]

    def format_history(self, session_id: str) -> str:
        turns = self.get_history(session_id)

        parts = []

        for turn in turns:
            speaker = "User" if turn.role == "user" else "Assistant"
            parts.append(f"{speaker}: {turn.content}")

        return "\n".join(parts)

    def has_history(self, session_id: str) -> bool:
        return session_id in self._sessions

    def size(self, session_id: str) -> int:
        session = self._sessions.get(session_id)
        return len(session) if session else 0

    def clear(self, session_id: str) -> None:
        if self._sessions.pop(session_id, None) is not None:
            logger.info("Conversation '%s' cleared.", session_id)


conversation_buffer = ConversationBuffer()