from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class BusinessContextState:
    session_id: str

    intent: Optional[str] = None

    metric: Optional[str] = None

    entity: Optional[str] = None

    group_by: Optional[str] = None

    time_period: Optional[str] = None

    comparison: Optional[str] = None

    filters: dict = field(default_factory=dict)

    chart_requested: bool = False

    last_sql: Optional[str] = None

    last_chart_path: Optional[str] = None

    last_question: Optional[str] = None

    updated_at: datetime = field(default_factory=datetime.now)
