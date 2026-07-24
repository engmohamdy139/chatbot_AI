from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

from app.core.exceptions import VisualizationError

logger = logging.getLogger(__name__)

CHART_DIR = Path("data/charts")

COLOR_PALETTE = [
    "#4E79A7", "#F28E2B", "#E15759", "#76B7B2", "#59A14F",
    "#EDC948", "#B07AA1", "#FF9DA7", "#9C755F", "#BAB0AC",
]


class ChartRecommender:
    PIE_MAX_CATEGORIES = 6
    _DATE_KEYWORDS = frozenset({
        "date", "day", "month", "year", "time", "timestamp", "datetime",
    })

    def recommend(
        self,
        df: pd.DataFrame,
        x_key: str,
        y_key: str,
    ) -> str:
        series = df[x_key]

        if self._is_date_column(series):
            return "line"

        unique_count = series.nunique()

        if unique_count <= self.PIE_MAX_CATEGORIES:
            if self._is_suitable_for_pie(df[y_key]):
                return "pie"

        return "bar"

    def _is_date_column(self, series: pd.Series) -> bool:
        name = str(series.name).lower() if series.name else ""
        if any(kw in name for kw in self._DATE_KEYWORDS):
            return True

        sample = series.dropna().astype(str).head(100)
        if sample.empty:
            return False
        parsed = pd.to_datetime(sample, errors="coerce")
        if parsed.isna().any():
            return False
        return True

    def _is_suitable_for_pie(self, series: pd.Series) -> bool:
        if not pd.api.types.is_numeric_dtype(series):
            return False
        return bool((series.dropna() >= 0).all())


