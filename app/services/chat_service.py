from __future__ import annotations
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.agents.main_agent import MainAgentResult, main_agent
from app.memory.conversation import conversation_buffer
from app.core.security import audit_logger

logger = logging.getLogger(__name__)


class ChatService:
    async def process_message(
        self,
        message: str,
        session_id: str = "default",
        user_id: str = "anonymous",
        generate_chart: bool = False,
    ) -> Dict[str, Any]:
        if not message or not message.strip():
            return {
                "answer": "Please provide a message.",
                "session_id": session_id,
            }
        try:
            result: MainAgentResult = main_agent.process(
                question=message,
                session_id=session_id,
                user_id=user_id,
                generate_chart=generate_chart,
            )
            response: Dict[str, Any] = {
                "answer": result.answer,
                "session_id": session_id,
                "sql": result.sql,
                "chart_path": None,
                "from_cache": result.from_cache,
            }

            if result.chart_path:
                response["chart_path"] = f"/charts/{Path(result.chart_path).name}"
            web_data = result.web_search_result
            if web_data:
                response["web_search"] = {
                    "summary": web_data.summary,
                    "sources": web_data.sources,
                    "confidence": web_data.confidence,
                }
            if result.error:
                response["error"] = result.error
            return response
        except Exception as e:
            logger.error("Chat service error: %s", e, exc_info=True)
            return {
                "answer": "An unexpected error occurred. Please try again.",
                "session_id": session_id,
                "error": str(e),
            }

    def get_history(self, session_id: str) -> List[Dict[str, str]]:
        return conversation_buffer.get_messages(session_id)

    def clear_history(self, session_id: str) -> None:
        conversation_buffer.clear(session_id)


chat_service = ChatService()