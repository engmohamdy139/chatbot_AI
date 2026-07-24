"""Unit tests for Business Glossary — deterministic, no LLM."""

import logging

logging.disable(logging.CRITICAL)

from app.constants.business_glossary import (
    BUSINESS_GLOSSARY,
    canonical_term,
    normalize_business_terms,
    expand_business_terms,
)


class TestCanonicalTerm:
    def test_revenue_synonyms(self):
        assert canonical_term("sales") == "revenue"
        assert canonical_term("income") == "revenue"
        assert canonical_term("turnover") == "revenue"

    def test_product_synonyms(self):
        assert canonical_term("items") == "product"
        assert canonical_term("goods") == "product"
        assert canonical_term("sku") == "product"

    def test_store_synonyms(self):
        assert canonical_term("branch") == "store"
        assert canonical_term("shop") == "store"
        assert canonical_term("location") == "store"
        assert canonical_term("outlet") == "store"

    def test_customer_synonyms(self):
        assert canonical_term("client") == "customer"
        assert canonical_term("buyer") == "customer"
        assert canonical_term("consumer") == "customer"
        assert canonical_term("shopper") == "customer"

    def test_ranking_synonyms(self):
        assert canonical_term("top") == "ranking"
        assert canonical_term("bottom") == "ranking"
        assert canonical_term("best") == "ranking"
        assert canonical_term("worst") == "ranking"

    def test_trend_synonyms(self):
        assert canonical_term("growth") == "trend"
        assert canonical_term("history") == "trend"
        assert canonical_term("historical") == "trend"

    def test_alert_synonyms(self):
        assert canonical_term("anomaly") == "alert"
        assert canonical_term("warning") == "alert"
        assert canonical_term("risk") == "alert"
        assert canonical_term("flag") == "alert"

    def test_unknown_word_unchanged(self):
        assert canonical_term("unknown") == "unknown"
        assert canonical_term("random") == "random"

    def test_canonical_term_unchanged(self):
        assert canonical_term("revenue") == "revenue"
        assert canonical_term("product") == "product"
        assert canonical_term("store") == "store"
        assert canonical_term("customer") == "customer"


class TestNormalizeBusinessTerms:
    def test_revenue_normalization(self):
        result = normalize_business_terms("Compare branch income")
        assert "store" in result
        assert "revenue" in result

    def test_product_normalization(self):
        result = normalize_business_terms("Top selling items by branch")
        assert "product" in result
        assert "store" in result

    def test_customer_normalization(self):
        result = normalize_business_terms("New client acquisition")
        assert "customer" in result

    def test_discount_normalization(self):
        result = normalize_business_terms("Promotion impact on earnings")
        assert "discount" in result
        assert "profit" in result

    def test_alert_normalization(self):
        result = normalize_business_terms("Show me anomalies and warnings")
        assert "alert" in result

    def test_ranking_normalization(self):
        result = normalize_business_terms("Best performing products")
        assert "ranking" in result
        assert "product" in result

    def test_no_synonyms_unchanged(self):
        result = normalize_business_terms("What is the total revenue in 2024?")
        assert "revenue" in result
        assert "2024" in result

    def test_multi_word_phrase(self):
        """Multi-word phrases like 'time series' should be normalized."""
        result = normalize_business_terms("Show time series of revenue")
        assert "trend" in result


class TestExpandBusinessTerms:
    def test_expand_adds_canonical(self):
        tokens = {"items", "revenue"}
        expanded = expand_business_terms(tokens)
        assert "items" in expanded
        assert "product" in expanded  # canonical of "items"
        assert "revenue" in expanded

    def test_expand_no_duplicates(self):
        tokens = {"revenue", "sales", "income"}
        expanded = expand_business_terms(tokens)
        assert "revenue" in expanded
        assert "sales" in expanded
        assert "income" in expanded
        # "revenue" should appear exactly once
        rev_count = sum(1 for t in expanded if t == "revenue")
        assert rev_count == 1

    def test_unknown_tokens_unchanged(self):
        tokens = {"unknown", "random", "revenue"}
        expanded = expand_business_terms(tokens)
        assert "unknown" in expanded
        assert "random" in expanded


class TestSchemaPruningIntegration:
    def test_synonyms_derived_from_glossary(self):
        """The SYNONYMS dict in schema_pruning should contain entries from the glossary."""
        from app.constants.schema_pruning import SYNONYMS
        assert SYNONYMS["sales"] == "revenue"
        assert SYNONYMS["branch"] == "store"
        assert SYNONYMS["client"] == "customer"
        assert SYNONYMS["items"] == "product"
        assert SYNONYMS["promotion"] == "discount"
        assert SYNONYMS["anomaly"] == "alert"

    def test_entity_keywords_cover_canonical_terms(self):
        """SchemaPruner entity keywords should include canonical business terms."""
        from app.constants.schema_pruning import ENTITY_KEYWORDS
        assert "product" in ENTITY_KEYWORDS
        assert "store" in ENTITY_KEYWORDS
        assert "customer" in ENTITY_KEYWORDS
        assert "discount" in ENTITY_KEYWORDS
        assert "alert" in ENTITY_KEYWORDS


class TestConsistentVocabulary:
    """Verify every component receives identical normalized vocabulary."""

    def _simulate_schema_pruner_normalize(self, text: str) -> str:
        """Mirror the SchemaPruner._normalize logic."""
        from app.memory.schema_pruner import schema_pruner
        return schema_pruner._normalize(text)

    def test_schema_pruner_and_glossary_agree_on_revenue(self):
        q = "Compare branch income"
        # SchemaPruner uses SYNONYMS which comes from the glossary
        pruner_normalized = self._simulate_schema_pruner_normalize(q)
        glossary_normalized = normalize_business_terms(q)
        # Both should contain "store" and "revenue" (the canonical forms)
        assert "store" in pruner_normalized
        assert "revenue" in pruner_normalized
        assert "store" in glossary_normalized
        assert "revenue" in glossary_normalized

    def test_schema_pruner_and_glossary_agree_on_product(self):
        q = "Top selling items by branch"
        pruner_normalized = self._simulate_schema_pruner_normalize(q)
        glossary_normalized = normalize_business_terms(q)
        assert "product" in pruner_normalized
        assert "store" in pruner_normalized
        assert "product" in glossary_normalized
        assert "store" in glossary_normalized

    def test_glossary_coverage(self):
        """Every term in the original SYNONYMS should still be covered."""
        from app.constants.schema_pruning import SYNONYMS
        original_synonyms = {
            "items", "goods", "merchandise", "sku", "skus",
            "branch", "branches", "shop", "shops", "location", "locations",
            "outlet", "outlets",
            "income", "sales", "turnover",
            "earnings", "margin", "profitability",
            "client", "clients", "buyer", "buyers", "shopper", "shoppers",
            "promotion", "promotions", "coupon", "coupons", "offer", "offers",
            "anomaly", "anomalies", "flag", "flags", "warning", "warnings",
        }
        for synonym in original_synonyms:
            assert synonym in SYNONYMS, f"Missing synonym: {synonym}"
            assert SYNONYMS[synonym] is not None, f"Synonym {synonym} has no canonical"
