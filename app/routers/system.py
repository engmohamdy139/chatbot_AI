from __future__ import annotations

import logging
from typing import Any, Dict, List
from pathlib import Path
from fastapi import APIRouter, HTTPException
from app.core.config import settings
from app.core.security import audit_logger, sql_validator
from app.infrastructure.database import database
from app.memory.schema_cache import schema_cache

logger = logging.getLogger(__name__)

router = APIRouter(tags=["system"])


@router.get("/health")
async def health() -> Dict[str, Any]:
    db_ok = False
    try:
        database.execute_query("SELECT 1")
        db_ok = True
    except Exception as e:
        logger.warning("Health check DB failed: %s", e)
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "disconnected",
        "version": "1.0.0",
        "app": "Sales Intelligence Chatbot",
    }


@router.get("/schema")
async def get_schema() -> Dict[str, Any]:
    loaded = schema_cache.build_schema()
    return {
        "tables": loaded["tables"],
        "total_tables": len(loaded["tables"]),
    }


@router.get("/audit")
async def get_audit_log(limit: int = 50) -> List[Dict[str, Any]]:
    return audit_logger.get_recent_queries(limit=limit)


@router.get("/stats")
async def get_stats() -> Dict[str, Any]:
    return {
        "max_rows": settings.max_rows,
        "query_timeout": settings.query_timeout,
        "model": settings.openai_model,
        "sql_model": settings.ollama_model,
        "blocked_keywords": settings.blocked_sql_keywords,
    }


@router.get("/charts")
async def get_charts() -> Dict[str, Any]:
    charts_dir = Path("data/charts")

    if not charts_dir.exists():
        return {
            "count": 0,
            "charts": [],
        }

    charts = sorted(
        charts_dir.glob("*.html"),
        key=lambda x: x.stat().st_mtime,
        reverse=True,
    )

    return {
        "count": len(charts),
        "charts": [
            {
                "name": chart.name,
                "url": f"/charts/{chart.name}",
            }
            for chart in charts
        ],
    }


@router.get("/charts/latest")
async def get_latest_chart() -> Dict[str, str]:
    charts_dir = Path("data/charts")

    if not charts_dir.exists():
        raise HTTPException(
            status_code=404,
            detail="No charts found",
        )

    charts = sorted(
        charts_dir.glob("*.html"),
        key=lambda x: x.stat().st_mtime,
        reverse=True,
    )

    if not charts:
        raise HTTPException(
            status_code=404,
            detail="No charts found",
        )

    latest = charts[0]

    return {
        "name": latest.name,
        "url": f"/charts/{latest.name}",
    }