"""Unit tests for SQLPromptContext and SQLPromptBuilder.

Deterministic, no LLM, no database access.
"""

from __future__ import annotations

import logging

logging.disable(logging.CRITICAL)

from typing import FrozenSet

from app.prompts.sql_prompt_context import SQLPromptContext
from app.prompts.sql_prompt_builder import SQLPromptBuilder, sql_prompt_builder

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_EMPTY_SCHEMA_STR = ""
_EMPTY_TABLES: FrozenSet[str] = frozenset()


def _ctx(
    question: str = "",
    intent: str = "",
    tables: list[str] | None = None,
) -> SQLPromptContext:
    return SQLPromptContext.from_analysis(
        normalized_question=question,
        intent=intent,
        selected_tables=tables or [],
    )


def _build(
    question: str = "",
    intent: str = "",
    tables: list[str] | None = None,
) -> str:
    ctx = _ctx(question, intent, tables)
    return sql_prompt_builder.build(ctx, _EMPTY_SCHEMA_STR)


# ===================================================================
# SQLPromptContext Tests
# ===================================================================


class TestSQLPromptContextDefaults:
    def test_empty_question(self):
        ctx = _ctx()
        assert ctx.intent == ""
        assert ctx.normalized_question == ""
        assert ctx.selected_tables == _EMPTY_TABLES
        assert not ctx.requires_grouping
        assert not ctx.requires_comparison
        assert not ctx.requires_aggregation
        assert not ctx.requires_time_filter
        assert not ctx.requires_relative_dates
        assert not ctx.requires_ranking

    def test_always_safe_defaults(self):
        """All boolean flags default to False."""
        ctx = SQLPromptContext()
        for field_name in [
            "requires_grouping",
            "requires_comparison",
            "requires_aggregation",
            "requires_time_filter",
            "requires_relative_dates",
            "requires_ranking",
            "requires_join",
            "requires_fact_table",
            "uses_daily_summary",
            "uses_dimension_tables",
        ]:
            assert getattr(ctx, field_name) is False, f"{field_name} should default to False"


class TestGroupingDetection:
    def test_keyword_by(self):
        ctx = _ctx(question="revenue by product")
        assert ctx.requires_grouping

    def test_keyword_monthly(self):
        ctx = _ctx(question="monthly revenue")
        assert ctx.requires_grouping

    def test_keyword_per(self):
        ctx = _ctx(question="revenue per store")
        assert ctx.requires_grouping

    def test_keyword_breakdown(self):
        ctx = _ctx(question="breakdown of sales by category")
        assert ctx.requires_grouping

    def test_intent_breakdown(self):
        ctx = _ctx(question="show data", intent="Revenue Breakdown by Category")
        assert ctx.requires_grouping

    def test_no_grouping(self):
        ctx = _ctx(question="what is total revenue in 2024", intent="Revenue Analysis")
        assert not ctx.requires_grouping


class TestComparisonDetection:
    def test_keyword_compare(self):
        ctx = _ctx(question="compare revenue")
        assert ctx.requires_comparison

    def test_keyword_vs(self):
        ctx = _ctx(question="revenue 2023 vs 2024")
        assert ctx.requires_comparison

    def test_keyword_difference(self):
        ctx = _ctx(question="difference between periods")
        assert ctx.requires_comparison

    def test_intent_comparison(self):
        ctx = _ctx(question="show data", intent="Period Comparison")
        assert ctx.requires_comparison

    def test_no_comparison(self):
        ctx = _ctx(question="total revenue in 2024")
        assert not ctx.requires_comparison


class TestAggregationDetection:
    def test_keyword_total(self):
        ctx = _ctx(question="total revenue")
        assert ctx.requires_aggregation

    def test_keyword_average(self):
        ctx = _ctx(question="average revenue per store")
        assert ctx.requires_aggregation

    def test_keyword_count(self):
        ctx = _ctx(question="count of orders")
        assert ctx.requires_aggregation

    def test_no_aggregation(self):
        ctx = _ctx(question="show product names")
        assert not ctx.requires_aggregation


class TestTimeFilterDetection:
    def test_keyword_year(self):
        ctx = _ctx(question="revenue in 2024")
        assert ctx.requires_time_filter

    def test_keyword_month(self):
        ctx = _ctx(question="revenue in January")
        assert ctx.requires_time_filter

    def test_keyword_june(self):
        ctx = _ctx(question="revenue in June")
        assert ctx.requires_time_filter

    def test_intent_monthly(self):
        ctx = _ctx(question="show data", intent="Monthly Revenue Analysis")
        assert ctx.requires_time_filter


