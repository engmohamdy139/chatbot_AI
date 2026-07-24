"""Tests for LangGraph SQL Workflow — no external API calls."""

from __future__ import annotations

import logging
logging.disable(logging.CRITICAL)

from typing import Any, Dict, List
from unittest.mock import MagicMock, patch

import pytest

from app.workflows.sql_workflow import SQLWorkflow
from app.workflows.sql_workflow.graph import build_sql_workflow_graph, _finish_node
from app.workflows.sql_workflow.state import SQLWorkflowState
from app.workflows.sql_workflow.router import (
    route_after_cache,
    route_after_cached_execute,
    route_after_execute,
    route_after_semantic,
    route_after_validate,
    route_retry,
)
from app.validators.semantic_sql_result_validator import (
    SemanticSQLValidationResult,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _valid_semantic_mock():
    """Return a MagicMock that always passes semantic validation."""
    m = MagicMock()
    m.validate.return_value = SemanticSQLValidationResult(is_valid=True)
    return m


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def default_state() -> SQLWorkflowState:
    return SQLWorkflowState(
        question="show monthly revenue for 2024",
        user_id="test_user",
        intent="Revenue Analysis",
        max_retries=3,
    )


@pytest.fixture
def valid_semantic():
    return _valid_semantic_mock()


# ---------------------------------------------------------------------------
# Graph creation
# ---------------------------------------------------------------------------

class TestGraphCreation:
    def test_build_graph_returns_compiled_graph(self):
        graph = build_sql_workflow_graph()
        assert graph is not None
        assert hasattr(graph, "invoke")


# ---------------------------------------------------------------------------
# Successful execution (cache miss)
# ---------------------------------------------------------------------------

class TestSuccessfulExecution:
    @patch("app.workflows.sql_workflow.nodes.database")
    @patch("app.workflows.sql_workflow.nodes.openai_client")
    @patch("app.workflows.sql_workflow.nodes.semantic_cache")
    @patch("app.workflows.sql_workflow.nodes.schema_cache")
    def test_successful_cache_miss_flow(
        self,
        mock_schema,
        mock_sem_cache,
        mock_llm,
        mock_db,
        default_state,
        valid_semantic,
    ):
        mock_schema.get_schema.return_value = {"tables": {}, "relationships": [], "metadata": {}}
        mock_schema.format_schema_for_prompt.return_value = "schema"
        mock_sem_cache.lookup.return_value = None
        mock_llm.chat.return_value = "SELECT SUM(amount) FROM sales"
        mock_db.execute_query.return_value = [{"total": 1000}]

        wf = SQLWorkflow(semantic_validator=valid_semantic)
        result = wf.invoke(default_state)

        assert result.success is True
        assert result.sql == "SELECT SUM(amount) FROM sales"
        assert result.rows == [{"total": 1000}]
        assert result.from_cache is False
        assert result.retry_count == 0

    @patch("app.workflows.sql_workflow.nodes.database")
    @patch("app.workflows.sql_workflow.nodes.openai_client")
    @patch("app.workflows.sql_workflow.nodes.semantic_cache")
    @patch("app.workflows.sql_workflow.nodes.schema_cache")
    def test_successful_cached_execution(
        self,
        mock_schema,
        mock_sem_cache,
        mock_llm,
        mock_db,
        default_state,
    ):
        mock_schema.get_schema.return_value = {"tables": {}, "relationships": [], "metadata": {}}
        mock_schema.format_schema_for_prompt.return_value = "schema"
        mock_sem_cache.lookup.return_value = {
            "sql": "SELECT cached FROM sales",
            "natural_query": "revenue",
            "similarity": 0.95,
        }
        mock_db.execute_query.return_value = [{"cached": 500}]

        wf = SQLWorkflow()
        result = wf.invoke(default_state)

        assert result.success is True
        assert result.from_cache is True
        assert result.sql == "SELECT cached FROM sales"
        assert result.rows == [{"cached": 500}]


# ---------------------------------------------------------------------------
# Retry execution
# ---------------------------------------------------------------------------

class TestRetryExecution:
    @patch("app.workflows.sql_workflow.nodes.database")
    @patch("app.workflows.sql_workflow.nodes.openai_client")
    @patch("app.workflows.sql_workflow.nodes.semantic_cache")
    @patch("app.workflows.sql_workflow.nodes.schema_cache")
    def test_retry_after_sql_validation_failure(
        self,
        mock_schema,
        mock_sem_cache,
        mock_llm,
        mock_db,
        default_state,
    ):
        mock_schema.get_schema.return_value = {"tables": {}, "relationships": [], "metadata": {}}
        mock_schema.format_schema_for_prompt.return_value = "schema"
        mock_sem_cache.lookup.return_value = None
        mock_llm.chat.return_value = "SELECT invalid"
        mock_db.execute_query.return_value = [{"total": 1000}]

        with patch("app.workflows.sql_workflow.nodes.sql_validator") as mock_validator:
            mock_validator.inject_row_limit.side_effect = lambda s: s
            mock_validator.validate.return_value = (False, "Blocked keyword: DROP")

            wf = SQLWorkflow()
            result = wf.invoke(default_state)

            assert result.success is False
            assert result.retry_count == 3
            assert result.validation_error == "Blocked keyword: DROP"

    @patch("app.workflows.sql_workflow.nodes.database")
    @patch("app.workflows.sql_workflow.nodes.openai_client")
    @patch("app.workflows.sql_workflow.nodes.semantic_cache")
    @patch("app.workflows.sql_workflow.nodes.schema_cache")
    def test_retry_after_execution_failure(
        self,
        mock_schema,
        mock_sem_cache,
        mock_llm,
        mock_db,
        default_state,
        valid_semantic,
    ):
        mock_schema.get_schema.return_value = {"tables": {}, "relationships": [], "metadata": {}}
        mock_schema.format_schema_for_prompt.return_value = "schema"
        mock_sem_cache.lookup.return_value = None
        mock_llm.chat.return_value = "SELECT SUM(amount) FROM sales"

        call_count = 0

        def execute_side_effect(sql, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                raise Exception("DB connection error")
            return [{"total": 1000}]

        mock_db.execute_query.side_effect = execute_side_effect

        wf = SQLWorkflow(semantic_validator=valid_semantic)
        result = wf.invoke(default_state)

        assert result.success is True
        assert result.retry_count == 2

    @patch("app.workflows.sql_workflow.nodes.database")
    @patch("app.workflows.sql_workflow.nodes.openai_client")
    @patch("app.workflows.sql_workflow.nodes.semantic_cache")
    @patch("app.workflows.sql_workflow.nodes.schema_cache")
    def test_retry_after_semantic_validation_failure(
        self,
        mock_schema,
        mock_sem_cache,
        mock_llm,
        mock_db,
        default_state,
    ):
        mock_schema.get_schema.return_value = {"tables": {}, "relationships": [], "metadata": {}}
        mock_schema.format_schema_for_prompt.return_value = "schema"
        mock_sem_cache.lookup.return_value = None
        mock_llm.chat.return_value = "SELECT SUM(amount) FROM sales"
        mock_db.execute_query.return_value = [{"total": 1000}]

        mock_sv = MagicMock()
        call_count = 0

        def validate_side_effect(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                return SemanticSQLValidationResult(
                    is_valid=False,
                    reason="Wrong metric",
                    error_type="wrong_metric",
                )
            return SemanticSQLValidationResult(is_valid=True)

        mock_sv.validate.side_effect = validate_side_effect

        wf = SQLWorkflow(semantic_validator=mock_sv)
        result = wf.invoke(default_state)

        assert result.success is True
        assert result.retry_count == 2


# ---------------------------------------------------------------------------
# Retry limit exceeded
# ---------------------------------------------------------------------------

class TestRetryLimit:
    @patch("app.workflows.sql_workflow.nodes.database")
    @patch("app.workflows.sql_workflow.nodes.openai_client")
    @patch("app.workflows.sql_workflow.nodes.semantic_cache")
    @patch("app.workflows.sql_workflow.nodes.schema_cache")
    def test_retry_limit_exceeded(
        self,
        mock_schema,
        mock_sem_cache,
        mock_llm,
        mock_db,
    ):
        mock_schema.get_schema.return_value = {"tables": {}, "relationships": [], "metadata": {}}
        mock_schema.format_schema_for_prompt.return_value = "schema"
        mock_sem_cache.lookup.return_value = None
        mock_llm.chat.return_value = "SELECT invalid"

        with patch("app.workflows.sql_workflow.nodes.sql_validator") as mock_validator:
            mock_validator.inject_row_limit.side_effect = lambda s: s
            mock_validator.validate.return_value = (False, "Invalid SQL")

            state = SQLWorkflowState(
                question="test",
                user_id="u",
                intent="",
                max_retries=2,
            )
            wf = SQLWorkflow()
            result = wf.invoke(state)

            assert result.success is False
            assert result.retry_count == 2
            assert result.validation_error == "Invalid SQL"


# ---------------------------------------------------------------------------
# Router decisions
# ---------------------------------------------------------------------------

class TestRouterDecisions:
    def test_route_after_cache_cache_hit(self):
        state = SQLWorkflowState(from_cache=True, cached_sql="SELECT 1")
        assert route_after_cache(state) == "execute_cached"

    def test_route_after_cache_cache_miss(self):
        state = SQLWorkflowState(from_cache=False)
        assert route_after_cache(state) == "load_schema"

    def test_route_after_validate_valid(self):
        state = SQLWorkflowState(sql_valid=True)
        assert route_after_validate(state) == "execute_sql"

    def test_route_after_validate_invalid(self):
        state = SQLWorkflowState(sql_valid=False)
        assert route_after_validate(state) == "increment_retry"

    def test_route_after_execute_success(self):
        state = SQLWorkflowState(error="")
        assert route_after_execute(state) == "semantic_validate"

    def test_route_after_execute_failure(self):
        state = SQLWorkflowState(error="DB error")
        assert route_after_execute(state) == "increment_retry"

    def test_route_after_semantic_valid(self):
        state = SQLWorkflowState(
            semantic_validation=SemanticSQLValidationResult(is_valid=True),
        )
        assert route_after_semantic(state) == "store_cache"

    def test_route_after_semantic_invalid(self):
        state = SQLWorkflowState(
            semantic_validation=SemanticSQLValidationResult(is_valid=False),
        )
        assert route_after_semantic(state) == "build_retry"

    def test_route_retry_can_retry(self):
        state = SQLWorkflowState(retry_count=1, max_retries=3)
        assert route_retry(state) == "regenerate_sql"

    def test_route_retry_exhausted(self):
        state = SQLWorkflowState(retry_count=3, max_retries=3)
        assert route_retry(state) == "exhausted"


# ---------------------------------------------------------------------------
# State propagation
# ---------------------------------------------------------------------------

class TestStatePropagation:
    @patch("app.workflows.sql_workflow.nodes.database")
    @patch("app.workflows.sql_workflow.nodes.openai_client")
    @patch("app.workflows.sql_workflow.nodes.semantic_cache")
    @patch("app.workflows.sql_workflow.nodes.schema_cache")
    def test_state_preserves_data(
        self,
        mock_schema,
        mock_sem_cache,
        mock_llm,
        mock_db,
        valid_semantic,
    ):
        mock_schema.get_schema.return_value = {"tables": {}, "relationships": [], "metadata": {}}
        mock_schema.format_schema_for_prompt.return_value = "schema"
        mock_sem_cache.lookup.return_value = None
        mock_llm.chat.return_value = "SELECT 1"
        mock_db.execute_query.return_value = [{"col": "val"}]

        state = SQLWorkflowState(
            question="show sales",
            user_id="user42",
            intent="Sales Analysis",
        )
        wf = SQLWorkflow(semantic_validator=valid_semantic)
        result = wf.invoke(state)

        assert result.success is True
        assert result.rows == [{"col": "val"}]

    @patch("app.workflows.sql_workflow.nodes.database")
    @patch("app.workflows.sql_workflow.nodes.openai_client")
    @patch("app.workflows.sql_workflow.nodes.semantic_cache")
    @patch("app.workflows.sql_workflow.nodes.schema_cache")
    def test_cached_sql_fallsthrough_to_llm(
        self,
        mock_schema,
        mock_sem_cache,
        mock_llm,
        mock_db,
        default_state,
        valid_semantic,
    ):
        mock_schema.get_schema.return_value = {"tables": {}, "relationships": [], "metadata": {}}
        mock_schema.format_schema_for_prompt.return_value = "schema"
        mock_sem_cache.lookup.return_value = {
            "sql": "SELECT bad_sql",
            "natural_query": "revenue",
            "similarity": 0.95,
        }
        call_count = 0

        def db_side_effect(sql, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("Cached query failed")
            return [{"total": 1000}]

        mock_db.execute_query.side_effect = db_side_effect
        mock_llm.chat.return_value = "SELECT SUM(amount) FROM sales"

        wf = SQLWorkflow(semantic_validator=valid_semantic)
        result = wf.invoke(default_state)

        assert result.success is True
        assert result.from_cache is False
        assert result.sql == "SELECT SUM(amount) FROM sales"


# ---------------------------------------------------------------------------
# Finish node
# ---------------------------------------------------------------------------

class TestFinishNode:
    def test_success_no_update(self):
        state = SQLWorkflowState(success=True)
        result = _finish_node(state)
        assert result == {}

    def test_failure_no_error_sets_default(self):
        state = SQLWorkflowState(success=False, error="")
        result = _finish_node(state)
        assert result == {"success": False, "error": "SQL generation failed"}

    def test_failure_with_error(self):
        state = SQLWorkflowState(success=False, error="DB error")
        result = _finish_node(state)
        assert result == {}


# ---------------------------------------------------------------------------
# Retry counter
# ---------------------------------------------------------------------------

class TestRetryCounter:
    def test_increment_retry_node(self):
        from app.workflows.sql_workflow.graph import _increment_retry_node
        state = SQLWorkflowState(retry_count=2)
        result = _increment_retry_node(state)
        assert result == {"retry_count": 3}


# ---------------------------------------------------------------------------
# SQLAgent backward compatibility
# ---------------------------------------------------------------------------

class TestSQLAgentIntegration:
    @patch("app.agents.sql_agent.SQLWorkflow")
    def test_agent_creates_workflow(self, mock_workflow_cls):
        from app.agents.sql_agent import SQLAgent
        agent = SQLAgent(max_retries=5)
        assert agent.max_retries == 5
        mock_workflow_cls.assert_called_once()

    @patch("app.agents.sql_agent.SQLWorkflow")
    def test_agent_invoke_passes_state(self, mock_workflow_cls):
        from app.agents.sql_agent import SQLAgent
        mock_wf = MagicMock()
        mock_wf.invoke.return_value = SQLWorkflowState(success=True, sql="SELECT 1")
        mock_workflow_cls.return_value = mock_wf

        agent = SQLAgent()
        result = agent.execute("test query")

        assert result.success is True
        assert result.sql == "SELECT 1"

    def test_to_result_converts_state(self):
        from app.agents.sql_agent import SQLAgent
        import time
        start = time.time()
        state = SQLWorkflowState(
            success=True,
            sql="SELECT 1",
            rows=[{"a": 1}],
            masked_rows=[{"a": 1}],
            from_cache=True,
            retry_count=0,
            error="",
        )
        result = SQLAgent._to_result(state, start)
        assert result.success is True
        assert result.sql == "SELECT 1"
        assert result.from_cache is True
        assert result.error is None

    def test_to_result_retries_exhausted(self):
        from app.agents.sql_agent import SQLAgent
        import time
        start = time.time()
        state = SQLWorkflowState(
            success=False,
            error="Last error detail",
            retry_count=3,
            max_retries=3,
        )
        result = SQLAgent._to_result(state, start)
        assert result.success is False
        assert "3 retries" in result.error
        assert "Last error detail" in result.error