class VisualizationTool:
    def __init__(self) -> None:
        CHART_DIR.mkdir(parents=True, exist_ok=True)
        self._recommender = ChartRecommender()

    def create_chart(
        self,
        data: List[Dict[str, Any]],
        title: str = "Chart",
        chart_type: str = "bar",
        x_key: Optional[str] = None,
        y_key: Optional[str] = None,
        filename: Optional[str] = None,
    ) -> str:
        if not data:
            raise VisualizationError("No data available for visualization.")

        df = pd.DataFrame(data)

        x_key = x_key or self._detect_x_key(df)
        y_key = y_key or self._detect_y_key(df)

        if x_key is None or y_key is None:
            raise VisualizationError(
                "Unable to detect suitable columns for visualization."
            )

        if not pd.api.types.is_numeric_dtype(df[y_key]):
            raise VisualizationError(
                f"Column '{y_key}' is not numeric."
            )

        chart_type = chart_type.lower()

        if chart_type == "auto":
            chart_type = self._recommender.recommend(df, x_key, y_key)

        y_keys = self._detect_y_keys(df, x_key)

        ser_count = len(y_keys)
        y_cols_str = "\n\n    ".join(y_keys)
        logger.info(
            "\n%s\nVisualization\n%s\n\nChart Type : %s\n\nX Column :\n\n    %s\n\nY Columns :\n\n    %s\n\nSeries Count : %d\n%s",
            "=" * 50, "=" * 50,
            chart_type, x_key, y_cols_str, ser_count, "=" * 50,
        )

        try:
            if chart_type == "bar":
                fig = self._build_bar(df, x_key, y_keys, title)
            elif chart_type == "line":
                fig = self._build_line(df, x_key, y_keys, title)
            elif chart_type == "pie":
                fig = self._build_pie(df, x_key, y_key, title)
            else:
                raise VisualizationError(
                    f"Unsupported chart type: {chart_type}"
                )

            fig = self._apply_layout(fig, title, chart_type)

            filename = (
                filename
                or f"chart_{len(list(CHART_DIR.glob('*.html')))}.html"
            )
            output_path = CHART_DIR / filename

            fig.write_html(
                output_path,
                include_plotlyjs=True,
                full_html=True,
                config={"responsive": True},
            )

            logger.info("Chart saved successfully: %s", output_path)
            return str(output_path)

        except VisualizationError:
            raise
        except Exception as e:
            raise VisualizationError(f"Chart creation failed: {e}") from e

    def _build_bar(
        self,
        df: pd.DataFrame,
        x_key: str,
        y_keys: List[str],
        title: str,
    ) -> go.Figure:
        color_discrete_sequence = COLOR_PALETTE
        if len(y_keys) == 1:
            y_key = y_keys[0]
            if "color" in df.columns or x_key == "color":
                fig = px.bar(
                    df,
                    x=x_key,
                    y=y_key,
                    title=title,
                    text_auto=".2s",
                    color_discrete_sequence=color_discrete_sequence,
                )
            else:
                fig = px.bar(
                    df,
                    x=x_key,
                    y=y_key,
                    title=title,
                    text_auto=".2s",
                    color_discrete_sequence=color_discrete_sequence,
                )
                fig.update_traces(
                    marker_color=COLOR_PALETTE[0],
                    textposition="outside",
                    hovertemplate=(
                        f"<b>%{{x}}</b><br>"
                        f"{y_key}: %{{y:,.2f}}<br>"
                        f"<extra></extra>"
                    ),
                )
        else:
            fig = px.bar(
                df,
                x=x_key,
                y=y_keys,
                title=title,
                text_auto=".2s",
                barmode="group",
                color_discrete_sequence=color_discrete_sequence,
            )
        return fig

    def _build_line(
        self,
        df: pd.DataFrame,
        x_key: str,
        y_keys: List[str],
        title: str,
    ) -> go.Figure:
        try:
            df = df.sort_values(by=x_key)
        except Exception:
            pass

        if len(y_keys) == 1:
            y_key = y_keys[0]
            if "color" in df.columns and x_key != "color":
                fig = px.line(
                    df,
                    x=x_key,
                    y=y_key,
                    title=title,
                    markers=True,
                    color_discrete_sequence=COLOR_PALETTE,
                )
            else:
                fig = px.line(
                    df,
                    x=x_key,
                    y=y_key,
                    title=title,
                    markers=True,
                    color_discrete_sequence=COLOR_PALETTE,
                )
                fig.update_traces(
                    line_color=COLOR_PALETTE[0],
                    mode="lines+markers",
                    hovertemplate=(
                        f"<b>%{{x}}</b><br>"
                        f"{y_key}: %{{y:,.2f}}<br>"
                        f"<extra></extra>"
                    ),
                )
        else:
            fig = px.line(
                df,
                x=x_key,
                y=y_keys,
                title=title,
                markers=True,
                color_discrete_sequence=COLOR_PALETTE,
            )
        return fig

    def _build_pie(
        self,
        df: pd.DataFrame,
        x_key: str,
        y_key: str,
        title: str,
    ) -> go.Figure:
        if len(df) > self._recommender.PIE_MAX_CATEGORIES:
            raise VisualizationError(
                f"Pie chart requires at most {self._recommender.PIE_MAX_CATEGORIES} categories, "
                f"but got {len(df)}."
            )

        fig = px.pie(
            df,
            names=x_key,
            values=y_key,
            title=title,
            color_discrete_sequence=COLOR_PALETTE,
        )
        fig.update_traces(
            textposition="inside",
            textinfo="percent+label",
            hovertemplate=(
                f"<b>%{{label}}</b><br>"
                f"{y_key}: %{{value:,.2f}} (%{{percent}})<br>"
                f"<extra></extra>"
            ),
        )
        return fig

    def _apply_layout(
        self,
        fig: go.Figure,
        title: str,
        chart_type: str,
    ) -> go.Figure:
        is_pie = chart_type == "pie"

        fig.update_layout(
            template="plotly_white",
            title={
                "text": title,
                "x": 0.5,
                "xanchor": "center",
                "font": {"size": 16, "family": "Arial, sans-serif"},
            },
            font={"family": "Arial, sans-serif", "size": 12},
            hoverlabel={
                "bgcolor": "white",
                "font_size": 12,
                "font_family": "Arial, sans-serif",
            },
            autosize=True,
            margin={"l": 60, "r": 40, "t": 60, "b": 80},
            height=600,
            legend={
                "orientation": "h",
                "yanchor": "bottom",
                "y": -0.25,
                "xanchor": "center",
                "x": 0.5,
                "font": {"size": 11},
            },
        )

        if is_pie:
            fig.update_layout(
                legend={
                    "orientation": "h",
                    "yanchor": "bottom",
                    "y": -0.2,
                    "xanchor": "center",
                    "x": 0.5,
                    "font": {"size": 11},
                },
            )
        else:
            fig.update_xaxes(
                title_font={"size": 13},
                tickfont={"size": 11},
                showgrid=True,
                gridcolor="#E5E7EB",
            )
            fig.update_yaxes(
                title_font={"size": 13},
                tickfont={"size": 11},
                tickformat=",.0f",
                showgrid=True,
                gridcolor="#E5E7EB",
            )

        return fig

    def export_csv(
        self,
        data: List[Dict[str, Any]],
        filename: str = "export.csv",
    ) -> str:
        if not data:
            raise VisualizationError("No data available for export.")

        output_path = CHART_DIR / filename

        with open(
            output_path,
            "w",
            newline="",
            encoding="utf-8",
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=list(data[0].keys()),
            )
            writer.writeheader()
            writer.writerows(data)

        logger.info("CSV exported successfully: %s", output_path)
        return str(output_path)

    def _detect_x_key(
        self,
        df: pd.DataFrame,
    ) -> Optional[str]:
        priority = [
            "date",
            "day",
            "month",
            "year",
            "product",
            "product_name",
            "customer",
            "customer_name",
            "store",
            "store_name",
            "category",
            "city",
            "brand",
            "name",
        ]

        columns = list(df.columns)

        for keyword in priority:
            for col in columns:
                if keyword in col.lower():
                    return col

        return columns[0] if columns else None

    def _detect_y_key(
        self,
        df: pd.DataFrame,
    ) -> Optional[str]:
        priority = [
            "revenue",
            "sales",
            "profit",
            "amount",
            "total",
            "quantity",
            "count",
            "cost",
            "price",
        ]

        columns = list(df.columns)

        for keyword in priority:
            for col in columns:
                if keyword in col.lower():
                    return col

        numeric_columns = df.select_dtypes(
            include=["number"]
        ).columns.tolist()

        if numeric_columns:
            return numeric_columns[0]

        return None

    def _detect_y_keys(
        self,
        df: pd.DataFrame,
        x_key: str,
    ) -> List[str]:
        return [
            col
            for col in df.select_dtypes(include=["number"]).columns
            if col != x_key
        ]


viz_tool = VisualizationTool()
