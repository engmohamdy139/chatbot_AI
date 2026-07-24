from __future__ import annotations

import logging
from typing import List

from app.memory.business_context.business_context_state import BusinessContextState
from app.memory.business_context.resolvers.base_resolver import BaseResolver
from app.memory.business_context.resolvers.comparison_resolver import ComparisonResolver
from app.memory.business_context.resolvers.metric_resolver import MetricResolver
from app.memory.business_context.resolvers.time_resolver import TimeResolver
from app.memory.business_context.resolvers.entity_resolver import EntityResolver
from app.memory.business_context.resolvers.filter_resolver import FilterResolver
from app.memory.business_context.resolvers.chart_resolver import ChartResolver

logger = logging.getLogger(__name__)


class BusinessContextResolver:
    def __init__(self) -> None:
        self._resolvers: List[BaseResolver] = [
            ComparisonResolver(),
            MetricResolver(),
            TimeResolver(),
            EntityResolver(),
            FilterResolver(),
            ChartResolver(),
        ]

    def resolve(self, question: str, state: BusinessContextState) -> str:
        q = question.strip()
        if not q:
            return q

        for resolver in self._resolvers:
            if resolver.can_resolve(q, state):
                resolved = resolver.resolve(q, state)
                logger.info(
                    "\n%s\nBusiness Context Resolver\n%s\n"
                    "\nOriginal Question: %s\nMatched Resolver: %s\nResolved Question: %s\n%s",
                    "=" * 50, "=" * 50,
                    q, resolver.__class__.__name__, resolved,
                    "=" * 50,
                )
                return resolved

        return q


business_context_resolver = BusinessContextResolver()
