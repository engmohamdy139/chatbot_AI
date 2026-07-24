from __future__ import annotations

import logging
import time
import uuid
from typing import Optional

from app.prompts.sql_prompt_builder import SQLPromptBuilder
from app.retry.sql_retry_builder import SQLRetryBuilder
from app.validators.semantic_sql_result_validator import SemanticSQLResultValidator
from app.workflows.sql_workflow.graph import build_sql_workflow_graph
from app.workflows.sql_workflow.logging import log_workflow_finish, log_workflow_start
from app.workflows.sql_workflow.state import SQLWorkflowState

logger = logging.getLogger(__name__)


class SQLWorkflow:

    def __init__(
        self,
        prompt_builder: Optional[SQLPromptBuilder] = None,
        semantic_validator: Optional[SemanticSQLResultValidator] = None,
        retry_builder: Optional[SQLRetryBuilder] = None,
    ) -> None:
        self._graph = build_sql_workflow_graph(
            prompt_builder=prompt_builder,
            semantic_validator=semantic_validator,
            retry_builder=retry_builder,
        )

    def invoke(self, state: SQLWorkflowState) -> SQLWorkflowState:
        workflow_id = uuid.uuid4().hex[:8]
        session_id = state.user_id or "anonymous"
        log_workflow_start(state, workflow_id, session_id)

        start = time.time()
        result_dict = self._graph.invoke(state)

        if isinstance(result_dict, dict):
            final_state = SQLWorkflowState(**result_dict)
        else:
            final_state = result_dict

        duration = (time.time() - start) * 1000
        final_state.duration_ms = duration

        log_workflow_finish(final_state, duration)

        return final_state
