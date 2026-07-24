from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


@dataclass
class TurnAnalysis:
    intent: str = ""
    metric: Optional[str] = None
    group_by: Optional[str] = None
    time_period: Optional[str] = None
    entity: Optional[str] = None
    comparison: Optional[str] = None


@dataclass
class Turn:
    user: str
    analysis: Optional[TurnAnalysis] = None
    expected_question: Optional[str] = None
    expected_state: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ConversationScenario:
    name: str
    session_id: str = "default"
    turns: List[Turn] = field(default_factory=list)


def load_scenario(path: Path) -> ConversationScenario:
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not isinstance(data, dict):
        raise ValueError(f"Scenario {path.name}: root must be a mapping")

    name = data.get("name")
    if not name or not isinstance(name, str):
        raise ValueError(f"Scenario {path.name}: missing or invalid 'name'")

    raw_turns = data.get("turns")
    if not isinstance(raw_turns, list) or len(raw_turns) == 0:
        raise ValueError(f"Scenario {path.name}: 'turns' must be a non-empty list")

    session_id = str(data.get("session_id", "default"))

    turns: List[Turn] = []
    for i, raw in enumerate(raw_turns):
        if not isinstance(raw, dict):
            raise ValueError(f"Scenario {path.name}, turn {i}: must be a mapping")

        user = raw.get("user")
        if user is None or not isinstance(user, str):
            raise ValueError(f"Scenario {path.name}, turn {i}: missing or invalid 'user'")

        analysis_raw = raw.get("analysis")
        analysis: Optional[TurnAnalysis] = None
        if analysis_raw is not None:
            if not isinstance(analysis_raw, dict):
                raise ValueError(f"Scenario {path.name}, turn {i}: 'analysis' must be a mapping")
            analysis = TurnAnalysis(
                intent=analysis_raw.get("intent", ""),
                metric=analysis_raw.get("metric"),
                group_by=analysis_raw.get("group_by"),
                time_period=analysis_raw.get("time_period"),
                entity=analysis_raw.get("entity"),
                comparison=analysis_raw.get("comparison"),
            )

        expected_question = raw.get("expected_question")
        if expected_question is not None and not isinstance(expected_question, str):
            raise ValueError(f"Scenario {path.name}, turn {i}: 'expected_question' must be a string")

        expected_state = raw.get("expected_state", {})
        if not isinstance(expected_state, dict):
            raise ValueError(f"Scenario {path.name}, turn {i}: 'expected_state' must be a mapping")

        turns.append(Turn(
            user=user,
            analysis=analysis,
            expected_question=expected_question,
            expected_state=expected_state,
        ))

    return ConversationScenario(name=name, session_id=session_id, turns=turns)


def load_all_scenarios(scenarios_dir: Path) -> List[ConversationScenario]:
    if not scenarios_dir.is_dir():
        raise FileNotFoundError(f"Scenarios directory not found: {scenarios_dir}")

    yaml_files = sorted(scenarios_dir.glob("*.yaml"))
    if not yaml_files:
        raise FileNotFoundError(f"No .yaml files found in {scenarios_dir}")

    scenarios = []
    for path in yaml_files:
        try:
            scenarios.append(load_scenario(path))
        except Exception as e:
            raise ValueError(f"Failed to load {path.name}: {e}") from e

    return scenarios
