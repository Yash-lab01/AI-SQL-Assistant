"""
Unit tests for the safety guard.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from safety.guard import SafetyGuard, Decision
from safety.classifier import QueryType


class TestSafetyGuard:
    """Test cases for the safety guard."""

    def setup_method(self):
        """Create a fresh guard for each test."""
        self.guard = SafetyGuard(read_only=False, row_limit=100)

    # ── ALLOW decisions ──
    def test_select_allowed(self):
        result = self.guard.check("SELECT * FROM users")
        assert result.decision == Decision.ALLOW

    def test_show_allowed(self):
        result = self.guard.check("SHOW TABLES")
        assert result.decision == Decision.ALLOW

    # ── BLOCK decisions ──
    def test_drop_blocked(self):
        result = self.guard.check("DROP TABLE users")
        assert result.decision == Decision.BLOCK

    def test_truncate_blocked(self):
        result = self.guard.check("TRUNCATE TABLE users")
        assert result.decision == Decision.BLOCK

    def test_delete_without_where_blocked(self):
        result = self.guard.check("DELETE FROM users")
        assert result.decision == Decision.BLOCK

    def test_update_without_where_blocked(self):
        result = self.guard.check("UPDATE users SET active = 0")
        assert result.decision == Decision.BLOCK

    def test_empty_query_blocked(self):
        result = self.guard.check("")
        assert result.decision == Decision.BLOCK

    # ── CONFIRM decisions ──
    def test_insert_needs_confirmation(self):
        result = self.guard.check("INSERT INTO users (name) VALUES ('Alice')")
        assert result.decision == Decision.CONFIRM

    def test_update_with_where_needs_confirmation(self):
        result = self.guard.check("UPDATE users SET name = 'Bob' WHERE id = 1")
        assert result.decision == Decision.CONFIRM

    def test_delete_with_where_needs_confirmation(self):
        result = self.guard.check("DELETE FROM users WHERE id = 1")
        assert result.decision == Decision.CONFIRM

    def test_create_table_needs_confirmation(self):
        result = self.guard.check("CREATE TABLE test (id INT)")
        assert result.decision == Decision.CONFIRM

    # ── Read-only mode ──
    def test_read_only_blocks_insert(self):
        guard = SafetyGuard(read_only=True, row_limit=100)
        result = guard.check("INSERT INTO users (name) VALUES ('Alice')")
        assert result.decision == Decision.BLOCK

    def test_read_only_allows_select(self):
        guard = SafetyGuard(read_only=True, row_limit=100)
        result = guard.check("SELECT * FROM users")
        assert result.decision == Decision.ALLOW

    # ── Row limit ──
    def test_row_limit_appended(self):
        result = self.guard.check("SELECT * FROM users")
        assert "LIMIT 100" in result.modified_sql

    def test_row_limit_not_doubled(self):
        result = self.guard.check("SELECT * FROM users LIMIT 50")
        assert "LIMIT 100" not in result.modified_sql
        assert "LIMIT 50" in result.modified_sql

    def test_count_no_limit(self):
        result = self.guard.check("SELECT COUNT(*) FROM users")
        assert "LIMIT" not in result.modified_sql

    # ── Multi-statement ──
    def test_multi_statement_write_blocked(self):
        result = self.guard.check("SELECT 1; DROP TABLE users")
        assert result.decision == Decision.BLOCK

    # ── Affected rows preview ──
    def test_delete_affected_rows_sql(self):
        result = self.guard.check("DELETE FROM users WHERE id = 1")
        assert result.affected_rows_sql is not None
        assert "COUNT" in result.affected_rows_sql

    def test_update_affected_rows_sql(self):
        result = self.guard.check("UPDATE users SET name = 'Bob' WHERE id = 1")
        assert result.affected_rows_sql is not None
        assert "COUNT" in result.affected_rows_sql


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
