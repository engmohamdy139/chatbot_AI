from __future__ import annotations

import logging
from typing import Optional

from app.constants.business_context_keywords import COMPARE_KEYWORDS
from app.memory.business_context.business_context_state import BusinessContextState
from app.memory.business_context.resolvers.base_resolver import BaseResolver

logger = logging.getLogger(__name__)


class ComparisonResolver(BaseResolver):
    def can_resolve(self, question: str, state: BusinessContextState) -> bool:
        if state.metric is None:
            return False
        q = question.lower().strip()
        for kw in COMPARE_KEYWORDS:
            if kw in q:
                return True
        return False

    def resolve(self, question: str, state: BusinessContextState) -> str:
        q = question.lower().strip()
        year = self._extract_year(q)

        metric = state.metric
        group = state.group_by or ""
        time_p = state.time_period or ""

        base = f"{metric}"
        if group:
            base = f"{base} by {group}"
        if time_p:
            base = f"{base} in {time_p}"

        if year:
            resolved = f"compare {base} with {year}"
        else:
            resolved = f"compare {base} with previous period"

        logger.info(
            "\n%s\nComparison Resolver\n%s\n\nDetected Pattern: %s\nPrevious Context: metric=%s group=%s time=%s\nGenerated Request: %s\n%s",
            "=" * 50, "=" * 50,
            q, metric, group or "-", time_p or "-", resolved,
            "=" * 50,
        )
        return resolved

    @staticmethod
    def _extract_year(text: str) -> Optional[str]:
        tokens = text.split()
        for t in tokens:
            t_clean = t.strip(".,;:!?")
            if t_clean.isdigit() and len(t_clean) == 4:
                return t_clean
        return None
