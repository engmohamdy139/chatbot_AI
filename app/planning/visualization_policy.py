"""
VisualizationPolicy

Deterministically decides whether a chart should be generated
from SQL query results.

No LLM, no embeddings, no external APIs.
"""

from __future__ import annotations

import logging
from typing import List, Tuple

import pandas as pd

from app.core.config import settings

logger = logging.getLogger(__name__)

# ---------- Keywords that signal explicit chart intent ----------

_EXPLICIT_CHART_KEYWORDS: List[str] = [
    "chart", "graph", "plot", "visualize", "visualization", "dashboard",
    "line chart", "bar chart", "pie chart", "scatter plot", "scatterplot",
    "line graph", "bar graph",
]


class VisualizationPolicy:
    """Determines whether a visualization should be generated.

    Fully deterministic. Consumes only:
      - The user's question
      - The SQL result DataFrame
      - The recommended chart type
    """

    def should_generate_chart(
        self,
        question: str,
        dataframe: pd.DataFrame,
        chart_type: str,
    ) -> Tuple[bool, str]:
        """Decide whether to generate a chart.

        Args:
            question: The user's original question.
            dataframe: The SQL result as a DataFrame.
            chart_type: The recommended chart type (line, bar, pie, scatter, auto).

        Returns:
            A tuple of (decision, reason).
        """
        chart_type = chart_type.lower()

        # ---------------------------------------------------------------
        # Rule 0: Explicit user intent — always generate (overrides all)
        # ---------------------------------------------------------------
        if self._user_explicitly_wants_chart(question):
            return self._log_and_return(
                question, chart_type, dataframe, True,
                "Explicit chart request detected.",
            )

        # ---------------------------------------------------------------
        # Rule 1: Line chart — always generate (bypasses row/column checks)
        # ---------------------------------------------------------------
        if chart_type == "line":
            return self._log_and_return(
                question, chart_type, dataframe, True,
                "Time-series visualization detected.",
            )

        # ---------------------------------------------------------------
        # Rule 2: Scatter chart — always generate
        # ---------------------------------------------------------------
        if chart_type in ("scatter", "scatterplot"):
            return self._log_and_return(
                question, chart_type, dataframe, True,
                "Scatter chart requested.",
            )

        # ---------------------------------------------------------------
        # Rule 3: Empty or trivial data
        # ---------------------------------------------------------------
        if dataframe.empty:
            return self._log_and_return(
                question, chart_type, dataframe, False,
                "DataFrame is empty.",
            )

        if len(dataframe) < 2:
            return self._log_and_return(
                question, chart_type, dataframe, False,
                "DataFrame contains only one row.",
            )

        if len(dataframe.columns) < 2:
            return self._log_and_return(
                question, chart_type, dataframe, False,
                "DataFrame contains only one column.",
            )

        # ---------------------------------------------------------------
        # Rule 4: Check if data is purely textual
        # ---------------------------------------------------------------
        numeric_cols = dataframe.select_dtypes(include=["number"]).columns.tolist()
        if not numeric_cols:
            return self._log_and_return(
                question, chart_type, dataframe, False,
                "No numeric columns found for visualization.",
            )

        # ---------------------------------------------------------------
        # Rule 5: Pie chart — check category limit
        # ---------------------------------------------------------------
        if chart_type == "pie":
            if len(dataframe) > settings.pie_max_categories:
                return self._log_and_return(
                    question, chart_type, dataframe, False,
                    f"Too many categories ({len(dataframe)}) for a meaningful pie chart "
                    f"(max {settings.pie_max_categories}).",
                )
            return self._log_and_return(
                question, chart_type, dataframe, True,
                f"Pie chart with {len(dataframe)} categories.",
            )

        # ---------------------------------------------------------------
        # Rule 6: Bar chart — check unique category count
        # ---------------------------------------------------------------
        if chart_type == "bar":
            cat_col = _detect_categorical_column(dataframe)
            if cat_col is not None:
                unique_count = int(dataframe[cat_col].nunique())
                if unique_count > settings.bar_max_categories:
                    return self._log_and_return(
                        question, chart_type, dataframe, False,
                        f"Too many categories ({unique_count}) for a meaningful bar chart "
                        f"(max {settings.bar_max_categories}).",
                    )
                return self._log_and_return(
                    question, chart_type, dataframe, True,
                    f"Bar chart with {unique_count} categories.",
                )
            return self._log_and_return(
                question, chart_type, dataframe, True,
                "Bar chart with default dimension.",
            )

        # ---------------------------------------------------------------
        # Rule 7: Auto / unknown — use data heuristics
        # ---------------------------------------------------------------
        return self._decide_auto(question, dataframe)

    # ------------------------------------------------------------------
    # Log-and-return helper
    # ------------------------------------------------------------------

    def _log_and_return(
        self,
        question: str,
        chart_type: str,
        df: pd.DataFrame,
        decision: bool,
        reason: str,
    ) -> Tuple[bool, str]:
        logger.info(self._format_log(question, chart_type, df, decision, reason))
        return decision, reason

    # ------------------------------------------------------------------
    # Explicit intent
    # ------------------------------------------------------------------

    @staticmethod
    def _user_explicitly_wants_chart(question: str) -> bool:
        q = question.lower()
        for kw in _EXPLICIT_CHART_KEYWORDS:
            if kw in q:
                return True
        return False

    @staticmethod
    def _decide_auto(question: str, df: pd.DataFrame) -> Tuple[bool, str]:
        x_col = _detect_dimension_column(df)
        if x_col and _looks_like_time_column(df[x_col]):
            return True, "Auto-detected time-series data."
        unique_count = _count_unique_in_dimension(df)
        if unique_count > settings.bar_max_categories:
            return True, "Auto-detected data with many categories."
        if unique_count <= settings.pie_max_categories:
            return True, "Auto-detected data suitable for visualization."
        return True, "Auto-detected visualization candidate."

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------

    @staticmethod
    def _format_log(
        question: str,
        chart_type: str,
        df: pd.DataFrame,
        decision: bool,
        reason: str,
    ) -> str:
        numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
        cat_col = _detect_categorical_column(df)
        unique_count = df[cat_col].nunique() if cat_col and cat_col in df.columns else 0

        lines = [
            "",
            "=" * 60,
            "Visualization Policy",
            "=" * 60,
            f"Question: {question}",
            f"Recommended Chart: {chart_type}",
            f"Rows: {len(df)}",
            f"Columns: {len(df.columns)}",
            f"Numeric Columns: {numeric_cols}",
            f"Categorical Columns: {[c for c in df.columns if c not in numeric_cols]}",
        ]
        if cat_col:
            lines.append(f"Unique Categories ({cat_col}): {unique_count}")
        if chart_type == "bar":
            lines.append(f"BAR_MAX_CATEGORIES: {settings.bar_max_categories}")
        if chart_type == "pie":
            lines.append(f"PIE_MAX_CATEGORIES: {settings.pie_max_categories}")
        lines.extend([
            f"Decision: {decision}",
            f"Reason: {reason}",
            "=" * 60,
        ])
        return "\n".join(lines)


