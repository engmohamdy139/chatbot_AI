"""Tests for Business Context Resolver — deterministic, no LLM, no DB."""

from __future__ import annotations

import logging

logging.disable(logging.CRITICAL)

from app.memory.business_context import (
    BusinessContextState,
    BusinessContextResolver,
    business_context_resolver,
    ComparisonResolver,
    TimeResolver,
    MetricResolver,
    EntityResolver,
    ChartResolver,
    FilterResolver,
)


def _state(**kwargs) -> BusinessContextState:
    defaults = dict(session_id="s1", metric="revenue", group_by="month", time_period="2024")
    defaults.update(kwargs)
    return BusinessContextState(**defaults)


# ===================================================================
# ComparisonResolver
# ===================================================================


class TestComparisonResolver:
    RESOLVER = ComparisonResolver()

    def test_compare_with_previous_year(self):
        s = _state(metric="revenue", group_by="month", time_period="2024")
        assert self.RESOLVER.can_resolve("compare with last year", s)
        result = self.RESOLVER.resolve("compare with last year", s)
        assert "revenue" in result
        assert "compare" in result

    def test_compare_with_explicit_year(self):
        s = _state(metric="profit", time_period="2024")
        assert self.RESOLVER.can_resolve("compare with 2023", s)
        result = self.RESOLVER.resolve("compare with 2023", s)
        assert "2023" in result

    def test_compare_against(self):
        s = _state()
        assert self.RESOLVER.can_resolve("compare against last year", s)

    def test_vs_keyword(self):
        s = _state(metric="revenue", time_period="2024")
        assert self.RESOLVER.can_resolve("vs 2023", s)

    def test_versus_keyword(self):
        s = _state(metric="revenue")
        assert self.RESOLVER.can_resolve("versus last year", s)

    def test_no_metric_returns_false(self):
        s = _state(metric=None)
        assert not self.RESOLVER.can_resolve("compare with 2023", s)

    def test_no_compare_keyword_returns_false(self):
        s = _state()
        assert not self.RESOLVER.can_resolve("show revenue", s)

    def test_missing_state_returns_original(self):
        s = _state(metric=None)
        assert not self.RESOLVER.can_resolve("compare with 2023", s)


# ===================================================================
# TimeResolver
# ===================================================================


class TestTimeResolver:
    RESOLVER = TimeResolver()

    def test_only_q1(self):
        s = _state()
        assert self.RESOLVER.can_resolve("only Q1", s)
        result = self.RESOLVER.resolve("only Q1", s)
        assert "Q1" in result

    def test_only_january(self):
        s = _state()
        assert self.RESOLVER.can_resolve("only january", s)
        result = self.RESOLVER.resolve("only january", s)
        assert "Jan" in result

    def test_january_abbreviated(self):
        s = _state()
        assert self.RESOLVER.can_resolve("jan", s)
        result = self.RESOLVER.resolve("jan", s)
        assert "Jan" in result

    def test_quarter_word(self):
        s = _state()
        assert self.RESOLVER.can_resolve("first quarter", s)
        result = self.RESOLVER.resolve("first quarter", s)
        assert "Q1" in result

    def test_metric_group_preserved(self):
        s = _state(metric="profit", group_by="store", time_period="2024")
        result = self.RESOLVER.resolve("only Q3", s)
        assert "profit" in result
        assert "store" in result
        assert "Q3" in result
        assert "2024" in result

    def test_no_metric_returns_false(self):
        s = _state(metric=None)
        assert not self.RESOLVER.can_resolve("only Q1", s)

    def test_no_time_keyword_returns_false(self):
        s = _state()
        assert not self.RESOLVER.can_resolve("show revenue", s)


# ===================================================================
# MetricResolver
# ===================================================================


