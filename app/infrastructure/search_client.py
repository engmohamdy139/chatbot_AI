from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    query: str
    summary: str
    sources: List[Dict[str, str]] = field(default_factory=list)
    confidence: float = 0.0
    provider: str = ""


class SearchClient:
    def __init__(self, api_key: Optional[str] = None) -> None:
        self.api_key = api_key or settings.search_api_key

    def search(
        self,
        query: str,
        max_results: int = 5,
    ) -> SearchResult:
        return self._search_tavily(query, max_results)

    def _search_tavily(
        self,
        query: str,
        max_results: int,
    ) -> SearchResult:

        if not self.api_key:
            raise RuntimeError("Tavily API key is not configured.")

        try:
            logger.info(
                "Searching Tavily | query='%s' | max_results=%d",
                query,
                max_results,
            )

            response = httpx.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": self.api_key,
                    "query": query,
                    "max_results": max_results,
                    "include_answer": True,
                },
                timeout=15,
            )

            response.raise_for_status()

            data = response.json()

            result = SearchResult(
                query=query,
                summary=data.get("answer", ""),
                sources=[
                    {
                        "title": item.get("title", ""),
                        "url": item.get("url", ""),
                    }
                    for item in data.get("results", [])
                ],
                confidence=0.9 if data.get("answer") else 0.5,
                provider="tavily",
            )

            logger.info(
                "Tavily search completed | sources=%d | confidence=%.2f",
                len(result.sources),
                result.confidence,
            )

            if not result.summary:
                logger.warning("Tavily returned no summary.")

            return result

        except httpx.HTTPStatusError as e:
            logger.exception(
                "Tavily HTTP error (%s): %s",
                e.response.status_code,
                e,
            )

        except httpx.TimeoutException:
            logger.exception("Tavily request timed out.")

        except Exception as e:
            logger.exception("Unexpected Tavily error: %s", e)

        return SearchResult(
            query=query,
            summary="Search failed.",
            sources=[],
            confidence=0.0,
            provider="tavily",
        )


search_client = SearchClient()