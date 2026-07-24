from __future__ import annotations

from abc import ABC, abstractmethod

from app.memory.business_context.business_context_state import BusinessContextState


class BaseResolver(ABC):
    @abstractmethod
    def can_resolve(
        self,
        question: str,
        state: BusinessContextState,
    ) -> bool:
        ...

    @abstractmethod
    def resolve(
        self,
        question: str,
        state: BusinessContextState,
    ) -> str:
        ...
