from __future__ import annotations

import logging
from typing import Optional

from app.constants.business_context_keywords import (
    TIME_KEYWORDS,
    _MONTH_NAMES,
    QUARTER_NAMES,
)
from app.memory.business_context.business_context_state import BusinessContextState
from app.memory.business_context.resolvers.base_resolver import BaseResolver

logger = logging.getLogger(__name__)


class TimeResolver(BaseResolver):
    _TIME_ONLY = {"only", "just"}

    def can_resolve(self, question: str, state: BusinessContextState) -> bool:
        if state.metric is None:
            return False
        return self._extract_time_spec(question.lower().strip()) is not None

    def resolve(self, question: str, state: BusinessContextState) -> str:
        q = question.lower().strip()
        spec = self._extract_time_spec(q)

        metric = state.metric
        group = state.group_by or ""
        time_p = state.time_period or ""

        base = f"{metric}"
        if group:
            base = f"{base} by {group}"

        if spec:
            if time_p:
                base = f"{base} for {spec} {time_p}"
            else:
                base = f"{base} for {spec}"
        elif time_p:
            base = f"{base} in {time_p}"

        logger.info(
            "\n%s\nTime Resolver\n%s\n\nDetected Pattern: %s\nPrevious Context: metric=%s group=%s time=%s\nGenerated Request: %s\n%s",
            "=" * 50, "=" * 50,
            q, metric, group or "-", time_p or "-", base,
            "=" * 50,
        )
        return base

    @staticmethod
    def _extract_time_spec(text: str) -> Optional[str]:
        for phrase in TIME_KEYWORDS:
            if " " in phrase and phrase in text:
                if phrase in _MONTH_NAMES:
                    return _MONTH_NAMES[phrase]
                if phrase in QUARTER_NAMES:
                    return QUARTER_NAMES[phrase]
        tokens = text.split()
        for token in tokens:
            t = token.strip(".,;:!?")
            if t in TimeResolver._TIME_ONLY:
                continue
            if t in _MONTH_NAMES:
                return _MONTH_NAMES[t]
            if t in QUARTER_NAMES:
                return QUARTER_NAMES[t]
        return None
