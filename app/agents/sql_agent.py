from __future__ import annotations
import logging
import time
import re
from datetime import datetime, date

_SLASH_DATE_PATTERN = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")

def _normalize_dates_in_query(self, query: str) -> str:
    """Convert DD/MM/YYYY dates in the user's question to unambiguous ISO format."""
    def replace(match):
        day, month, year = match.groups()
        try:
            dt = datetime(int(year), int(month), int(day))  # day-first interpretation
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return match.group(0)  # leave unparseable matches untouched
    return _SLASH_DATE_PATTERN.sub(replace, query)
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.exceptions import (
    SQLAgentError,
    AgentMaxRetriesExceeded,
)
from app.core.security import audit_logger, pii_masker, sql_validator

from app.infrastructure.database import database
from app.infrastructure.llm_client import ollama_client

from app.memory.schema_cache import schema_cache
from app.memory.semantic_cache import semantic_cache

from app.prompts.sql_prompt import (
    SQL_SYSTEM_PROMPT,
    SQL_USER_PROMPT,
    SQL_FEW_SHOT_EXAMPLES,
    SQL_RETRY_SYSTEM_PROMPT,
    SQL_RETRY_USER_PROMPT,
)

logger = logging.getLogger(__name__)


@dataclass
class SQLAgentResult:
    success: bool
    sql: str = ""
    rows: List[Dict[str, Any]] = field(default_factory=list)
    masked_rows: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None
    duration_ms: float = 0.0
    from_cache: bool = False
    retries: int = 0


