"""Unit tests for SQLRetryBuilder — deterministic, no LLM."""

import logging

logging.disable(logging.CRITICAL)

from app.retry.sql_retry_builder import (
    SQLRetryBuilder,
    sql_retry_builder,
    RetryInstruction,
)
from app.validators.semantic_sql_result_validator import (
    SemanticSQLValidationResult,
)


def _result(
    is_valid: bool = False,
    reason: str = "",
    error_type: str = "unknown",
) -> SemanticSQLValidationResult:
    return SemanticSQLValidationResult(
        is_valid=is_valid,
        confidence=0.2,
        reason=reason,
        error_type=error_type,
    )


SELECT_ALL = "SELECT * FROM daily_summary_insights"


class TestErrorTypes:
    def test_wrong_table(self):
        r = _result(error_type="wrong_table", reason="Used wrong table")
        instruction = sql_retry_builder.build("Revenue", SELECT_ALL, r)
        assert instruction.error_type == "wrong_table"
        assert "incorrect table" in instruction.instruction

    def test_wrong_metric(self):
        r = _result(error_type="wrong_metric", reason="Returned profit instead of revenue")
        instruction = sql_retry_builder.build("Revenue", SELECT_ALL, r)
        assert instruction.error_type == "wrong_metric"
        assert "incorrect metric" in instruction.instruction

    def test_wrong_entity(self):
        r = _result(error_type="wrong_entity", reason="Shows products instead of stores")
        instruction = sql_retry_builder.build("Top stores", SELECT_ALL, r)
        assert instruction.error_type == "wrong_entity"
        assert "wrong business entity" in instruction.instruction

    def test_wrong_time(self):
        r = _result(error_type="wrong_time", reason="Returned May instead of June")
        instruction = sql_retry_builder.build("Revenue in June", SELECT_ALL, r)
        assert instruction.error_type == "wrong_time"
        assert "incorrect time filter" in instruction.instruction

    def test_wrong_aggregation(self):
        r = _result(error_type="wrong_aggregation", reason="Daily instead of monthly")
        instruction = sql_retry_builder.build("Monthly revenue", SELECT_ALL, r)
        assert instruction.error_type == "wrong_aggregation"
        assert "aggregation" in instruction.instruction

    def test_missing_group_by(self):
        r = _result(error_type="missing_group_by", reason="Missing GROUP BY")
        instruction = sql_retry_builder.build("Revenue by month", SELECT_ALL, r)
        assert instruction.error_type == "missing_group_by"
        assert "GROUP BY" in instruction.instruction

    def test_missing_dimension(self):
        r = _result(error_type="missing_dimension", reason="Grouped column not in SELECT")
        instruction = sql_retry_builder.build("Revenue by month", SELECT_ALL, r)
        assert instruction.error_type == "missing_dimension"
        assert "grouped column" in instruction.instruction

    def test_empty_result(self):
        r = _result(error_type="empty_result", reason="Query returned zero rows")
        instruction = sql_retry_builder.build("Revenue in 2024", SELECT_ALL, r)
        assert instruction.error_type == "empty_result"
        assert "returned zero rows" in instruction.instruction

    def test_missing_filter(self):
        r = _result(error_type="missing_filter", reason="No year filter")
        instruction = sql_retry_builder.build("Revenue 2024", SELECT_ALL, r)
        assert instruction.error_type == "missing_filter"
        assert "missing filter" in instruction.instruction

    def test_wrong_sqlite_function(self):
        r = _result(error_type="wrong_sqlite_function", reason="strftime with unsupported %Q format")
        instruction = sql_retry_builder.build("Quarterly revenue", SELECT_ALL, r)
        assert instruction.error_type == "wrong_sqlite_function"
        assert "%Q" in instruction.instruction
        assert "CASE" in instruction.instruction
        assert "Q1" in instruction.instruction
        assert "Q2" in instruction.instruction
        assert "Q3" in instruction.instruction
        assert "Q4" in instruction.instruction

    def test_unknown(self):
        r = _result(error_type="unknown", reason="Something went wrong")
        instruction = sql_retry_builder.build("Revenue", SELECT_ALL, r)
        assert instruction.error_type == "unknown"
        assert "failed validation" in instruction.instruction


class TestFallback:
    def test_none_error_type_falls_to_unknown(self):
        r = _result(error_type=None, reason="No error type")
        instruction = sql_retry_builder.build("Revenue", SELECT_ALL, r)
        assert instruction.error_type == "unknown"

    def test_empty_error_type_falls_to_unknown(self):
        r = SemanticSQLValidationResult(
            is_valid=False,
            confidence=0.2,
            reason="Something",
            error_type="",
        )
        instruction = sql_retry_builder.build("Revenue", SELECT_ALL, r)
        # The dataclass default is None, not empty string
        assert instruction.error_type == "unknown"


class TestFormatErrorMessage:
    def test_known_error_type_includes_instruction(self):
        r = _result(error_type="wrong_time", reason="Returned May instead of June")
        instruction = sql_retry_builder.build("Revenue in June", SELECT_ALL, r)
        msg = sql_retry_builder.format_error_message(instruction)
        assert "Semantic mismatch" in msg
        assert "Error type: wrong_time" in msg
        assert "Retry instruction" in msg
        assert "incorrect time filter" in msg

    def test_unknown_error_type_omits_instruction(self):
        r = _result(error_type="unknown", reason="Something went wrong")
        instruction = sql_retry_builder.build("Revenue", SELECT_ALL, r)
        msg = sql_retry_builder.format_error_message(instruction)
        assert "Semantic mismatch" in msg
        assert "Error type" not in msg
        assert "Retry instruction" not in msg


class TestTemplatesComplete:
    """Every supported error type must have a template."""

    _EXPECTED_TYPES = {
        "wrong_table",
        "wrong_metric",
        "wrong_entity",
        "wrong_time",
        "wrong_aggregation",
        "missing_group_by",
        "missing_dimension",
        "empty_result",
        "missing_filter",
        "wrong_sqlite_function",
        "unknown",
    }

    def test_all_types_have_templates(self):
        from app.retry.sql_retry_builder import _RETRY_TEMPLATES
        assert self._EXPECTED_TYPES == set(_RETRY_TEMPLATES.keys())

    def test_each_template_is_non_empty(self):
        from app.retry.sql_retry_builder import _RETRY_TEMPLATES
        for error_type, template in _RETRY_TEMPLATES.items():
            assert template.strip(), f"Template for {error_type} is empty"
