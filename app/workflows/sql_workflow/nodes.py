from __future__ import annotations

import logging
import re
import time
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.security import audit_logger, pii_masker, sql_validator
from app.infrastructure.database import database
from app.infrastructure.llm_client import openai_client
from app.memory.schema_cache import schema_cache
from app.memory.semantic_cache import semantic_cache
from app.prompts.sql_prompt import (
    SQL_FEW_SHOT_EXAMPLES,
    SQL_RETRY_SYSTEM_PROMPT,
    SQL_RETRY_USER_PROMPT,
    SQL_USER_PROMPT,
)
from app.prompts.sql_prompt_builder import SQLPromptBuilder
from app.prompts.sql_prompt_builder import sql_prompt_builder as _default_prompt_builder
from app.retry.sql_retry_builder import SQLRetryBuilder
from app.retry.sql_retry_builder import sql_retry_builder as _default_retry_builder
from app.validators.semantic_sql_result_validator import (
    SemanticSQLResultValidator,
    SemanticSQLValidationResult,
)
from app.validators.semantic_sql_result_validator import (
    semantic_sql_result_validator as _default_semantic_validator,
)
from app.observability.llm_observer import observe_llm_call
from app.workflows.sql_workflow.logging import NODE_NAMES, log_node_error, log_node_retry, log_node_success, log_node_start
from app.workflows.sql_workflow.state import SQLWorkflowState

logger = logging.getLogger(__name__)

_SLASH_DATE_PATTERN = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")


def _normalize_dates_in_query(query: str) -> str:
    def replace(match):
        day, month, year = match.groups()
        try:
            dt = datetime(int(year), int(month), int(day))
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return match.group(0)
    return _SLASH_DATE_PATTERN.sub(replace, query)


def _extract_sql(response: str) -> str:
    cleaned = response.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        cleaned = "\n".join(
            line for line in lines if not line.startswith("```")
        ).strip()
    if cleaned.upper().startswith("SELECT"):
        return cleaned
    for line in cleaned.split("\n"):
        if line.strip().upper().startswith("SELECT"):
            return line.strip()
    return cleaned.strip()


def normalize_dates_node(state: SQLWorkflowState) -> dict:
    log_node_start(NODE_NAMES["normalize_dates"])
    t0 = time.time()
    normalized = _normalize_dates_in_query(state.question)
    duration = (time.time() - t0) * 1000
    log_node_success(NODE_NAMES["normalize_dates"], duration)
    return {"question": normalized}


def check_cache_node(state: SQLWorkflowState) -> dict:
    log_node_start(NODE_NAMES["check_cache"])
    t0 = time.time()
    cached = semantic_cache.lookup(state.question)
    duration = (time.time() - t0) * 1000
    if cached:
        log_node_success(
            NODE_NAMES["check_cache"], duration,
            **{"Cache Hit": "YES", "Similarity": f"{cached['similarity']:.3f}"},
        )
        return {
            "from_cache": True,
            "cached_sql": cached["sql"],
        }
    log_node_success(NODE_NAMES["check_cache"], duration, **{"Cache Hit": "NO"})
    return {"from_cache": False, "cached_sql": ""}


def load_schema_node(state: SQLWorkflowState) -> dict:
    log_node_start(NODE_NAMES["load_schema"])
    t0 = time.time()
    schema = schema_cache.get_schema()
    if schema is None:
        cache_status = "MISS"
        schema = schema_cache.build_schema()
        schema_cache.set_schema(schema)
    else:
        cache_status = "HIT"
    original_table_count = len(schema.get("tables", {}))
    if state.question:
        from app.memory.schema_pruner import schema_pruner
        schema = schema_pruner.prune(state.question, schema)
    formatted = schema_cache.format_schema_for_prompt(schema)
    duration = (time.time() - t0) * 1000
    table_count = len(schema.get("tables", {}))
    reduction = round((1 - table_count / original_table_count) * 100) if original_table_count > 0 else 0
    log_node_success(
        NODE_NAMES["load_schema"], duration,
        **{"Schema Cache": cache_status, "Tables": str(table_count), "Reduction": f"{reduction}%"},
    )
    return {"schema_dict": schema, "schema": formatted}


