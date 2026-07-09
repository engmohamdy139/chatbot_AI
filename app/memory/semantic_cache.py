from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app.core.config import settings
from app.infrastructure.cache_client import cache
from app.infrastructure.llm_client import hf_embedding_client

logger = logging.getLogger(__name__)

SEMANTIC_CACHE_PREFIX = "semantic:"
EMBEDDING_CACHE_PREFIX = "embed:"
SEMANTIC_TTL = settings.redis_ttl_semantic
COSINE_THRESHOLD = 0.90


class SemanticCache:
    def __init__(self, threshold: float = COSINE_THRESHOLD) -> None:
        self.threshold = threshold

    def _get_cache_key(self, query: str) -> str:
        return f"{SEMANTIC_CACHE_PREFIX}{hashlib.sha256(query.encode()).hexdigest()}"

    def _get_embedding_key(self, query: str) -> str:
        return f"{EMBEDDING_CACHE_PREFIX}{hashlib.sha256(query.encode()).hexdigest()}"

    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        arr_a = np.asarray(a, dtype=np.float32)
        arr_b = np.asarray(b, dtype=np.float32)

        dot = float(np.dot(arr_a, arr_b))
        norm_a = float(np.linalg.norm(arr_a))
        norm_b = float(np.linalg.norm(arr_b))

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return dot / (norm_a * norm_b)

    def _get_embedding(self, text: str) -> List[float]:
        cached = cache.get(self._get_embedding_key(text))

        if cached:
            try:
                return json.loads(cached)
            except (json.JSONDecodeError, TypeError):
                pass

        try:
            embedding = hf_embedding_client.embed(text)
            embedding_list = embedding.tolist()

            cache.set(
                self._get_embedding_key(text),
                json.dumps(embedding_list),
                ttl_seconds=SEMANTIC_TTL,
            )

            return embedding_list

        except Exception as e:
            logger.warning("Embedding failed, skipping semantic cache: %s", e)
            return []

    def lookup(self, query: str) -> Optional[Dict[str, Any]]:
        try:
            query_embedding = self._get_embedding(query)

            if not query_embedding:
                return None

            stored_entries = self._get_all_entries()

            best_match: Optional[Tuple[Dict[str, Any], float]] = None

            for entry_data in stored_entries.values():

                embedding = entry_data.get("embedding")

                if not embedding:
                    continue

                similarity = self._cosine_similarity(
                    query_embedding,
                    embedding,
                )

                logger.info(
                    "Similarity between '%s' and '%s' = %.4f",
                    query,
                    entry_data["query"],
                    similarity,
                )

                if similarity > self.threshold:
                    if best_match is None or similarity > best_match[1]:
                        best_match = (entry_data, similarity)

            if best_match:
                entry, similarity = best_match

                logger.info(
                    "Semantic cache hit (similarity=%.4f): %s",
                    similarity,
                    entry["query"],
                )

                return {
                    "sql": entry["sql"],
                    "natural_query": entry["query"],
                    "similarity": similarity,
                }

            return None

        except Exception as e:
            logger.warning("Semantic cache lookup failed: %s", e)
            return None

    def store(self, query: str, sql: str) -> None:
        try:
            embedding = self._get_embedding(query)

            entry = {
                "query": query,
                "sql": sql,
                "timestamp": datetime.now().isoformat(),
            }

            if embedding:
                entry["embedding"] = embedding

            cache.set(
                self._get_cache_key(query),
                json.dumps(entry),
                ttl_seconds=SEMANTIC_TTL,
            )

        except Exception as e:
            logger.warning("Failed to store in semantic cache: %s", e)

    def _get_all_entries(self) -> Dict[str, Dict[str, Any]]:
        entries: Dict[str, Dict[str, Any]] = {}

        try:
            keys = cache.keys(f"{SEMANTIC_CACHE_PREFIX}*")

            for key in keys:
                raw = cache.get(key)

                if not raw:
                    continue

                try:
                    data = json.loads(raw)

                    if "embedding" in data:
                        entries[data["query"]] = data

                except json.JSONDecodeError:
                    continue

        except Exception as e:
            logger.warning("Failed to load semantic cache entries: %s", e)

        return entries

    def clear(self) -> None:
        try:
            for key in cache.keys(f"{SEMANTIC_CACHE_PREFIX}*"):
                cache.delete(key)

            for key in cache.keys(f"{EMBEDDING_CACHE_PREFIX}*"):
                cache.delete(key)

            logger.info("Semantic cache cleared")

        except Exception as e:
            logger.warning("Failed to clear semantic cache: %s", e)


semantic_cache = SemanticCache()