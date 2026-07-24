from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from app.memory.business_context import (
    BusinessContextManager,
    BusinessContextState,
    business_context_manager,
)


@dataclass
class MockAnalysis:
    intent: str = ""
    metric: Optional[str] = None
    group_by: Optional[str] = None
    time_period: Optional[str] = None
    entity: Optional[str] = None
    comparison: Optional[str] = None

    requires_clarification: bool = False
    clarification_question: Optional[str] = None
    confidence: float = 0.95
    rewritten_query: str = ""


@dataclass
class TurnResult:
    turn_index: int
    original_question: str
    resolved_question: str
    state_before: BusinessContextState
    state_after: BusinessContextState
    matched: Dict[str, bool] = field(default_factory=dict)


class ConversationTestSession:
    def __init__(
        self,
        session_id: str = "default",
        manager: Optional[BusinessContextManager] = None,
    ) -> None:
        self.session_id = session_id
        self._manager = manager or business_context_manager
        self._manager.clear(session_id)

    def send(
        self,
        question: str,
        analysis: Optional[MockAnalysis] = None,
        turn_index: int = 0,
    ) -> TurnResult:
        state_before = self._manager.get_state(self.session_id)

        resolved = self._manager.resolve(self.session_id, question)

        if analysis is not None:
            self._manager.update(self.session_id, analysis, resolved)

        state_after = self._manager.get_state(self.session_id)

        matched: Dict[str, bool] = {}
        if analysis:
            if analysis.metric:
                matched["metric"] = state_after.metric == analysis.metric
            if analysis.group_by:
                matched["group_by"] = state_after.group_by == analysis.group_by
            if analysis.time_period:
                matched["time_period"] = state_after.time_period == analysis.time_period
            if analysis.intent:
                matched["intent"] = state_after.intent == analysis.intent

        return TurnResult(
            turn_index=turn_index,
            original_question=question,
            resolved_question=resolved,
            state_before=state_before,
            state_after=state_after,
            matched=matched,
        )

    def state(self) -> BusinessContextState:
        return self._manager.get_state(self.session_id)

    def clear(self) -> None:
        self._manager.clear(self.session_id)

    def assert_state_contains(self, expected: Dict[str, Any]) -> None:
        state = self.state()
        for key, value in expected.items():
            actual = getattr(state, key, None)
            if key == "chart_requested":
                assert actual == value, (
                    f"State field '{key}': expected {value!r}, got {actual!r}"
                )
                continue
            if isinstance(value, str):
                assert value.lower() == (actual or "").lower(), (
                    f"State field '{key}': expected {value!r}, got {actual!r}"
                )
            else:
                assert actual == value, (
                    f"State field '{key}': expected {value!r}, got {actual!r}"
                )
