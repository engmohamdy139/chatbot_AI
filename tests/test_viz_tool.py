"""Tests for VisualizationTool multi-series support — no external deps."""

from __future__ import annotations

import logging

logging.disable(logging.CRITICAL)

from typing import Any, Dict, List
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
import plotly.graph_objects as go

from app.tools.viz_tool import VisualizationTool, ChartRecommender


@pytest.fixture
def tool() -> VisualizationTool:
    return VisualizationTool()


@pytest.fixture
def multi_metric_data() -> List[Dict[str, Any]]:
    return [
        {"month": "Jan", "revenue": 100, "profit": 30},
        {"month": "Feb", "revenue": 200, "profit": 50},
        {"month": "Mar", "revenue": 150, "profit": 40},
    ]


@pytest.fixture
def single_metric_data() -> List[Dict[str, Any]]:
    return [
        {"month": "Jan", "revenue": 100},
        {"month": "Feb", "revenue": 200},
        {"month": "Mar", "revenue": 150},
    ]


# ===================================================================
# _detect_y_keys
# ===================================================================


class TestDetectYKeys:
    def test_detects_all_numeric_except_x(self, tool: VisualizationTool):
        df = pd.DataFrame({"month": ["Jan", "Feb"], "revenue": [100, 200], "profit": [30, 50]})
        keys = tool._detect_y_keys(df, "month")
        assert keys == ["revenue", "profit"]

    def test_single_numeric(self, tool: VisualizationTool):
        df = pd.DataFrame({"month": ["Jan", "Feb"], "revenue": [100, 200]})
        keys = tool._detect_y_keys(df, "month")
        assert keys == ["revenue"]

    def test_no_numeric(self, tool: VisualizationTool):
        df = pd.DataFrame({"month": ["Jan", "Feb"], "label": ["A", "B"]})
        keys = tool._detect_y_keys(df, "month")
        assert keys == []


# ===================================================================
# _build_line
# ===================================================================


class TestBuildLine:
    def test_single_metric_backward_compat(self, tool: VisualizationTool):
        df = pd.DataFrame({"month": ["Jan", "Feb"], "revenue": [100, 200]})
        fig = tool._build_line(df, "month", ["revenue"], "Title")
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 1

    def test_multi_metric_two_traces(self, tool: VisualizationTool):
        df = pd.DataFrame({"month": ["Jan", "Feb"], "revenue": [100, 200], "profit": [30, 50]})
        fig = tool._build_line(df, "month", ["revenue", "profit"], "Title")
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 2
        assert fig.data[0].name == "revenue"
        assert fig.data[1].name == "profit"

    def test_multi_metric_three_traces(self, tool: VisualizationTool):
        df = pd.DataFrame({
            "month": ["Jan", "Feb"],
            "revenue": [100, 200],
            "profit": [30, 50],
            "cost": [70, 150],
        })
        fig = tool._build_line(df, "month", ["revenue", "profit", "cost"], "Title")
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 3


# ===================================================================
# _build_bar
# ===================================================================


class TestBuildBar:
    def test_single_metric_backward_compat(self, tool: VisualizationTool):
        df = pd.DataFrame({"month": ["Jan", "Feb"], "revenue": [100, 200]})
        fig = tool._build_bar(df, "month", ["revenue"], "Title")
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 1

    def test_multi_metric_grouped_bars(self, tool: VisualizationTool):
        df = pd.DataFrame({"month": ["Jan", "Feb"], "revenue": [100, 200], "profit": [30, 50]})
        fig = tool._build_bar(df, "month", ["revenue", "profit"], "Title")
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 2
        assert fig.data[0].name == "revenue"
        assert fig.data[1].name == "profit"

    def test_multi_metric_three_traces(self, tool: VisualizationTool):
        df = pd.DataFrame({
            "month": ["Jan", "Feb"],
            "revenue": [100, 200],
            "profit": [30, 50],
            "cost": [70, 150],
        })
        fig = tool._build_bar(df, "month", ["revenue", "profit", "cost"], "Title")
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 3


# ===================================================================
# _build_pie — unchanged
# ===================================================================