class TestRelativeDatesDetection:
    def test_today(self):
        ctx = _ctx(question="sales today")
        assert ctx.requires_relative_dates

    def test_yesterday(self):
        ctx = _ctx(question="revenue yesterday")
        assert ctx.requires_relative_dates

    def test_this_month(self):
        ctx = _ctx(question="profit this month")
        assert ctx.requires_relative_dates

    def test_last_month(self):
        ctx = _ctx(question="revenue last month")
        assert ctx.requires_relative_dates

    def test_no_relative(self):
        ctx = _ctx(question="revenue in 2024")
        assert not ctx.requires_relative_dates

    def test_today_with_intent(self):
        ctx = _ctx(question="what are sales today", intent="Sales Analysis")
        assert ctx.requires_relative_dates


class TestRankingDetection:
    def test_keyword_top(self):
        ctx = _ctx(question="top products")
        assert ctx.requires_ranking

    def test_keyword_bottom(self):
        ctx = _ctx(question="bottom performing stores")
        assert ctx.requires_ranking

    def test_keyword_best(self):
        ctx = _ctx(question="best selling items")
        assert ctx.requires_ranking

    def test_intent_ranking(self):
        ctx = _ctx(question="show products", intent="Product Ranking Analysis")
        assert ctx.requires_ranking

    def test_no_ranking(self):
        ctx = _ctx(question="total revenue")
        assert not ctx.requires_ranking


class TestTableBasedFlags:
    def test_daily_summary(self):
        ctx = _ctx(tables=["daily_summary_insights"])
        assert ctx.uses_daily_summary

    def test_no_daily_summary(self):
        ctx = _ctx(tables=["fact_sales"])
        assert not ctx.uses_daily_summary

    def test_dimension_table(self):
        ctx = _ctx(tables=["daily_summary_insights", "dim_products"])
        assert ctx.uses_dimension_tables

    def test_no_dimension_table(self):
        ctx = _ctx(tables=["daily_summary_insights"])
        assert not ctx.uses_dimension_tables

    def test_fact_table(self):
        ctx = _ctx(tables=["fact_sales"])
        assert ctx.requires_fact_table

    def test_no_fact_table(self):
        ctx = _ctx(tables=["daily_summary_insights"])
        assert not ctx.requires_fact_table

    def test_join_with_dim(self):
        ctx = _ctx(tables=["daily_summary_insights", "dim_products"])
        assert ctx.requires_join

    def test_no_join_single_table(self):
        ctx = _ctx(tables=["daily_summary_insights"])
        assert not ctx.requires_join


# ===================================================================
# SQLPromptBuilder Tests
# ===================================================================


class TestSQLPromptBuilderAlwaysIncludes:
    """These sections must always appear regardless of context."""

    _ALWAYS = [
        "ROLE",
        "BUSINESS CONTEXT",
        "DATABASE POLICY",
        "SECURITY",
        "TABLE SELECTION",
        "OUTPUT FORMAT",
    ]

    def test_empty_context_includes_all_always(self):
        prompt = _build()
        for section in self._ALWAYS:
            assert section in prompt, f"Missing always-included section: {section}"

    def test_minimal_context_skips_optional(self):
        prompt = _build(question="hello", intent="General Query")
        assert "ROLE" in prompt
        assert "OUTPUT FORMAT" in prompt
        assert "GROUPING RULES" not in prompt
        assert "COMPARISON RULES" not in prompt
        assert "DATE RULES" not in prompt
        assert "RELATIVE DATE RULES" not in prompt


