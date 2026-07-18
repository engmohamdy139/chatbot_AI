from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from app.core.config import SCHEMA_REGISTRY, TABLE_RELATIONSHIPS, settings
from app.infrastructure.cache_client import cache

logger = logging.getLogger(__name__)

SCHEMA_CACHE_KEY = "db:schema"
SCHEMA_TTL = settings.redis_ttl_schema


class SchemaCache:
    def get_schema(self) -> Optional[Dict[str, Any]]:
        cached = cache.get(SCHEMA_CACHE_KEY)
        if cached:
            try:
                logger.info("Loaded schema from cache.")
                return json.loads(cached)
            except json.JSONDecodeError:
                logger.warning("Failed to decode cached schema")
                cache.delete(SCHEMA_CACHE_KEY)
        return None

    def set_schema(self, schema: Dict[str, Any]) -> None:
        try:
            cache.set(SCHEMA_CACHE_KEY, json.dumps(schema), ttl_seconds=SCHEMA_TTL)
            logger.info("Schema cached successfully.")
        except Exception as e:
            logger.warning("Failed to cache schema: %s", e)

    def build_schema(self) -> Dict[str, Any]:
        logger.info("Building schema metadata...")
        return {
            "tables": SCHEMA_REGISTRY,
            "relationships": TABLE_RELATIONSHIPS,
            "descriptions": self._build_descriptions(),
        }

    def _build_descriptions(self) -> Dict[str, str]:
        return {
            "dim_customers": "Customer dimension table with demographics and loyalty info",
            "dim_products": "Product dimension table with brand, category, cocoa percentage",
            "dim_stores": "Store dimension table with location and store type",
            "fact_sales": "Sales fact table with orders, revenue, cost, profit metrics",
            "daily_summary_insights": "Pre-aggregated daily summary of key business metrics",
            "customers_insights": "Daily customer acquisition and retention metrics",
            "products_insights": "Daily product performance by category with rankings",
            "stores_insights": "Daily store performance by category with rankings",
            "discounts_insights": "Daily discount analysis comparing zero-discount orders",
            "kpi_dashboard": "Daily KPI dashboard with revenue and profit deltas",
            "alerts_insights": "System alerts for anomalies in sales data",
        }

    def format_schema_for_prompt(self) -> str:
        schema = self.get_schema()
        if schema is None:
            logger.info("Schema cache MISS. Building schema...")
            schema = self.build_schema()
            self.set_schema(schema)
        else:
            logger.info("Schema cache HIT.")
        lines = ["Database Schema:", "=" * 80]
        for table_name, columns in schema["tables"].items():
            lines.append(f"\nTable: {table_name}")
            lines.append("-" * 60)
            desc = schema.get("descriptions", {}).get(table_name, "")
            if desc:
                lines.append(f"  Description: {desc}")
            for col_name, col_type in columns.items():
                lines.append(f"  - {col_name}: {col_type}")
            if table_name in schema.get("relationships", {}):
                rels = schema["relationships"][table_name]
                lines.append(f"  Relationships: {', '.join(rels)}")
        logger.debug("Formatted schema for LLM prompt.")
        return "\n".join(lines)


schema_cache = SchemaCache()