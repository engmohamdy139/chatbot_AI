"""Unit tests for VisualizationPolicy — deterministic, no LLM, no DB."""

from __future__ import annotations

import logging

logging.disable(logging.CRITICAL)

import pandas as pd
import pytest

from app.planning.visualization_policy import (
    VisualizationPolicy,
    visualization_policy,
    _detect_categorical_column,
    _looks_like_time_column,
)


def _df(rows: list[dict] | None = None, columns: list[str] | None = None) -> pd.DataFrame:
    if rows is not None:
        return pd.DataFrame(rows)
    if columns is not None:
        return pd.DataFrame({c: [] for c in columns})
    return pd.DataFrame()


def decision(policy: VisualizationPolicy, question: str, df: pd.DataFrame, chart_type: str = "bar") -> tuple[bool, str]:
    return policy.should_generate_chart(question, df, chart_type)


# ===================================================================
# Explicit user intent
# ===================================================================


class TestExplicitChartIntent:
    POLICY = VisualizationPolicy()

    def test_chart_keyword(self):
        df = _df([{"product": "A", "revenue": 100}])
        ok, _ = decision(self.POLICY, "Show me a chart of revenue", df)
        assert ok

    def test_graph_keyword(self):
        df = _df([{"product": "A", "revenue": 100}])
        ok, _ = decision(self.POLICY, "Show revenue graph", df)
        assert ok

    def test_visualize_keyword(self):
        df = _df([{"product": "A", "revenue": 100}])
        ok, _ = decision(self.POLICY, "Visualize revenue by product", df)
        assert ok

    def test_dashboard_keyword(self):
        df = _df([{"product": "A", "revenue": 100}])
        ok, _ = decision(self.POLICY, "Show me the dashboard", df)
        assert ok

    def test_line_chart_keyword(self):
        df = _df([{"month": "Jan", "revenue": 100}])
        ok, _ = decision(self.POLICY, "Create line chart of revenue", df)
        assert ok

    def test_bar_chart_keyword(self):
        df = _df([{"product": "A", "revenue": 100}])
        ok, _ = decision(self.POLICY, "Show bar chart of revenue", df)
        assert ok

    def test_pie_chart_keyword(self):
        df = _df([{"product": "A", "revenue": 100}])
        ok, _ = decision(self.POLICY, "Show pie chart", df)
        assert ok

    def test_scatter_plot_keyword(self):
        df = _df([{"x": 1, "y": 2}])
        ok, _ = decision(self.POLICY, "Show scatter plot", df)
        assert ok

    def test_explicit_overrides_empty_data(self):
        """Even empty data should be overridden by explicit intent."""
        df = _df()
        ok, _ = decision(self.POLICY, "Show me a chart", df)
        assert ok


# ===================================================================
# Empty/trivial data rejection
# ===================================================================


class TestEmptyOrTrivialData:
    POLICY = VisualizationPolicy()

    def test_empty_dataframe_rejected(self):
        df = _df()
        ok, reason = decision(self.POLICY, "revenue", df)
        assert not ok
        assert "empty" in reason.lower()

    def test_one_row_rejected(self):
        df = _df([{"product": "A", "revenue": 100}])
        ok, reason = decision(self.POLICY, "revenue", df)
        assert not ok
        assert "one row" in reason.lower()

    def test_one_column_rejected(self):
        df = _df(rows=[{"revenue": 100}, {"revenue": 200}])
        ok, reason = decision(self.POLICY, "revenue", df)
        assert not ok
        assert "one column" in reason.lower()

    def test_no_numeric_column_rejected(self):
        df = _df([{"product": "A", "category": "X"}, {"product": "B", "category": "Y"}])
        ok, reason = decision(self.POLICY, "products", df)
        assert not ok
        assert "no numeric" in reason.lower()


# ===================================================================
# Line chart rules
# ===================================================================


class TestLineChart:
    POLICY = VisualizationPolicy()

    def test_line_always_true(self):
        df = _df([{"month": "Jan", "revenue": 100}])
        ok, _ = decision(self.POLICY, "monthly revenue", df, "line")
        assert ok

    def test_line_single_row(self):
        """Line charts are useful even with 1 data point."""
        df = _df([{"date": "2024-01-01", "revenue": 100}])
        ok, _ = decision(self.POLICY, "revenue today", df, "line")
        assert ok

    def test_line_large_dataset(self):
        df = _df([{"date": f"2024-01-{d:02d}", "revenue": d * 10} for d in range(1, 366)])
        ok, _ = decision(self.POLICY, "daily revenue 2024", df, "line")
        assert ok


# ===================================================================
# Bar chart rules
# ===================================================================


class TestBarChart:
    POLICY = VisualizationPolicy()

    def test_bar_within_limit(self):
        df = _df([{"product": f"P{i}", "revenue": i * 10} for i in range(20)])
        ok, reason = decision(self.POLICY, "revenue by product", df, "bar")
        assert ok
        assert "categories" in reason.lower()

    def test_bar_exceeds_limit(self):
        df = _df([{"product": f"P{i}", "revenue": i * 10} for i in range(150)])
        ok, reason = decision(self.POLICY, "revenue by product", df, "bar")
        assert not ok
        assert "too many" in reason.lower()

    def test_bar_at_exact_limit(self):
        df = _df([{"product": f"P{i}", "revenue": i * 10} for i in range(100)])
        ok, _ = decision(self.POLICY, "revenue by product", df, "bar")
        assert ok


# ===================================================================
# Pie chart rules
# ===================================================================