# ------------------------------------------------------------------
# Module-level helpers (deterministic, no side effects)
# ------------------------------------------------------------------


def _detect_categorical_column(df: pd.DataFrame) -> str | None:
    """Find the most likely categorical/dimension column."""
    numeric_cols = set(df.select_dtypes(include=["number"]).columns)
    for col in df.columns:
        if col in numeric_cols:
            continue
        # Skip columns that look like IDs
        lowered = col.lower()
        if lowered.endswith("_id") or lowered == "id":
            continue
        return col
    return None


def _detect_dimension_column(df: pd.DataFrame) -> str | None:
    """Find the first non-numeric, non-ID column."""
    return _detect_categorical_column(df)


def _looks_like_time_column(series: pd.Series) -> bool:
    """Check if a column looks like a time/date dimension."""
    name = str(series.name).lower() if series.name else ""
    time_keywords = {"date", "day", "month", "year", "time", "timestamp", "datetime", "week", "quarter"}
    if any(kw in name for kw in time_keywords):
        return True
    sample = series.dropna().astype(str).head(100)
    if sample.empty:
        return False
    parsed = pd.to_datetime(sample, errors="coerce")
    return not parsed.isna().any()


def _count_unique_in_dimension(df: pd.DataFrame) -> int:
    """Count unique values in the first categorical column."""
    cat_col = _detect_categorical_column(df)
    if cat_col is None:
        return 0
    return int(df[cat_col].nunique())


visualization_policy = VisualizationPolicy()
