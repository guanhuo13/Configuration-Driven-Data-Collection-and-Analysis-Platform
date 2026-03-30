import asyncio
import sqlite3
from pathlib import Path

from dcap.models.task import TaskNodeConfig
from dcap.analysis.pipeline import AnalysisPipeline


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


def test_analysis_pipeline_query_and_python(tmp_path: Path) -> None:
    db_url = _prepare_sqlite_db(tmp_path / "pipeline_analysis.db")
    node = TaskNodeConfig.model_validate(
        {
            "node_id": "ana_1",
            "node_type": "analysis",
            "name": "analysis",
            "depends_on": [],
            "input_bindings": [
                {
                    "input_key": "table_input",
                    "artifact_type": "table",
                    "literal_value": {"table_name": "news_article"},
                }
            ],
            "output_bindings": [
                {"output_key": "query_result", "artifact_type": "query_result"},
            ],
            "parameters": {
                "sql": {
                    "database_url": db_url,
                    "query": "SELECT title, views FROM {table_name} ORDER BY views DESC",
                    "source_input_key": "table_input",
                    "max_rows": 50,
                },
                "python": {
                    "enabled": True,
                    "bootstrap_code": "_result = result_rows[0]['views']",
                    "allowed_modules": ["math", "json"],
                },
                "export": {"enabled": False},
            },
        }
    )

    pipeline = AnalysisPipeline(workspace_root=str(tmp_path))
    outputs = asyncio.run(
        pipeline.run(
            node=node,
            inputs={"table_input": {"table_name": "news_article"}},
        )
    )

    query_result = outputs["query_result"]
    assert query_result["row_count"] == 2
    assert query_result["rows"][0]["views"] == 2