class TestPieChart:
    POLICY = VisualizationPolicy()

    def test_pie_within_limit(self):
        df = _df([{"product": f"P{i}", "revenue": i * 10} for i in range(5)])
        ok, _ = decision(self.POLICY, "revenue distribution", df, "pie")
        assert ok

    def test_pie_exceeds_limit(self):
        df = _df([{"product": f"P{i}", "revenue": i * 10} for i in range(10)])
        ok, reason = decision(self.POLICY, "revenue distribution", df, "pie")
        assert not ok
        assert "too many" in reason.lower()


# ===================================================================
# Scatter chart rules
# ===================================================================


class TestScatterChart:
    POLICY = VisualizationPolicy()

    def test_scatter_always_true(self):
        df = _df([{"x": i, "y": i * 2} for i in range(10)])
        ok, _ = decision(self.POLICY, "scatter of revenue vs cost", df, "scatter")
        assert ok

    def test_scatter_two_rows(self):
        df = _df([{"x": 1, "y": 2}, {"x": 3, "y": 4}])
        ok, _ = decision(self.POLICY, "scatter plot", df, "scatter")
        assert ok


# ===================================================================
# Auto decision
# ===================================================================


class TestAutoDecision:
    POLICY = VisualizationPolicy()

    def test_auto_with_date_column(self):
        df = _df([{"date": "2024-01-01", "revenue": 100}, {"date": "2024-01-02", "revenue": 200}])
        ok, _ = decision(self.POLICY, "revenue trend", df, "auto")
        assert ok

    def test_auto_without_date(self):
        df = _df([{"product": "A", "revenue": 100}, {"product": "B", "revenue": 200}])
        ok, _ = decision(self.POLICY, "revenue by product", df, "auto")
        assert ok


# ===================================================================
# Monthly / Quarterly revenue (real-world scenarios)
# ===================================================================


class TestMonthlyQuarterlyRevenue:
    POLICY = VisualizationPolicy()

    def test_monthly_revenue_line(self):
        df = _df([{"month": "2024-01", "revenue": 1000}, {"month": "2024-02", "revenue": 1200}])
        ok, _ = decision(self.POLICY, "monthly revenue", df, "line")
        assert ok

    def test_quarterly_revenue_line(self):
        df = _df([{"quarter": "Q1", "revenue": 5000}, {"quarter": "Q2", "revenue": 6000}])
        ok, _ = decision(self.POLICY, "quarterly revenue", df, "line")
        assert ok

    def test_daily_revenue_large_line(self):
        df = _df([{"day": f"2024-01-{d:02d}", "revenue": 100 * d} for d in range(1, 32)])
        ok, _ = decision(self.POLICY, "daily revenue", df, "line")
        assert ok


# ===================================================================
# Store / Customer / Product performance
# ===================================================================


class TestPerformanceQueries:
    POLICY = VisualizationPolicy()

    def test_store_performance_bar(self):
        df = _df([{"store": f"Store {i}", "revenue": i * 1000} for i in range(10)])
        ok, _ = decision(self.POLICY, "store performance", df, "bar")
        assert ok

    def test_customer_performance_bar(self):
        df = _df([{"customer": f"Cust {i}", "spend": i * 100} for i in range(5)])
        ok, _ = decision(self.POLICY, "customer spend", df, "bar")
        assert ok

    def test_product_revenue_20_categories_bar(self):
        df = _df([{"product": f"P{i}", "revenue": i * 100} for i in range(20)])
        ok, _ = decision(self.POLICY, "product revenue", df, "bar")
        assert ok

    def test_product_revenue_150_categories_bar_rejected(self):
        df = _df([{"product": f"P{i}", "revenue": i * 100} for i in range(150)])
        ok, _ = decision(self.POLICY, "product revenue", df, "bar")
        assert not ok


# ===================================================================
# Single KPI
# ===================================================================


class TestSingleKPI:
    POLICY = VisualizationPolicy()

    def test_single_kpi_rejected(self):
        """A single numeric value should not be charted."""
        df = _df([{"total_revenue": 5000000}])
        ok, _ = decision(self.POLICY, "total revenue 2024", df)
        assert not ok


# ===================================================================
# Logging
# ===================================================================


class TestLogging:
    POLICY = VisualizationPolicy()

    def test_format_log_contains_decision(self, caplog):
        logging.disable(logging.NOTSET)
        caplog.set_level(logging.INFO)
        df = _df([{"date": "2024-01-01", "revenue": 100}, {"date": "2024-01-02", "revenue": 200}])
        ok, reason = decision(self.POLICY, "daily revenue", df, "line")
        assert ok
        # The log should contain key fields
        assert any("Visualization Policy" in msg for msg in caplog.messages)
        assert any("Decision: True" in msg for msg in caplog.messages)


# ===================================================================
# Helpers
# ===================================================================


class TestHelpers:
    def test_detect_categorical_column(self):
        df = _df([{"product": "A", "revenue": 100}, {"product": "B", "revenue": 200}])
        assert _detect_categorical_column(df) == "product"

    def test_detect_categorical_skips_id(self):
        df = _df([{"product_id": "A", "revenue": 100}])
        assert _detect_categorical_column(df) is None

    def test_detect_categorical_none_for_all_numeric(self):
        df = _df([{"revenue": 100}, {"revenue": 200}])
        assert _detect_categorical_column(df) is None

    def test_looks_like_time_column_by_name(self):
        df = _df([{"date": "2024-01-01", "value": 100}])
        assert _looks_like_time_column(df["date"])

    def test_looks_like_time_column_by_value(self):
        s = pd.Series(["2024-01-01", "2024-01-02"], name="x")
        assert _looks_like_time_column(s)

    def test_not_time_column(self):
        s = pd.Series(["apple", "banana"], name="product")
        assert not _looks_like_time_column(s)
