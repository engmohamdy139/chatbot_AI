from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Optional

from app.constants.business_glossary import normalize_business_terms
from app.core.config import settings
from app.infrastructure.llm_client import OpenAIClient, openai_client
from app.observability.llm_observer import observe_llm_call
from app.prompts.query_analyzer_prompt import (
    QUERY_ANALYZER_SYSTEM_PROMPT,
    QUERY_ANALYZER_FEW_SHOT,
    QUERY_ANALYZER_USER_PROMPT,
)

logger = logging.getLogger(__name__)


@dataclass
class QueryAnalysisResult:
    """Result of analyzing a user's business request.

    This is the contract between the Main Agent and the SQL Agent.
    It determines whether the request is complete enough for SQL generation.
    """

    intent: str
    rewritten_query: str
    requires_clarification: bool = False
    clarification_question: Optional[str] = None
    confidence: float = 0.0


class LLMQueryAnalyzer:
    """Analyzes user requests before they reach the SQL Agent.

    This component is stateless, uses no conversation memory, and never
    generates SQL or accesses the database. It only performs reasoning
    about the completeness and clarity of the user's request.
    """

    def __init__(self, llm_client: Optional[OpenAIClient] = None) -> None:
        self._llm = llm_client or openai_client

    def analyze(self, question: str) -> QueryAnalysisResult:
        normalized = normalize_business_terms(question)
        messages = [
            {
                "role": "system",
                "content": QUERY_ANALYZER_SYSTEM_PROMPT
                + "\n\n"
                + QUERY_ANALYZER_FEW_SHOT,
            },
            {
                "role": "user",
                "content": QUERY_ANALYZER_USER_PROMPT.format(question=normalized),
            },
        ]

        try:
            response = observe_llm_call(
                operation="query_analyzer",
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
            result = QueryAnalysisResult(
                intent=data.get("intent", "General Business Query"),
                rewritten_query=data.get("rewritten_query", question),
                requires_clarification=bool(
                    data.get("requires_clarification", False)
                ),
                clarification_question=data.get("clarification_question"),
                confidence=float(data.get("confidence", 0.0)),
            )
            logger.info(
                "Query analysis: intent=%s, requires_clarification=%s, confidence=%.2f",
                result.intent,
                result.requires_clarification,
                result.confidence,
            )
            return result

        except Exception as e:
            logger.warning("Query analysis failed: %s, passing through", e)
            return QueryAnalysisResult(
                intent="General Business Query",
                rewritten_query=question,
                requires_clarification=False,
                clarification_question=None,
                confidence=0.0,
            )


query_analyzer = LLMQueryAnalyzer()
