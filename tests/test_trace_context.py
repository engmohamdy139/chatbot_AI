"""Tests for TraceContext and Langfuse tracing via logging.py — no network calls."""

from __future__ import annotations

import logging
logging.disable(logging.CRITICAL)

from unittest.mock import MagicMock, patch

import pytest

from app.observability.trace_context import TraceContext, get_trace_context


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _reset_trace_ctx():
    get_trace_context().clear()
    yield
    get_trace_context().clear()


@pytest.fixture
def mock_langfuse():
    """Return (mock_client, mock_trace) with Langfuse enabled."""
    with patch("app.observability.trace_context.is_enabled", return_value=True):
        with patch("app.observability.trace_context.get_client") as mock_get:
            mock_client = MagicMock()
            mock_trace = MagicMock()
            mock_client.trace.return_value = mock_trace
            mock_get.return_value = mock_client
            yield mock_client, mock_trace


# ---------------------------------------------------------------------------
# TraceContext — disabled mode
# ---------------------------------------------------------------------------

class TestDisabled:
    def test_start_trace_noops_when_disabled(self):
        ctx = get_trace_context()
        ctx.start_trace(name="test", workflow_id="w1")
        assert ctx._trace is None

    def test_finish_trace_noops_when_disabled(self):
        ctx = get_trace_context()
        ctx.finish_trace()
        assert ctx._trace is None

    def test_start_span_noops_when_disabled(self):
        ctx = get_trace_context()
        ctx.start_span(name="node1")
        assert ctx._active_spans == {}

    def test_finish_span_noops_when_disabled(self):
        ctx = get_trace_context()
        ctx.finish_span(name="node1")

    def test_error_span_noops_when_disabled(self):
        ctx = get_trace_context()
        ctx.error_span(name="node1", error="err")

    def test_update_trace_noops_when_disabled(self):
        ctx = get_trace_context()
        ctx.update_trace(metadata={"k": "v"})


# ---------------------------------------------------------------------------
# TraceContext — enabled mode (trace lifecycle)
# ---------------------------------------------------------------------------