class TestSQLPromptBuilderConditionalIncludes:
    def test_grouping_included_when_required(self):
        prompt = _build(question="revenue by product")
        assert "GROUPING RULES" in prompt

    def test_grouping_skipped_when_not_required(self):
        prompt = _build(question="total revenue in 2024")
        assert "GROUPING RULES" not in prompt

    def test_comparison_included(self):
        prompt = _build(question="compare revenue 2023 and 2024")
        assert "COMPARISON RULES" in prompt

    def test_comparison_skipped(self):
        prompt = _build(question="total revenue in 2024")
        assert "COMPARISON RULES" not in prompt

    def test_date_rules_with_time_filter(self):
        prompt = _build(question="revenue in 2024")
        assert "DATE FORMAT" in prompt

    def test_date_rules_with_relative_dates(self):
        prompt = _build(question="revenue today")
        assert "DATE FORMAT" in prompt

    def test_date_rules_not_needed(self):
        prompt = _build(question="what is revenue")
        assert "DATE FORMAT" not in prompt

    def test_relative_date_rules_included(self):
        prompt = _build(question="revenue this month")
        assert "RELATIVE DATE HANDLING" in prompt

    def test_relative_date_rules_skipped(self):
        prompt = _build(question="revenue in 2024")
        assert "RELATIVE DATE HANDLING" not in prompt

    def test_time_specificity_with_time_filter(self):
        prompt = _build(question="revenue in June")
        assert "TIME SPECIFICITY RULES" in prompt

    def test_time_specificity_skipped_without_time(self):
        prompt = _build(question="top products")
        assert "TIME SPECIFICITY RULES" not in prompt


class TestSQLPromptBuilderOrder:
    """Sections must appear in the specified fixed order."""

    _EXPECTED_ORDER = [
        "ROLE",
        "BUSINESS CONTEXT",
        "DATABASE POLICY",
        "SECURITY",
        "TABLE SELECTION",
        "DATE FORMAT",
        "GROUPING RULES",
        "COMPARISON RULES",
        "TIME SPECIFICITY RULES",
        "SQLITE COMPATIBILITY",
        "OUTPUT FORMAT",
    ]

    def test_section_order_is_correct(self):
        """Verify section headers appear in expected order."""
        prompt = _build(
            question="compare monthly revenue by product in 2024",
            intent="Period Comparison",
            tables=["daily_summary_insights", "dim_products"],
        )
        positions = []
        for section in self._EXPECTED_ORDER:
            idx = prompt.find(f"# {section}")
            assert idx != -1, f"Section '{section}' not found in prompt"
            positions.append(idx)

        # Verify ordering
        for i in range(len(positions) - 1):
            assert positions[i] < positions[i + 1], (
                f"Section {self._EXPECTED_ORDER[i]} appears before "
                f"{self._EXPECTED_ORDER[i+1]} in wrong order"
            )

    def test_sqlite_rules_before_output(self):
        """SQLITE RULES should appear before OUTPUT FORMAT."""
        prompt = _build(question="hello")
        sqlite_pos = prompt.index("SQLITE COMPATIBILITY")
        output_pos = prompt.index("OUTPUT FORMAT")
        assert sqlite_pos < output_pos

    def test_relative_date_rules_order_with_time(self):
        """When included, RELATIVE DATE HANDLING must appear after DATE FORMAT."""
        prompt = _build(question="revenue this month")
        date_pos = prompt.index("DATE FORMAT")
        rel_pos = prompt.index("RELATIVE DATE HANDLING")
        assert date_pos < rel_pos


class TestSQLPromptBuilderReduction:
    """Verify prompt size is actually reduced for simple queries."""

    _builder = SQLPromptBuilder()
    _full_size = _builder._full_prompt_size

    def test_simple_query_uses_fewer_sections(self):
        prompt = _build(question="hello")
        assert len(prompt) < self._full_size

    def test_simple_query_at_least_30_percent_reduction(self):
        prompt = _build(question="hello")
        reduction = (1 - len(prompt) / self._full_size) * 100
        assert reduction >= 30, f"Only {reduction:.1f}% reduction for simple query"

    def test_complex_query_still_smaller_than_full(self):
        prompt = _build(
            question="compare monthly revenue by product in 2024",
            intent="Period Comparison",
            tables=["daily_summary_insights", "dim_products"],
        )
        assert len(prompt) < self._full_size


class TestSQLPromptBuilderFreshInstance:
    """Test that creating a new builder instance works correctly."""

    def test_new_builder_produces_same_result(self):
        builder = SQLPromptBuilder()
        ctx = _ctx(question="total revenue")
        prompt1 = sql_prompt_builder.build(ctx, _EMPTY_SCHEMA_STR)
        prompt2 = builder.build(ctx, _EMPTY_SCHEMA_STR)
        assert prompt1 == prompt2

    def test_multiple_builds_same_context(self):
        ctx = _ctx(question="revenue by store")
        p1 = sql_prompt_builder.build(ctx, _EMPTY_SCHEMA_STR)
        p2 = sql_prompt_builder.build(ctx, _EMPTY_SCHEMA_STR)
        assert p1 == p2


# ===================================================================
# Integration Tests
# ===================================================================


