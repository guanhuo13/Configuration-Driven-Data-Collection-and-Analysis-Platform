import asyncio
import csv
import sqlite3
from pathlib import Path

from dcap.models.task import TaskNodeConfig
from dcap.storage.pipeline import StoragePipeline


def test_storage_pipeline_should_insert_csv_into_sqlite(tmp_path: Path) -> None:
    csv_path = tmp_path / "detail.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=["title", "published_at", "views"])
        writer.writeheader()
        writer.writerow({"title": "a", "published_at": "2026-01-01 00:00:00", "views": "1"})
        writer.writerow({"title": "b", "published_at": "2026-01-02 00:00:00", "views": "2"})

    db_path = tmp_path / "storage.db"

    node = TaskNodeConfig.model_validate(
        {
            "node_id": "sto_news_article",
            "node_type": "storage",
            "name": "storage",
            "depends_on": [],
            "input_bindings": [
                {
                    "input_key": "source_csv",
                    "artifact_type": "csv",
                    "literal_value": {"csv_path": str(csv_path)},
                }
            ],
            "output_bindings": [{"output_key": "article_table", "artifact_type": "table"}],
            "parameters": {
                "storage": {
                    "database_url": f"sqlite:///{db_path}",
                    "source_input_key": "source_csv",
                    "model": {
                        "model_id": "news_article",
                        "table_name": "news_article",
                        "version": "v1",
                        "fields": [
                            {"name": "title", "data_type": "string", "nullable": False},
                            {"name": "published_at", "data_type": "datetime", "nullable": True},
                            {"name": "views", "data_type": "integer", "nullable": True},
                        ],
                    },
                    "mapping": [
                        {"csv_field": "title", "model_field": "title", "required": True},
                        {"csv_field": "published_at", "model_field": "published_at"},
                        {"csv_field": "views", "model_field": "views"},
                    ],
                    "migration": {"enabled": False, "auto_apply": False},
                    "batch_size": 100,
                }
            },
        }
    )

    pipeline = StoragePipeline()
    outputs = asyncio.run(pipeline.run(node=node, inputs={"source_csv": {"csv_path": str(csv_path)}}))

    meta = outputs["article_table"]
    assert meta["table_name"] == "news_article"
    assert meta["inserted_rows"] == 2
    assert Path(db_path).exists()

    conn = sqlite3.connect(str(db_path))
    try:
        cursor = conn.execute("SELECT COUNT(*) FROM news_article")
        count = cursor.fetchone()[0]
    finally:
        conn.close()

    assert count == 2