class TestBuildPie:
    def test_pie_unchanged(self, tool: VisualizationTool):
        df = pd.DataFrame({"category": ["A", "B", "C"], "revenue": [100, 200, 150]})
        fig = tool._build_pie(df, "category", "revenue", "Title")
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 1

    def test_pie_still_single_metric(self, tool: VisualizationTool):
        """Pie should not use multiple numeric columns even if present."""
        df = pd.DataFrame({
            "category": ["A", "B"],
            "revenue": [100, 200],
            "profit": [30, 50],
        })
        fig = tool._build_pie(df, "category", "revenue", "Title")
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 1


# ===================================================================
# create_chart — end-to-end
# ===================================================================


class TestCreateChart:
    def test_single_metric_line(self, tool: VisualizationTool, single_metric_data):
        with patch.object(go.Figure, "write_html", return_value=None):
            path = tool.create_chart(single_metric_data, "Rev", "line")
        assert isinstance(path, str)
        assert path.endswith(".html")

    def test_multi_metric_line(self, tool: VisualizationTool, multi_metric_data):
        with patch.object(go.Figure, "write_html", return_value=None):
            path = tool.create_chart(multi_metric_data, "Rev vs Profit", "line")
        assert isinstance(path, str)

    def test_multi_metric_bar(self, tool: VisualizationTool, multi_metric_data):
        with patch.object(go.Figure, "write_html", return_value=None):
            path = tool.create_chart(multi_metric_data, "Rev vs Profit", "bar")
        assert isinstance(path, str)

    def test_pie_single_metric(self, tool: VisualizationTool):
        data = [{"category": "A", "revenue": 100}, {"category": "B", "revenue": 200}]
        with patch.object(go.Figure, "write_html", return_value=None):
            path = tool.create_chart(data, "Pie", "pie")
        assert isinstance(path, str)

    def test_explicit_y_key_still_works(self, tool: VisualizationTool, single_metric_data):
        with patch.object(go.Figure, "write_html", return_value=None):
            path = tool.create_chart(
                single_metric_data, "Rev", "line",
                x_key="month", y_key="revenue",
            )
        assert isinstance(path, str)

    def test_empty_data_raises(self, tool: VisualizationTool):
        with pytest.raises(Exception):
            tool.create_chart([], "Empty")

    def test_auto_detects_line_for_time(self, tool: VisualizationTool):
        data = [{"date": "2024-01-01", "revenue": 100}, {"date": "2024-01-02", "revenue": 200}]
        with patch.object(go.Figure, "write_html", return_value=None):
            path = tool.create_chart(data, "Auto", "auto")
        assert isinstance(path, str)


# ===================================================================
# _detect_y_keys excludes X column
# ===================================================================


class TestXColumnExcluded:
    def test_x_excluded_from_y_keys(self, tool: VisualizationTool):
        """Numeric X column should still be excluded from Y series."""
        df = pd.DataFrame({"year": [2020, 2021], "revenue": [100, 200], "profit": [30, 50]})
        keys = tool._detect_y_keys(df, "year")
        assert "year" not in keys
        assert keys == ["revenue", "profit"]

    def test_numeric_x_excluded(self, tool: VisualizationTool):
        df = pd.DataFrame({"year": [2020, 2021], "revenue": [100, 200]})
        keys = tool._detect_y_keys(df, "year")
        assert "year" not in keys
        assert keys == ["revenue"]


# ===================================================================
# Logging
# ===================================================================


class TestLogging:
    def test_log_contains_series_count(self, tool: VisualizationTool, caplog):
        logging.disable(logging.NOTSET)
        caplog.set_level(logging.INFO)
        data = [{"month": "Jan", "revenue": 100, "profit": 30}]
        with patch.object(go.Figure, "write_html", return_value=None):
            tool.create_chart(data, "Test", "line")
        assert any("Series Count : 2" in msg for msg in caplog.messages)

    def test_log_contains_single_series_count(self, tool: VisualizationTool, caplog):
        logging.disable(logging.NOTSET)
        caplog.set_level(logging.INFO)
        data = [{"month": "Jan", "revenue": 100}]
        with patch.object(go.Figure, "write_html", return_value=None):
            tool.create_chart(data, "Test", "line")
        assert any("Series Count : 1" in msg for msg in caplog.messages)
