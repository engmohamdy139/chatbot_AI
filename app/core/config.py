from __future__ import annotations
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional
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


SCHEMA_REGISTRY: Dict[str, Dict[str, str]] = {
    "dim_customers": {
        "customer_id": "INTEGER PRIMARY KEY",
        "age": "INTEGER",
        "gender": "TEXT",
        "loyalty_member": "INTEGER",
        "join_date": "TEXT",
    },
    "dim_products": {
        "product_id": "INTEGER PRIMARY KEY",
        "product_name": "TEXT",
        "brand": "TEXT",
        "category": "TEXT",
        "cocoa_percent": "REAL",
        "weight_g": "REAL",
    },
    "dim_stores": {
        "store_id": "INTEGER PRIMARY KEY",
        "store_name": "TEXT",
        "city": "TEXT",
        "country": "TEXT",
        "store_type": "TEXT",
    },
    "fact_sales": {
        "order_id": "INTEGER PRIMARY KEY",
        "order_date": "TEXT",
        "product_id": "INTEGER",
        "store_id": "INTEGER",
        "customer_id": "INTEGER",
        "quantity": "INTEGER",
        "unit_price": "REAL",
        "discount": "REAL",
        "revenue": "REAL",
        "cost": "REAL",
        "profit": "REAL",
    },
    "daily_summary_insights": {
        "current_day": "TEXT PRIMARY KEY",
        "revenue": "REAL",
        "profit": "REAL",
        "total_cost": "REAL",
        "orders": "INTEGER",
        "units": "INTEGER",
        "unique_customers": "INTEGER",
        "unique_products": "INTEGER",
    },
    "customers_insights": {
        "current_day": "TEXT PRIMARY KEY",
        "customers_yesterday": "INTEGER",
        "customers_current": "INTEGER",
        "delta_customers": "INTEGER",
        "delta_customers_pct": "REAL",
    },
    "products_insights": {
        "current_day": "TEXT",
        "category": "TEXT",
        "rank": "INTEGER",
        "product_id": "INTEGER",
        "revenue_yesterday": "REAL",
        "revenue_current": "REAL",
        "delta_revenue": "REAL",
        "delta_revenue_pct": "REAL",
    },
    "stores_insights": {
        "current_day": "TEXT",
        "category": "TEXT",
        "rank": "INTEGER",
        "store_id": "INTEGER",
        "revenue_yesterday": "REAL",
        "revenue_current": "REAL",
        "delta_revenue": "REAL",
        "delta_revenue_pct": "REAL",
    },
    "discounts_insights": {
        "current_day": "TEXT PRIMARY KEY",
        "orders_yest_0pct": "INTEGER",
        "orders_curr_0pct": "INTEGER",
        "delta_orders_0pct": "INTEGER",
        "revenue_yest_0pct": "REAL",
        "revenue_curr_0pct": "REAL",
        "delta_revenue_0pct": "REAL",
    },
    "kpi_dashboard": {
        "current_day": "TEXT PRIMARY KEY",
        "revenue_yesterday": "REAL",
        "revenue_current": "REAL",
        "delta_revenue": "REAL",
        "delta_revenue_pct": "REAL",
        "profit_yesterday": "REAL",
        "profit_current": "REAL",
        "delta_profit": "REAL",
        "delta_profit_pct": "REAL",
    },
    "alerts_insights": {
        "alert_id": "INTEGER PRIMARY KEY",
        "current_day": "TEXT",
        "severity": "TEXT",
        "area": "TEXT",
        "flag": "TEXT",
        "detail": "TEXT",
        "recommendation": "TEXT",
    },
}

TABLE_RELATIONSHIPS: Dict[str, List[str]] = {
    "fact_sales": ["dim_products", "dim_stores", "dim_customers"],
    "dim_products": ["fact_sales"],
    "dim_stores": ["fact_sales"],
    "dim_customers": ["fact_sales"],
}

AGGREGATE_TABLES = [
    "daily_summary_insights",
    "customers_insights",
    "products_insights",
    "stores_insights",
    "discounts_insights",
    "kpi_dashboard",
    "alerts_insights",
]

DIMENSION_TABLES = ["dim_customers", "dim_products", "dim_stores"]
FACT_TABLES = ["fact_sales"]