class TestMetricResolver:
    RESOLVER = MetricResolver()

    def test_use_profit_instead(self):
        s = _state(metric="revenue", group_by="month")
        assert self.RESOLVER.can_resolve("use profit instead", s)
        result = self.RESOLVER.resolve("use profit instead", s)
        assert "profit" in result
        assert "month" in result

    def test_profit_instead(self):
        s = _state(metric="revenue", group_by="month")
        assert self.RESOLVER.can_resolve("profit instead", s)
        result = self.RESOLVER.resolve("profit instead", s)
        assert "profit" in result

    def test_replace_revenue(self):
        s = _state(metric="revenue", group_by="month")
        assert self.RESOLVER.can_resolve("replace revenue with profit", s)
        result = self.RESOLVER.resolve("replace revenue with profit", s)
        assert "profit" in result

    def test_use_sales_instead(self):
        s = _state(metric="profit")
        assert self.RESOLVER.can_resolve("use sales instead", s)
        result = self.RESOLVER.resolve("use sales instead", s)
        assert "revenue" in result

    def test_no_metric_returns_false(self):
        s = _state(metric=None)
        assert not self.RESOLVER.can_resolve("use profit instead", s)

    def test_no_instead_keyword_returns_false(self):
        s = _state()
        assert not self.RESOLVER.can_resolve("show revenue", s)


# ===================================================================
# EntityResolver
# ===================================================================


class TestEntityResolver:
    RESOLVER = EntityResolver()

    def test_same_for_stores(self):
        s = _state(metric="revenue", time_period="2024")
        assert self.RESOLVER.can_resolve("same for stores", s)
        result = self.RESOLVER.resolve("same for stores", s)
        assert "revenue" in result
        assert "store" in result
        assert "2024" in result

    def test_same_for_customers(self):
        s = _state()
        assert self.RESOLVER.can_resolve("same for customers", s)
        result = self.RESOLVER.resolve("same for customers", s)
        assert "customer" in result

    def test_same_for_products(self):
        s = _state()
        assert self.RESOLVER.can_resolve("same for products", s)
        result = self.RESOLVER.resolve("same for products", s)
        assert "product" in result

    def test_same_analysis_for_stores(self):
        s = _state()
        assert self.RESOLVER.can_resolve("same analysis for stores", s)
        result = self.RESOLVER.resolve("same analysis for stores", s)
        assert "store" in result

    def test_entity_with_time(self):
        s = _state(metric="profit", time_period="2023")
        result = self.RESOLVER.resolve("same for stores", s)
        assert "profit" in result
        assert "store" in result
        assert "2023" in result

    def test_no_metric_returns_false(self):
        s = _state(metric=None)
        assert not self.RESOLVER.can_resolve("same for stores", s)

    def test_no_entity_keyword_returns_false(self):
        s = _state()
        assert not self.RESOLVER.can_resolve("show revenue", s)


# ===================================================================
# ChartResolver
# ===================================================================


class TestChartResolver:
    RESOLVER = ChartResolver()

    def test_draw_it(self):
        s = _state()
        assert self.RESOLVER.can_resolve("draw it", s)
        result = self.RESOLVER.resolve("draw it", s)
        assert "chart" in result

    def test_plot_it(self):
        s = _state()
        assert self.RESOLVER.can_resolve("plot it", s)
        result = self.RESOLVER.resolve("plot it", s)
        assert "chart" in result

    def test_show_graph(self):
        s = _state()
        assert self.RESOLVER.can_resolve("show graph", s)

    def test_create_chart(self):
        s = _state()
        assert self.RESOLVER.can_resolve("create chart", s)

    def test_make_a_chart(self):
        s = _state()
        assert self.RESOLVER.can_resolve("make a chart", s)

    def test_with_group_and_time(self):
        s = _state(metric="revenue", group_by="month", time_period="2024")
        result = self.RESOLVER.resolve("draw it", s)
        assert "month" in result
        assert "2024" in result

    def test_no_metric_returns_false(self):
        s = _state(metric=None)
        assert not self.RESOLVER.can_resolve("draw it", s)

    def test_no_chart_keyword_returns_false(self):
        s = _state()
        assert not self.RESOLVER.can_resolve("show revenue", s)


# ===================================================================
# FilterResolver
# ===================================================================


class TestFilterResolver:
    RESOLVER = FilterResolver()

    def test_only_premium_customers(self):
        s = _state(metric="revenue")
        assert self.RESOLVER.can_resolve("only premium customers", s)
        result = self.RESOLVER.resolve("only premium customers", s)
        assert "revenue" in result
        assert "premium customers" in result

    def test_only_online_stores(self):
        s = _state()
        assert self.RESOLVER.can_resolve("only online stores", s)
        result = self.RESOLVER.resolve("only online stores", s)
        assert "online stores" in result

    def test_only_chocolate_products(self):
        s = _state(metric="revenue", group_by="month", time_period="2024")
        result = self.RESOLVER.resolve("only chocolate products", s)
        assert "chocolate" in result
        assert "2024" in result
        assert "month" in result

    def test_no_metric_returns_false(self):
        s = _state(metric=None)
        assert not self.RESOLVER.can_resolve("only premium", s)

    def test_empty_question_returns_false(self):
        s = _state()
        assert not self.RESOLVER.can_resolve("", s)

    def test_no_filter_keyword_returns_false(self):
        s = _state()
        assert not self.RESOLVER.can_resolve("show revenue", s)


