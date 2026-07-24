from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Tuple

from tests.conversation.conversation_test_session import (
    ConversationTestSession,
    MockAnalysis,
)
from tests.conversation.scenario_loader import (
    ConversationScenario,
    Turn,
    load_all_scenarios,
)

logger = logging.getLogger(__name__)

_SEPARATOR = "=" * 52


def _log_turn(
    scenario_name: str,
    turn_index: int,
    original: str,
    resolved: str,
    state_before: dict,
    state_after: dict,
) -> None:
    lines = [
        _SEPARATOR,
        "Conversation Scenario",
        _SEPARATOR,
        f"Scenario: {scenario_name}",
        f"Turn #{turn_index}",
        "",
        f"Original Question: {original}",
        f"Resolved Question: {resolved}",
        "",
        "State Before:",
    ]
    for k, v in sorted(state_before.items()):
        lines.append(f"  {k}: {v or '-'}")
    lines.append("")
    lines.append("State After:")
    for k, v in sorted(state_after.items()):
        lines.append(f"  {k}: {v or '-'}")
    lines.append(_SEPARATOR)
    logger.info("\n".join(lines))


def _turn_key(turn: Turn) -> int:
    return len(turn.user)


def run_scenario(
    scenario: ConversationScenario,
    session: ConversationTestSession,
) -> List[str]:
    errors: List[str] = []

    for i, turn in enumerate(scenario.turns):
        analysis = None
        if turn.analysis is not None:
            analysis = MockAnalysis(
                intent=turn.analysis.intent,
                metric=turn.analysis.metric,
                group_by=turn.analysis.group_by,
                time_period=turn.analysis.time_period,
                entity=turn.analysis.entity,
                comparison=turn.analysis.comparison,
            )

        result = session.send(
            question=turn.user,
            analysis=analysis,
            turn_index=i,
        )

        _log_turn(
            scenario_name=scenario.name,
            turn_index=i,
            original=result.original_question,
            resolved=result.resolved_question,
            state_before={
                "intent": result.state_before.intent,
                "metric": result.state_before.metric,
                "group_by": result.state_before.group_by,
                "time_period": result.state_before.time_period,
                "entity": result.state_before.entity,
                "comparison": result.state_before.comparison,
            },
            state_after={
                "intent": result.state_after.intent,
                "metric": result.state_after.metric,
                "group_by": result.state_after.group_by,
                "time_period": result.state_after.time_period,
                "entity": result.state_after.entity,
                "comparison": result.state_after.comparison,
            },
        )

        if turn.expected_question is not None:
            expected = turn.expected_question.strip().lower()
            actual = result.resolved_question.strip().lower()
            if expected != actual:
                errors.append(
                    f"[Turn {i}] Question mismatch:\n"
                    f"  Expected: {turn.expected_question}\n"
                    f"  Actual:   {result.resolved_question}"
                )

        if turn.expected_state:
            try:
                session.assert_state_contains(turn.expected_state)
            except AssertionError as e:
                errors.append(f"[Turn {i}] State mismatch: {e}")

    return errors


def run_all_scenarios(
    scenarios_dir: Path | None = None,
    session_id: str = "default",
) -> List[Tuple[str, List[str]]]:
    if scenarios_dir is None:
        scenarios_dir = Path(__file__).parent / "scenarios"

    scenarios = load_all_scenarios(scenarios_dir)
    results: List[Tuple[str, List[str]]] = []

    for scenario in scenarios:
        session = ConversationTestSession(
            session_id=session_id,
        )
        errors = run_scenario(scenario, session)
        results.append((scenario.name, errors))

    return results
