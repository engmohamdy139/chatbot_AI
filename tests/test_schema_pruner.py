"""Unit tests for SchemaPruner — deterministic, no LLM involved."""

import json
import logging
from pathlib import Path

import pytest

from app.memory.schema_pruner import SchemaPruner, schema_pruner

# Disable logging noise during tests
logging.disable(logging.CRITICAL)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def full_schema():
    return {
        "tables": {
            "dim_customers": {
                "customer_id": "INTEGER PRIMARY KEY",
                "name": "TEXT",
                "loyalty_member": "INTEGER",
            },
            "dim_products": {
                "product_id": "INTEGER PRIMARY KEY",
                "product_name": "TEXT",
                "category": "TEXT",
                "brand": "TEXT",
            },
            "dim_stores": {
                "store_id": "INTEGER PRIMARY KEY",
                "store_name": "TEXT",
                "store_type": "TEXT",
                "city": "TEXT",
            },
            "fact_sales": {
                "sale_id": "INTEGER PRIMARY KEY",
                "order_date": "TEXT",
                "product_id": "INTEGER",
                "store_id": "INTEGER",
                "customer_id": "INTEGER",
                "quantity": "INTEGER",
                "revenue": "REAL",
                "profit": "REAL",
                "discount": "REAL",
            },
            "daily_summary_insights": {
                "current_day": "TEXT",
                "revenue": "REAL",
                "profit": "REAL",
                "orders": "INTEGER",
                "new_customers": "INTEGER",
            },
            "customers_insights": {
                "current_day": "TEXT",
                "new_customers": "INTEGER",
                "total_customers": "INTEGER",
                "avg_spend": "REAL",
            },
            "products_insights": {
                "current_day": "TEXT",
                "product_id": "INTEGER",
                "revenue": "REAL",
                "profit": "REAL",
                "units_sold": "INTEGER",
            },
            "stores_insights": {
                "current_day": "TEXT",
                "store_id": "INTEGER",
                "revenue": "REAL",
                "profit": "REAL",
            },
            "discounts_insights": {
                "current_day": "TEXT",
                "discount_rate": "REAL",
                "order_count": "INTEGER",
                "revenue": "REAL",
                "profit": "REAL",
            },
            "kpi_dashboard": {
                "dashboard_date": "TEXT",
                "total_revenue": "REAL",
                "total_profit": "REAL",
                "total_orders": "INTEGER",
            },
            "alerts_insights": {
                "alert_id": "INTEGER PRIMARY KEY",
                "alert_type": "TEXT",
                "severity": "TEXT",
                "message": "TEXT",
            },
        },
        "relationships": {
            "fact_sales": ["dim_products", "dim_stores", "dim_customers"],
            "products_insights": ["dim_products"],
            "stores_insights": ["dim_stores"],
            "customers_insights": ["dim_customers"],
            "dim_products": ["fact_sales", "products_insights"],
            "dim_stores": ["fact_sales", "stores_insights"],
            "dim_customers": ["fact_sales", "customers_insights"],
        },
        "metadata": {
            "dim_customers": {
                "use": "Customer details, demographics, and loyalty info.",
                "avoid": "Revenue, profit, or daily aggregates.",
            },
            "dim_products": {
                "use": "Product names, brands, categories, and attributes.",
                "avoid": "Sales metrics or daily performance data.",
            },
            "dim_stores": {
                "use": "Store names, locations, and store type.",
                "avoid": "Revenue, profit, or daily aggregates.",
            },
            "fact_sales": {
                "use": "Transaction-level analysis and joins with dimension tables.",
                "avoid": "Fast historical summaries.",
            },
            "daily_summary_insights": {
                "use": "Historical daily, monthly, and yearly reporting.",
                "avoid": "Per-product or per-store rankings.",
            },
            "customers_insights": {
                "use": "Customer acquisition, retention, and spend trends.",
                "avoid": "Product, store, or discount-specific analysis.",
            },
            "products_insights": {
                "use": "Daily product rankings and performance comparison.",
                "avoid": "Customer, store, or discount-specific analysis.",
            },
            "stores_insights": {
                "use": "Daily store rankings and performance comparison.",
                "avoid": "Product, customer, or discount-specific analysis.",
            },
            "discounts_insights": {
                "use": "Discount impact on orders, revenue, and profit.",
                "avoid": "Non-discount sales or product rankings.",
            },
            "kpi_dashboard": {
                "use": "Today's KPI dashboard and day-over-day comparison only.",
                "avoid": "Multi-month trends or historical aggregation.",
            },
            "alerts_insights": {
                "use": "Anomaly alerts and flagged data issues.",
                "avoid": "Standard business queries or aggregates.",
            },
        },
    }


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _prune(question: str, schema: dict) -> dict:
    """Thin wrapper for cleaner test assertions."""
    return schema_pruner.prune(question, schema)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestRevenueQueries:
    def test_total_revenue(self, full_schema):
        result = _prune("What is the total revenue in 2024?", full_schema)
        tables = list(result["tables"].keys())
        assert "daily_summary_insights" in tables
        # Revenue is a generic metric; the pruner keeps all tables where
        # "revenue" appears in the "use" metadata.
        assert "products_insights" in tables  # "Daily product rankings" also uses revenue

    def test_revenue_by_product(self, full_schema):
        result = _prune("Show revenue by product category", full_schema)
        tables = list(result["tables"].keys())
        assert "products_insights" in tables
        assert "dim_products" in tables  # auto-included dim table

    def test_revenue_by_store(self, full_schema):
        result = _prune("Show total revenue by store for 2024", full_schema)
        tables = list(result["tables"].keys())
        assert "stores_insights" in tables
        assert "dim_stores" in tables  # auto-included dim table

    def test_monthly_revenue(self, full_schema):
        result = _prune("Show monthly revenue during 2024", full_schema)
        tables = list(result["tables"].keys())
        assert "daily_summary_insights" in tables


