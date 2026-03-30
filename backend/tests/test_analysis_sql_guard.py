import pytest

from dcap.analysis.sql_guard import ensure_safe_readonly_sql


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM news_article",
        "WITH t AS (SELECT 1 AS x) SELECT x FROM t",
        "select title from news_article limit 10;",
    ],
)
def test_sql_guard_accepts_readonly_queries(sql: str) -> None:
    ensure_safe_readonly_sql(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM news_article",
        "UPDATE news_article SET title='x'",
        "SELECT 1; DROP TABLE news_article;",
        "INSERT INTO news_article(title) VALUES('x')",
    ],
)
def test_sql_guard_rejects_write_or_multi_statement(sql: str) -> None:
    with pytest.raises(ValueError):
        ensure_safe_readonly_sql(sql)
