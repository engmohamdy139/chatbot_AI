from __future__ import annotations

import logging
from typing import Optional

from app.constants.business_glossary import BUSINESS_GLOSSARY, canonical_term
from app.memory.business_context.business_context_state import BusinessContextState
from app.memory.business_context.resolvers.base_resolver import BaseResolver
from app.constants.business_context_keywords import ENTITY_KEYWORDS

logger = logging.getLogger(__name__)

_ENTITY_MAP = {
    "store": "store",
    "stores": "store",
    "branch": "store",
    "branches": "store",
    "location": "store",
    "locations": "store",
    "shop": "store",
    "shops": "store",
    "outlet": "store",
    "outlets": "store",
    "customer": "customer",
    "customers": "customer",
    "client": "customer",
    "clients": "customer",
    "product": "product",
    "products": "product",
    "item": "product",
    "items": "product",
    "category": "category",
    "categories": "category",
}


class EntityResolver(BaseResolver):
    def can_resolve(self, question: str, state: BusinessContextState) -> bool:
        if state.metric is None:
            return False
        q = question.lower().strip()
        for kw in ENTITY_KEYWORDS:
            if kw in q:
                return True
        return False

    def resolve(self, question: str, state: BusinessContextState) -> str:
        q = question.lower().strip()
        entity = self._extract_entity(q)

        if entity is None:
            return q

        metric = state.metric
        time_p = state.time_period or ""

        base = f"{metric} by {entity}"
        if time_p:
            base = f"{base} in {time_p}"

        logger.info(
            "\n%s\nEntity Resolver\n%s\n\nDetected Pattern: %s\nPrevious Context: metric=%s time=%s\nGenerated Request: %s\n%s",
            "=" * 50, "=" * 50,
            q, metric, time_p or "-", base,
            "=" * 50,
        )
        return base

    @staticmethod
    def _extract_entity(text: str) -> Optional[str]:
        tokens = text.split()
        for token in tokens:
            t = token.strip(".,;:!?")
            if t in _ENTITY_MAP:
                return _ENTITY_MAP[t]
            canonical = canonical_term(t)
            if canonical in BUSINESS_GLOSSARY and canonical in _ENTITY_MAP.values():
                return canonical
        return None
