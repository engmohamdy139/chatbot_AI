from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import sqlglot
from sqlglot import exp

from app.core.config import settings

logger = logging.getLogger(__name__)


class SQLValidator:
    def __init__(self) -> None:
        self.blocked_keywords = settings.blocked_sql_keywords
        self.max_rows = settings.max_rows

    def validate(self, sql: str) -> Tuple[bool, str]:
        sql_stripped = sql.strip().rstrip(";").strip()
        if not sql_stripped:
            return False, "Empty SQL statement"

        keyword_check, keyword_msg = self._check_blocked_keywords(sql_stripped)
        if not keyword_check:
            return False, keyword_msg

        ast_check, ast_msg = self._parse_ast(sql_stripped)
        if not ast_check:
            return False, ast_msg

        return True, ""

    def _check_blocked_keywords(self, sql: str) -> Tuple[bool, str]:
        sql_upper = sql.upper()
        for keyword in self.blocked_keywords:
            pattern = r"\b" + re.escape(keyword) + r"\b"
            if re.search(pattern, sql_upper):
                return False, f"Blocked keyword detected: {keyword}"
        return True, ""

    def _parse_ast(self, sql: str) -> Tuple[bool, str]:
        try:
            tree = sqlglot.parse_one(sql, dialect="sqlite")
        except Exception as e:
            return False, f"SQL parsing error: {e!s}"

        if tree is None:
            return False, "Could not parse SQL statement"

        allowed_types = (exp.Select, exp.SetOperation)
        if not isinstance(tree, allowed_types):
            return False, "Only SELECT statements are allowed"

        return True, ""

    def inject_row_limit(self, sql: str) -> str:
        sql_stripped = sql.strip().rstrip(";").strip()
        sql_upper = sql_stripped.upper()
        if re.search(r"\bLIMIT\s+\d+", sql_upper):
            return sql_stripped
        return f"{sql_stripped} LIMIT {self.max_rows}"

    def validate_row_count(self, rows: List[Dict[str, Any]]) -> Tuple[bool, str]:
        if len(rows) > self.max_rows:
            return False, f"Row count {len(rows)} exceeds limit of {self.max_rows}"
        return True, ""


class AuditLogger:
    def __init__(self, log_path: Optional[str] = None) -> None:
        path = log_path or settings.audit_log_path
        self.log_dir = Path(path).parent
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = Path(path)
        self._ensure_file()

    def _ensure_file(self) -> None:
        if not self.log_path.exists():
            self.log_path.touch()

    def log_query(
        self,
        user_id: str,
        sql: str,
        result_summary: str,
        duration_ms: float,
        success: bool,
        error: Optional[str] = None,
    ) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "type": "sql_query",
            "user_id": user_id,
            "sql": sql,
            "result_summary": result_summary,
            "duration_ms": round(duration_ms, 2),
            "success": success,
        }

        if error:
            entry["error"] = error

        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def log_web_search(
        self,
        user_id: str,
        query: str,
        provider: str,
        duration_ms: float,
        success: bool,
    ) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "type": "web_search",
            "user_id": user_id,
            "query": query,
            "provider": provider,
            "duration_ms": round(duration_ms, 2),
            "success": success,
        }

        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def get_recent_queries(self, limit: int = 50) -> List[Dict[str, Any]]:
        if not self.log_path.exists():
            return []

        entries: List[Dict[str, Any]] = []

        with open(self.log_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()

                if line:
                    try:
                        entries.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue

        return entries[-limit:]


class PIIMasker:
    def __init__(self) -> None:
        self._salt = settings.pii_salt

    def hash_id(self, value: Any) -> str:
        raw = str(value)
        return hashlib.sha256(f"{raw}{self._salt}".encode()).hexdigest()[:12]

    def bin_age(self, age: Optional[int]) -> str:
        if age is None:
            return "unknown"
        if age < 18:
            return "under_18"
        if age < 25:
            return "18_24"
        if age < 35:
            return "25_34"
        if age < 45:
            return "35_44"
        if age < 55:
            return "45_54"
        if age < 65:
            return "55_64"
        return "65_plus"

    def mask_row(self, row: Dict[str, Any]) -> Dict[str, Any]:
        masked = dict(row)
        for key in list(masked.keys()):
            key_lower = key.lower()
            if "customer_id" in key_lower or "customerid" in key_lower:
                masked[key] = self.hash_id(masked[key])
            if "age" == key_lower:
                masked[key] = self.bin_age(masked.get(key))
            if key_lower in ("email", "phone", "address", "ssn", "credit_card"):
                masked[key] = "[REDACTED]"
            if key_lower in ("name", "customer_name", "full_name"):
                masked[key] = self.hash_id(masked[key])
        return masked

    def mask_rows(self, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [self.mask_row(row) for row in rows]

    def strip_pii_from_text(self, text: str) -> str:
        email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
        text = re.sub(email_pattern, "[EMAIL_REDACTED]", text)
        phone_pattern = r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b"
        text = re.sub(phone_pattern, "[PHONE_REDACTED]", text)
        ssn_pattern = r"\b\d{3}-\d{2}-\d{4}\b"
        text = re.sub(ssn_pattern, "[SSN_REDACTED]", text)
        return text


sql_validator = SQLValidator()
audit_logger = AuditLogger()
pii_masker = PIIMasker()