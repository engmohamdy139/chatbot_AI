from __future__ import annotations

import logging
from typing import Any, Dict, List

from app.core.config import settings
from app.infrastructure.database import DatabaseClient, database as default_database

logger = logging.getLogger(__name__)


class SchemaLoader:
    def __init__(self, database: DatabaseClient | None = None) -> None:
        self._database = database or default_database

    def load_schema(self) -> Dict[str, Any]:
        if not settings.is_sqlite:
            raise RuntimeError("SchemaLoader currently only supports SQLite databases")

        logger.info("Extracting schema directly from the database...")
        tables = self._load_tables()
        relationships = self._load_relationships(tables)
        return {
            "tables": tables,
            "relationships": relationships,
        }

    def _load_tables(self) -> Dict[str, Dict[str, str]]:
        table_names = self._get_table_names()
        tables: Dict[str, Dict[str, str]] = {}
        for name in table_names:
            tables[name] = self._get_columns(name)
        return tables

    def _get_table_names(self) -> List[str]:
        rows = self._database.execute_query(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%' "
            "ORDER BY name"
        )
        return [row["name"] for row in rows]

    def _get_columns(self, table_name: str) -> Dict[str, str]:
        rows = self._database.execute_query(
            f"PRAGMA table_info('{table_name}')"
        )
        columns: Dict[str, str] = {}
        for row in rows:
            col_name = row["name"]
            col_type = row["type"]
            if row.get("pk"):
                col_type = f"{col_type} PRIMARY KEY"
            columns[col_name] = col_type
        return columns

    def _load_relationships(
        self,
        tables: Dict[str, Dict[str, str]],
    ) -> Dict[str, List[str]]:
        forward: Dict[str, List[str]] = {}

        for table_name in tables:
            try:
                fk_rows = self._database.execute_query(
                    f"PRAGMA foreign_key_list('{table_name}')"
                )
            except Exception:
                fk_rows = []

            refs: List[str] = []
            seen: set[str] = set()
            for row in fk_rows:
                ref_table = row.get("table")
                if ref_table and ref_table not in seen:
                    refs.append(ref_table)
                    seen.add(ref_table)
            if refs:
                forward[table_name] = refs

        reverse: Dict[str, List[str]] = {}
        for table_name in tables:
            for parent, children in forward.items():
                if table_name in children:
                    if table_name not in reverse:
                        reverse[table_name] = []
                    reverse[table_name].append(parent)

        relationships: Dict[str, List[str]] = {}
        for table_name in sorted(tables.keys()):
            rels: List[str] = []
            if table_name in forward:
                rels.extend(forward[table_name])
            if table_name in reverse:
                rels.extend(reverse[table_name])
            if rels:
                relationships[table_name] = rels

        return relationships
