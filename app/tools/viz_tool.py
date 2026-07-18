from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import plotly.express as px
import pandas as pd

from app.core.exceptions import VisualizationError

logger = logging.getLogger(__name__)

CHART_DIR = Path("data/charts")


class VisualizationTool:
    def __init__(self) -> None:
        CHART_DIR.mkdir(parents=True, exist_ok=True)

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

        
        try:

            if chart_type.lower() == "bar":

                fig = px.bar(
                    df,
                    x=x_key,
                    y=y_key,
                    title=title,
                    text_auto=True,
                )
                fig.update_traces(textposition="outside")

            elif chart_type.lower() == "line":

                fig = px.line(
                    df,
                    x=x_key,
                    y=y_key,
                    title=title,
                    markers=True,
                )
                fig.update_traces(mode="lines+markers")

            elif chart_type.lower() == "pie":

                fig = px.pie(
                    df,
                    names=x_key,
                    values=y_key,
                    title=title,
                )
                fig.update_traces(textposition="inside",textinfo="percent+label")

            else:
                raise VisualizationError(
                    f"Unsupported chart type: {chart_type}"
                )

            fig.update_layout(
                template="plotly_white",
                title_x=0.5,
                height=600,
                width=1000,
            )

            filename = (
                filename
                or f"chart_{len(list(CHART_DIR.glob('*.html')))}.html"
            )

            output_path = CHART_DIR / filename

            fig.write_html(
                output_path,
                include_plotlyjs=True,
                full_html=True,
            )

            logger.info(
                "Chart saved successfully: %s",
                output_path,
            )

            return str(output_path)

        except Exception as e:
            raise VisualizationError(
                f"Chart creation failed: {e}"
            ) from e

    def export_csv(
        self,
        data: List[Dict[str, Any]],
        filename: str = "export.csv",
    ) -> str:

        if not data:
            raise VisualizationError(
                "No data available for export."
            )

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

        logger.info(
            "CSV exported successfully: %s",
            output_path,
        )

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


viz_tool = VisualizationTool()