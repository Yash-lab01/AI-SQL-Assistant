"""
SQL Query Classifier for AI SQL Assistant.
Classifies SQL queries as READ, WRITE, DESTRUCTIVE, or DDL
using sqlparse tokenization and regex patterns.
"""

import re
import sqlparse
from enum import Enum


class QueryType(Enum):
    """Classification types for SQL queries."""

    READ = "READ"  # SELECT, SHOW, DESCRIBE, EXPLAIN
    WRITE = "WRITE"  # INSERT, UPDATE (with WHERE), DELETE (with WHERE)
    DESTRUCTIVE = "DESTRUCTIVE"  # DROP, TRUNCATE, DELETE/UPDATE without WHERE
    DDL = "DDL"  # CREATE, ALTER (non-destructive)
    UNKNOWN = "UNKNOWN"


# Patterns that indicate destructive operations
DESTRUCTIVE_PATTERNS = [
    # DROP anything
    re.compile(r"\bDROP\s+(TABLE|DATABASE|INDEX|VIEW|SCHEMA)\b", re.IGNORECASE),
    # TRUNCATE
    re.compile(r"\bTRUNCATE\s+(TABLE\s+)?\w+", re.IGNORECASE),
    # DELETE without WHERE
    re.compile(r"\bDELETE\s+FROM\s+\S+\s*;?\s*$", re.IGNORECASE),
    # UPDATE without WHERE
    re.compile(r"\bUPDATE\s+\S+\s+SET\b(?!.*\bWHERE\b)", re.IGNORECASE | re.DOTALL),
    # ALTER TABLE ... DROP
    re.compile(r"\bALTER\s+TABLE\s+\S+\s+DROP\b", re.IGNORECASE),
]

# Read-only statement types
READ_KEYWORDS = {"SELECT", "SHOW", "DESCRIBE", "DESC", "EXPLAIN"}

# Write statement types (need further analysis for WHERE clause)
WRITE_KEYWORDS = {"INSERT", "UPDATE", "DELETE", "REPLACE"}

# DDL statement types
DDL_KEYWORDS = {"CREATE", "ALTER"}


def classify_query(sql: str) -> QueryType:
    """
    Classify a SQL query into READ, WRITE, DESTRUCTIVE, or DDL.

    Args:
        sql: SQL query string (single statement).

    Returns:
        QueryType enum value.
    """
    if not sql or not sql.strip():
        return QueryType.UNKNOWN

    # Normalize whitespace
    clean_sql = " ".join(sql.strip().split())

    # Check destructive patterns first (highest priority)
    for pattern in DESTRUCTIVE_PATTERNS:
        if pattern.search(clean_sql):
            return QueryType.DESTRUCTIVE

    # Parse with sqlparse to get statement type
    parsed = sqlparse.parse(clean_sql)
    if not parsed:
        return QueryType.UNKNOWN

    statement = parsed[0]
    first_token = statement.get_type()

    # sqlparse returns the statement type (SELECT, INSERT, etc.)
    if first_token:
        upper_type = first_token.upper()
        if upper_type in READ_KEYWORDS:
            return QueryType.READ
        if upper_type in DDL_KEYWORDS:
            return QueryType.DDL
        if upper_type in WRITE_KEYWORDS:
            return QueryType.WRITE

    # Fallback: check first keyword manually
    first_word = clean_sql.split()[0].upper().rstrip(";")
    if first_word in READ_KEYWORDS:
        return QueryType.READ
    if first_word in DDL_KEYWORDS:
        return QueryType.DDL
    if first_word in WRITE_KEYWORDS:
        return QueryType.WRITE
    if first_word in {"DROP", "TRUNCATE"}:
        return QueryType.DESTRUCTIVE

    return QueryType.UNKNOWN


def classify_multi_statement(sql: str) -> list[tuple[str, QueryType]]:
    """
    Classify multiple SQL statements separated by semicolons.

    Returns highest-risk classification if any statement is destructive.

    Args:
        sql: SQL string potentially containing multiple statements.

    Returns:
        List of (statement_str, QueryType) tuples.
    """
    statements = sqlparse.split(sql)
    results = []
    for stmt in statements:
        stmt = stmt.strip()
        if stmt:
            results.append((stmt, classify_query(stmt)))
    return results


def get_highest_risk(classifications: list[tuple[str, QueryType]]) -> QueryType:
    """
    Get the highest risk level from a list of classified statements.
    Risk order: DESTRUCTIVE > WRITE > DDL > READ > UNKNOWN
    """
    risk_order = {
        QueryType.DESTRUCTIVE: 4,
        QueryType.WRITE: 3,
        QueryType.DDL: 2,
        QueryType.READ: 1,
        QueryType.UNKNOWN: 0,
    }

    if not classifications:
        return QueryType.UNKNOWN

    return max(classifications, key=lambda x: risk_order.get(x[1], 0))[1]
