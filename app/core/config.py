from __future__ import annotations
from dataclasses import field
from typing import List

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    openai_api_key: str = ""
    openai_base_url: str =""
    openai_model: str = "llama-3.3-70b-versatile"
    huggingface_api_key: str = ""
    huggingface_embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    openai_embedding_model: str = "text-embedding-ada-002"

    pii_salt: str = "sales_chatbot_pii_salt_2024"
    
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"
    ollama_temperature: float = 0.1

    redis_url: str = "redis://localhost:6379/0"
    redis_ttl_schema: int = 3600
    redis_ttl_semantic: int = 86400

    database_url: str = "sqlite:///data/chocolate.db"
    database_echo: bool = False

    search_api_key: str = ""
    search_provider: str = ""

    weather_api_key: str = ""

    log_level: str = "INFO"
    audit_log_path: str = "logs/audit.log"

    max_rows: int = 10000
    query_timeout: int = 30
    conversation_buffer_turns: int = 5
    max_sql_retries: int = 3
    bar_max_categories: int = 100
    pie_max_categories: int = 6
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    blocked_sql_keywords: List[str] = field(
        default_factory=lambda: [
            "DELETE", "DROP", "TRUNCATE", "ALTER", "INSERT",
            "UPDATE", "CREATE", "GRANT", "REVOKE", "EXECUTE",
        ]
    )

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @property
    def is_sqlite(self) -> bool:
        return "sqlite" in self.database_url


settings = Settings()