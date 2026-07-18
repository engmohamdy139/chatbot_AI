from __future__ import annotations


class SalesChatbotError(Exception):
    pass


class DatabaseConnectionError(SalesChatbotError):
    pass


class DatabaseExecutionError(SalesChatbotError):
    pass


class SQLValidationError(SalesChatbotError):
    pass


class SQLBlockedKeywordError(SQLValidationError):
    pass


class SQLRowLimitExceededError(SQLValidationError):
    pass


class LLMError(SalesChatbotError):
    pass


class LLMConnectionError(LLMError):
    pass


class LLMResponseError(LLMError):
    pass


class CacheError(SalesChatbotError):
    pass


class CacheConnectionError(CacheError):
    pass


class SearchError(SalesChatbotError):
    pass


class WebSearchError(SalesChatbotError):
    pass


class PromptInjectionError(WebSearchError):
    pass


class VisualizationError(SalesChatbotError):
    pass


class AgentError(SalesChatbotError):
    pass


class SQLAgentError(AgentError):
    pass


class AgentMaxRetriesExceeded(AgentError):
    pass


class ConfigurationError(SalesChatbotError):
    pass


class PIIMaskingError(SalesChatbotError):
    pass