class TestProductQueries:
    def test_top_products(self, full_schema):
        result = _prune("What are the top 5 products by revenue?", full_schema)
        tables = list(result["tables"].keys())
        assert "products_insights" in tables
        assert "dim_products" in tables  # auto-included

    def test_most_profitable_product(self, full_schema):
        result = _prune("Which product was the most profitable in 2024?", full_schema)
        tables = list(result["tables"].keys())
        assert "products_insights" in tables


class TestCustomerQueries:
    def test_loyalty_members(self, full_schema):
        result = _prune("How many customers are loyalty members?", full_schema)
        tables = list(result["tables"].keys())
        assert "customers_insights" in tables or "dim_customers" in tables

    def test_customer_trend(self, full_schema):
        result = _prune("Show the new customer acquisition trend in 2024", full_schema)
        tables = list(result["tables"].keys())
        assert "customers_insights" in tables
        assert "dim_customers" in tables  # auto-included

    def test_customer_spend(self, full_schema):
        result = _prune("What is the average customer spend per day in 2024?", full_schema)
        tables = list(result["tables"].keys())
        assert "customers_insights" in tables


class TestDiscountQueries:
    def test_discount_impact(self, full_schema):
        result = _prune("What is the impact of discounts on profit?", full_schema)
        tables = list(result["tables"].keys())
        assert "discounts_insights" in tables

    def test_discount_orders(self, full_schema):
        result = _prune("How many orders had zero discount?", full_schema)
        tables = list(result["tables"].keys())
        assert "discounts_insights" in tables or "fact_sales" in tables


class TestAlertQueries:
    def test_alerts(self, full_schema):
        result = _prune("Show me recent alerts", full_schema)
        tables = list(result["tables"].keys())
        assert "alerts_insights" in tables

    def test_anomaly_flags(self, full_schema):
        result = _prune("Are there any anomalies in the data?", full_schema)
        tables = list(result["tables"].keys())
        assert "alerts_insights" in tables


class TestKPIQueries:
    def test_kpi_dashboard(self, full_schema):
        result = _prune("Show today's KPI dashboard", full_schema)
        tables = list(result["tables"].keys())
        assert "kpi_dashboard" in tables


class TestFallback:
    def test_unknown_query_returns_full_schema(self, full_schema):
        """When no table scores > 0, return full schema unchanged."""
        result = _prune("What is the meaning of life?", full_schema)
        assert len(result["tables"]) == len(full_schema["tables"])

    def test_greeting_returns_full(self, full_schema):
        result = _prune("Hello, how are you?", full_schema)
        assert len(result["tables"]) == len(full_schema["tables"])


class TestSynonyms:
    def test_items_to_product(self, full_schema):
        """'items' should be normalized to 'product'."""
        result = _prune("Top selling items by revenue", full_schema)
        tables = list(result["tables"].keys())
        assert "products_insights" in tables

    def test_branch_to_store(self, full_schema):
        """'branch' should be normalized to 'store'."""
        result = _prune("Revenue by branch", full_schema)
        tables = list(result["tables"].keys())
        assert "stores_insights" in tables or "dim_stores" in tables

    def test_client_to_customer(self, full_schema):
        """'client' should be normalized to 'customer'."""
        result = _prune("New client acquisition", full_schema)
        tables = list(result["tables"].keys())
        assert "customers_insights" in tables

    def test_income_to_revenue(self, full_schema):
        """'income' should be normalized to 'revenue'."""
        result = _prune("Total income by product", full_schema)
        # Should match products_insights (product + revenue/income)
        assert "products_insights" in list(result["tables"].keys())