def generate_sql_node(
    state: SQLWorkflowState,
    prompt_builder: Optional[SQLPromptBuilder] = None,
) -> dict:
    log_node_start(NODE_NAMES["generate_sql"])
    t0 = time.time()
    from app.prompts.sql_prompt_context import SQLPromptContext

    pb = prompt_builder or _default_prompt_builder
    selected_tables = (
        list(state.schema_dict.get("tables", {}).keys())
        if state.schema_dict
        else []
    )
    context = SQLPromptContext.from_analysis(
        normalized_question=state.question,
        intent=state.intent,
        selected_tables=selected_tables,
    )
    system_prompt = pb.build(context, state.schema)
    system_prompt = system_prompt + "\n\n" + SQL_FEW_SHOT_EXAMPLES

    today = date.today().isoformat()
    user_prompt = SQL_USER_PROMPT.format(
        schema=state.schema,
        query=state.question,
        today=today,
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    prompt_size = len(system_prompt) + len(user_prompt)
    response = observe_llm_call(
        operation="generate_sql",
        model=settings.openai_model,
        prompt=messages,
        callable=lambda: openai_client.chat(messages, temperature=0.1),
        metadata={"prompt_size": prompt_size},
    )
    sql = _extract_sql(response)
    duration = (time.time() - t0) * 1000
    log_node_success(
        NODE_NAMES["generate_sql"], duration,
        **{"LLM": settings.openai_model, "Prompt size": str(prompt_size), "Completion size": str(len(response))},
    )
    return {"sql": sql, "retry_count": 0}


def regenerate_sql_node(
    state: SQLWorkflowState,
    prompt_builder: Optional[SQLPromptBuilder] = None,
) -> dict:
    log_node_retry(NODE_NAMES["regenerate_sql"], state.retry_count, state.max_retries, state.error or "")
    t0 = time.time()
    today = date.today().isoformat()
    system_prompt = SQL_RETRY_SYSTEM_PROMPT
    user_prompt = SQL_RETRY_USER_PROMPT.format(
        schema=state.schema,
        query=state.question,
        previous_sql=state.sql,
        error=state.error or "",
        today=today,
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    prompt_size = len(system_prompt) + len(user_prompt)
    response = observe_llm_call(
        operation="regenerate_sql",
        model=settings.openai_model,
        prompt=messages,
        callable=lambda: openai_client.chat(messages, temperature=0.1),
        metadata={"prompt_size": prompt_size},
    )
    sql = _extract_sql(response)
    duration = (time.time() - t0) * 1000
    log_node_success(
        NODE_NAMES["regenerate_sql"], duration,
        **{"LLM": settings.openai_model, "Prompt size": str(prompt_size), "Completion size": str(len(response))},
    )
    return {"sql": sql}


def validate_sql_node(state: SQLWorkflowState) -> dict:
    log_node_start(NODE_NAMES["validate_sql"])
    t0 = time.time()
    sql = sql_validator.inject_row_limit(state.sql)
    valid, msg = sql_validator.validate(sql)
    duration = (time.time() - t0) * 1000
    if not valid:
        log_node_success(NODE_NAMES["validate_sql"], duration, **{"Valid": "NO", "Error": msg})
        return {"sql_valid": False, "validation_error": msg}
    log_node_success(NODE_NAMES["validate_sql"], duration, **{"Valid": "YES"})
    return {"sql_valid": True, "validation_error": ""}


def execute_sql_node(state: SQLWorkflowState) -> dict:
    log_node_start(NODE_NAMES["execute_sql"])
    sql = sql_validator.inject_row_limit(state.sql)
    t0 = time.time()
    try:
        rows = database.execute_query(sql, timeout=settings.query_timeout)
        row_check, row_msg = sql_validator.validate_row_count(rows)
        elapsed = (time.time() - t0) * 1000
        if not row_check:
            audit_logger.log_query(
                user_id=state.user_id,
                sql=sql,
                result_summary="",
                duration_ms=elapsed,
                success=False,
                error=row_msg,
            )
            log_node_success(NODE_NAMES["execute_sql"], elapsed, **{"Execution time": f"{elapsed:.0f} ms", "Rows": str(len(rows)), "Result": "REJECTED", "Reason": row_msg})
            return {"error": row_msg, "rows": [], "masked_rows": []}
        masked_rows = pii_masker.mask_rows(rows)
        audit_logger.log_query(
            user_id=state.user_id,
            sql=sql,
            result_summary=f"{len(rows)} rows",
            duration_ms=elapsed,
            success=True,
        )
        log_node_success(NODE_NAMES["execute_sql"], elapsed, **{"Execution time": f"{elapsed:.0f} ms", "Rows": str(len(rows))})
        return {"rows": rows, "masked_rows": masked_rows, "error": ""}
    except Exception as e:
        elapsed = (time.time() - t0) * 1000
        audit_logger.log_query(
            user_id=state.user_id,
            sql=sql,
            result_summary="",
            duration_ms=elapsed,
            success=False,
            error=str(e),
        )
        log_node_error(NODE_NAMES["execute_sql"], elapsed, str(e))
        return {"error": str(e), "rows": [], "masked_rows": []}


def semantic_validate_node(
    state: SQLWorkflowState,
    semantic_validator: Optional[SemanticSQLResultValidator] = None,
) -> dict:
    log_node_start(NODE_NAMES["semantic_validate"])
    t0 = time.time()
    validator = semantic_validator or _default_semantic_validator
    column_names = (
        list(state.rows[0].keys()) if state.rows else []
    )
    result = validator.validate(
        user_question=state.question,
        rewritten_query=state.question,
        generated_sql=state.sql,
        columns=column_names,
        sample_rows=state.masked_rows[:20],
    )
    duration = (time.time() - t0) * 1000
    extra = {
        "Validation": "VALID" if result.is_valid else "INVALID",
        "Confidence": f"{result.confidence:.2f}",
    }
    if not result.is_valid:
        extra["Reason"] = result.reason
        extra["Error type"] = result.error_type
    log_node_success(NODE_NAMES["semantic_validate"], duration, **extra)
    return {"semantic_validation": result}


def build_retry_node(
    state: SQLWorkflowState,
    retry_builder: Optional[SQLRetryBuilder] = None,
) -> dict:
    log_node_start(NODE_NAMES["build_retry"])
    t0 = time.time()
    rb = retry_builder or _default_retry_builder
    validation: SemanticSQLValidationResult = state.semantic_validation
    if validation is None:
        duration = (time.time() - t0) * 1000
        log_node_success(NODE_NAMES["build_retry"], duration, **{"Status": "SKIPPED", "Reason": "No validation result"})
        return {"retry_instruction": "", "error": "Semantic validation result missing"}
    instruction = rb.build(
        question=state.question,
        previous_sql=state.sql,
        validator_result=validation,
    )
    error_msg = rb.format_error_message(instruction)
    duration = (time.time() - t0) * 1000
    log_node_success(NODE_NAMES["build_retry"], duration, **{"Status": "BUILT"})
    return {"retry_instruction": instruction.instruction, "error": error_msg}


def store_cache_node(state: SQLWorkflowState) -> dict:
    log_node_start(NODE_NAMES["store_cache"])
    t0 = time.time()
    try:
        semantic_cache.store(state.question, state.sql)
        duration = (time.time() - t0) * 1000
        log_node_success(NODE_NAMES["store_cache"], duration, **{"Stored": "YES"})
    except Exception as e:
        duration = (time.time() - t0) * 1000
        log_node_error(NODE_NAMES["store_cache"], duration, str(e), **{"Stored": "FAILED"})
    return {"success": True}
