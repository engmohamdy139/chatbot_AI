from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from typing import Any, Dict, Generator, List, Optional

from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.exceptions import (
    DatabaseConnectionError,
    DatabaseExecutionError,
)

logger = logging.getLogger(__name__)


class DatabaseClient:
    def __init__(self, database_url: Optional[str] = None) -> None:
        url = database_url or settings.database_url

        logger.info("Initializing database connection...")

        self.engine = create_engine(
            url,
            echo=settings.database_echo,
            connect_args=(
                {"check_same_thread": False}
                if settings.is_sqlite
                else {}
            ),
        )

        self._test_connection()

    def _test_connection(self) -> None:
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))

            logger.info("Database connection established successfully")

        except SQLAlchemyError as e:
            logger.exception("Database connection failed")

            raise DatabaseConnectionError(
                f"Failed to connect to database: {e!s}"
            ) from e

    @contextmanager
    def get_connection(self) -> Generator[Connection, None, None]:
        conn = self.engine.connect()

        logger.debug("Database connection opened")

        try:
            yield conn
            conn.commit()

        except SQLAlchemyError as e:
            conn.rollback()

            logger.exception("Transaction rolled back")

            raise DatabaseExecutionError(
                f"Database error: {e!s}"
            ) from e

        finally:
            conn.close()

            logger.debug("Database connection closed")

    def execute_query(
        self,
        sql: str,
        params: Optional[Dict[str, Any]] = None,
        timeout: int = 30,
    ) -> List[Dict[str, Any]]:

        start = time.time()

        logger.info("Executing SQL query...")

        try:
            with self.get_connection() as conn:

                stmt = text(sql)

                if params:
                    stmt = stmt.bindparams(**params)

                    logger.debug(
                        "Query parameters: %s",
                        params,
                    )

                result = conn.execute(stmt)

                columns = list(result.keys())

                rows = [
                    dict(zip(columns, row))
                    for row in result.fetchall()
                ]

            elapsed = (time.time() - start) * 1000

            logger.info(
                "Query executed successfully in %.2f ms | rows=%d",
                elapsed,
                len(rows),
            )

            logger.debug("Executed SQL:\n%s", sql)

            return rows

        except SQLAlchemyError as e:
            elapsed = (time.time() - start) * 1000

            logger.exception(
                "Query failed after %.2f ms",
                elapsed,
            )

            raise DatabaseExecutionError(
                f"Query execution failed: {e!s}"
            ) from e

    def get_schema_info(self) -> List[Dict[str, Any]]:
        logger.info("Loading database schema...")

        if settings.is_sqlite:
            return self._get_sqlite_schema()

        return self._get_generic_schema()

    def _get_sqlite_schema(self) -> List[Dict[str, Any]]:
        sql = """
            SELECT
                name AS table_name,
                sql AS create_statement
            FROM sqlite_master
            WHERE type='table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """

        return self.execute_query(sql)

    def _get_generic_schema(self) -> List[Dict[str, Any]]:
        sql = """
            SELECT
                table_name,
                column_name,
                data_type
            FROM information_schema.columns
            WHERE table_schema = 'public'
            ORDER BY
                table_name,
                ordinal_position
        """

        return self.execute_query(sql)


database = DatabaseClient()