class TestDimensionAutoInclude:
    def test_products_insight_includes_dim_products(self, full_schema):
        result = _prune("Product performance by revenue", full_schema)
        assert "products_insights" in result["tables"]
        assert "dim_products" in result["tables"]

    def test_stores_insight_includes_dim_stores(self, full_schema):
        result = _prune("Store performance comparison", full_schema)
        assert "stores_insights" in result["tables"]
        assert "dim_stores" in result["tables"]

    def test_customers_insight_includes_dim_customers(self, full_schema):
        result = _prune("Customer acquisition trend", full_schema)
        assert "customers_insights" in result["tables"]
        assert "dim_customers" in result["tables"]

    def test_no_duplicate_dim_tables(self, full_schema):
        """If dim table is already selected, do not duplicate."""
        result = _prune("Customer analysis with customer details", full_schema)
        dim_count = sum(1 for t in result["tables"] if t == "dim_customers")
        assert dim_count <= 1


class TestRelationships:
    def test_only_retained_relationships(self, full_schema):
        result = _prune("What is the total revenue in 2024?", full_schema)
        for table, rels in result.get("relationships", {}).items():
            assert table in result["tables"]
            for r in rels:
                assert r in result["tables"], (
                    f"Relationship {table} -> {r} references removed table"
                )

    def test_no_orphan_relationships(self, full_schema):
        result = _prune("Product performance by revenue", full_schema)
        for table, rels in result.get("relationships", {}).items():
            for r in rels:
                assert r in result["tables"]


class TestSchemaStructure:
    def test_original_not_modified(self, full_schema):
        original_keys = set(full_schema["tables"].keys())
        _prune("What is the total revenue?", full_schema)
        assert set(full_schema["tables"].keys()) == original_keys

    def test_preserves_schema_structure(self, full_schema):
        result = _prune("Show revenue by store", full_schema)
        assert "tables" in result
        assert "relationships" in result
        assert "metadata" in result

    def test_metadata_preserved(self, full_schema):
        result = _prune("Customer analysis", full_schema)
        for table in result["tables"]:
            if table in full_schema.get("metadata", {}):
                assert table in result.get("metadata", {})

    def test_table_columns_preserved(self, full_schema):
        result = _prune("What is the total revenue in 2024?", full_schema)
        if "daily_summary_insights" in result["tables"]:
            cols = result["tables"]["daily_summary_insights"]
            assert "revenue" in cols
            assert "profit" in cols


class TestNormalization:
    def test_case_insensitive(self, full_schema):
        r1 = _prune("REVENUE BY PRODUCT", full_schema)
        r2 = _prune("revenue by product", full_schema)
        assert set(r1["tables"]) == set(r2["tables"])

    def test_punctuation_removed(self, full_schema):
        r1 = _prune("What's the total revenue?", full_schema)
        r2 = _prune("What is the total revenue", full_schema)
        assert set(r1["tables"]) == set(r2["tables"])


class TestThresholdFiltering:
    def test_weak_tables_removed(self, full_schema):
        """Query with strong entity+metric signal should drop weakly-related tables."""
        result = _prune("Show revenue by product category", full_schema)
        tables = list(result["tables"].keys())
        assert "products_insights" in tables
        # "discount" doesn't appear in the question; discounts_insights scores
        # low from just the generic "revenue" overlap.  With threshold >=0.70×max,
        # it should be dropped.
        assert "discounts_insights" not in tables, (
            "discounts_insights should fall below threshold without a discount keyword"
        )

    def test_strongest_table_only(self, full_schema):
        """When one table clearly dominates, only the strong table and its dim survive."""
        result = _prune("Which store had the highest revenue in 2024?", full_schema)
        tables = list(result["tables"].keys())
        assert "stores_insights" in tables
        assert "dim_stores" in tables
        # Without "product" or "customer" in the question, product/customer
        # tables should fall below threshold.
        for weak in ("products_insights", "dim_products", "customers_insights"):
            assert weak not in tables, f"{weak} should be excluded by threshold"

    def test_tied_highest_scores(self, full_schema):
        """Tables sharing the max score must all be kept."""
        # "Daily product rankings" and "daily summary" both match "daily" + "revenue" strongly.
        # Use a query that hits products_insights and stores_insights equally hard.
        result = _prune("Compare product and store performance", full_schema)
        tables = list(result["tables"].keys())
        assert "products_insights" in tables
        assert "stores_insights" in tables

    def test_dimension_auto_include_after_threshold(self, full_schema):
        """Dimension tables must follow their insight table through thresholding."""
        result = _prune("Product performance ranking", full_schema)
        assert "products_insights" in result["tables"]
        assert "dim_products" in result["tables"]

    def test_zero_score_fallback(self, full_schema):
        """When every score is 0, return the full schema unchanged."""
        result = _prune("What is the meaning of life?", full_schema)
        assert len(result["tables"]) == len(full_schema["tables"])

    def test_token_matching_store_not_history(self, full_schema):
        """Token 'store' must NOT match 'history' via substring."""
        result = _prune("store", full_schema)
        # "store" should match dim_stores and stores_insights strongly.
        assert "stores_insights" in result["tables"]
        # daily_summary_insights metadata contains "historical" and "daily",
        # neither of which is token "store" — it should be excluded.
        assert "daily_summary_insights" not in result["tables"], (
            "daily_summary_insights 'historical' should not substring-match 'store'"
        )
