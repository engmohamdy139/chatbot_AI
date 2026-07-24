from __future__ import annotations

import logging
import time
from functools import partial
from typing import Optional

from langgraph.graph import END, StateGraph

from app.core.security import sql_validator
from app.prompts.sql_prompt_builder import SQLPromptBuilder
from app.prompts.sql_prompt_builder import sql_prompt_builder as _default_prompt_builder
from app.retry.sql_retry_builder import SQLRetryBuilder
from app.retry.sql_retry_builder import sql_retry_builder as _default_retry_builder
from app.validators.semantic_sql_result_validator import (
    SemanticSQLResultValidator,
)
from app.validators.semantic_sql_result_validator import (
    semantic_sql_result_validator as _default_semantic_validator,
)
from app.workflows.sql_workflow.nodes import (
    build_retry_node,
    check_cache_node,
    execute_sql_node,
    generate_sql_node,
    load_schema_node,
    normalize_dates_node,
    regenerate_sql_node,
    semantic_validate_node,
    store_cache_node,
    validate_sql_node,
)
from app.workflows.sql_workflow.router import (
    route_after_cached_execute,
    route_after_cache,
    route_after_execute,
    route_after_semantic,
    route_after_validate,
    route_retry,
)
from app.workflows.sql_workflow.logging import NODE_NAMES, log_node_error, log_node_start, log_node_success
from app.workflows.sql_workflow.state import SQLWorkflowState

logger = logging.getLogger(__name__)


def _increment_retry_node(state: SQLWorkflowState) -> dict:
    log_node_start(NODE_NAMES["increment_retry"])
    t0 = time.time()
    count = state.retry_count + 1
    duration = (time.time() - t0) * 1000
    log_node_success(NODE_NAMES["increment_retry"], duration, **{"Retry count": str(count)})
    return {"retry_count": count}


def _execute_cached_sql_node(state: SQLWorkflowState) -> dict:
    log_node_start(NODE_NAMES["execute_cached"])
    t0 = time.time()
    sql_validator.inject_row_limit(state.cached_sql)
    state.sql = state.cached_sql
    result = execute_sql_node(state)
    result.pop("sql", None)
    duration = (time.time() - t0) * 1000
    if not result.get("error"):
        result["success"] = True
        result["sql"] = state.cached_sql
        result["from_cache"] = True
        log_node_success(NODE_NAMES["execute_cached"], duration, **{"Status": "CACHED"})
    else:
        result["from_cache"] = False
        log_node_success(NODE_NAMES["execute_cached"], duration, **{"Status": "FALLBACK", "Error": result["error"]})
    return result


def _finish_node(state: SQLWorkflowState) -> dict:
    log_node_start(NODE_NAMES["finish"])
    if not state.success and not state.error:
        return {"success": False, "error": "SQL generation failed"}
    return {}


def _exhausted_node(state: SQLWorkflowState) -> dict:
    log_node_start(NODE_NAMES["exhausted"])
    t0 = time.time()
    count = state.retry_count
    duration = (time.time() - t0) * 1000
    log_node_error(NODE_NAMES["exhausted"], duration, f"Retries exhausted after {count} attempt(s)")
    return {"success": False, "retry_count": count}


def build_sql_workflow_graph(
    prompt_builder: Optional[SQLPromptBuilder] = None,
    semantic_validator: Optional[SemanticSQLResultValidator] = None,
    retry_builder: Optional[SQLRetryBuilder] = None,
) -> StateGraph:
    pb = prompt_builder or _default_prompt_builder
    sv = semantic_validator or _default_semantic_validator
    rb = retry_builder or _default_retry_builder

    def _bind(fn, **kwargs):
        from functools import partial
        return partial(fn, **kwargs)

    builder = StateGraph(SQLWorkflowState)

    builder.add_node("normalize_dates", normalize_dates_node)
    builder.add_node("check_cache", check_cache_node)
    builder.add_node("execute_cached", _execute_cached_sql_node)
    builder.add_node("load_schema", load_schema_node)
    builder.add_node("generate_sql", _bind(generate_sql_node, prompt_builder=pb))
    builder.add_node("regenerate_sql", _bind(regenerate_sql_node, prompt_builder=pb))
    builder.add_node("validate_sql", validate_sql_node)
    builder.add_node("execute_sql", execute_sql_node)
    builder.add_node("semantic_validate", _bind(semantic_validate_node, semantic_validator=sv))
    builder.add_node("build_retry", _bind(build_retry_node, retry_builder=rb))
    builder.add_node("increment_retry", _increment_retry_node)
    builder.add_node("store_cache", store_cache_node)
    builder.add_node("finish", _finish_node)
    builder.add_node("exhausted", _exhausted_node)

    builder.add_edge("normalize_dates", "check_cache")

    builder.add_conditional_edges(
        "check_cache",
        route_after_cache,
        {"execute_cached": "execute_cached", "load_schema": "load_schema"},
    )

    builder.add_conditional_edges(
        "execute_cached",
        route_after_cached_execute,
        {"finish": "finish", "load_schema": "load_schema"},
    )

    builder.add_edge("load_schema", "generate_sql")
    builder.add_edge("generate_sql", "validate_sql")
    builder.add_edge("regenerate_sql", "validate_sql")

    builder.add_conditional_edges(
        "validate_sql",
        route_after_validate,
        {"execute_sql": "execute_sql", "increment_retry": "increment_retry"},
    )

    builder.add_conditional_edges(
        "execute_sql",
        route_after_execute,
        {"semantic_validate": "semantic_validate", "increment_retry": "increment_retry"},
    )

    builder.add_conditional_edges(
        "semantic_validate",
        route_after_semantic,
        {"store_cache": "store_cache", "build_retry": "build_retry"},
    )

    builder.add_edge("build_retry", "increment_retry")

    builder.add_conditional_edges(
        "increment_retry",
        route_retry,
        {"regenerate_sql": "regenerate_sql", "exhausted": "exhausted"},
    )

    builder.add_edge("store_cache", "finish")
    builder.add_edge("exhausted", "finish")
    builder.add_edge("finish", END)

    builder.set_entry_point("normalize_dates")

    return builder.compile()