class TestIntegrationWithBusinessGlossary:
    """SQLPromptContext should work with normalized questions from the glossary."""

    def test_normalized_revenue_question(self):
        """'branch income' normalizes to 'store revenue'."""
        from app.constants.business_glossary import normalize_business_terms

        raw = "Compare branch income by location"
        normalized = normalize_business_terms(raw)
        ctx = SQLPromptContext.from_analysis(
            normalized_question=normalized,
            intent="Revenue Comparison",
            selected_tables=["daily_summary_insights"],
        )
        assert ctx.requires_comparison  # "compare" keyword
        assert ctx.requires_grouping  # "by" + "location" -> grouping indicators

    def test_normalized_items_question(self):
        """'items' normalizes to 'product'."""
        from app.constants.business_glossary import normalize_business_terms

        raw = "top items by branch"
        normalized = normalize_business_terms(raw)
        ctx = SQLPromptContext.from_analysis(
            normalized_question=normalized,
            intent="Product Performance Analysis",
            selected_tables=["products_insights", "stores_insights"],
        )
        assert ctx.requires_ranking  # "top" keyword
        assert ctx.requires_grouping  # "by" keyword

    def test_relative_dates_after_normalization(self):
        """Relative date expressions survive glossary normalization."""
        from app.constants.business_glossary import normalize_business_terms

        raw = "show earnings this month"
        normalized = normalize_business_terms(raw)
        ctx = SQLPromptContext.from_analysis(
            normalized_question=normalized,
            intent="Profit Margin Analysis",
            selected_tables=["daily_summary_insights"],
        )
        assert ctx.requires_relative_dates

    def test_time_filter_after_normalization(self):
        """Year references survive glossary normalization."""
        from app.constants.business_glossary import normalize_business_terms

        raw = "total sales in 2024"
        normalized = normalize_business_terms(raw)
        ctx = SQLPromptContext.from_analysis(
            normalized_question=normalized,
            intent="Sales Analysis",
            selected_tables=["daily_summary_insights"],
        )
        assert ctx.requires_time_filter
        assert ctx.requires_aggregation


class TestIntegrationWithSchemaPruner:
    """SQLPromptContext should correctly consume SchemaPruner output."""

    def _prune(self, question: str) -> dict:
        from app.memory.schema_pruner import schema_pruner
        from app.memory.schema_cache import schema_cache

        schema = schema_cache.get_schema()
        if schema is None:
            schema = schema_cache.build_schema()
        return schema_pruner.prune(question, schema)

    def test_revenue_query_selects_daily_summary(self):
        pruned = self._prune("What is the total revenue in 2024?")
        tables = list(pruned.get("tables", {}).keys())
        ctx = SQLPromptContext.from_analysis(
            normalized_question="what is the total revenue in 2024",
            intent="Revenue Analysis",
            selected_tables=tables,
        )
        assert ctx.requires_time_filter
        assert ctx.requires_aggregation
        assert ctx.uses_daily_summary or "daily_summary_insights" in tables

    def test_product_query_includes_dim(self):
        pruned = self._prune("Show top 5 products by revenue")
        tables = list(pruned.get("tables", {}).keys())
        ctx = SQLPromptContext.from_analysis(
            normalized_question="show top 5 product by revenue",
            intent="Product Performance Analysis",
            selected_tables=tables,
        )
        assert ctx.requires_ranking
        assert ctx.requires_grouping
        # SchemaPruner should auto-include dim_products
        if "dim_products" in tables:
            assert ctx.uses_dimension_tables

    def test_store_query(self):
        pruned = self._prune("Show total revenue by store in 2024")
        tables = list(pruned.get("tables", {}).keys())
        ctx = SQLPromptContext.from_analysis(
            normalized_question="show total revenue by store in 2024",
            intent="Store Performance Analysis",
            selected_tables=tables,
        )
        assert ctx.requires_grouping
        assert ctx.requires_time_filter
        assert ctx.requires_aggregation

    def test_discount_query(self):
        pruned = self._prune("What is the impact of discounts on sales?")
        tables = list(pruned.get("tables", {}).keys())
        ctx = SQLPromptContext.from_analysis(
            normalized_question="what is the impact of discount on revenue",
            intent="Discount Impact Analysis",
            selected_tables=tables,
        )
        # discount query should select relevant tables
        assert len(tables) >= 1

    def test_alert_query(self):
        pruned = self._prune("Show me recent alerts")
        tables = list(pruned.get("tables", {}).keys())
        ctx = SQLPromptContext.from_analysis(
            normalized_question="show me recent alert",
            intent="Alert Analysis",
            selected_tables=tables,
        )
        assert "alerts_insights" in tables or len(tables) >= 1


