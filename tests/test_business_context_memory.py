"""Tests for BusinessContextMemory — deterministic, no LLM, no DB."""

from __future__ import annotations

import logging
from threading import Thread

logging.disable(logging.CRITICAL)

from app.memory.business_context import (
    BusinessContextState,
    BusinessContextMemory,
    business_context_memory,
)


def _defaults(session_id: str = "s1", **kwargs) -> BusinessContextState:
    return BusinessContextState(session_id=session_id, **kwargs)


class TestCreate:
    def test_create_returns_state(self):
        mem = BusinessContextMemory()
        state = mem.create("s1")
        assert isinstance(state, BusinessContextState)
        assert state.session_id == "s1"

    def test_create_stores_in_memory(self):
        mem = BusinessContextMemory()
        mem.create("s1")
        assert mem.exists("s1")

    def test_create_multiple_sessions(self):
        mem = BusinessContextMemory()
        mem.create("s1")
        mem.create("s2")
        assert mem.exists("s1")
        assert mem.exists("s2")

    def test_create_sets_updated_at(self):
        mem = BusinessContextMemory()
        state = mem.create("s1")
        assert state.updated_at is not None


class TestGet:
    def test_get_returns_stored_state(self):
        mem = BusinessContextMemory()
        created = mem.create("s1")
        loaded = mem.get("s1")
        assert loaded.session_id == "s1"
        assert loaded.updated_at == created.updated_at

    def test_get_unknown_session_returns_default(self):
        mem = BusinessContextMemory()
        state = mem.get("unknown")
        assert state.session_id == "unknown"
        assert state.intent is None
        assert state.metric is None
        assert state.entity is None
        assert state.last_sql is None
        assert state.filters == {}
        assert state.chart_requested is False

    def test_get_unknown_does_not_create(self):
        mem = BusinessContextMemory()
        mem.get("unknown")
        assert not mem.exists("unknown")


class TestUpdate:
    def test_update_overwrites_fields(self):
        mem = BusinessContextMemory()
        mem.create("s1")
        updated = _defaults("s1", metric="revenue", entity="product")
        mem.update("s1", updated)
        state = mem.get("s1")
        assert state.metric == "revenue"
        assert state.entity == "product"

    def test_update_refreshes_updated_at(self):
        mem = BusinessContextMemory()
        original = mem.create("s1")
        updated = _defaults("s1", metric="revenue")
        refreshed = mem.update("s1", updated)
        assert refreshed.updated_at >= original.updated_at

    def test_update_creates_if_not_exists(self):
        mem = BusinessContextMemory()
        state = _defaults("s1", metric="revenue")
        mem.update("s1", state)
        assert mem.exists("s1")
        assert mem.get("s1").metric == "revenue"

    def test_overwrite_state(self):
        mem = BusinessContextMemory()
        mem.create("s1")
        v1 = _defaults("s1", metric="revenue")
        mem.update("s1", v1)
        v2 = _defaults("s1", metric="profit")
        mem.update("s1", v2)
        assert mem.get("s1").metric == "profit"

    def test_overwrite_preserves_session_id(self):
        mem = BusinessContextMemory()
        mem.create("s1")
        state = _defaults("s1", metric="revenue")
        mem.update("s1", state)
        assert mem.get("s1").session_id == "s1"


class TestExists:
    def test_exists_true_after_create(self):
        mem = BusinessContextMemory()
        mem.create("s1")
        assert mem.exists("s1")

    def test_exists_false_before_create(self):
        mem = BusinessContextMemory()
        assert not mem.exists("s1")

    def test_exists_false_after_clear(self):
        mem = BusinessContextMemory()
        mem.create("s1")
        mem.clear("s1")
        assert not mem.exists("s1")


class TestClear:
    def test_clear_removes_session(self):
        mem = BusinessContextMemory()
        mem.create("s1")
        mem.clear("s1")
        assert not mem.exists("s1")

    def test_clear_unknown_session_no_error(self):
        mem = BusinessContextMemory()
        mem.clear("unknown")
        assert not mem.exists("unknown")

    def test_clear_keeps_other_sessions(self):
        mem = BusinessContextMemory()
        mem.create("s1")
        mem.create("s2")
        mem.clear("s1")
        assert not mem.exists("s1")
        assert mem.exists("s2")


class TestClearAll:
    def test_clear_all_removes_all(self):
        mem = BusinessContextMemory()
        mem.create("s1")
        mem.create("s2")
        mem.clear_all()
        assert not mem.exists("s1")
        assert not mem.exists("s2")

    def test_clear_all_empty_store_no_error(self):
        mem = BusinessContextMemory()
        mem.clear_all()


class TestSessionIsolation:
    def test_sessions_do_not_interfere(self):
        mem = BusinessContextMemory()
        mem.create("s1")
        mem.create("s2")

        s1 = _defaults("s1", metric="revenue")
        mem.update("s1", s1)
        s2 = _defaults("s2", metric="profit")
        mem.update("s2", s2)

        assert mem.get("s1").metric == "revenue"
        assert mem.get("s2").metric == "profit"

    def test_clear_one_does_not_affect_other(self):
        mem = BusinessContextMemory()
        mem.create("s1")
        mem.create("s2")
        mem.clear("s1")
        assert not mem.exists("s1")
        assert mem.exists("s2")


class TestSingleton:
    def test_business_context_memory_is_singleton(self):
        assert business_context_memory is not None
        assert isinstance(business_context_memory, BusinessContextMemory)

    def test_singleton_shares_state(self):
        business_context_memory.create("singleton_test")
        assert business_context_memory.exists("singleton_test")
        business_context_memory.clear("singleton_test")
        assert not business_context_memory.exists("singleton_test")


class TestThreadSafety:
    def test_concurrent_create(self):
        mem = BusinessContextMemory()
        results = []

        def worker(sid: str):
            mem.create(sid)
            results.append(mem.exists(sid))

        threads = [Thread(target=worker, args=(f"t{i}",)) for i in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert all(results)
        for i in range(10):
            assert mem.exists(f"t{i}")

    def test_concurrent_update(self):
        mem = BusinessContextMemory()
        mem.create("shared")

        def worker():
            s = mem.get("shared")
            s.metric = "revenue"
            mem.update("shared", s)

        threads = [Thread(target=worker) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert mem.get("shared").metric == "revenue"
