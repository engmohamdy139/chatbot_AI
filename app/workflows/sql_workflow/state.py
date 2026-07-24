from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class SQLWorkflowState:
    question: str = ""
    user_id: str = "anonymous"
    intent: str = ""
    schema: str = ""
    schema_dict: Dict[str, Any] = field(default_factory=dict)
    from_cache: bool = False
    cached_sql: str = ""
    sql: str = ""
    rows: List[Dict[str, Any]] = field(default_factory=list)
    masked_rows: List[Dict[str, Any]] = field(default_factory=list)
    sql_valid: bool = True
    validation_error: str = ""
    semantic_validation: Any = None
    retry_instruction: str = ""
    retry_count: int = 0
    max_retries: int = 3
    error: str = ""
    duration_ms: float = 0.0
    success: bool = False
