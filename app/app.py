from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.core.config import settings
from app.infrastructure.llm_client import ollama_client
from app.observability import shutdown as langfuse_shutdown
from app.routers import chat, system

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title="Sales Intelligence Chatbot",
        description="Multi-Agent Chatbot for Retail Analytics — "
        "answers natural language questions about chocolate sales data.",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(chat.router)
    app.include_router(system.router)
    app.mount("/charts",StaticFiles(directory="data/charts"),name="charts")

    @app.on_event("startup")
    async def startup() -> None:
        logger.info(
            "Sales Intelligence Chatbot starting up. DB: %s, LLM: %s, SQL: %s",
            settings.database_url,
            settings.openai_model,
            settings.ollama_model,
        )

    @app.on_event("shutdown")
    async def shutdown() -> None:
        logger.info("Sales Intelligence Chatbot shutting down")
        ollama_client.close()
        langfuse_shutdown()

    return app


app = create_app()