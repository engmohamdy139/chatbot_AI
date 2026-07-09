from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query

from app.services.chat_service import chat_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("")
async def chat(
    message: str = Query(..., description="User message"),
    session_id: str = Query("default", description="Session identifier"),
    user_id: str = Query("anonymous", description="User identifier"),
    generate_chart: bool = Query(False, description="Generate chart from results"),
) -> Dict[str, Any]:
    if not message or not message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    try:
        result = await chat_service.process_message(
            message=message,
            session_id=session_id,
            user_id=user_id,
            generate_chart=generate_chart,
        )
        return result
    except Exception as e:
        logger.error("Chat endpoint error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/history")
async def get_history(
    session_id: str = Query("default", description="Session identifier"),
) -> List[Dict[str, str]]:
    try:
        return chat_service.get_history(session_id)
    except Exception as e:
        logger.error("History endpoint error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/history")
async def clear_history(
    session_id: str = Query("default", description="Session identifier"),
) -> Dict[str, str]:
    try:
        chat_service.clear_history(session_id)
        return {"status": "cleared", "session_id": session_id}
    except Exception as e:
        logger.error("Clear history endpoint error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))