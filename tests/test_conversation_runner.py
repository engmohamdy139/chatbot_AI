from __future__ import annotations

from pathlib import Path

import pytest

from tests.conversation.conversation_test_session import ConversationTestSession
from tests.conversation.runner import run_scenario
from tests.conversation.scenario_loader import load_all_scenarios

SCENARIOS_DIR = Path(__file__).parent / "conversation" / "scenarios"
scenarios = load_all_scenarios(SCENARIOS_DIR)


@pytest.mark.parametrize(
    "scenario",
    scenarios,
    ids=[s.name for s in scenarios],
)
def test_conversation_scenario(scenario):
    session = ConversationTestSession(session_id=scenario.session_id)
    errors = run_scenario(scenario, session)
    if errors:
        pytest.fail("\n".join(errors))
