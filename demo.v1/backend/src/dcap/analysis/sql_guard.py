from __future__ import annotations

import re

FORBIDDEN_KEYWORDS = (
    "insert",
    "update",
    "delete",
    "drop",
    "alter",
    "create",
    "truncate",
    "grant",
    "revoke",
    "vacuum",
    "attach",
    "detach",
    "pragma",
)


def ensure_safe_readonly_sql(sql: str) -> None:
    stripped = sql.strip()
    if not stripped:
        raise ValueError("SQL is empty")

    normalized = _strip_sql_comments(stripped)
    lowered = normalized.lower()

    if not (lowered.startswith("select") or lowered.startswith("with")):
        raise ValueError("Only SELECT or WITH queries are allowed")

    if _has_multiple_statements(normalized):
        raise ValueError("Multiple SQL statements are not allowed")

    pattern = r"\\b(" + "|".join(FORBIDDEN_KEYWORDS) + r")\\b"
    if re.search(pattern, lowered, flags=re.IGNORECASE):
        raise ValueError("SQL contains forbidden write/ddl keywords")


def _strip_sql_comments(sql: str) -> str:
    no_inline = re.sub(r"--.*?$", "", sql, flags=re.MULTILINE)
    no_block = re.sub(r"/\\*.*?\\*/", "", no_inline, flags=re.DOTALL)
    return no_block.strip()


def _has_multiple_statements(sql: str) -> bool:
    body = sql.strip()
    if body.endswith(";"):
        body = body[:-1]
    return ";" in body
