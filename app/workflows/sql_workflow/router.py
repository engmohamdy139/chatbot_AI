from __future__ import annotations

import logging
from typing import Literal

from app.workflows.sql_workflow.state import SQLWorkflowState

logger = logging.getLogger(__name__)


def route_after_cache(state: SQLWorkflowState) -> Literal["execute_cached", "load_schema"]:
    if state.from_cache and state.cached_sql:
        return "execute_cached"
    return "load_schema"


def route_after_cached_execute(
    state: SQLWorkflowState,
) -> Literal["finish", "load_schema"]:
    if state.success:
        return "finish"
    return "load_schema"


def route_after_validate(
    state: SQLWorkflowState,
) -> Literal["execute_sql", "increment_retry"]:
    if state.sql_valid:
        return "execute_sql"
    return "increment_retry"


def route_after_execute(
    state: SQLWorkflowState,
) -> Literal["semantic_validate", "increment_retry"]:
    if not state.error:
        return "semantic_validate"
    return "increment_retry"


def route_after_semantic(
    state: SQLWorkflowState,
) -> Literal["store_cache", "build_retry"]:
    if state.semantic_validation and state.semantic_validation.is_valid:
        return "store_cache"
    return "build_retry"


def route_retry(state: SQLWorkflowState) -> Literal["regenerate_sql", "exhausted"]:
    if state.retry_count < state.max_retries:
        logger.warning(
            "Retry %d/%d. Previous attempt failed: %s",
            state.retry_count + 1,
            state.max_retries,
            state.error,
        )
        return "regenerate_sql"
    return "exhausted"
