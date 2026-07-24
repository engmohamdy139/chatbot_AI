from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

from app.core.config import settings
from app.infrastructure.cache_client import cache
from app.infrastructure.database import database
from app.infrastructure.schema_loader import SchemaLoader

logger = logging.getLogger(__name__)

SCHEMA_CACHE_KEY = "db:schema"
SCHEMA_TTL = settings.redis_ttl_schema


class SchemaCache:
    def __init__(self) -> None:
        self._loader = SchemaLoader(database)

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
        logger.info("Building schema metadata from database...")
        loaded = self._loader.load_schema()
        return {
            "tables": loaded["tables"],
            "relationships": loaded["relationships"],
            "metadata": self._build_table_metadata(),
        }

    def _build_table_metadata(self) -> Dict[str, Dict[str, str]]:
        return {
            "dim_customers": {
                "use": (
                    "customer names, "
                    "customer demographics, "
                    "customer attributes, "
                    "loyalty program, "
                    "membership status, "
                    "customer segmentation, "
                    "customer lookup, "
                    "reference data"
                ),
                "avoid": (
                    "revenue, "
                    "sales metrics, "
                    "profit, "
                    "aggregates, "
                    "daily summaries, "
                    "transaction totals"
                ),
            },
            "dim_products": {
                "use": (
                    "product names, "
                    "product catalog, "
                    "brands, "
                    "categories, "
                    "SKU, "
                    "product attributes, "
                    "product lookup, "
                    "reference data"
                ),
                "avoid": (
                    "revenue, "
                    "sales, "
                    "profit, "
                    "order counts, "
                    "aggregated metrics, "
                    "daily performance"
                ),
            },
            "dim_stores": {
                "use": (
                    "store names, "
                    "store locations, "
                    "store type, "
                    "store lookup, "
                    "reference data, "
                    "city, "
                    "region"
                ),
                "avoid": (
                    "revenue, "
                    "sales, "
                    "profit, "
                    "aggregates, "
                    "daily summaries, "
                    "performance metrics"
                ),
            },
            "fact_sales": {
                "use": (
                    "transaction-level, "
                    "granular sales, "
                    "individual orders, "
                    "per-row details, "
                    "joins with dimensions, "
                    "order-level analysis, "
                    "raw sales data, "
                    "line items"
                ),
                "avoid": (
                    "pre-aggregated summaries, "
                    "fast historical, "
                    "daily rollups, "
                    "monthly totals, "
                    "executive dashboard"
                ),
            },
            "daily_summary_insights": {
                "use": (
                    "historical, "
                    "daily revenue, "
                    "monthly revenue, "
                    "yearly revenue, "
                    "profit trends, "
                    "sales trends, "
                    "growth trends, "
                    "time series, "
                    "aggregated metrics, "
                    "overall performance, "
                    "executive reporting, "
                    "business KPIs, "
                    "period comparison, "
                    "forecast baseline"
                ),
                "avoid": (
                    "product ranking, "
                    "store ranking, "
                    "customer ranking, "
                    "per-product analysis, "
                    "discount effectiveness, "
                    "transaction details"
                ),
            },
            "customers_insights": {
                "use": (
                    "customer acquisition, "
                    "new customers, "
                    "customer retention, "
                    "loyalty metrics, "
                    "repeat purchases, "
                    "customer lifetime value, "
                    "customer spend, "
                    "spend trends, "
                    "customer growth, "
                    "segmentation, "
                    "cohort analysis"
                ),
                "avoid": (
                    "product ranking, "
                    "store ranking, "
                    "discount analysis, "
                    "product performance, "
                    "inventory, "
                    "daily aggregates without customer context"
                ),
            },
            "products_insights": {
                "use": (
                    "product ranking, "
                    "best sellers, "
                    "worst sellers, "
                    "top products, "
                    "bottom products, "
                    "product revenue, "
                    "product profit, "
                    "product profitability, "
                    "category performance, "
                    "brand performance, "
                    "SKU analysis, "
                    "product comparison, "
                    "product trends"
                ),
                "avoid": (
                    "customer analysis, "
                    "store analysis, "
                    "discount analysis, "
                    "customer retention, "
                    "loyalty, "
                    "regional comparison"
                ),
            },
            "stores_insights": {
                "use": (
                    "store ranking, "
                    "top stores, "
                    "bottom stores, "
                    "store revenue, "
                    "store profit, "
                    "store profitability, "
                    "regional comparison, "
                    "branch comparison, "
                    "location performance, "
                    "store trends, "
                    "store growth"
                ),
                "avoid": (
                    "product ranking, "
                    "customer analysis, "
                    "discount analysis, "
                    "product performance, "
                    "SKU data, "
                    "customer retention"
                ),
            },
            "discounts_insights": {
                "use": (
                    "discount effectiveness, "
                    "discount impact, "
                    "promotion performance, "
                    "promotion ROI, "
                    "coupon usage, "
                    "coupon analysis, "
                    "offer analysis, "
                    "discount rate, "
                    "promotional sales, "
                    "discount profitability"
                ),
                "avoid": (
                    "non-discount sales, "
                    "full-price analysis, "
                    "product ranking without discount, "
                    "customer loyalty, "
                    "store ranking, "
                    "standard aggregates"
                ),
            },
            "kpi_dashboard": {
                "use": (
                    "today, "
                    "yesterday, "
                    "day-over-day, "
                    "comparison, "
                    "current day, "
                    "live KPIs, "
                    "real-time metrics, "
                    "executive dashboard, "
                    "daily monitoring, "
                    "current status, "
                    "snapshot, "
                    "daily performance review"
                ),
                "avoid": (
                    "multi-month trends, "
                    "historical aggregation, "
                    "yearly comparison, "
                    "long-term analysis, "
                    "product ranking, "
                    "store ranking"
                ),
            },
            "alerts_insights": {
                "use": (
                    "anomalies, "
                    "alerts, "
                    "flagged issues, "
                    "abnormal behavior, "
                    "risk detection, "
                    "outliers, "
                    "threshold violations, "
                    "unusual patterns, "
                    "warning signs, "
                    "data quality issues, "
                    "exceptions"
                ),
                "avoid": (
                    "standard business queries, "
                    "revenue analysis, "
                    "sales reporting, "
                    "trend analysis, "
                    "aggregates, "
                    "routine metrics"
                ),
            },
        }

    def format_schema_for_prompt(self, schema: dict | None = None) -> str:
        if schema is None:
            schema = self.get_schema()
            if schema is None:
                logger.info("Schema cache MISS. Building schema...")
                schema = self.build_schema()
                self.set_schema(schema)
            else:
                logger.info("Schema cache HIT.")
        return self._render_schema(schema)

    def _render_schema(self, schema: dict) -> str:
        lines = [
            "Database Engine: SQLite",
            "Database Schema:",
            "=" * 80,
        ]
        
        for table_name, columns in schema["tables"].items():
            lines.append(f"\nTable: {table_name}")
            lines.append("-" * 60)
            meta = schema.get("metadata", {}).get(table_name, {})
            if meta.get("use"):
                lines.append(f"  Use: {meta['use']}")
            if meta.get("avoid"):
                lines.append(f"  Avoid: {meta['avoid']}")
            for col_name, col_type in columns.items():
                lines.append(f"  - {col_name}: {col_type}")
            if table_name in schema.get("relationships", {}):
                rels = schema["relationships"][table_name]
                lines.append(f"  Relationships: {', '.join(rels)}")
        logger.debug("Formatted schema for LLM prompt.")
        return "\n".join(lines)


schema_cache = SchemaCache()