class SQLAgent:

    def __init__(self, max_retries: int = 3) -> None:
        self.max_retries = max_retries


    def execute(self, natural_query: str, user_id: str = "anonymous") -> SQLAgentResult:
        start = time.time()
        result = SQLAgentResult(success=False)
        logger.info("User Query: %s", natural_query)

        natural_query = self._normalize_dates_in_query(natural_query)
        logger.info("Normalized query: %s", natural_query)

        try:
            cached = self._check_cache(natural_query)
            if cached:
                logger.info(
                    "Semantic cache HIT (%.3f): %s",
                    cached["similarity"],
                    cached["natural_query"],
                )

                result.sql = cached["sql"]
                result.from_cache = True
                logger.info("Using cached SQL.")
                result.retries = 0

                execution_result = self._execute_sql(
                    cached["sql"],
                    user_id,
                )
                if execution_result["success"]:
                    result.success = True
                    result.rows = execution_result["rows"]
                    result.masked_rows = execution_result["masked_rows"]
                    result.duration_ms = (time.time() - start) * 1000
                    return result
                else:
                    logger.warning(
                        "Cached SQL failed: %s. Falling back to LLM generation.",
                        execution_result["error"],
                    )

            logger.info("Loading schema from cache...")
            schema = self._get_schema()
            logger.info("Semantic cache MISS. Generating SQL with Ollama...")
            sql = self._generate_sql(natural_query, schema)
            result.retries = 0
            while result.retries < self.max_retries:
                if result.retries > 0:
                    logger.warning(
                        "Retry %d/%d. Previous attempt failed: %s",
                        result.retries + 1,
                        self.max_retries,
                        result.error,
                    )
                    sql = self._regenerate_sql(natural_query, schema, sql ,result.error or "")
                valid, msg = self._validate_sql(sql)
                if not valid:
                    logger.warning("SQL Validation Failed: %s", msg)
                    result.error = msg
                    result.retries += 1
                    continue
                execution_result = self._execute_sql(sql, user_id)
                if execution_result["success"]:
                    result.success = True
                    result.sql = sql
                    result.rows = execution_result["rows"]
                    result.masked_rows = execution_result["masked_rows"]
                    result.duration_ms = (time.time() - start) * 1000
                    self._store_cache(natural_query, sql)
                    logger.info("SQL stored in semantic cache.")
                    return result
                else:
                    result.error = execution_result.get("error", "Execution failed")
                    result.retries += 1
            raise AgentMaxRetriesExceeded(
                f"SQL generation failed after {self.max_retries} retries. Last error: {result.error}"
            )
        except SQLAgentError:
            raise
        except Exception as e:
            logger.exception("SQL Agent failed.")
            result.success = False
            result.error = f"SQL Agent error: {e!s}"
            result.duration_ms = (time.time() - start) * 1000
            return result
        

    def _check_cache(self, query: str) -> Optional[Dict[str, Any]]:
        logger.info("Checking semantic cache...")
        return semantic_cache.lookup(query)


    def _store_cache(self, query: str, sql: str) -> None:
        try:
            semantic_cache.store(query, sql)
            logger.info("Stored SQL in semantic cache.")
        except Exception as e:
            logger.warning("Failed to store semantic cache: %s", e)


    def _get_schema(self) -> str:
        return schema_cache.format_schema_for_prompt()



    _SLASH_DATE_PATTERN = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")

    def _normalize_dates_in_query(self, query: str) -> str:
        """Convert DD/MM/YYYY dates in the user's question to unambiguous ISO format."""
        def replace(match):
            day, month, year = match.groups()
            try:
                dt = datetime(int(year), int(month), int(day))  # day-first interpretation
                return dt.strftime("%Y-%m-%d")
            except ValueError:
                return match.group(0)  # leave unparseable matches untouched
        return _SLASH_DATE_PATTERN.sub(replace, query)
    

    def _generate_sql(self, query: str, schema: str) -> str:
        system_prompt = (
            SQL_SYSTEM_PROMPT
            + "\n\n"
            + SQL_FEW_SHOT_EXAMPLES
        )
        today = date.today().isoformat()
        messages = [
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": SQL_USER_PROMPT.format(
                    schema=schema,
                    query=query,
                    today = today,
                ),
            },
        ]

        response = ollama_client.chat(messages, temperature=0.1)
        logger.debug("Raw LLM response:\n%s", response)
        sql = self._extract_sql(response)
        logger.info("Generated SQL:\n%s", sql)
        return sql


    def _regenerate_sql(self, query: str, schema: str,previous_sql: str, error_msg: str) -> str:
        today = date.today().isoformat()
        messages = [
            {
                "role": "system",
                "content": SQL_RETRY_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": SQL_RETRY_USER_PROMPT.format(
                    schema=schema,
                    query=query,
                    previous_sql=previous_sql,
                    error=error_msg,
                    today = today,
                ),
            },
        ]

        response = ollama_client.chat(messages, temperature=0.1)
        logger.debug("Retry response:\n%s", response)
        sql = self._extract_sql(response)
        logger.info("Regenerated SQL:\n%s", sql)
        return sql


    def _extract_sql(self, response: str) -> str:
        cleaned = response.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            cleaned = "\n".join(
                line for line in lines if not line.startswith("```")
            ).strip()
        if cleaned.upper().startswith("SELECT"):
            return cleaned
        for line in cleaned.split("\n"):
            if line.strip().upper().startswith("SELECT"):
                return line.strip()
        return cleaned.strip()


    def _validate_sql(self, sql: str) -> Tuple[bool, str]:
        sql = sql_validator.inject_row_limit(sql)
        logger.debug("Validating generated SQL.")
        valid, msg = sql_validator.validate(sql)
        return valid, msg


    def _execute_sql(
        self, sql: str, user_id: str
    ) -> Dict[str, Any]:
        sql = sql_validator.inject_row_limit(sql)
        start = time.time()
        try:
            rows = database.execute_query(sql, timeout=settings.query_timeout)
            logger.info("SQL executed successfully. Returned %d rows.", len(rows))
            row_check, row_msg = sql_validator.validate_row_count(rows)
            if not row_check:
                return {"success": False, "error": row_msg, "rows": [], "masked_rows": []}
            masked_rows = pii_masker.mask_rows(rows)
            elapsed = (time.time() - start) * 1000
            audit_logger.log_query(
                user_id=user_id,
                sql=sql,
                result_summary=f"{len(rows)} rows",
                duration_ms=elapsed,
                success=True,
            )
            return {"success": True, "rows": rows, "masked_rows": masked_rows}
        except Exception as e:
            elapsed = (time.time() - start) * 1000
            audit_logger.log_query(
                user_id=user_id,
                sql=sql,
                result_summary="",
                duration_ms=elapsed,
                success=False,
                error=str(e),
            )
            return {"success": False, "error": str(e), "rows": [], "masked_rows": []}


sql_agent = SQLAgent()