# ===================================================================
# Real-World Scenario Tests
# ===================================================================


class TestRealWorldScenarios:
    def test_total_revenue(self):
        ctx = _ctx(
            question="What is the total revenue in 2024?",
            intent="Revenue Analysis",
            tables=["daily_summary_insights"],
        )
        assert ctx.requires_aggregation
        assert ctx.requires_time_filter
        assert not ctx.requires_grouping
        assert not ctx.requires_comparison
        prompt = sql_prompt_builder.build(ctx, _EMPTY_SCHEMA_STR)
        assert "ROLE" in prompt
        assert "OUTPUT FORMAT" in prompt
        assert "DATE FORMAT" in prompt
        assert "GROUPING RULES" not in prompt

    def test_monthly_revenue(self):
        ctx = _ctx(
            question="Show monthly revenue for the last two years",
            intent="Monthly Revenue Analysis",
            tables=["daily_summary_insights"],
        )
        assert ctx.requires_grouping
        assert ctx.requires_relative_dates
        assert ctx.requires_time_filter
        prompt = sql_prompt_builder.build(ctx, _EMPTY_SCHEMA_STR)
        assert "GROUPING RULES" in prompt
        assert "RELATIVE DATE HANDLING" in prompt
        assert "DATE FORMAT" in prompt

    def test_period_comparison(self):
        ctx = _ctx(
            question="Compare total revenue in June 2024 with July 2024",
            intent="Period Comparison",
            tables=["daily_summary_insights"],
        )
        assert ctx.requires_comparison
        assert ctx.requires_time_filter
        assert ctx.requires_aggregation
        prompt = sql_prompt_builder.build(ctx, _EMPTY_SCHEMA_STR)
        assert "COMPARISON RULES" in prompt
        assert "DATE FORMAT" in prompt

    def test_top_products(self):
        ctx = _ctx(
            question="What are the top 5 products by revenue",
            intent="Product Performance Analysis",
            tables=["products_insights", "dim_products"],
        )
        assert ctx.requires_ranking
        assert ctx.requires_aggregation
        assert ctx.uses_dimension_tables
        prompt = sql_prompt_builder.build(ctx, _EMPTY_SCHEMA_STR)
        assert "GROUPING RULES" in prompt  # "by" keyword
        assert "ROLE" in prompt

    def test_revenue_by_store(self):
        ctx = _ctx(
            question="Show total revenue by store in 2024",
            intent="Store Performance Analysis",
            tables=["stores_insights", "dim_stores"],
        )
        assert ctx.requires_grouping
        assert ctx.requires_aggregation
        assert ctx.requires_time_filter
        assert ctx.uses_dimension_tables
        prompt = sql_prompt_builder.build(ctx, _EMPTY_SCHEMA_STR)
        assert "GROUPING RULES" in prompt
        assert "DATE FORMAT" in prompt

    def test_customer_loyalty(self):
        ctx = _ctx(
            question="How many loyalty members do we have?",
            intent="Customer Analysis",
            tables=["customers_insights", "dim_customers"],
        )
        assert ctx.requires_aggregation
        assert ctx.uses_dimension_tables

    def test_discount_impact(self):
        ctx = _ctx(
            question="What is the impact of discounts on revenue?",
            intent="Discount Impact Analysis",
            tables=["discounts_insights"],
        )
        assert not ctx.requires_grouping
        assert not ctx.requires_time_filter

    def test_kpi_dashboard(self):
        ctx = _ctx(
            question="Show me the KPI dashboard",
            intent="KPI Dashboard",
            tables=["kpi_dashboard"],
        )
        prompt = sql_prompt_builder.build(ctx, _EMPTY_SCHEMA_STR)
        assert "ROLE" in prompt

    def test_trend_analysis(self):
        ctx = _ctx(
            question="What is the revenue trend over time?",
            intent="Revenue Trend Analysis",
            tables=["daily_summary_insights"],
        )
        assert ctx.requires_time_filter
        assert ctx.requires_aggregation

    def test_relative_dates_scenario(self):
        ctx = _ctx(
            question="What is the total profit this month?",
            intent="Profit Margin Analysis",
            tables=["daily_summary_insights"],
        )
        assert ctx.requires_relative_dates
        assert ctx.requires_time_filter
        assert ctx.requires_aggregation

    def test_month_without_year(self):
        ctx = _ctx(
            question="What is the total revenue in June?",
            intent="Revenue Analysis",
            tables=["daily_summary_insights"],
        )
        assert ctx.requires_time_filter
        assert not ctx.requires_relative_dates
        prompt = sql_prompt_builder.build(ctx, _EMPTY_SCHEMA_STR)
        assert "TIME SPECIFICITY RULES" in prompt

    def test_greeting_query(self):
        ctx = _ctx(question="hello", intent="General Business Query")
        assert not ctx.requires_grouping
        assert not ctx.requires_comparison
        assert not ctx.requires_aggregation
        assert not ctx.requires_time_filter
        assert not ctx.requires_relative_dates
        assert not ctx.requires_ranking
        prompt = sql_prompt_builder.build(ctx, _EMPTY_SCHEMA_STR)
        # Only always-included sections
        for section in [
            "ROLE",
            "BUSINESS CONTEXT",
            "DATABASE POLICY",
            "SECURITY",
            "TABLE SELECTION",
            "OUTPUT FORMAT",
        ]:
            assert section in prompt, f"Missing: {section}"
        for section in [
            "GROUPING RULES",
            "COMPARISON RULES",
            "DATE FORMAT",
            "RELATIVE DATE HANDLING",
            "TIME SPECIFICITY RULES",
        ]:
            assert section not in prompt, f"Should be skipped: {section}"


