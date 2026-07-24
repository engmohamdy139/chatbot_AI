from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, Optional

from app.constants.business_glossary import BUSINESS_GLOSSARY, canonical_term
from app.memory.business_context.business_context_memory import (
    BusinessContextMemory,
    business_context_memory,
)
from app.memory.business_context.business_context_resolver import (
    BusinessContextResolver,
    business_context_resolver,
)
from app.memory.business_context.business_context_state import BusinessContextState

logger = logging.getLogger(__name__)

_METRIC_CANONICALS = set(BUSINESS_GLOSSARY.keys())

_GROUP_KEYWORDS = {
    "month", "monthly", "quarter", "quarterly", "year", "yearly",
    "day", "daily", "week", "weekly",
    "store", "stores", "product", "products", "customer", "customers",
    "category", "categories", "brand", "city", "region",
}

_MONTH_TOKENS = {
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
}

_QUARTER_TOKENS = {"q1", "q2", "q3", "q4", "quarter"}


class BusinessContextManager:
    def __init__(
        self,
        memory: Optional[BusinessContextMemory] = None,
        resolver: Optional[BusinessContextResolver] = None,
    ) -> None:
        self._memory = memory or business_context_memory
        self._resolver = resolver or business_context_resolver

    def resolve(self, session_id: str, question: str) -> str:
        if not question or not question.strip():
            return question
        state = self._memory.get(session_id)
        resolved = self._resolver.resolve(question, state)

        if resolved != question:
            logger.info(
                "\n%s\nBusiness Context Manager\n%s\n"
                "\nSession: %s\nOriginal Question: %s\nResolved Question: %s\n%s",
                "=" * 50, "=" * 50,
                session_id, question, resolved, "=" * 50,
            )
        return resolved

    def update(
        self,
        session_id: str,
        analysis: Any,
        question: str,
    ) -> BusinessContextState:
        state = self._memory.get(session_id)

        intent = getattr(analysis, "intent", None) if analysis else None
        if intent:
            state.intent = intent

        if analysis:
            metric = getattr(analysis, "metric", None)
            if metric:
                state.metric = metric
            group_by = getattr(analysis, "group_by", None)
            if group_by:
                state.group_by = group_by
            time_period = getattr(analysis, "time_period", None)
            if time_period:
                state.time_period = time_period

        self._update_field_from_question(state, question)

        state.updated_at = datetime.now()
        state.last_question = question

        self._memory.update(session_id, state)

        updated_fields = self._format_updated_fields(state)
        logger.info(
            "\n%s\nBusiness Context Manager\n%s\n"
            "\nSession: %s\nUpdated Fields:\n%s\nCurrent State: intent=%s metric=%s group=%s time=%s\n%s",
            "=" * 50, "=" * 50,
            session_id, updated_fields,
            state.intent or "-", state.metric or "-",
            state.group_by or "-", state.time_period or "-",
            "=" * 50,
        )
        return state

    def clear(self, session_id: str) -> None:
        self._memory.clear(session_id)
        logger.info(
            "\n%s\nBusiness Context Manager\n%s\n\nSession: %s\nAction: Cleared\n%s",
            "=" * 50, "=" * 50, session_id, "=" * 50,
        )

    def get_state(self, session_id: str) -> BusinessContextState:
        return self._memory.get(session_id)

    def _update_field_from_question(
        self,
        state: BusinessContextState,
        question: str,
    ) -> None:
        q = question.lower().strip()
        tokens = q.split()

        metric = self._extract_metric(tokens)
        if metric and metric != state.metric:
            state.metric = metric

        group_by = self._extract_group_by(q, tokens)
        if group_by and group_by != state.group_by:
            state.group_by = group_by

        time_period = self._extract_time_period(tokens)
        if time_period and time_period != state.time_period:
            state.time_period = time_period

    @staticmethod
    def _extract_metric(tokens):
        for token in tokens:
            t = token.strip(".,;:!?")
            canonical = canonical_term(t)
            if canonical in _METRIC_CANONICALS:
                return canonical
        return None

    @staticmethod
    def _extract_group_by(text, tokens):
        by_idx = None
        for i, token in enumerate(tokens):
            if token == "by" and i + 1 < len(tokens):
                by_idx = i
                break

        if by_idx is not None:
            next_token = tokens[by_idx + 1].strip(".,;:!?")
            if next_token in _GROUP_KEYWORDS:
                return next_token

        for token in tokens:
            t = token.strip(".,;:!?")
            if t == "daily":
                return "day"
            if t in ("monthly", "quarterly", "yearly", "weekly"):
                return t.replace("ly", "")
            if t == "per":
                return "unit"

        return None

    @staticmethod
    def _extract_time_period(tokens):
        skip_next = False
        for token in tokens:
            if token == "by":
                skip_next = True
                continue
            if skip_next:
                skip_next = False
                continue
            t = token.strip(".,;:!?")
            if t.isdigit() and len(t) == 4:
                return t
            if t in _MONTH_TOKENS:
                return t.capitalize()
            if t in _QUARTER_TOKENS:
                return t.upper()

        return None

    @staticmethod
    def _format_updated_fields(state: BusinessContextState) -> str:
        lines = []
        for field in ("intent", "metric", "group_by", "time_period", "entity", "comparison"):
            val = getattr(state, field, None)
            if val:
                lines.append(f"  {field}: {val}")
        return "\n".join(lines) if lines else "  (no fields updated)"


business_context_manager = BusinessContextManager()
