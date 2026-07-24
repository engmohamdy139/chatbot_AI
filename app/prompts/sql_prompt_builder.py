"""
SQLPromptBuilder

Deterministic prompt orchestration layer.

Assembles ONLY the prompt sections required for the current business question.

Input:
  - SQLPromptContext
  - Pruned schema (formatted string)

Output:
  - A single system prompt string

No LLM calls.
No database access.
No embeddings.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Tuple

from app.prompts.sql_prompt_context import SQLPromptContext
from app.prompts.sql_sections.role import ROLE_SECTION
from app.prompts.sql_sections.business_context import BUSINESS_CONTEXT_SECTION
from app.prompts.sql_sections.database_policy import DATABASE_POLICY_SECTION
from app.prompts.sql_sections.security import SECURITY_SECTION
from app.prompts.sql_sections.table_selection import TABLE_SELECTION_SECTION
from app.prompts.sql_sections.date_rules import DATE_RULES_SECTION
from app.prompts.sql_sections.relative_date_rules import RELATIVE_DATE_RULES_SECTION
from app.prompts.sql_sections.grouping_rules import GROUPING_RULES_SECTION
from app.prompts.sql_sections.comparison_rules import COMPARISON_RULES_SECTION
from app.prompts.sql_sections.time_specificity_rules import TIME_SPECIFICITY_RULES_SECTION
from app.prompts.sql_sections.sqlite_rules import SQLITE_RULES_SECTION
from app.prompts.sql_sections.output_format import OUTPUT_FORMAT_SECTION

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Section registry
# ---------------------------------------------------------------------------

# (section_id, name, constant)
_SECTION_DEFINITIONS: List[Tuple[str, str, str]] = [
    ("ROLE", "ROLE", ROLE_SECTION),
    ("BUSINESS_CONTEXT", "BUSINESS CONTEXT", BUSINESS_CONTEXT_SECTION),
    ("DATABASE_POLICY", "DATABASE POLICY", DATABASE_POLICY_SECTION),
    ("SECURITY", "SECURITY", SECURITY_SECTION),
    ("TABLE_SELECTION", "TABLE SELECTION", TABLE_SELECTION_SECTION),
    ("DATE_RULES", "DATE RULES", DATE_RULES_SECTION),
    ("RELATIVE_DATE_RULES", "RELATIVE DATE RULES", RELATIVE_DATE_RULES_SECTION),
    ("GROUPING_RULES", "GROUPING RULES", GROUPING_RULES_SECTION),
    ("COMPARISON_RULES", "COMPARISON RULES", COMPARISON_RULES_SECTION),
    ("TIME_SPECIFICITY_RULES", "TIME SPECIFICITY RULES", TIME_SPECIFICITY_RULES_SECTION),
    ("SQLITE_RULES", "SQLITE RULES", SQLITE_RULES_SECTION),
    ("OUTPUT_FORMAT", "OUTPUT FORMAT", OUTPUT_FORMAT_SECTION),
]

# Sections that are ALWAYS included regardless of context
_ALWAYS_INCLUDE: FrozenSet[str] = frozenset({
    "ROLE",
    "BUSINESS_CONTEXT",
    "DATABASE_POLICY",
    "SECURITY",
    "TABLE_SELECTION",
    "OUTPUT_FORMAT",
})

# Sections that are ALWAYS included when time_filter is True
_INCLUDE_WITH_TIME: FrozenSet[str] = frozenset({"DATE_RULES"})

# Sections that are ALWAYS included with relative_dates
_INCLUDE_WITH_RELATIVE_DATES: FrozenSet[str] = frozenset({
    "DATE_RULES",
    "RELATIVE_DATE_RULES",
})


@dataclass
class PromptStats:
    """Statistics for the assembled prompt."""

    original_size_chars: int = 0
    final_size_chars: int = 0
    reduction_percent: float = 0.0
    estimated_tokens_original: int = 0
    estimated_tokens_final: int = 0
    build_time_ms: float = 0.0
    sections_included: List[str] = field(default_factory=list)
    sections_skipped: List[str] = field(default_factory=list)


class SQLPromptBuilder:
    """Orchestrates dynamic assembly of SQL generation prompts.

    Consumes SQLPromptContext to determine which sections to include.
    Assembles sections in a fixed order.
    """

    # The full prompt size (all sections assembled) is pre-computed once
    _full_prompt: str | None = None
    _full_prompt_size: int = 0

    def __init__(self) -> None:
        if SQLPromptBuilder._full_prompt is None:
            SQLPromptBuilder._full_prompt = self._join_all_sections()
            SQLPromptBuilder._full_prompt_size = len(
                SQLPromptBuilder._full_prompt
            )

    @staticmethod
    def _join_all_sections() -> str:
        parts: List[str] = []
        for _, _, text in _SECTION_DEFINITIONS:
            parts.append(text.strip())
        return "\n\n\n".join(parts)

    def build(
        self,
        context: SQLPromptContext,
        pruned_schema: str = "",
    ) -> str:
        """Assemble a dynamic SQL prompt for the given context.

        Args:
            context: The prompt context with section-inclusion flags.
            pruned_schema: The formatted pruned schema string (optional).

        Returns:
            A single string containing only the relevant prompt sections.
        """
        start = time.perf_counter()

        # Determine which sections to include
        include_ids: set[str] = set()
        skip_ids: list[str] = []

        for section_id, section_name, _ in _SECTION_DEFINITIONS:
            if self._should_include(section_id, context):
                include_ids.add(section_id)
            else:
                skip_ids.append(section_name)

        # Build in fixed order
        selected_parts: List[str] = []
        included_names: List[str] = []
        for section_id, section_name, section_text in _SECTION_DEFINITIONS:
            if section_id in include_ids:
                selected_parts.append(section_text.strip())
                included_names.append(section_name)

        prompt = "\n\n\n".join(selected_parts)
        build_time = (time.perf_counter() - start) * 1000

        # Stats
        stats = PromptStats(
            original_size_chars=self._full_prompt_size,
            final_size_chars=len(prompt),
            reduction_percent=(
                (1 - len(prompt) / self._full_prompt_size) * 100
                if self._full_prompt_size > 0
                else 0.0
            ),
            estimated_tokens_original=self._full_prompt_size // 4,
            estimated_tokens_final=len(prompt) // 4,
            build_time_ms=round(build_time, 2),
            sections_included=included_names,
            sections_skipped=skip_ids,
        )

        self._log(context, stats, prompt)

        return prompt

    # ------------------------------------------------------------------
    # Section inclusion rules
    # ------------------------------------------------------------------

    @staticmethod
    def _should_include(section_id: str, ctx: SQLPromptContext) -> bool:
        """Determine whether a section should be included."""
        if section_id in _ALWAYS_INCLUDE:
            return True

        if section_id == "DATE_RULES":
            return ctx.requires_time_filter or ctx.requires_relative_dates

        if section_id == "RELATIVE_DATE_RULES":
            return ctx.requires_relative_dates

        if section_id == "GROUPING_RULES":
            return ctx.requires_grouping

        if section_id == "COMPARISON_RULES":
            return ctx.requires_comparison

        if section_id == "TIME_SPECIFICITY_RULES":
            return ctx.requires_time_filter

        if section_id == "SQLITE_RULES":
            return True  # always include for safety

        return False

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------

    def _log(
        self,
        context: SQLPromptContext,
        stats: PromptStats,
        prompt: str,
    ) -> None:
        logger.info("")
        logger.info("=" * 60)
        logger.info("SQL Prompt Builder")
        logger.info("=" * 60)
        logger.info("Original Question: %s", context.normalized_question)
        logger.info("Intent: %s", context.intent)
        logger.info("")
        logger.info("Prompt Context")
        logger.info("-" * 40)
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
        logger.info("")
        logger.info("Selected Prompt Sections")
        logger.info("-" * 40)
        for s in stats.sections_included:
            logger.info("  %s", s)
        logger.info("")
        logger.info("Skipped Prompt Sections")
        logger.info("-" * 40)
        if stats.sections_skipped:
            for s in stats.sections_skipped:
                logger.info("  %s", s)
        else:
            logger.info("  (none)")
        logger.info("")
        logger.info("Pruned Tables: %s", sorted(context.selected_tables))
        logger.info("Build Time: %.1f ms", stats.build_time_ms)
        logger.info("")
        logger.info("=" * 60)
        logger.info("Prompt Statistics")
        logger.info("=" * 60)
        logger.info("Original Prompt Size: %d characters", stats.original_size_chars)
        logger.info("Final Prompt Size: %d characters", stats.final_size_chars)
        logger.info("Reduction: %.1f%%", stats.reduction_percent)
        logger.info("Estimated Tokens (Original): %d", stats.estimated_tokens_original)
        logger.info("Estimated Tokens (Final): %d", stats.estimated_tokens_final)
        logger.info("Token Reduction: %.1f%%", (
            (1 - stats.estimated_tokens_final / stats.estimated_tokens_original) * 100
            if stats.estimated_tokens_original > 0 else 0.0
        ))
        logger.info("Prompt Build Time: %.1f ms", stats.build_time_ms)
        logger.info("=" * 60)


sql_prompt_builder = SQLPromptBuilder()