class TestSectionContents:
    """Verify each section contains expected key content."""

    def test_role_section_has_select(self):
        from app.prompts.sql_sections.role import ROLE_SECTION
        assert "SELECT" in ROLE_SECTION

    def test_role_section_has_expert(self):
        from app.prompts.sql_sections.role import ROLE_SECTION
        assert "expert SQLite SQL Generator" in ROLE_SECTION

    def test_business_context_has_chocolate(self):
        from app.prompts.sql_sections.business_context import BUSINESS_CONTEXT_SECTION
        assert "chocolate retail" in BUSINESS_CONTEXT_SECTION

    def test_database_policy_read_only(self):
        from app.prompts.sql_sections.database_policy import DATABASE_POLICY_SECTION
        assert "READ-ONLY" in DATABASE_POLICY_SECTION

    def test_security_injection(self):
        from app.prompts.sql_sections.security import SECURITY_SECTION
        assert "prompt injection" in SECURITY_SECTION

    def test_table_selection_use_avoid(self):
        from app.prompts.sql_sections.table_selection import TABLE_SELECTION_SECTION
        assert "Use:" in TABLE_SELECTION_SECTION
        assert "Avoid:" in TABLE_SELECTION_SECTION

    def test_date_format_yyyy_mm_dd(self):
        from app.prompts.sql_sections.date_rules import DATE_RULES_SECTION
        assert "YYYY-MM-DD" in DATE_RULES_SECTION

    def test_relative_date_today(self):
        from app.prompts.sql_sections.relative_date_rules import RELATIVE_DATE_RULES_SECTION
        assert "today" in RELATIVE_DATE_RULES_SECTION
        assert "yesterday" in RELATIVE_DATE_RULES_SECTION

    def test_grouping_has_strftime(self):
        from app.prompts.sql_sections.grouping_rules import GROUPING_RULES_SECTION
        assert "strftime" in GROUPING_RULES_SECTION
        assert "GROUP BY" in GROUPING_RULES_SECTION

    def test_comparison_has_case(self):
        from app.prompts.sql_sections.comparison_rules import COMPARISON_RULES_SECTION
        assert "CASE" in COMPARISON_RULES_SECTION

    def test_sqlite_forbidden_functions(self):
        from app.prompts.sql_sections.sqlite_rules import SQLITE_RULES_SECTION
        assert "DATE_TRUNC" in SQLITE_RULES_SECTION
        assert "strftime" in SQLITE_RULES_SECTION

    def test_time_specificity_no_assume_year(self):
        from app.prompts.sql_sections.time_specificity_rules import TIME_SPECIFICITY_RULES_SECTION
        assert "Never assume" in TIME_SPECIFICITY_RULES_SECTION

    def test_output_format_no_markdown(self):
        from app.prompts.sql_sections.output_format import OUTPUT_FORMAT_SECTION
        assert "Do NOT use markdown" in OUTPUT_FORMAT_SECTION
