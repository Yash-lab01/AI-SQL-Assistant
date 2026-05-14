"""
Input sanitizer for AI SQL Assistant.
Detects and prevents SQL injection patterns in natural language input.
"""

import re


# Patterns that suggest SQL injection attempts in user input
INJECTION_PATTERNS = [
    # Classic injection: ' OR 1=1 --
    re.compile(r"('\s*OR\s+\d+\s*=\s*\d+)", re.IGNORECASE),
    # Comment-based injection: --
    re.compile(r"(--\s*$|;\s*--)", re.IGNORECASE),
    # UNION-based injection
    re.compile(r"\bUNION\s+(ALL\s+)?SELECT\b", re.IGNORECASE),
    # Stacked queries in NL input: ; DROP TABLE
    re.compile(r";\s*(DROP|DELETE|TRUNCATE|UPDATE|INSERT|ALTER)\b", re.IGNORECASE),
    # xp_cmdshell (SQL Server specific, but good to catch)
    re.compile(r"\bxp_cmdshell\b", re.IGNORECASE),
    # LOAD_FILE / INTO OUTFILE (MySQL file access)
    re.compile(r"\b(LOAD_FILE|INTO\s+OUTFILE|INTO\s+DUMPFILE)\b", re.IGNORECASE),
    # SLEEP / BENCHMARK (timing attacks)
    re.compile(r"\b(SLEEP|BENCHMARK)\s*\(", re.IGNORECASE),
]


def sanitize_input(user_input: str) -> dict:
    """
    Sanitize natural language input from the user.

    Args:
        user_input: Raw natural language input string.

    Returns:
        dict with keys:
            - 'clean': sanitized input string
            - 'is_safe': bool indicating if input appears safe
            - 'warnings': list of warning messages for detected issues
    """
    if not user_input or not user_input.strip():
        return {
            "clean": "",
            "is_safe": False,
            "warnings": ["Empty input."],
        }

    warnings = []
    clean = user_input.strip()

    # Check for injection patterns
    for pattern in INJECTION_PATTERNS:
        match = pattern.search(clean)
        if match:
            warnings.append(
                f"⚠️ Suspicious pattern detected: '{match.group()[:50]}'"
            )

    # Check for excessive special characters (potential injection)
    special_count = len(re.findall(r"[;'\"\-\-]", clean))
    if special_count > 10:
        warnings.append(
            f"⚠️ Unusual number of special characters ({special_count}) in input."
        )

    # Strip null bytes
    clean = clean.replace("\x00", "")

    # Normalize whitespace
    clean = " ".join(clean.split())

    # Limit input length (prevent prompt injection via very long inputs)
    max_length = 1000
    if len(clean) > max_length:
        clean = clean[:max_length]
        warnings.append(
            f"⚠️ Input truncated to {max_length} characters."
        )

    is_safe = len(warnings) == 0

    return {
        "clean": clean,
        "is_safe": is_safe,
        "warnings": warnings,
    }
