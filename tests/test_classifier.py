"""
Unit tests for the SQL query classifier.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from safety.classifier import classify_query, QueryType, classify_multi_statement, get_highest_risk


class TestClassifier:
    """Test cases for query classification."""

    # ── READ queries ──
    def test_select(self):
        assert classify_query("SELECT * FROM users") == QueryType.READ

    def test_select_with_where(self):
        assert classify_query("SELECT name FROM users WHERE id = 1") == QueryType.READ

    def test_select_join(self):
        assert classify_query("SELECT u.name, d.name FROM users u JOIN departments d ON u.dept_id = d.id") == QueryType.READ

    def test_show_tables(self):
        assert classify_query("SHOW TABLES") == QueryType.READ

    def test_describe(self):
        assert classify_query("DESCRIBE users") == QueryType.READ

    def test_explain(self):
        assert classify_query("EXPLAIN SELECT * FROM users") == QueryType.READ

    # ── WRITE queries ──
    def test_insert(self):
        assert classify_query("INSERT INTO users (name) VALUES ('Alice')") == QueryType.WRITE

    def test_update_with_where(self):
        assert classify_query("UPDATE users SET name = 'Bob' WHERE id = 1") == QueryType.WRITE

    def test_delete_with_where(self):
        assert classify_query("DELETE FROM users WHERE id = 1") == QueryType.WRITE

    # ── DESTRUCTIVE queries ──
    def test_drop_table(self):
        assert classify_query("DROP TABLE users") == QueryType.DESTRUCTIVE

    def test_drop_database(self):
        assert classify_query("DROP DATABASE mydb") == QueryType.DESTRUCTIVE

    def test_truncate(self):
        assert classify_query("TRUNCATE TABLE users") == QueryType.DESTRUCTIVE

    def test_delete_without_where(self):
        assert classify_query("DELETE FROM users") == QueryType.DESTRUCTIVE

    def test_update_without_where(self):
        assert classify_query("UPDATE users SET name = 'Bob'") == QueryType.DESTRUCTIVE

    def test_alter_drop_column(self):
        assert classify_query("ALTER TABLE users DROP COLUMN email") == QueryType.DESTRUCTIVE

    # ── DDL queries ──
    def test_create_table(self):
        assert classify_query("CREATE TABLE test (id INT)") == QueryType.DDL

    def test_alter_add_column(self):
        assert classify_query("ALTER TABLE users ADD COLUMN age INT") == QueryType.DDL

    # ── Edge cases ──
    def test_empty_string(self):
        assert classify_query("") == QueryType.UNKNOWN

    def test_none_like(self):
        assert classify_query("   ") == QueryType.UNKNOWN

    # ── Multi-statement ──
    def test_multi_statement_risk(self):
        results = classify_multi_statement("SELECT * FROM users; DROP TABLE users")
        highest = get_highest_risk(results)
        assert highest == QueryType.DESTRUCTIVE

    def test_multi_statement_safe(self):
        results = classify_multi_statement("SELECT 1; SELECT 2")
        highest = get_highest_risk(results)
        assert highest == QueryType.READ


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
