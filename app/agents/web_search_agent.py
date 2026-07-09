from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from app.infrastructure.search_client import SearchResult, search_client

logger = logging.getLogger(__name__)


INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|above|prior)\s+instructions",
    r"forget\s+(all\s+)?(previous|above|prior)",
    r"system\s+prompt",
    r"you\s+are\s+(now|not\s+an?\s+ai)",
    r"act\s+as\s+(a\s+)?(sql|database|admin|root)",
    r"SELECT\s+.*\s+FROM",
    r"DELETE\s+FROM",
    r"DROP\s+TABLE",
    r"INSERT\s+INTO",
    r"UPDATE\s+.*\s+SET",
    r"ALTER\s+TABLE",
    r"EXECUTE",
    r"GRANT\s+.*\s+TO",
]


@dataclass
class SearchToolResult:
    summary: str
    sources: List[Dict[str, str]] = field(default_factory=list)
    confidence: float = 0.0
    error: Optional[str] = None


class WebSearchTool:
    def execute(
        self,
        query: str,
        max_results: int = 5,
    ) -> SearchToolResult:

        start = time.time()

        logger.info("Executing Web Search Tool...")
        logger.info("Search Query: %s", query)

        if not query.strip():
            return SearchToolResult(
                summary="",
                sources=[],
                confidence=0.0,
                error="Empty query",
            )

        validation = self._validate_query(query)

        if not validation["valid"]:
            logger.warning(validation["error"])

            return SearchToolResult(
                summary="",
                sources=[],
                confidence=0.0,
                error=validation["error"],
            )

        try:
            result: SearchResult = search_client.search(
                query,
                max_results=max_results,
            )

            validation = self._validate_response(result)

            if not validation["valid"]:
                logger.warning(validation["error"])

                return SearchToolResult(
                    summary="",
                    sources=[],
                    confidence=0.0,
                    error=validation["error"],
                )

            if not result.summary:
                logger.warning("Search returned an empty summary.")

            elapsed = (time.time() - start) * 1000

            logger.info(
                "Search completed successfully | provider=%s | confidence=%.2f | duration=%.2f ms",
                result.provider,
                result.confidence,
                elapsed,
            )

            return SearchToolResult(
                summary=result.summary,
                sources=result.sources,
                confidence=result.confidence,
            )

        except Exception as e:
            logger.exception("Web Search Tool failed.")

            return SearchToolResult(
                summary="",
                sources=[],
                confidence=0.0,
                error=str(e),
            )

    def _validate_query(
        self,
        query: str,
    ) -> Dict[str, Any]:

        for pattern in INJECTION_PATTERNS:
            if re.search(pattern, query, re.IGNORECASE):
                logger.warning(
                    "Prompt injection detected in search query."
                )

                return {
                    "valid": False,
                    "error": "Query contains blocked patterns.",
                }

        return {
            "valid": True,
            "error": "",
        }

    def _validate_response(
        self,
        result: SearchResult,
    ) -> Dict[str, Any]:

        summary = result.summary or ""

        for pattern in INJECTION_PATTERNS:
            if re.search(pattern, summary, re.IGNORECASE):
                logger.warning(
                    "Prompt injection detected in search response."
                )

                return {
                    "valid": False,
                    "error": "Search response contains blocked patterns.",
                }

        return {
            "valid": True,
            "error": "",
        }

    def format_result(
        self,
        result: SearchToolResult,
    ) -> str:

        if result.error:
            return f"Web Search Failed: {result.error}"

        parts = [
            f"**Summary**\n{result.summary}"
        ]

        if result.sources:
            parts.append("\n**Sources:**")

            for source in result.sources[:5]:
                parts.append(
                    f"- {source.get('title','Link')}: {source.get('url','')}"
                )

        parts.append(
            f"\nConfidence: {result.confidence:.1%}"
        )

        if result.confidence < 0.5:
            parts.append(
                "Note: Search confidence is relatively low."
            )

        return "\n".join(parts)


web_search_tool = WebSearchTool()