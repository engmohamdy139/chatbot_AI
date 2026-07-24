"""Tests for BusinessContextManager — orchestration layer."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional
from unittest.mock import MagicMock, create_autospec

logging.disable(logging.CRITICAL)

import pytest

from app.memory.business_context import (
    BusinessContextManager,
    BusinessContextMemory,
    BusinessContextResolver,
    BusinessContextState,
    business_context_manager,
)


@dataclass
class FakeAnalysis:
    intent: str = "Revenue Analysis"
    rewritten_query: str = ""
    requires_clarification: bool = False
    clarification_question: Optional[str] = None
    confidence: float = 0.95


@pytest.fixture
def fresh_memory() -> BusinessContextMemory:
    return BusinessContextMemory()


@pytest.fixture
def fake_resolver() -> BusinessContextResolver:
    r = create_autospec(BusinessContextResolver)
    r.resolve.return_value = "resolved question"
    return r


@pytest.fixture
def manager(fresh_memory: BusinessContextMemory) -> BusinessContextManager:
    return BusinessContextManager(memory=fresh_memory)


# ===================================================================
# resolve
# ===================================================================


class TestResolve:
    def test_resolve_returns_question_unchanged_when_no_context(self, manager: BusinessContextManager):
        result = manager.resolve("s1", "show revenue")
        assert result == "show revenue"

    def test_resolve_loads_memory(self, manager: BusinessContextManager):
        result = manager.resolve("new_session", "hello")
        assert result is not None

    def test_resolve_empty_question(self, manager: BusinessContextManager):
        assert manager.resolve("s1", "") == ""
        assert manager.resolve("s1", "   ") == "   "

    def test_resolve_with_context_changes_question(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(intent="Revenue Analysis"), "monthly revenue for 2024")
        result = manager.resolve("s1", "use profit instead")
        assert "profit" in result.lower()
        assert "month" in result.lower() or "monthly" in result.lower()

    def test_resolve_without_state_returns_original(self, manager: BusinessContextManager):
        result = manager.resolve("unknown", "draw it")
        assert result == "draw it"

    def test_resolve_comparison(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(intent="Revenue Analysis"), "monthly revenue 2024")
        result = manager.resolve("s1", "compare with 2023")
        assert "compare" in result.lower()
        assert "2023" in result

    def test_resolve_draw_chart(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(intent="Revenue Analysis"), "monthly revenue")
        result = manager.resolve("s1", "draw it")
        assert "chart" in result.lower()

    def test_resolve_filter_only(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(intent="Revenue Analysis"), "revenue 2024")
        result = manager.resolve("s1", "only premium customers")
        assert "premium" in result.lower()


# ===================================================================
# update
# ===================================================================


class TestUpdate:
    def test_update_sets_intent(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(intent="Profit Analysis"), "profit")
        state = manager.get_state("s1")
        assert state.intent == "Profit Analysis"

    def test_update_sets_metric_from_question(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(), "monthly revenue")
        state = manager.get_state("s1")
        assert state.metric == "revenue"

    def test_update_sets_group_by(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(), "monthly revenue")
        state = manager.get_state("s1")
        assert state.group_by == "month"

    def test_update_sets_time_period(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(), "revenue 2024")
        state = manager.get_state("s1")
        assert state.time_period == "2024"

    def test_update_sets_last_question(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(), "monthly revenue 2024")
        state = manager.get_state("s1")
        assert state.last_question == "monthly revenue 2024"

    def test_update_multiple_times(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(intent="Revenue"), "monthly revenue 2024")
        manager.update("s1", FakeAnalysis(intent="Profit"), "quarterly profit 2023")
        state = manager.get_state("s1")
        assert state.intent == "Profit"
        assert state.metric == "profit"
        assert state.group_by == "quarter"
        assert state.time_period == "2023"

    def test_update_preserves_intent_when_not_overwritten(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(intent="Revenue"), "revenue 2024")
        manager.update("s1", FakeAnalysis(intent="Revenue"), "revenue")  # no time period in question
        state = manager.get_state("s1")
        assert state.time_period == "2024"

    def test_update_overwrites_metric(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(), "revenue 2024")
        manager.update("s1", FakeAnalysis(), "profit 2023")
        state = manager.get_state("s1")
        assert state.metric == "profit"

    def test_update_overwrites_time(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(), "revenue 2024")
        manager.update("s1", FakeAnalysis(), "revenue 2025")
        state = manager.get_state("s1")
        assert state.time_period == "2025"

    def test_update_does_not_overwrite_with_none(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(intent="Revenue"), "revenue 2024")
        manager.update("s1", FakeAnalysis(intent=None), "revenue")
        state = manager.get_state("s1")
        assert state.intent == "Revenue"

    def test_update_without_analysis_keeps_previous(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(intent="Revenue"), "revenue 2024")
        manager.update("s1", None, "revenue")
        state = manager.get_state("s1")
        assert state.intent == "Revenue"

    def test_update_quarterly_group(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(), "quarterly revenue")
        state = manager.get_state("s1")
        assert state.group_by == "quarter"

    def test_update_group_by_store(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(), "revenue by store")
        state = manager.get_state("s1")
        assert state.group_by == "store"


# ===================================================================
# clear
# ===================================================================


class TestClear:
    def test_clear_removes_state(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(), "revenue")
        assert manager.get_state("s1").metric == "revenue"
        manager.clear("s1")
        state = manager.get_state("s1")
        assert state.metric is None

    def test_clear_unknown_session_no_error(self, manager: BusinessContextManager):
        manager.clear("unknown")


# ===================================================================
# get_state
# ===================================================================


class TestGetState:
    def test_get_state_returns_default_when_no_state(self, manager: BusinessContextManager):
        state = manager.get_state("unknown")
        assert state.session_id == "unknown"
        assert state.metric is None

    def test_get_state_returns_updated_values(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(intent="Profit"), "profit 2024")
        state = manager.get_state("s1")
        assert state.intent == "Profit"
        assert state.metric == "profit"
        assert state.time_period == "2024"


# ===================================================================
# Multiple sessions
# ===================================================================


class TestMultipleSessions:
    def test_sessions_are_isolated(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(intent="Revenue"), "revenue 2024")
        manager.update("s2", FakeAnalysis(intent="Profit"), "profit 2023")
        assert manager.get_state("s1").metric == "revenue"
        assert manager.get_state("s2").metric == "profit"
        assert manager.get_state("s1").time_period == "2024"
        assert manager.get_state("s2").time_period == "2023"

    def test_clear_one_does_not_affect_other(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(), "revenue")
        manager.update("s2", FakeAnalysis(), "profit")
        manager.clear("s1")
        assert manager.get_state("s1").metric is None
        assert manager.get_state("s2").metric == "profit"


# ===================================================================
# Integration flow
# ===================================================================


class TestIntegrationFlow:
    def test_resolve_then_update_round_trip(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(intent="Revenue"), "monthly revenue 2024")
        resolved = manager.resolve("s1", "use profit instead")
        assert "profit" in resolved.lower()
        assert "month" in resolved.lower()

    def test_resolve_then_update_overwrites(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(intent="Revenue"), "monthly revenue 2024")
        manager.resolve("s1", "use profit instead")
        manager.update("s1", FakeAnalysis(intent="Profit"), "monthly profit 2023")
        state = manager.get_state("s1")
        assert state.metric == "profit"
        assert state.time_period == "2023"

    def test_full_flow(self, manager: BusinessContextManager):
        q1 = manager.resolve("s1", "show monthly revenue for 2024")
        assert "revenue" in q1.lower()
        manager.update("s1", FakeAnalysis(intent="Revenue Analysis"), q1)

        q2 = manager.resolve("s1", "use profit instead")
        assert "profit" in q2.lower()

    def test_chain_of_updates(self, manager: BusinessContextManager):
        manager.update("s1", FakeAnalysis(), "revenue 2024")
        manager.update("s1", FakeAnalysis(intent="Profit"), "profit 2023")
        manager.update("s1", FakeAnalysis(intent="Sales"), "sales 2022")
        state = manager.get_state("s1")
        assert state.intent == "Sales"
        assert state.metric == "revenue"
        assert state.time_period == "2022"


# ===================================================================
# Logging
# ===================================================================


class TestLogging:
    def test_update_logs_fields(self, manager: BusinessContextManager, caplog):
        logging.disable(logging.NOTSET)
        caplog.set_level(logging.INFO)
        manager.update("s1", FakeAnalysis(intent="Revenue Analysis"), "monthly revenue 2024")
        assert any("Business Context Manager" in msg for msg in caplog.messages)
        assert any("metric: revenue" in msg for msg in caplog.messages)
        assert any("group_by: month" in msg for msg in caplog.messages)

    def test_resolve_logs_when_changed(self, manager: BusinessContextManager, caplog):
        logging.disable(logging.NOTSET)
        caplog.set_level(logging.INFO)
        manager.update("s1", FakeAnalysis(), "monthly revenue 2024")
        manager.resolve("s1", "use profit instead")
        assert any("Resolved Question" in msg for msg in caplog.messages)
