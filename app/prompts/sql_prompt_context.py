"""
SQLPromptContext

Deterministic dataclass that converts outputs from existing pipeline
components into prompt assembly flags for the SQLPromptBuilder.

Consumes:
  - QueryAnalyzer output (intent, rewritten_query)
  - Business Glossary output (normalized_question)
  - SchemaPruner output (selected_tables)

Never analyzes the question itself.
Never duplicates logic from other components.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Collection, FrozenSet, Iterable, Set

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Keyword sets — used ONLY for converting already-analyzed text into flags.
# These are NOT business analysis; they are prompt-construction heuristics.
# ---------------------------------------------------------------------------

_GROUPING_INDICATORS: FrozenSet[str] = frozenset({
    "by", "per", "monthly", "weekly", "daily", "yearly", "quarterly",
    "group", "grouped", "breakdown", "segment", "segments",
    "each", "every", "distribution", "split",
})

_COMPARISON_INDICATORS: FrozenSet[str] = frozenset({
    "compare", "comparison", "vs", "versus", "difference", "different",
    "change", "changes", "changed",
})

_AGGREGATION_INDICATORS: FrozenSet[str] = frozenset({
    "total", "totals", "sum", "average", "avg", "mean",
    "count", "counts", "number", "maximum", "minimum",
    "revenue", "sales", "profit", "earnings", "margin",
    "aggregate", "aggregation",
    "many",
})

_TIME_INDICATORS: FrozenSet[str] = frozenset({
    "in", "during", "for",
    "year", "month", "week", "day", "quarter",
    "2020", "2021", "2022", "2023", "2024", "2025", "2026",
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
    "q1", "q2", "q3", "q4",
    "time", "period", "range", "duration",
    "trend", "trends",
    "over", "between", "since", "from", "until", "during",
})

_RELATIVE_DATE_PHRASES: FrozenSet[str] = frozenset({
    "today", "yesterday",
    "this month", "this week", "this year", "this quarter",
    "last month", "last week", "last year", "last quarter",
    "past month", "past week", "past year",
    "current month", "current year",
    "last", "past", "current",
})

_RANKING_INDICATORS: FrozenSet[str] = frozenset({
    "top", "bottom", "best", "worst", "highest", "lowest",
    "rank", "ranked", "ranking",
})

_PUNCTUATION_RE = re.compile(r"[^\w\s]")
_WHITESPACE_RE = re.compile(r"\s+")


def _tokenize(text: str) -> Set[str]:
    text = text.lower()
    text = _PUNCTUATION_RE.sub(" ", text)
    text = _WHITESPACE_RE.sub(" ", text).strip()
    return set(text.split())


def _contains_any(text: str, keywords: FrozenSet[str]) -> bool:
    lowered = text.lower()
    for kw in keywords:
        if " " in kw:
            if kw in lowered:
                return True
        else:
            if kw in lowered:
                return True
    return False


def _contains_any_token(text: str, keywords: FrozenSet[str]) -> bool:
    tokens = _tokenize(text)
    return bool(tokens & keywords)


# ---------------------------------------------------------------------------
# Intent-based derivation helpers
# ---------------------------------------------------------------------------

_INTENT_GROUPING_MARKERS: FrozenSet[str] = frozenset({
    "breakdown", "by category", "by store", "by product",
    "by month", "by year", "by quarter", "by region",
    "grouping", "monthly", "yearly", "quarterly", "weekly", "daily",
    "distribution", "split", "per",
})

_INTENT_COMPARISON_MARKERS: FrozenSet[str] = frozenset({
    "comparison", "compare",
})

_INTENT_AGGREGATION_MARKERS: FrozenSet[str] = frozenset({
    "total", "sum", "count", "average",
})

_INTENT_TIME_MARKERS: FrozenSet[str] = frozenset({
    "time", "period", "monthly", "yearly", "quarterly",
    "ytd", "mtd", "trend",
})

_INTENT_RANKING_MARKERS: FrozenSet[str] = frozenset({
    "top", "best", "ranking", "rank",
})


def _intent_suggests(intent: str, markers: FrozenSet[str]) -> bool:
    lowered = intent.lower()
    for m in markers:
        if m in lowered:
            return True
    return False


# ---------------------------------------------------------------------------
# SQLPromptContext
# ---------------------------------------------------------------------------


@dataclass
class SQLPromptContext:
    """Deterministic context for assembling a dynamic SQL prompt.

    All fields are derived from existing pipeline component outputs.
    No business analysis or LLM calls.
    """

    # --- Inputs (from pipeline components) ---

    intent: str = ""
    normalized_question: str = ""
    selected_tables: FrozenSet[str] = field(default_factory=frozenset)

    # --- Derived flags ---

    requires_grouping: bool = False
    requires_comparison: bool = False
    requires_aggregation: bool = False
    requires_time_filter: bool = False
    requires_relative_dates: bool = False
    requires_ranking: bool = False
    requires_join: bool = False
    requires_fact_table: bool = False
    uses_daily_summary: bool = False
    uses_dimension_tables: bool = False

    @classmethod
    def from_analysis(
        cls,
        normalized_question: str,
        intent: str = "",
        selected_tables: Collection[str] | None = None,
    ) -> SQLPromptContext:
        """Build context from existing pipeline outputs.

        Args:
            normalized_question: The question after Business Glossary normalization.
            intent: The intent label from the Query Analyzer.
            selected_tables: The list of table names retained by the Schema Pruner.

        Returns:
            A fully populated SQLPromptContext.
        """
        tables = frozenset(selected_tables or [])

        # Derive flags from intent (strong signal) + normalized question
        requires_grouping = cls._flag_from(
            intent, normalized_question, _INTENT_GROUPING_MARKERS,
            _GROUPING_INDICATORS,
        )
        requires_comparison = cls._flag_from(
            intent, normalized_question, _INTENT_COMPARISON_MARKERS,
            _COMPARISON_INDICATORS,
        )
        requires_aggregation = cls._flag_from(
            intent, normalized_question, _INTENT_AGGREGATION_MARKERS,
            _AGGREGATION_INDICATORS,
        )
        requires_time_filter = cls._flag_from(
            intent, normalized_question, _INTENT_TIME_MARKERS,
            _TIME_INDICATORS,
        )
        requires_relative_dates = _contains_any(
            normalized_question, _RELATIVE_DATE_PHRASES,
        )
        requires_ranking = cls._flag_from(
            intent, normalized_question, _INTENT_RANKING_MARKERS,
            _RANKING_INDICATORS,
        )

        # Table-based flags
        uses_daily_summary = "daily_summary_insights" in tables
        uses_dimension_tables = any(t.startswith("dim_") for t in tables)
        requires_fact_table = "fact_sales" in tables
        requires_join = len(tables) > 1 and (
            uses_dimension_tables or requires_fact_table
        )

        context = cls(
            intent=intent,
            normalized_question=normalized_question,
            selected_tables=tables,
            requires_grouping=requires_grouping,
            requires_comparison=requires_comparison,
            requires_aggregation=requires_aggregation,
            requires_time_filter=requires_time_filter,
            requires_relative_dates=requires_relative_dates,
            requires_ranking=requires_ranking,
            requires_join=requires_join,
            requires_fact_table=requires_fact_table,
            uses_daily_summary=uses_daily_summary,
            uses_dimension_tables=uses_dimension_tables,
        )

        logger.info("SQLPromptContext built:")
        logger.info("  requires_grouping=%s", context.requires_grouping)
        logger.info("  requires_comparison=%s", context.requires_comparison)
        logger.info("  requires_aggregation=%s", context.requires_aggregation)
        logger.info("  requires_time_filter=%s", context.requires_time_filter)
        logger.info("  requires_relative_dates=%s", context.requires_relative_dates)
        logger.info("  requires_ranking=%s", context.requires_ranking)
        logger.info("  requires_join=%s", context.requires_join)
        logger.info("  requires_fact_table=%s", context.requires_fact_table)
        logger.info("  uses_daily_summary=%s", context.uses_daily_summary)
        logger.info("  uses_dimension_tables=%s", context.uses_dimension_tables)

        return context

    @staticmethod
    def _flag_from(
        intent: str,
        question: str,
        intent_markers: FrozenSet[str],
        keyword_markers: FrozenSet[str],
    ) -> bool:
        """Determine a boolean flag from intent (strong) or question keywords.

        Intent match takes priority over keyword detection.
        """
        if intent and _intent_suggests(intent, intent_markers):
            return True
        return _contains_any_token(question, keyword_markers)
