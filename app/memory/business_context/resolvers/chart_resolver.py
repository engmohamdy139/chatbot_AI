from __future__ import annotations

import logging

from app.constants.business_context_keywords import CHART_KEYWORDS
from app.memory.business_context.business_context_state import BusinessContextState
from app.memory.business_context.resolvers.base_resolver import BaseResolver

logger = logging.getLogger(__name__)


class ChartResolver(BaseResolver):
    def can_resolve(self, question: str, state: BusinessContextState) -> bool:
        if state.metric is None:
            return False
        q = question.lower().strip()
        for kw in CHART_KEYWORDS:
            if kw in q:
                return True
        return False

    def resolve(self, question: str, state: BusinessContextState) -> str:
        q = question.lower().strip()

        metric = state.metric
        group = state.group_by or ""
        time_p = state.time_period or ""

        base = f"show {metric} chart"
        if group:
            base = f"show {metric} by {group} chart"
        if time_p:
            base = f"{base} for {time_p}"

        logger.info(
            "\n%s\nChart Resolver\n%s\n\nDetected Pattern: %s\nPrevious Context: metric=%s group=%s time=%s\nGenerated Request: %s\n%s",
            "=" * 50, "=" * 50,
            q, metric, group or "-", time_p or "-", base,
            "=" * 50,
        )
        return base
