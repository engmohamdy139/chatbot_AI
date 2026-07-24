"""
Business Glossary

Single source of truth for business terminology across all components.
Deterministic, no LLM, no embeddings.
"""

from __future__ import annotations

import logging
import re
from typing import Dict, List, Set

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Glossary: canonical term → list of synonyms
# ---------------------------------------------------------------------------

BUSINESS_GLOSSARY: Dict[str, List[str]] = {
    "revenue": [
        "sales",
        "income",
        "turnover",
    ],
    "profit": [
        "earnings",
        "net profit",
        "gross profit",
        "margin",
        "profitability",
    ],
    "product": [
        "item",
        "items",
        "goods",
        "merchandise",
        "sku",
        "skus",
    ],
    "store": [
        "branch",
        "branches",
        "location",
        "locations",
        "shop",
        "shops",
        "outlet",
        "outlets",
    ],
    "customer": [
        "client",
        "clients",
        "buyer",
        "buyers",
        "consumer",
        "consumers",
        "shopper",
        "shoppers",
    ],
    "discount": [
        "promotion",
        "promotions",
        "promo",
        "coupon",
        "coupons",
        "offer",
        "offers",
    ],
    "trend": [
        "growth",
        "history",
        "historical",
        "over time",
        "time series",
    ],
    "ranking": [
        "top",
        "bottom",
        "best",
        "worst",
        "highest",
        "lowest",
    ],
    "alert": [
        "anomaly",
        "anomalies",
        "warning",
        "warnings",
        "issue",
        "issues",
        "risk",
        "risks",
        "flag",
        "flags",
    ],
}

# ---------------------------------------------------------------------------
# Reverse map: synonym → canonical
# ---------------------------------------------------------------------------

_REVERSE_GLOSSARY: Dict[str, str] = {}
for canonical, synonyms in BUSINESS_GLOSSARY.items():
    for synonym in synonyms:
        _REVERSE_GLOSSARY[synonym] = canonical

# Multi-word phrases sorted longest first so "time series" is matched before "time"
_MULTI_WORD_PHRASES: List[str] = sorted(
    [s for s in _REVERSE_GLOSSARY if " " in s],
    key=len,
    reverse=True,
)

# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

_PUNCTUATION_RE = re.compile(r"[^\w\s]")
_WHITESPACE_RE = re.compile(r"\s+")


def canonical_term(word: str) -> str:
    """Return the canonical business term for a given word.

    Args:
        word: A single word to look up.

    Returns:
        The canonical term if found, otherwise the original word unchanged.
    """
    return _REVERSE_GLOSSARY.get(word, word)


def normalize_business_terms(text: str) -> str:
    """Replace all synonyms in text with their canonical business terms.

    Steps:
        - Lowercase
        - Remove punctuation
        - Collapse whitespace
        - Replace multi-word phrases first, then single-word synonyms

    Args:
        text: Raw user input or metadata string.

    Returns:
        Text with every recognized synonym replaced by its canonical term.
    """
    text = text.lower()
    text = _PUNCTUATION_RE.sub(" ", text)
    text = _WHITESPACE_RE.sub(" ", text).strip()

    # Replace multi-word phrases first (longest first, avoids partial matches)
    for phrase in _MULTI_WORD_PHRASES:
        if phrase in text:
            canonical = _REVERSE_GLOSSARY[phrase]
            text = text.replace(phrase, canonical)

    # Replace single-word synonyms
    words = text.split()
    replaced = []
    replacements_log: List[str] = []
    for w in words:
        canonical = _REVERSE_GLOSSARY.get(w)
        if canonical:
            replaced.append(canonical)
            if w != canonical:
                replacements_log.append(f"  {w} -> {canonical}")
        else:
            replaced.append(w)

    result = " ".join(replaced)

    if replacements_log:
        logger.info("Business Glossary")
        logger.info("Original: %s", text)
        logger.info("Normalized: %s", result)
        for entry in replacements_log:
            logger.info(entry)

    return result


def expand_business_terms(tokens: Set[str]) -> Set[str]:
    """Expand a set of tokens to include their canonical forms.

    For each token, the canonical term is added to the set if different
    from the original.

    Args:
        tokens: A set of individual word tokens.

    Returns:
        The original set with canonical terms added.
    """
    expanded = set(tokens)
    for t in tokens:
        canonical = _REVERSE_GLOSSARY.get(t)
        if canonical and canonical not in expanded:
            expanded.add(canonical)
    return expanded
