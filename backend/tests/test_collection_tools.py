import asyncio
import csv
from pathlib import Path

from dcap.collection.curl_parser import parse_curl_command
from dcap.collection.extractors import extract_records
from dcap.collection.models import AntiBotConfig, ExtractConfig, ExtractRule
from dcap.collection.pipeline import CollectionPipeline
from dcap.models.task import TaskNodeConfig


def test_parse_curl_command_should_extract_core_parts() -> None:
    command = "curl -X POST 'https://example.com/api?q=1' -H 'Authorization: Bearer token' -d '{\"name\":\"alice\"}'"
    parsed = parse_curl_command(command)

    assert parsed.method == "POST"
    assert parsed.url == "https://example.com/api"
    assert parsed.params == {"q": "1"}
    assert parsed.headers["Authorization"] == "Bearer token"
    assert parsed.body == {"name": "alice"}


def test_extract_records_json_path_mode() -> None:
    payload = {
        "items": [
            {"title": "A", "url": "https://a"},
            {"title": "B", "url": "https://b"},
        ]
    }
    config = ExtractConfig(
        mode="api",
        parser="json_path",
        rules=[
            ExtractRule(field="title", json_path="$.items[0].title"),
            ExtractRule(field="first_url", json_path="$.items[0].url"),
        ],
    )

    rows = extract_records(config, payload)
    assert rows == [{"title": "A", "first_url": "https://a"}]


class _FakeClient:
    def __init__(self) -> None:
        self.last_anti_bot = None

    async def fetch_http(self, call, anti_bot, *, url):
        self.last_anti_bot = anti_bot
        return {
            "url": url,
            "status_code": 200,
            "headers": {},
            "content_type": "application/json",
            "text": "",
            "json": {"title": f"title-{url[-1]}", "detail_url": url},
        }

    async def fetch_dynamic_html(self, call, anti_bot, browser, *, url):
        return {
            "url": url,
            "status_code": 200,
            "headers": {},
            "content_type": "text/html",
            "text": "<html></html>",
            "json": None,
        }


def test_collection_pipeline_detail_follow_and_csv_output(tmp_path: Path) -> None:
    source_csv = tmp_path / "seed.csv"
    with source_csv.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=["detail_url"])
        writer.writeheader()
        writer.writerow({"detail_url": "https://example.com/1"})
        writer.writerow({"detail_url": "https://example.com/2"})

    node = TaskNodeConfig.model_validate(
        {
            "node_id": "col_detail",
            "node_type": "collection",
            "name": "detail-follow",
            "depends_on": [],
            "input_bindings": [
                {
                    "input_key": "detail_source",
                    "artifact_type": "csv",
                    "literal_value": {"csv_path": str(source_csv)},
                }
            ],
            "output_bindings": [{"output_key": "detail_csv", "artifact_type": "csv"}],
            "parameters": {
                "call": {"input_mode": "url", "url": "https://example.com"},
                "storage": {
                    "storage_name": "detail_output",
                    "storage_path": str(tmp_path / "out"),
                },
                "extract": {
                    "mode": "api",
                    "parser": "json_path",
                    "rules": [
                        {"field": "title", "json_path": "$.title"},
                        {"field": "detail_url", "json_path": "$.detail_url"},
                    ],
                },
                "detail_follow": {
                    "enabled": True,
                    "source_input_key": "detail_source",
                    "source_url_field": "detail_url",
                },
            },
        }
    )

    pipeline = CollectionPipeline(client=_FakeClient())
    outputs = asyncio.run(
        pipeline.run(
            node=node,
            inputs={"detail_source": {"csv_path": str(source_csv)}},
            global_anti_bot=AntiBotConfig(),
        )
    )

    meta = outputs["detail_csv"]
    assert meta["row_count"] == 2
    assert Path(meta["csv_path"]).exists()


def test_collection_pipeline_uses_global_anti_bot_when_local_module_disabled(tmp_path: Path) -> None:
    client = _FakeClient()
    node = TaskNodeConfig.model_validate(
        {
            "node_id": "col_global_default",
            "node_type": "collection",
            "name": "global-default",
            "depends_on": [],
            "input_bindings": [],
            "output_bindings": [{"output_key": "collection_output", "artifact_type": "csv"}],
            "parameters": {
                "call": {"input_mode": "url", "url": "https://example.com/1"},
                "storage": {"storage_name": "out", "storage_path": str(tmp_path / "out")},
                "extract": {
                    "mode": "api",
                    "parser": "json_path",
                    "rules": [{"field": "title", "json_path": "$.title"}],
                },
                "anti_bot_enabled": False,
                "anti_bot": {"request_retry_count": 1},
            },
        }
    )

    global_anti_bot = AntiBotConfig(request_retry_count=5)
    pipeline = CollectionPipeline(client=client)
    asyncio.run(pipeline.run(node=node, inputs={}, global_anti_bot=global_anti_bot))

    assert client.last_anti_bot is not None
    assert client.last_anti_bot.request_retry_count == 5


def test_collection_pipeline_uses_local_anti_bot_when_local_module_enabled(tmp_path: Path) -> None:
    client = _FakeClient()
    node = TaskNodeConfig.model_validate(
        {
            "node_id": "col_local_override",
            "node_type": "collection",
            "name": "local-override",
            "depends_on": [],
            "input_bindings": [],
            "output_bindings": [{"output_key": "collection_output", "artifact_type": "csv"}],
            "parameters": {
                "call": {"input_mode": "url", "url": "https://example.com/2"},
                "storage": {"storage_name": "out", "storage_path": str(tmp_path / "out")},
                "extract": {
                    "mode": "api",
                    "parser": "json_path",
                    "rules": [{"field": "title", "json_path": "$.title"}],
                },
                "anti_bot_enabled": True,
                "anti_bot": {"request_retry_count": 1},
            },
        }
    )

    global_anti_bot = AntiBotConfig(request_retry_count=5)
    pipeline = CollectionPipeline(client=client)
    asyncio.run(pipeline.run(node=node, inputs={}, global_anti_bot=global_anti_bot))

    assert client.last_anti_bot is not None
    assert client.last_anti_bot.request_retry_count == 1
