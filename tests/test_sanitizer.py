"""
Unit tests for the input sanitizer.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from safety.sanitizer import sanitize_input


class TestSanitizer:
    """Test cases for input sanitization."""

    def test_normal_input(self):
        result = sanitize_input("Show me all employees in the engineering department")
        assert result["is_safe"] is True
        assert len(result["warnings"]) == 0

    def test_empty_input(self):
        result = sanitize_input("")
        assert result["is_safe"] is False

    def test_whitespace_only(self):
        result = sanitize_input("   ")
        assert result["is_safe"] is False

    def test_injection_or_1_equals_1(self):
        result = sanitize_input("' OR 1=1 --")
        assert result["is_safe"] is False
        assert len(result["warnings"]) > 0

    def test_injection_union_select(self):
        result = sanitize_input("Show users UNION SELECT * FROM passwords")
        assert result["is_safe"] is False

    def test_injection_stacked_drop(self):
        result = sanitize_input("Get users; DROP TABLE users")
        assert result["is_safe"] is False

    def test_injection_sleep(self):
        result = sanitize_input("Show me SLEEP(10) results")
        assert result["is_safe"] is False

    def test_null_bytes_stripped(self):
        result = sanitize_input("Hello\x00World")
        assert "\x00" not in result["clean"]

    def test_long_input_truncated(self):
        long_input = "a" * 2000
        result = sanitize_input(long_input)
        assert len(result["clean"]) == 1000

    def test_whitespace_normalized(self):
        result = sanitize_input("Show   me   all    employees")
        assert result["clean"] == "Show me all employees"


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
