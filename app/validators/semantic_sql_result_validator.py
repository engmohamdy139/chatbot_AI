from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from app.constants.business_glossary import normalize_business_terms
from app.core.config import settings
from app.infrastructure.llm_client import OpenAIClient, openai_client
from app.observability.llm_observer import observe_llm_call
from app.prompts.semantic_sql_result_validator_prompt import (
    SEMANTIC_VALIDATOR_SYSTEM_PROMPT,
    SEMANTIC_VALIDATOR_USER_PROMPT,
)

logger = logging.getLogger(__name__)


@dataclass
class SemanticSQLValidationResult:
    """Result of semantic validation on SQL execution output.

    Determines whether the returned data correctly answers
    the user's original business question.
    """

    is_valid: bool = False
    confidence: float = 0.0
    reason: str = ""
    error_type: Optional[str] = None


class SemanticSQLResultValidator:
    """Validates whether SQL execution results semantically answer the user's question.

    This component is stateless. It uses the same lightweight reasoning LLM
    as the Query Analyzer. It never generates or modifies SQL.
    """

    def __init__(self, llm_client: Optional[OpenAIClient] = None) -> None:
        self._llm = llm_client or openai_client

    def validate(
        self,
        user_question: str,
        rewritten_query: str,
        generated_sql: str,
        columns: List[str],
        sample_rows: List[Dict[str, Any]],
    ) -> SemanticSQLValidationResult:
        # Use rewritten_query for validation as it represents
        # the refined business question passed to the SQL Agent
        question_for_validation = normalize_business_terms(
            rewritten_query or user_question
        )

        normalized_columns = [normalize_business_terms(c) for c in columns]
        sample_rows_json = json.dumps(
            sample_rows, indent=2, default=str, ensure_ascii=False
        )

        messages = [
            {
                "role": "system",
                "content": SEMANTIC_VALIDATOR_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": SEMANTIC_VALIDATOR_USER_PROMPT.format(
                    question=question_for_validation,
                    sql=generated_sql,
                    columns=json.dumps(normalized_columns, ensure_ascii=False),
                    sample_rows=sample_rows_json,
                ),
            },
        ]

        try:
            response = observe_llm_call(
                operation="semantic_validation",
                model=settings.openai_model,
                prompt=messages,
                callable=lambda: self._llm.chat(
                    messages=messages,
                    temperature=0.0,
                    max_tokens=512,
                ),
            )
            response = response.strip()
            if response.startswith("```"):
                response = re.sub(r"^```(?:json)?\s*", "", response)
                response = re.sub(r"\s*```$", "", response)

            data = json.loads(response)
            error_type = data.get("error_type")
            if error_type is not None:
                error_type = str(error_type)
            result = SemanticSQLValidationResult(
                is_valid=bool(data.get("is_valid", False)),
                confidence=float(data.get("confidence", 0.0)),
                reason=str(data.get("reason", "")),
                error_type=error_type,
            )
            logger.info(
                "Semantic validation: is_valid=%s, confidence=%.2f, reason=%s, error_type=%s",
                result.is_valid,
                result.confidence,
                result.reason,
                result.error_type,
            )
            return result

        except Exception as e:
            logger.warning("Semantic validation LLM call failed: %s", e)
            return SemanticSQLValidationResult(
                is_valid=True,
                confidence=0.0,
                reason=f"Validation skipped due to LLM error: {e!s}",
            )


semantic_sql_result_validator = SemanticSQLResultValidator()
