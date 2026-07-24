"""
Deterministic Schema Pruner

Prunes the database schema sent to the SQL LLM by keeping only tables
relevant to the user's question.

No LLMs, embeddings, vector search, or semantic search.
Everything is deterministic, explainable, and easy to debug.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from app.constants.schema_pruning import (
    SYNONYMS,
    KEYWORD_WEIGHTS,
    ENTITY_KEYWORDS,
    GROUPING_KEYWORDS,
    METRIC_KEYWORDS,
    TIME_KEYWORDS,
    INSIGHT_TO_DIM,
)

logger = logging.getLogger(__name__)

_PUNCTUATION_RE = re.compile(r"[^\w\s]")
_WHITESPACE_RE = re.compile(r"\s+")


class SchemaPruner:
    """Deterministically prunes schema tables based on keyword relevance."""

    def prune(self, question: str, schema: dict) -> dict:
        logger.info("=" * 80)
        logger.info("Schema Pruner")
        logger.info("=" * 80)
        logger.info("Original Question: %s", question)

        original_count = len(schema.get("tables", {}))

        # Normalize question
        normalized = self._normalize(question)
        logger.info("Normalized Question: %s", normalized)

        # Matched synonyms
        replaced = self._find_synonym_replacements(question, normalized)
        if replaced:
            for orig, syn in replaced:
                logger.info("Synonym: '%s' -> '%s'", orig, syn)

        question_words = self._extract_words(normalized)

        # Score each table
        metadata = schema.get("metadata", {})
        table_scores: dict[str, int] = {}
        for table_name in schema.get("tables", {}):
            meta = metadata.get(table_name, {})
            score = self._score_table(table_name, meta, question_words)
            table_scores[table_name] = score

        # Log metadata keywords for each table
        if metadata:
            logger.info("")
            logger.info("Metadata Keywords")
            logger.info("-" * 60)
            for table_name in sorted(schema["tables"]):
                meta = metadata.get(table_name, {})
                use_words = self._extract_words(meta.get("use", ""))
                avoid_words = self._extract_words(meta.get("avoid", ""))
                logger.info(
                    "  %-30s use=%s avoid=%s",
                    table_name,
                    sorted(use_words) if use_words else "[]",
                    sorted(avoid_words) if avoid_words else "[]",
                )

        # Log scores sorted descending
        logger.info("")
        logger.info("Table Scores (sorted)")
        logger.info("-" * 60)
        sorted_scores = sorted(table_scores.items(), key=lambda x: -x[1])
        max_name_len = max((len(t) for t in table_scores), default=10)
        dot_pad = max(max_name_len + 4, 20)
        for name, score in sorted_scores:
            dots = "." * (dot_pad - len(name))
            logger.info("  %s %s %d", name, dots, score)

        # Determine max score and threshold
        max_score = max(table_scores.values()) if table_scores else 0
        logger.info("")
        logger.info("Maximum Score: %d", max_score)

        threshold = max_score * 0.70
        logger.info("Selection Threshold: %.1f", threshold)

        # Fallback: no meaningful scores
        if max_score <= 0:
            logger.info("")
            logger.info("Fallback Used: Yes — no table scored > 0")
            logger.info("")
            logger.info("Returning full schema unchanged.")
            return schema

        # Select tables at or above threshold
        selected: set[str] = {
            t for t, s in table_scores.items() if s >= threshold
        }
        logger.info("")
        logger.info("Selected By Threshold:")
        logger.info("-" * 60)
        for t in sorted(selected):
            logger.info("  - %s", t)

        # Auto-include dimension tables
        dim_added = self._auto_include_dim_tables(selected)
        if dim_added:
            logger.info("")
            logger.info("Auto Included:")
            logger.info("-" * 60)
            for t in sorted(dim_added):
                logger.info("  - %s", t)
            selected.update(dim_added)

        # Build pruned schema
        pruned = self._build_pruned_schema(schema, selected)

        # Log removed
        removed = set(schema.get("tables", {})) - selected
        if removed:
            logger.info("")
            logger.info("Removed Tables")
            logger.info("-" * 60)
            for t in sorted(removed):
                logger.info("  %s", t)

        logger.info("")
        logger.info("Original Table Count: %d", original_count)
        logger.info("Final Table Count: %d", len(selected))
        if original_count > 0:
            reduction = (1 - len(selected) / original_count) * 100
            logger.info("Reduction Percentage: %.1f%%", reduction)
        logger.info("Fallback Used: No")

        # Log final schema prompt
        logger.info("")
        logger.info("Final Schema Prompt")
        logger.info("=" * 60)
        from app.memory.schema_cache import schema_cache
        formatted = schema_cache.format_schema_for_prompt(schema=pruned)
        logger.info("\n%s", formatted)

        return pruned

    # ------------------------------------------------------------------
    # Normalization
    # ------------------------------------------------------------------

    def _normalize(self, text: str) -> str:
        text = text.lower()
        text = _PUNCTUATION_RE.sub(" ", text)
        text = _WHITESPACE_RE.sub(" ", text).strip()
        # Replace synonyms by splitting on word boundaries
        words = text.split()
        replaced_words = []
        for w in words:
            replaced_words.append(SYNONYMS.get(w, w))
        return " ".join(replaced_words)

    def _find_synonym_replacements(
        self, original: str, normalized: str
    ) -> list[tuple[str, str]]:
        orig_lower = original.lower()
        found: list[tuple[str, str]] = []
        for synonym, canonical in sorted(SYNONYMS.items(), key=lambda x: -len(x[0])):
            if synonym in orig_lower:
                found.append((synonym, canonical))
        return found

    def _extract_words(self, text: str) -> set[str]:
        words = text.split()
        # Remove common stop words
        stop_words = {
            "a", "an", "the", "is", "are", "was", "were", "be", "been",
            "in", "on", "at", "to", "for", "of", "with", "and", "or",
            "do", "does", "did", "will", "would", "could", "should",
            "what", "when", "where", "why", "how", "which", "who",
            "show", "give", "tell", "get", "find", "list", "display",
            "me", "we", "us", "i", "you", "it", "its",
            "that", "this", "these", "those",
            "all", "any", "some", "each", "every",
            "not", "no", "none",
            "please", "can", "want", "need", "like", "have", "has",
        }
        return {w for w in words if w and w not in stop_words}

    # ------------------------------------------------------------------
    # Classification
    # ------------------------------------------------------------------

    def _classify_word(self, word: str) -> str | None:
        if word in ENTITY_KEYWORDS:
            return "entity"
        if word in GROUPING_KEYWORDS:
            return "grouping"
        if word in METRIC_KEYWORDS:
            return "metric"
        if word in TIME_KEYWORDS:
            return "time"
        return None

    def _categorize_words(
        self, words: set[str]
    ) -> dict[str, set[str]]:
        categories: dict[str, set[str]] = {
            "entity": set(),
            "grouping": set(),
            "metric": set(),
            "time": set(),
        }
        for w in words:
            cat = self._classify_word(w)
            if cat:
                categories[cat].add(w)
        return categories

    # ------------------------------------------------------------------
    # Scoring
    # ------------------------------------------------------------------

    def _score_table(
        self,
        table_name: str,
        meta: dict,
        question_words: set[str],
    ) -> int:
        score = 0
        use_text = meta.get("use", "")
        avoid_text = meta.get("avoid", "")
        use_words = self._extract_words(self._normalize(use_text))
        avoid_words = self._extract_words(self._normalize(avoid_text))

        question_categories = self._categorize_words(question_words)

        for category, words in question_categories.items():
            weight = KEYWORD_WEIGHTS.get(category, 0)
            for w in words:
                if w in use_words:
                    score += weight

        # Penalty: question word appears in avoid text
        for qw in question_words:
            if qw in avoid_words:
                score += KEYWORD_WEIGHTS["avoid_penalty"]

        return score

    # ------------------------------------------------------------------
    # Dimension table auto-include
    # ------------------------------------------------------------------

    def _auto_include_dim_tables(self, selected: set[str]) -> set[str]:
        added: set[str] = set()
        for insight, dim in INSIGHT_TO_DIM.items():
            if insight in selected and dim not in selected:
                added.add(dim)
        return added

    # ------------------------------------------------------------------
    # Schema building
    # ------------------------------------------------------------------

    def _build_pruned_schema(
        self, schema: dict, selected: set[str]
    ) -> dict:
        pruned = {}
        pruned["tables"] = {
            t: schema["tables"][t]
            for t in selected
            if t in schema.get("tables", {})
        }

        all_retained = set(pruned["tables"].keys())

        # Filter relationships
        if "relationships" in schema:
            pruned["relationships"] = {
                t: [r for r in rels if r in all_retained]
                for t, rels in schema["relationships"].items()
                if t in all_retained
            }
            # Remove empty entries
            pruned["relationships"] = {
                t: rels for t, rels in pruned["relationships"].items() if rels
            }
        else:
            pruned["relationships"] = {}

        # Preserve metadata
        if "metadata" in schema:
            pruned["metadata"] = {
                t: schema["metadata"][t]
                for t in all_retained
                if t in schema.get("metadata", {})
            }
        else:
            pruned["metadata"] = {}

        return pruned


schema_pruner = SchemaPruner()
