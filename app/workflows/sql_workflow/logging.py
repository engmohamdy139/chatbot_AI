from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from app.observability.trace_context import get_trace_context
from app.workflows.sql_workflow.state import SQLWorkflowState

logger = logging.getLogger(__name__)

_SEP = "=" * 60
_NODE_SEP = "-" * 60

NODE_NAMES: Dict[str, str] = {
    "normalize_dates": "Normalize Query",
    "check_cache": "Semantic Cache",
    "execute_cached": "Execute Cached SQL",
    "load_schema": "Schema Loader",
    "generate_sql": "SQL Generation",
    "regenerate_sql": "SQL Regeneration",
    "validate_sql": "SQL Validation",
    "execute_sql": "Execute SQL",
    "semantic_validate": "Semantic Validation",
    "build_retry": "Build Retry Instruction",
    "increment_retry": "Increment Retry",
    "store_cache": "Semantic Cache Store",
    "finish": "Finish",
    "exhausted": "Retries Exhausted",
}


def _node_header(name: str) -> str:
    return f"\n{_NODE_SEP}\nNode\n{name}\n{_NODE_SEP}\n"


def log_workflow_start(state: SQLWorkflowState, workflow_id: str, session_id: str) -> None:
    logger.info(
        "\n%s\nSQL Workflow\n%s\n\nWorkflow ID  : %s\nSession ID  : %s\nQuestion     : %s\n%s",
        _SEP, _SEP, workflow_id, session_id, state.question, _SEP,
    )
    ctx = get_trace_context()
    ctx.start_trace(
        name="SQL Workflow",
        workflow_id=workflow_id,
        session_id=session_id,
        metadata={"question": state.question},
    )


def log_workflow_finish(state: SQLWorkflowState, duration_ms: float) -> None:
    logger.info(
        "\n%s\nWorkflow Finished\n%s\n\nStatus     : %s\nRetry Count : %d\nDuration   : %.0f ms\n%s",
        _SEP, _SEP,
        "SUCCESS" if state.success else "FAILED",
        state.retry_count,
        duration_ms,
        _SEP,
    )
    ctx = get_trace_context()
    ctx.finish_trace(metadata={
        "status": "SUCCESS" if state.success else "FAILED",
        "duration_ms": duration_ms,
        "retry_count": state.retry_count,
    })


def log_node_start(name: str) -> None:
    logger.info("%s\nStatus : STARTED", _node_header(name))
    ctx = get_trace_context()
    ctx.start_span(name=name)


def log_node_success(name: str, duration_ms: float, **extra: Any) -> None:
    parts = [
        _node_header(name),
        "Status : SUCCESS",
        f"Duration : {duration_ms:.0f} ms",
    ]
    for k, v in extra.items():
        if v is not None:
            parts.append(f"{k} : {v}")
    logger.info("\n".join(parts))
    ctx = get_trace_context()
    ctx.finish_span(name=name, metadata={
        "duration_ms": duration_ms,
        **{k: v for k, v in extra.items() if v is not None},
    })


def log_node_error(name: str, duration_ms: float, error: str, **extra: Any) -> None:
    parts = [
        _node_header(name),
        "Status : ERROR",
        f"Duration : {duration_ms:.0f} ms",
        f"Error : {error}",
    ]
    for k, v in extra.items():
        if v is not None:
            parts.append(f"{k} : {v}")
    logger.info("\n".join(parts))
    ctx = get_trace_context()
    ctx.error_span(name=name, error=error, metadata={
        "duration_ms": duration_ms,
        **{k: v for k, v in extra.items() if v is not None},
    })


def log_node_retry(name: str, attempt: int, max_retries: int, error: str) -> None:
    logger.info(
        "%s\nStatus : RETRY\nAttempt : %d/%d\nError : %s",
        _node_header(name), attempt, max_retries, error,
    )
    ctx = get_trace_context()
    ctx.update_trace(metadata={
        "retry_attempt": attempt,
        "retry_max": max_retries,
        "retry_error": error,
    })
