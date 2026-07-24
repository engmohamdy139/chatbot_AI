from __future__ import annotations
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from app.core.exceptions import SQLAgentError

from app.prompts.sql_prompt_builder import (
    SQLPromptBuilder,
    sql_prompt_builder as _default_prompt_builder,
)
from app.retry.sql_retry_builder import (
    SQLRetryBuilder,
    sql_retry_builder as _default_retry_builder,
)
from app.validators.semantic_sql_result_validator import (
    SemanticSQLResultValidator,
    semantic_sql_result_validator as _default_semantic_validator,
)
from app.workflows.sql_workflow import SQLWorkflow
from app.workflows.sql_workflow.state import SQLWorkflowState

logger = logging.getLogger(__name__)


@dataclass
class SQLAgentResult:
    success: bool
    sql: str = ""
    rows: List[Dict[str, Any]] = field(default_factory=list)
    masked_rows: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None
    duration_ms: float = 0.0
    from_cache: bool = False
    retries: int = 0


class SQLAgent:

    def __init__(
        self,
        max_retries: int = 3,
        semantic_validator: Optional[SemanticSQLResultValidator] = None,
        retry_builder: Optional[SQLRetryBuilder] = None,
        prompt_builder: Optional[SQLPromptBuilder] = None,
    ) -> None:
        self.max_retries = max_retries
        self._semantic_validator = semantic_validator or _default_semantic_validator
        self._retry_builder = retry_builder or _default_retry_builder
        self._prompt_builder = prompt_builder or _default_prompt_builder
        self._workflow = SQLWorkflow(
            prompt_builder=self._prompt_builder,
            semantic_validator=self._semantic_validator,
            retry_builder=self._retry_builder,
        )


    def execute(self, natural_query: str, user_id: str = "anonymous", intent: str = "") -> SQLAgentResult:
        start = time.time()
        logger.info("User Query: %s", natural_query)

        try:
            state = SQLWorkflowState(
                question=natural_query,
                user_id=user_id,
                intent=intent,
                max_retries=self.max_retries,
            )

            final_state = self._workflow.invoke(state)

            return self._to_result(final_state, start)
        except SQLAgentError:
            raise
        except Exception as e:
            logger.exception("SQL Agent failed.")
            result = SQLAgentResult(success=False)
            result.error = f"SQL Agent error: {e!s}"
            result.duration_ms = (time.time() - start) * 1000
            return result


    @staticmethod
    def _to_result(state: SQLWorkflowState, start: float) -> SQLAgentResult:
        error: Optional[str] = None
        if not state.success:
            if state.retry_count >= state.max_retries:
                error = (
                    f"SQL Agent error: SQL generation failed after {state.max_retries} retries."
                    f" Last error: {state.error}"
                )
            else:
                error = state.error or "SQL Agent error"
        return SQLAgentResult(
            success=state.success,
            sql=state.sql,
            rows=state.rows,
            masked_rows=state.masked_rows,
            error=error,
            duration_ms=(time.time() - start) * 1000,
            from_cache=state.from_cache,
            retries=state.retry_count,
        )


sql_agent = SQLAgent()
