"""
Safety Guard for AI SQL Assistant.
Pre-execution hook that blocks, confirms, or allows queries
based on classification. Also handles row-limit and read-only mode.
"""

import re
from enum import Enum
from dataclasses import dataclass

from safety.classifier import QueryType, classify_query, classify_multi_statement, get_highest_risk
from utils.config import Config


class Decision(Enum):
    """Safety gate decision types."""

    ALLOW = "ALLOW"  # Execute immediately
    CONFIRM = "CONFIRM"  # Requires user confirmation
    BLOCK = "BLOCK"  # Blocked entirely


@dataclass
class SafetyResult:
    """Result of a safety check."""

    decision: Decision
    query_type: QueryType
    original_sql: str
    modified_sql: str  # May have LIMIT appended
    reason: str
    affected_rows_sql: str = None  # SQL to preview affected rows


class SafetyGuard:
    """
    Pre-execution safety gate for SQL queries.

    Responsibilities:
    - Block destructive queries (DROP, TRUNCATE, DELETE/UPDATE without WHERE)
    - Require confirmation for write queries
    - Enforce read-only mode
    - Auto-append LIMIT to unbounded SELECT queries
    """

    def __init__(self, read_only: bool = None, row_limit: int = None):
        self.read_only = read_only if read_only is not None else Config.READ_ONLY_MODE
        self.row_limit = row_limit if row_limit is not None else Config.DEFAULT_ROW_LIMIT

    def check(self, sql: str) -> SafetyResult:
        """
        Check a SQL query and return a safety decision.

        Args:
            sql: SQL query string to evaluate.

        Returns:
            SafetyResult with decision, modified SQL, and reason.
        """
        if not sql or not sql.strip():
            return SafetyResult(
                decision=Decision.BLOCK,
                query_type=QueryType.UNKNOWN,
                original_sql=sql,
                modified_sql=sql,
                reason="Empty query.",
            )

        clean_sql = sql.strip().rstrip(";").strip()

        # Check for multiple statements (potential injection)
        classifications = classify_multi_statement(clean_sql)
        if len(classifications) > 1:
            highest_risk = get_highest_risk(classifications)
            if highest_risk in (QueryType.DESTRUCTIVE, QueryType.WRITE, QueryType.DDL):
                return SafetyResult(
                    decision=Decision.BLOCK,
                    query_type=highest_risk,
                    original_sql=sql,
                    modified_sql=sql,
                    reason="Multi-statement queries containing write/destructive operations are blocked for safety.",
                )

        query_type = classify_query(clean_sql)

        # Read-only mode: block everything except READ
        if self.read_only and query_type != QueryType.READ:
            return SafetyResult(
                decision=Decision.BLOCK,
                query_type=query_type,
                original_sql=sql,
                modified_sql=sql,
                reason=f"Read-only mode is enabled. {query_type.value} queries are not allowed.",
            )

        # DESTRUCTIVE: always block
        if query_type == QueryType.DESTRUCTIVE:
            return SafetyResult(
                decision=Decision.BLOCK,
                query_type=query_type,
                original_sql=sql,
                modified_sql=sql,
                reason=self._get_destructive_reason(clean_sql),
            )

        # WRITE: require confirmation
        if query_type == QueryType.WRITE:
            affected_sql = self._build_affected_rows_query(clean_sql)
            return SafetyResult(
                decision=Decision.CONFIRM,
                query_type=query_type,
                original_sql=sql,
                modified_sql=clean_sql,
                reason=f"This is a {query_type.value} operation that will modify data.",
                affected_rows_sql=affected_sql,
            )

        # DDL: require confirmation
        if query_type == QueryType.DDL:
            return SafetyResult(
                decision=Decision.CONFIRM,
                query_type=query_type,
                original_sql=sql,
                modified_sql=clean_sql,
                reason="This is a DDL operation that will modify the database structure.",
            )

        # READ: allow, but apply row limit if needed
        if query_type == QueryType.READ:
            modified = self._apply_row_limit(clean_sql)
            return SafetyResult(
                decision=Decision.ALLOW,
                query_type=query_type,
                original_sql=sql,
                modified_sql=modified,
                reason="Read-only query. Safe to execute.",
            )

        # UNKNOWN: block for safety
        return SafetyResult(
            decision=Decision.BLOCK,
            query_type=query_type,
            original_sql=sql,
            modified_sql=sql,
            reason="Could not determine query type. Blocked for safety.",
        )

    def _apply_row_limit(self, sql: str) -> str:
        """
        Auto-append LIMIT to SELECT queries that don't already have one.
        Only applies to SELECT statements.
        """
        upper_sql = sql.upper().strip()

        if not upper_sql.startswith("SELECT"):
            return sql

        # Don't add LIMIT if already present
        if re.search(r"\bLIMIT\s+\d+", upper_sql):
            return sql

        # Don't add LIMIT to COUNT/aggregate-only queries
        if re.search(r"SELECT\s+(COUNT|SUM|AVG|MIN|MAX)\s*\(", upper_sql) and "GROUP BY" not in upper_sql:
            return sql

        return f"{sql} LIMIT {self.row_limit}"

    def _get_destructive_reason(self, sql: str) -> str:
        """Generate a human-readable reason for why a query was blocked."""
        upper = sql.upper()

        if "DROP" in upper:
            return "🛑 DROP operations are blocked. This would permanently delete database objects."
        if "TRUNCATE" in upper:
            return "🛑 TRUNCATE is blocked. This would delete ALL rows from the table irreversibly."
        if "DELETE" in upper and "WHERE" not in upper:
            return "🛑 DELETE without WHERE clause is blocked. This would delete ALL rows from the table."
        if "UPDATE" in upper and "WHERE" not in upper:
            return "🛑 UPDATE without WHERE clause is blocked. This would modify ALL rows in the table."
        if "ALTER" in upper and "DROP" in upper:
            return "🛑 ALTER TABLE DROP is blocked. This would permanently remove columns or constraints."

        return "🛑 This query was classified as destructive and has been blocked."

    def _build_affected_rows_query(self, sql: str) -> str:
        """
        Build a SELECT COUNT(*) query to preview how many rows
        would be affected by a DELETE or UPDATE statement.

        Returns None if not applicable.
        """
        upper = sql.upper().strip()

        # DELETE FROM table WHERE ...
        delete_match = re.match(
            r"DELETE\s+FROM\s+(\S+)\s+WHERE\s+(.*)",
            sql,
            re.IGNORECASE | re.DOTALL,
        )
        if delete_match:
            table = delete_match.group(1)
            where = delete_match.group(2)
            return f"SELECT COUNT(*) as affected_rows FROM {table} WHERE {where}"

        # UPDATE table SET ... WHERE ...
        update_match = re.match(
            r"UPDATE\s+(\S+)\s+SET\s+.*?\s+WHERE\s+(.*)",
            sql,
            re.IGNORECASE | re.DOTALL,
        )
        if update_match:
            table = update_match.group(1)
            where = update_match.group(2)
            return f"SELECT COUNT(*) as affected_rows FROM {table} WHERE {where}"

        return None
