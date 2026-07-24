"""Tests for LLM observer — no network calls, Langfuse mocked."""

from __future__ import annotations

import logging
logging.disable(logging.CRITICAL)

from unittest.mock import MagicMock, patch

import pytest

from app.observability.llm_observer import observe_llm_call


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _reset_trace_ctx():
    from app.observability.trace_context import get_trace_context
    get_trace_context().clear()
    yield
    get_trace_context().clear()


@pytest.fixture
def mock_trace():
    """Return a MagicMock trace usable for generation assertions."""
    trace = MagicMock()
    gen = MagicMock()
    trace.generation.return_value = gen
    return trace


def _setup_enabled_context(trace):
    """Set up the module-level TraceContext with an active trace."""
    from app.observability.trace_context import get_trace_context
    ctx = get_trace_context()
    ctx.workflow_id = "wf-1"
    ctx.session_id = "s-1"
    ctx._trace = trace


# ---------------------------------------------------------------------------
# Disabled mode (no active trace — should be the default state)
# ---------------------------------------------------------------------------

class TestDisabled:
    def test_returns_callable_result(self):
        result = observe_llm_call(
            operation="test_op",
            model="test-model",
            callable=lambda: "hello",
        )
        assert result == "hello"

    def test_no_generation_when_no_trace(self):
        with patch("app.observability.llm_observer.get_trace_context") as mock_get:
            ctx = MagicMock()
            ctx._trace = None
            mock_get.return_value = ctx
            result = observe_llm_call(
                operation="test_op",
                model="test-model",
                callable=lambda: "ok",
            )
            mock_get.assert_called_once()
            assert result == "ok"

    def test_exception_still_propagates(self):
        with pytest.raises(RuntimeError, match="boom"):
            observe_llm_call(
                operation="test_op",
                model="test-model",
                callable=lambda: (_ for _ in ()).throw(RuntimeError("boom")),
            )


# ---------------------------------------------------------------------------
# Enabled mode (active trace present)
# ---------------------------------------------------------------------------

class TestEnabled:
    def test_creates_generation_on_trace(self, mock_trace):
        _setup_enabled_context(mock_trace)

        result = observe_llm_call(
            operation="generate_sql",
            model="llama-3.3-70b-versatile",
            prompt=[{"role": "user", "content": "hello"}],
            callable=lambda: "SELECT 1",
        )

        assert result == "SELECT 1"
        mock_trace.generation.assert_called_once()
        call_kwargs = mock_trace.generation.call_args[1]
        assert call_kwargs["name"] == "generate_sql"
        assert call_kwargs["model"] == "llama-3.3-70b-versatile"
        assert call_kwargs["input"] == [{"role": "user", "content": "hello"}]
        assert call_kwargs["metadata"]["workflow_id"] == "wf-1"
        assert call_kwargs["metadata"]["session_id"] == "s-1"
        assert call_kwargs["metadata"]["operation"] == "generate_sql"

    def test_ends_generation_with_success(self, mock_trace):
        _setup_enabled_context(mock_trace)
        gen = mock_trace.generation.return_value

        observe_llm_call(
            operation="test",
            model="m",
            callable=lambda: "result",
        )

        gen.end.assert_called_once()
        end_kwargs = gen.end.call_args[1]
        assert end_kwargs["output"] == "result"
        assert end_kwargs["metadata"]["success"] is True
        assert "duration_ms" in end_kwargs["metadata"]

    def test_includes_extra_metadata(self, mock_trace):
        _setup_enabled_context(mock_trace)
        gen = mock_trace.generation.return_value

        observe_llm_call(
            operation="test",
            model="m",
            callable=lambda: "ok",
            metadata={"prompt_size": 100, "rows": 5},
        )

        start_meta = mock_trace.generation.call_args[1]["metadata"]
        assert start_meta["prompt_size"] == 100

        end_meta = gen.end.call_args[1]["metadata"]
        assert end_meta["rows"] == 5

    def test_prompt_optional(self, mock_trace):
        _setup_enabled_context(mock_trace)

        observe_llm_call(
            operation="test",
            model="m",
            callable=lambda: "ok",
        )

        call_kwargs = mock_trace.generation.call_args[1]
        assert "input" not in call_kwargs or call_kwargs["input"] is None


# ---------------------------------------------------------------------------
# Exception handling
# ---------------------------------------------------------------------------

class TestExceptions:
    def test_re_raises_callable_exception(self, mock_trace):
        _setup_enabled_context(mock_trace)

        with pytest.raises(ValueError, match="fail"):
            observe_llm_call(
                operation="test",
                model="m",
                callable=lambda: (_ for _ in ()).throw(ValueError("fail")),
            )

    def test_records_failure_in_generation(self, mock_trace):
        _setup_enabled_context(mock_trace)
        gen = mock_trace.generation.return_value

        with pytest.raises(ValueError):
            observe_llm_call(
                operation="test",
                model="m",
                callable=lambda: (_ for _ in ()).throw(ValueError("fail")),
            )

        gen.end.assert_called_once()
        end_kwargs = gen.end.call_args[1]
        assert end_kwargs["metadata"]["success"] is False
        assert "fail" in end_kwargs["metadata"]["error"]

    def test_langfuse_error_does_not_propagate(self, mock_trace):
        mock_trace.generation.side_effect = RuntimeError("langfuse boom")
        _setup_enabled_context(mock_trace)

        result = observe_llm_call(
            operation="test",
            model="m",
            callable=lambda: "still works",
        )

        assert result == "still works"


# ---------------------------------------------------------------------------
# Node name mapping consistency
# ---------------------------------------------------------------------------

class TestNodeNames:
    def test_all_node_names_are_mapped(self):
        from app.workflows.sql_workflow.logging import NODE_NAMES

        assert "normalize_dates" in NODE_NAMES
        assert NODE_NAMES["generate_sql"] == "SQL Generation"
        assert NODE_NAMES["execute_sql"] == "Execute SQL"


# ---------------------------------------------------------------------------
# Smoke test — observe_llm_call exported from package
# ---------------------------------------------------------------------------

class TestPackageExport:
    def test_exported_from_observability(self):
        from app.observability import observe_llm_call as exported
        assert exported is observe_llm_call
