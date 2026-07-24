from __future__ import annotations

import logging

from app.constants.business_context_keywords import FILTER_KEYWORDS
from app.memory.business_context.business_context_state import BusinessContextState
from app.memory.business_context.resolvers.base_resolver import BaseResolver

logger = logging.getLogger(__name__)


class FilterResolver(BaseResolver):
    def can_resolve(self, question: str, state: BusinessContextState) -> bool:
        if state.metric is None:
            return False
        q = question.lower().strip()
        if not q:
            return False
        q_no_punct = q.strip(".,;:!?")
        if q_no_punct.startswith("only"):
            rest = q_no_punct[4:].strip()
            if rest:
                return True
        tokens = q.split()
        return any(t.strip(".,;:!?") in FILTER_KEYWORDS for t in tokens)

    def resolve(self, question: str, state: BusinessContextState) -> str:
        q = question.lower().strip()

        metric = state.metric
        group = state.group_by or ""
        time_p = state.time_period or ""

        base = f"{metric}"
        if group:
            base = f"{base} by {group}"
        base = f"{base} {q}"
        if time_p:
            base = f"{base} in {time_p}"

        logger.info(
            "\n%s\nFilter Resolver\n%s\n\nDetected Pattern: %s\nPrevious Context: metric=%s group=%s time=%s\nGenerated Request: %s\n%s",
            "=" * 50, "=" * 50,
            q, metric, group or "-", time_p or "-", base,
            "=" * 50,
        )
        return base
