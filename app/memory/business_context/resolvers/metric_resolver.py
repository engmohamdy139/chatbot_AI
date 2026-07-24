from __future__ import annotations

import logging
from typing import Optional

from app.constants.business_context_keywords import INSTEAD_KEYWORDS, METRIC_TRIGGER_KEYWORDS
from app.constants.business_glossary import BUSINESS_GLOSSARY, canonical_term
from app.memory.business_context.business_context_state import BusinessContextState
from app.memory.business_context.resolvers.base_resolver import BaseResolver

logger = logging.getLogger(__name__)


class MetricResolver(BaseResolver):
    def can_resolve(self, question: str, state: BusinessContextState) -> bool:
        if state.metric is None:
            return False
        q = question.lower().strip()
        has_instead = any(kw in q for kw in INSTEAD_KEYWORDS)
        has_trigger = any(q.startswith(kw) or f" {kw} " in f" {q} " for kw in METRIC_TRIGGER_KEYWORDS)
        if not (has_instead or has_trigger):
            return False
        return self._extract_metric(q, state.metric) is not None

    def resolve(self, question: str, state: BusinessContextState) -> str:
        q = question.lower().strip()
        new_metric = self._extract_metric(q, state.metric)

        if new_metric is None:
            return q

        metric = new_metric
        group = state.group_by or ""
        time_p = state.time_period or ""

        base = f"{metric}"
        if group:
            base = f"{base} by {group}"
        if time_p:
            base = f"{base} in {time_p}"

        logger.info(
            "\n%s\nMetric Resolver\n%s\n\nDetected Pattern: %s\nPrevious Context: metric=%s group=%s time=%s\nGenerated Request: %s\n%s",
            "=" * 50, "=" * 50,
            q, state.metric, group or "-", time_p or "-", base,
            "=" * 50,
        )
        return base

    @staticmethod
    def _extract_metric(text: str, current_metric: str) -> Optional[str]:
        tokens = text.split()
        for token in tokens:
            t = token.strip(".,;:!?")
            canonical = canonical_term(t)
            if canonical in BUSINESS_GLOSSARY and canonical != current_metric:
                return canonical
        return None