class TestTraceLifecycle:
    def test_start_trace_calls_langfuse(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        ctx = get_trace_context()
        ctx.start_trace(name="SQL Workflow", workflow_id="wf-1", session_id="s-1", metadata={"q": "test"})

        mock_client.trace.assert_called_once_with(
            name="SQL Workflow",
            metadata={"workflow_id": "wf-1", "session_id": "s-1", "q": "test"},
        )
        assert ctx._trace is mock_trace
        assert ctx.workflow_id == "wf-1"
        assert ctx.session_id == "s-1"

    def test_finish_trace_calls_update(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        ctx = get_trace_context()
        ctx.start_trace(name="t", workflow_id="w1")
        ctx.finish_trace(metadata={"status": "SUCCESS", "duration_ms": 100})

        mock_trace.update.assert_called_once_with(
            metadata={"status": "SUCCESS", "duration_ms": 100},
        )

    def test_finish_trace_clears_state(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        ctx = get_trace_context()
        ctx.start_trace(name="t", workflow_id="w1")
        ctx.finish_trace()

        assert ctx._trace is None
        assert ctx._active_spans == {}

    def test_update_trace_calls_update(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        ctx = get_trace_context()
        ctx.start_trace(name="t", workflow_id="w1")
        ctx.update_trace(metadata={"retry_attempt": 1})

        mock_trace.update.assert_called_with(
            metadata={"retry_attempt": 1},
        )


# ---------------------------------------------------------------------------
# TraceContext — enabled mode (span lifecycle)
# ---------------------------------------------------------------------------

class TestSpanLifecycle:
    def test_start_span_creates_span(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        mock_span = MagicMock()
        mock_trace.span.return_value = mock_span

        ctx = get_trace_context()
        ctx.start_trace(name="t", workflow_id="w1")
        ctx.start_span(name="Normalize Query", metadata={"key": "val"})

        mock_trace.span.assert_called_once_with(
            name="Normalize Query",
            metadata={
                "workflow_id": "w1",
                "session_id": "",
                "node_name": "Normalize Query",
                "key": "val",
            },
        )
        assert ctx._active_spans["Normalize Query"] is mock_span

    def test_finish_span_ends_span(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        mock_span = MagicMock()
        mock_trace.span.return_value = mock_span

        ctx = get_trace_context()
        ctx.start_trace(name="t", workflow_id="w1")
        ctx.start_span(name="node1")
        ctx.finish_span(name="node1", metadata={"duration_ms": 5})

        mock_span.end.assert_called_once_with(
            metadata={"status": "success", "duration_ms": 5},
        )
        assert "node1" not in ctx._active_spans

    def test_error_span_sets_error_level(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        mock_span = MagicMock()
        mock_trace.span.return_value = mock_span

        ctx = get_trace_context()
        ctx.start_trace(name="t", workflow_id="w1")
        ctx.start_span(name="node1")
        ctx.error_span(name="node1", error="DB error", metadata={"duration_ms": 10})

        mock_span.end.assert_called_once_with(
            level="ERROR",
            metadata={"status": "error", "error": "DB error", "duration_ms": 10},
        )

    def test_start_span_noop_without_trace(self, mock_langfuse):
        ctx = get_trace_context()
        ctx.start_span(name="node1")
        assert ctx._active_spans == {}

    def test_finish_span_noop_for_unknown_span(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        ctx = get_trace_context()
        ctx.start_trace(name="t", workflow_id="w1")
        ctx.finish_span(name="nonexistent")


# ---------------------------------------------------------------------------
# TraceContext — singleton
# ---------------------------------------------------------------------------

class TestSingleton:
    def test_get_trace_context_returns_same_instance(self):
        ctx1 = get_trace_context()
        ctx2 = get_trace_context()
        assert ctx1 is ctx2

    def test_clear_resets_state(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        ctx = get_trace_context()
        ctx.start_trace(name="t", workflow_id="w1")
        ctx.clear()
        assert ctx._trace is None
        assert ctx._active_spans == {}
        assert ctx.workflow_id == ""
        assert ctx.session_id == ""


# ---------------------------------------------------------------------------
# TraceContext — error handling (exceptions never propagate)
# ---------------------------------------------------------------------------

class TestErrorHandling:
    def test_start_trace_exception_logged_not_raised(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        mock_client.trace.side_effect = RuntimeError("boom")
        ctx = get_trace_context()
        # Should not raise
        ctx.start_trace(name="t", workflow_id="w1")
        # After failure, state should be clean
        assert ctx._trace is None

    def test_finish_trace_exception_logged_not_raised(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        ctx = get_trace_context()
        ctx.start_trace(name="t", workflow_id="w1")
        mock_trace.update.side_effect = RuntimeError("boom")
        ctx.finish_trace()
        # Should not raise, and state should still clear
        assert ctx._trace is None

    def test_start_span_exception_logged_not_raised(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        mock_trace.span.side_effect = RuntimeError("boom")
        ctx = get_trace_context()
        ctx.start_trace(name="t", workflow_id="w1")
        ctx.start_span(name="node1")
        assert ctx._active_spans == {}


# ---------------------------------------------------------------------------
# logging.py integration — Langfuse enabled
# ---------------------------------------------------------------------------

class TestLoggingIntegration:
    def test_log_workflow_start_creates_trace(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        from app.workflows.sql_workflow.logging import log_workflow_start
        from app.workflows.sql_workflow.state import SQLWorkflowState

        state = SQLWorkflowState(question="show revenue")
        log_workflow_start(state, workflow_id="wf-1", session_id="s-1")

        mock_client.trace.assert_called_once()
        call_kwargs = mock_client.trace.call_args[1]
        assert call_kwargs["name"] == "SQL Workflow"
        assert call_kwargs["metadata"]["question"] == "show revenue"
        assert call_kwargs["metadata"]["workflow_id"] == "wf-1"

    def test_log_workflow_finish_ends_trace(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        from app.workflows.sql_workflow.logging import log_workflow_finish
        from app.workflows.sql_workflow.state import SQLWorkflowState

        state = SQLWorkflowState(success=True, retry_count=0)
        ctx = get_trace_context()
        ctx.start_trace(name="SQL Workflow", workflow_id="w1")

        log_workflow_finish(state, duration_ms=100)

        mock_trace.update.assert_called_once()
        meta = mock_trace.update.call_args[1]["metadata"]
        assert meta["status"] == "SUCCESS"
        assert meta["duration_ms"] == 100
        assert meta["retry_count"] == 0

    def test_log_node_start_creates_span(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        mock_span = MagicMock()
        mock_trace.span.return_value = mock_span
        from app.workflows.sql_workflow.logging import log_node_start

        ctx = get_trace_context()
        ctx.start_trace(name="SQL Workflow", workflow_id="w1")

        log_node_start("Normalize Query")

        mock_trace.span.assert_called_with(
            name="Normalize Query",
            metadata={"workflow_id": "w1", "session_id": "", "node_name": "Normalize Query"},
        )

    def test_log_node_success_ends_span_with_metadata(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        mock_span = MagicMock()
        mock_trace.span.return_value = mock_span
        from app.workflows.sql_workflow.logging import log_node_success, log_node_start

        ctx = get_trace_context()
        ctx.start_trace(name="SQL Workflow", workflow_id="w1")
        log_node_start("Semantic Cache")
        log_node_success("Semantic Cache", duration_ms=5, **{"Cache Hit": "YES", "Similarity": "0.950"})

        mock_span.end.assert_called_once_with(
            metadata={
                "status": "success",
                "duration_ms": 5,
                "Cache Hit": "YES",
                "Similarity": "0.950",
            },
        )

    def test_log_node_error_ends_span_with_error(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        mock_span = MagicMock()
        mock_trace.span.return_value = mock_span
        from app.workflows.sql_workflow.logging import log_node_error, log_node_start

        ctx = get_trace_context()
        ctx.start_trace(name="SQL Workflow", workflow_id="w1")
        log_node_start("Execute SQL")
        log_node_error("Execute SQL", duration_ms=20, error="DB timeout", **{"Rows": "0"})

        mock_span.end.assert_called_once_with(
            level="ERROR",
            metadata={
                "status": "error",
                "error": "DB timeout",
                "duration_ms": 20,
                "Rows": "0",
            },
        )

    def test_log_node_retry_updates_trace(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        from app.workflows.sql_workflow.logging import log_node_retry

        ctx = get_trace_context()
        ctx.start_trace(name="SQL Workflow", workflow_id="w1")

        log_node_retry("SQL Regeneration", attempt=1, max_retries=3, error="Invalid SQL")

        mock_trace.update.assert_called_with(
            metadata={"retry_attempt": 1, "retry_max": 3, "retry_error": "Invalid SQL"},
        )

    def test_one_trace_per_workflow(self, mock_langfuse):
        mock_client, mock_trace = mock_langfuse
        from app.workflows.sql_workflow.logging import (
            log_node_start,
            log_node_success,
            log_node_error,
            log_node_retry,
            log_workflow_finish,
            log_workflow_start,
        )
        from app.workflows.sql_workflow.state import SQLWorkflowState

        state = SQLWorkflowState(question="show sales", intent="Sales")
        log_workflow_start(state, workflow_id="wf-1", session_id="s-1")

        assert mock_client.trace.call_count == 1

        state2 = SQLWorkflowState(success=True, retry_count=0)
        log_workflow_finish(state2, duration_ms=50)

        assert mock_trace.update.call_count == 1


# ---------------------------------------------------------------------------
# logging.py integration — Langfuse disabled (no trace/span calls)
# ---------------------------------------------------------------------------

class TestLoggingDisabled:
    def test_no_traces_when_disabled(self):
        from app.workflows.sql_workflow.logging import log_workflow_start
        from app.workflows.sql_workflow.state import SQLWorkflowState

        ctx = get_trace_context()
        ctx.clear()

        state = SQLWorkflowState(question="test", user_id="u")
        log_workflow_start(state, workflow_id="w1", session_id="s1")

        assert ctx._trace is None
