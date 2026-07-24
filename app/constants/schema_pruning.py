"""
Schema Pruning Configuration

All business knowledge for the deterministic schema pruner.
No hardcoded values inside schema_pruner.py — import from here.
"""

from app.constants.business_glossary import BUSINESS_GLOSSARY

# Synonyms derived from the shared Business Glossary (single source of truth)
SYNONYMS: dict[str, str] = {}
for canonical, synonyms in BUSINESS_GLOSSARY.items():
    for synonym in synonyms:
        if synonym not in SYNONYMS:
            SYNONYMS[synonym] = canonical

KEYWORD_WEIGHTS: dict[str, int] = {
    "entity": 4,
    "grouping": 3,
    "metric": 2,
    "time": 1,
    "avoid_penalty": -3,
}

ENTITY_KEYWORDS: set[str] = {
    "product", "products", "sku", "skus",
    "store", "stores", "branch", "branches", "shop", "shops", "location", "locations", "outlet", "outlets",
    "customer", "customers", "client", "clients", "buyer", "buyers",
    "discount", "discounts", "promotion", "promotions", "coupon", "coupons", "offer", "offers",
    "alert", "alerts", "anomaly", "anomalies", "flag", "flags", "warning", "warnings",
    "category", "categories",
    "brand", "brands",
    "region", "regions",
    "city", "cities",
    "kpi", "kpis",
    "dashboard",
}

GROUPING_KEYWORDS: set[str] = {
    "by", "per", "group", "grouped", "breakdown",
    "monthly", "weekly", "daily", "yearly", "quarterly",
    "month", "week", "day", "year", "quarter",
    "category", "categories",
    "segment", "segments",
    "over", "trend",
    "each", "every",
    "distribution", "split",
    "comparison", "compare", "comparative",
    "ranking", "rank", "ranked",
    "top", "bottom", "best", "worst",
    "list", "show",
}

METRIC_KEYWORDS: set[str] = {
    "revenue", "sales", "income", "turnover",
    "profit", "profits", "earnings", "margin", "profitability",
    "cost", "costs", "expense", "expenses",
    "count", "counts", "number",
    "quantity", "quantities", "qty", "units", "unit",
    "amount", "amounts", "total", "totals", "sum",
    "average", "avg", "mean",
    "rate", "rates",
    "growth", "growth rate",
    "percentage", "percent", "%",
    "value", "values",
    "price", "prices", "pricing",
    "spend", "spending",
    "order", "orders",
    "transaction", "transactions",
    "performance", "performing",
    "metric", "metrics",
    "kpi", "kpis",
    "impact", "effect",
    "analysis", "analytics",
    "insight", "insights",
}

TIME_KEYWORDS: set[str] = {
    "today", "yesterday",
    "daily", "day",
    "weekly", "week", "weeks",
    "monthly", "month", "months",
    "quarterly", "quarter", "quarters",
    "yearly", "annual", "annually", "year", "years",
    "current", "previous", "last", "past",
    "this", "next", "upcoming",
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "oct", "nov", "dec",
    "q1", "q2", "q3", "q4",
    "2020", "2021", "2022", "2023", "2024", "2025",
    "time", "period", "range", "duration",
    "trend", "trends", "historical", "history",
    "ytd", "mtd", "wtd",
    "since", "from", "until", "during",
    "comparison", "compare", "vs", "versus",
    "over", "between",
}

# Dimension tables to auto-include when their insight table is selected
INSIGHT_TO_DIM: dict[str, str] = {
    "products_insights": "dim_products",
    "stores_insights": "dim_stores",
    "customers_insights": "dim_customers",
}
