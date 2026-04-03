import sqlite3
from pathlib import Path

import pytest

from dcap.analysis.models import PythonExecuteRequest, SQLExportRequest, SQLQueryRequest
from dcap.analysis.toolkit import AnalysisToolkit


def _prepare_sqlite_db(db_path: Path) -> str:
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS news_article (title TEXT, views INTEGER)")
        conn.execute("DELETE FROM news_article")
        conn.execute("INSERT INTO news_article(title, views) VALUES ('a', 1)")
        conn.execute("INSERT INTO news_article(title, views) VALUES ('b', 2)")
        conn.commit()
    finally:
        conn.close()
    return f"sqlite:///{db_path}"


def test_toolkit_query_should_return_rows(tmp_path: Path) -> None:
    db_url = _prepare_sqlite_db(tmp_path / "analysis.db")
    toolkit = AnalysisToolkit(workspace_root=str(tmp_path))

    result = toolkit.query(
        SQLQueryRequest(
            database_url=db_url,
            query="SELECT title, views FROM news_article ORDER BY views DESC",
            max_rows=10,
            offset=0,
        )
    )

    assert result.row_count == 2
    assert result.columns == ["title", "views"]
    assert result.rows[0]["views"] == 2


def test_toolkit_python_execute_should_capture_output() -> None:
    toolkit = AnalysisToolkit(workspace_root=".")
    result = toolkit.execute_python(
        PythonExecuteRequest(
            code="print('ok')\n_result = len(result_rows)",
            result_rows=[{"a": 1}, {"a": 2}],
            result_columns=["a"],
            allowed_modules=["math", "json"],
        )
    )

    assert result.success is True
    assert "ok" in result.stdout
    assert result.result_preview == 2


def test_toolkit_export_query_result(tmp_path: Path) -> None:
    pytest.importorskip("openpyxl")

    db_url = _prepare_sqlite_db(tmp_path / "analysis_export.db")
    toolkit = AnalysisToolkit(workspace_root=str(tmp_path))
    query_result = toolkit.query(
        SQLQueryRequest(
            database_url=db_url,
            query="SELECT title, views FROM news_article ORDER BY views DESC",
            max_rows=10,
            offset=0,
        )
    )

    export = toolkit.export_query_result(
        SQLExportRequest(query_result=query_result, output_dir="runs/analysis", file_name="demo.xlsx")
    )

    assert Path(export.file_path).exists()
    assert export.row_count == query_result.row_count


def test_toolkit_export_query_result_with_long_text(tmp_path: Path) -> None:
    pytest.importorskip("openpyxl")

    db_path = tmp_path / "analysis_export_long.db"
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS t (content TEXT)")
        conn.execute("DELETE FROM t")
        conn.execute("INSERT INTO t(content) VALUES (?)", ("x" * 40000,))
        conn.commit()
    finally:
        conn.close()

    toolkit = AnalysisToolkit(workspace_root=str(tmp_path))
    query_result = toolkit.query(
        SQLQueryRequest(
            database_url=f"sqlite:///{db_path}",
            query="SELECT content FROM t",
            max_rows=10,
            offset=0,
        )
    )

    export = toolkit.export_query_result(
        SQLExportRequest(query_result=query_result, output_dir="runs/analysis", file_name="demo_long.xlsx")
    )

    assert Path(export.file_path).exists()
    assert export.row_count == 1
