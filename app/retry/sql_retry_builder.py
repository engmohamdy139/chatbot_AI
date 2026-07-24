"""
Smart SQL Retry Builder

Provides targeted corrective instructions to the SQL Generator
based on the error type detected by the Semantic Validator.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, Optional

from app.validators.semantic_sql_result_validator import (
    SemanticSQLValidationResult,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Templates — one per error type
# ---------------------------------------------------------------------------

_RETRY_TEMPLATES: Dict[str, str] = {
    "wrong_table": (
        "The previous SQL used an incorrect table that does not match "
        "the business question.\n"
        "Consult the schema metadata (\"Use\" and \"Avoid\") to select "
        "a table whose purpose matches the user's intent.\n"
        "Do NOT invent columns.\n"
        "Do NOT use columns that are not present in the provided schema."
    ),
    "wrong_metric": (
        "The previous SQL used an incorrect metric column.\n"
        "Keep the business intent unchanged.\n"
        "Correct ONLY the metric column in the SELECT clause.\n"
        "Do not modify filters, groupings, or other parts of the query."
    ),
    "wrong_entity": (
        "The SQL result shows the wrong business entity "
        "(e.g., products instead of stores).\n"
        "Change which table and columns you query to match the entity "
        "the user asked about.\n"
        "Consult the schema metadata to find the correct table "
        "for this entity."
    ),
    "wrong_time": (
        "The previous SQL used an incorrect time filter.\n"
        "Keep the business intent unchanged.\n"
        "Correct ONLY the time period in the WHERE clause.\n"
        "Do not modify any other part of the query.\n"
        "All date columns are stored as TEXT in 'YYYY-MM-DD' format."
    ),
    "wrong_aggregation": (
        "The aggregation level in the result does not match what "
        "the user requested.\n"
        "Check whether the user asked for total, average, monthly, "
        "daily, etc.\n"
        "Adjust the aggregation function and/or GROUP BY clause "
        "accordingly.\n"
        "Do not change the business intent."
    ),
    "missing_group_by": (
        "The query uses aggregation functions (SUM, COUNT, AVG) "
        "but is missing a GROUP BY clause, or the grouped field "
        "is not included in SELECT.\n"
        "Add a GROUP BY clause with the dimension column.\n"
        "Include the grouped column in SELECT with a meaningful alias.\n"
        "ORDER BY the grouped field."
    ),
    "missing_dimension": (
        "The query groups by a field but does not include "
        "that field in SELECT.\n"
        "Add the grouped column to the SELECT clause "
        "with a meaningful alias.\n"
        "ORDER BY the grouped field."
    ),
    "empty_result": (
        "The query returned zero rows when data was expected.\n"
        "Check the WHERE clause filters.\n"
        "The time period or other condition may be too restrictive.\n"
        "Broaden the filter or verify the correct date range.\n"
        "If the question mentions relative dates like 'today' or "
        "'this month', use today's date to compute exact boundaries."
    ),
    "missing_filter": (
        "The query is missing a necessary WHERE filter "
        "that was implied by the question.\n"
        "Add the missing filter condition.\n"
        "For example, if the user asked for a specific year, "
        "add a year filter to the WHERE clause.\n"
        "Do not change the business intent."
    ),
    "wrong_sqlite_function": (
        "The previous SQL uses an invalid SQLite function or "
        "an unsupported strftime format specifier.\n"
        "SQLite strftime does NOT support %Q or %q for quarters.\n"
        "Use the CASE expression below for quarterly grouping:\n"
        "CASE\n"
        "  WHEN CAST(strftime('%m', date_col) AS INTEGER) BETWEEN 1 AND 3 "
        "THEN 'Q1'\n"
        "  WHEN CAST(strftime('%m', date_col) AS INTEGER) BETWEEN 4 AND 6 "
        "THEN 'Q2'\n"
        "  WHEN CAST(strftime('%m', date_col) AS INTEGER) BETWEEN 7 AND 9 "
        "THEN 'Q3'\n"
        "  WHEN CAST(strftime('%m', date_col) AS INTEGER) BETWEEN 10 AND 12 "
        "THEN 'Q4'\n"
        "END AS quarter\n"
        "Do not use strftime with %Q or %q.\n"
        "Do not change the business intent."
    ),
    "unknown": (
        "The previous SQL query failed validation.\n"
        "Analyze the error below carefully.\n"
        "Correct the SQL while preserving the original business intent.\n"
        "Generate ONLY one valid SQLite SELECT query."
    ),
}


@dataclass
class RetryInstruction:
    """A targeted corrective instruction for the SQL Generator."""

    error_type: str
    instruction: str
    reason: str = ""


class SQLRetryBuilder:
    """Builds targeted retry instructions from semantic validation results."""

    def build(
        self,
        question: str,
        previous_sql: str,
        validator_result: SemanticSQLValidationResult,
    ) -> RetryInstruction:
        error_type = validator_result.error_type or "unknown"

        template = _RETRY_TEMPLATES.get(error_type, _RETRY_TEMPLATES["unknown"])

        instruction = RetryInstruction(
            error_type=error_type,
            instruction=template,
            reason=validator_result.reason,
        )

        logger.info("")
        logger.info("=" * 60)
        logger.info("Retry Builder")
        logger.info("=" * 60)
        logger.info("Detected Error: %s", error_type)
        logger.info("Reason: %s", validator_result.reason)
        logger.info("Retry Instruction:")
        for line in template.strip().split("\n"):
            logger.info("  %s", line.strip())
        logger.info("Previous SQL:")
        for line in previous_sql.strip().split("\n"):
            logger.info("  %s", line)
        logger.info("=" * 60)

        return instruction

    def format_error_message(
        self, instruction: RetryInstruction
    ) -> str:
        """Format a human-readable error message for the retry prompt.

        This message is passed as the {error} placeholder in
        SQL_RETRY_USER_PROMPT.
        """
        if instruction.error_type == "unknown":
            return f"Semantic mismatch: {instruction.reason}"
        return (
            f"Semantic mismatch: {instruction.reason}\n"
            f"Error type: {instruction.error_type}\n"
            f"Retry instruction: {instruction.instruction}"
        )


sql_retry_builder = SQLRetryBuilder()