# ===================================================================
# BusinessContextResolver (orchestrator)
# ===================================================================


class TestBusinessContextResolver:
    def test_complete_question_unchanged(self):
        s = _state(metric="revenue")
        result = business_context_resolver.resolve("show monthly revenue for 2024", s)
        assert "show monthly revenue for 2024" in result

    def test_compare_with_previous_year(self):
        s = _state(metric="revenue", group_by="month", time_period="2024")
        result = business_context_resolver.resolve("compare with last year", s)
        assert "revenue" in result
        assert "compare" in result

    def test_compare_with_explicit_year(self):
        s = _state(metric="revenue", time_period="2024")
        result = business_context_resolver.resolve("compare with 2023", s)
        assert "2023" in result

    def test_draw_it(self):
        s = _state(metric="revenue", group_by="month", time_period="2024")
        result = business_context_resolver.resolve("draw it", s)
        assert "chart" in result
        assert "month" in result
        assert "2024" in result

    def test_plot_it(self):
        s = _state(metric="revenue")
        result = business_context_resolver.resolve("plot it", s)
        assert "chart" in result

    def test_show_graph(self):
        s = _state(metric="revenue")
        result = business_context_resolver.resolve("show graph", s)
        assert "show" in result.lower()

    def test_use_profit_instead(self):
        s = _state(metric="revenue", group_by="month")
        result = business_context_resolver.resolve("use profit instead", s)
        assert "profit" in result
        assert "month" in result

    def test_only_q1(self):
        s = _state(metric="revenue", time_period="2024")
        result = business_context_resolver.resolve("only Q1", s)
        assert "Q1" in result

    def test_same_for_stores(self):
        s = _state(metric="revenue", time_period="2024")
        result = business_context_resolver.resolve("same for stores", s)
        assert "store" in result

    def test_only_premium_customers(self):
        s = _state(metric="revenue", time_period="2024")
        result = business_context_resolver.resolve("only premium customers", s)
        assert "premium" in result

    def test_unknown_command_returns_original(self):
        s = _state(metric="revenue")
        result = business_context_resolver.resolve("hello", s)
        assert result == "hello"

    def test_empty_question_returns_empty(self):
        s = _state(metric="revenue")
        result = business_context_resolver.resolve("", s)
        assert result == ""

    def test_missing_context_returns_original(self):
        s = _state(metric=None)
        result = business_context_resolver.resolve("compare with 2023", s)
        assert result == "compare with 2023"

    def test_missing_context_for_time(self):
        s = _state(metric=None)
        result = business_context_resolver.resolve("only Q1", s)
        assert result == "only Q1"

    def test_missing_context_for_chart(self):
        s = _state(metric=None)
        result = business_context_resolver.resolve("draw it", s)
        assert result == "draw it"

    def test_missing_context_for_entity(self):
        s = _state(metric=None)
        result = business_context_resolver.resolve("same for stores", s)
        assert result == "same for stores"

    def test_missing_context_for_filter(self):
        s = _state(metric=None)
        result = business_context_resolver.resolve("only premium", s)
        assert result == "only premium"

    def test_resolver_priority_comparison_first(self):
        s = _state(metric="revenue", group_by="month", time_period="2024")
        result = business_context_resolver.resolve("compare with 2023 only Q1", s)
        assert "compare" in result
        assert "Q1" not in result


# ===================================================================
# Logging
# ===================================================================


class TestLogging:
    def test_resolver_logs_match(self, caplog):
        logging.disable(logging.NOTSET)
        caplog.set_level(logging.INFO)
        s = _state(metric="revenue", time_period="2024")
        business_context_resolver.resolve("use profit instead", s)
        assert any("Metric Resolver" in msg for msg in caplog.messages)
        assert any("Business Context Resolver" in msg for msg in caplog.messages)
        assert any("profit" in msg for msg in caplog.messages)
