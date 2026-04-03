from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from dcap.collection.client import CollectionHttpClient, merge_anti_bot
from dcap.collection.curl_parser import parse_curl_command
from dcap.collection.extractors import extract_records
from dcap.collection.models import AntiBotConfig, CollectionNodeParameters, ExtractMode, normalize_collection_parameters
from dcap.models.ids import IDFactory
from dcap.models.task import TaskNodeConfig


class CollectionPipeline:
    def __init__(self, client: CollectionHttpClient | None = None) -> None:
        self._client = client or CollectionHttpClient()

    async def run(
        self,
        node: TaskNodeConfig,
        inputs: dict[str, Any],
        global_anti_bot: AntiBotConfig,
    ) -> dict[str, Any]:
        params = normalize_collection_parameters(node.parameters, node.node_id)
        anti_bot = merge_anti_bot(global_anti_bot, params.anti_bot)
        call = self._prepare_call_config(params, inputs)

        targets = self._resolve_targets(params=params, call_url=call.url, inputs=inputs)
        if not targets:
            raise ValueError("collection target urls are empty")

        responses: list[dict[str, Any]] = []
        for url in targets:
            if params.extract.mode == ExtractMode.DYNAMIC:
                response = await self._client.fetch_dynamic_html(call, anti_bot, params.browser, url=url)
            else:
                response = await self._client.fetch_http(call, anti_bot, url=url)
            responses.append(response)

        records: list[dict[str, Any]] = []
        for response in responses:
            payload = response.get("json") if params.extract.mode == ExtractMode.API else response.get("text", "")
            records.extend(extract_records(params.extract, payload))

        storage_meta = self._store_outputs(params=params, responses=responses, records=records)
        outputs: dict[str, Any] = {}
        for output in node.output_bindings:
            outputs[output.output_key] = dict(storage_meta)
        if not outputs:
            outputs["collection_output"] = dict(storage_meta)
        return outputs

    def _prepare_call_config(self, params: CollectionNodeParameters, inputs: dict[str, Any]):
        call = params.call
        if call.input_mode.value == "curl" and call.curl_command:
            parsed = parse_curl_command(call.curl_command)
            if call.timeout_seconds:
                parsed.timeout_seconds = call.timeout_seconds
            if call.verify_tls is not None:
                parsed.verify_tls = call.verify_tls
            if call.headers:
                parsed.headers.update(call.headers)
            if call.params:
                parsed.params.update(call.params)
            if call.cookies:
                parsed.cookies.update(call.cookies)
            if call.body is not None:
                parsed.body = call.body
            call = parsed

        if not call.url:
            call.url = self._pick_seed_url(inputs)
        return call

    def _resolve_targets(self, params: CollectionNodeParameters, call_url: str | None, inputs: dict[str, Any]) -> list[str]:
        if params.detail_follow.enabled:
            source = inputs.get(params.detail_follow.source_input_key)
            return self._resolve_detail_urls(source, params.detail_follow.source_url_field)
        return [call_url] if call_url else []

    def _resolve_detail_urls(self, source: Any, url_field: str) -> list[str]:
        if source is None:
            return []
        if isinstance(source, str):
            return [source]
        if isinstance(source, list):
            urls: list[str] = []
            for item in source:
                if isinstance(item, dict) and item.get(url_field):
                    urls.append(str(item[url_field]))
            return urls
        if isinstance(source, dict):
            if "csv_path" in source:
                return _read_csv_column(source["csv_path"], url_field)
            if source.get(url_field):
                return [str(source[url_field])]
        return []

    def _pick_seed_url(self, inputs: dict[str, Any]) -> str | None:
        for key in ("seed_url", "url", "request_url"):
            value = inputs.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return None

    def _store_outputs(
        self,
        params: CollectionNodeParameters,
        responses: list[dict[str, Any]],
        records: list[dict[str, Any]],
    ) -> dict[str, Any]:
        storage_dir = Path(params.storage.storage_path)
        storage_dir.mkdir(parents=True, exist_ok=True)
        csv_name = params.storage.csv_file_name or f"{params.storage.storage_name}.csv"
        csv_path = storage_dir / csv_name

        _write_csv(csv_path, records)

        raw_path: str | None = None
        if params.storage.raw_dump_enabled:
            raw_file = storage_dir / f"{params.storage.storage_name}_raw.jsonl"
            with raw_file.open("w", encoding="utf-8") as fp:
                for response in responses:
                    fp.write(json.dumps(response, ensure_ascii=False) + "\n")
            raw_path = str(raw_file)

        return {
            "storage_id": IDFactory.store_target_id(),
            "storage_name": params.storage.storage_name,
            "csv_path": str(csv_path),
            "raw_path": raw_path,
            "row_count": len(records),
            "columns": sorted(list(records[0].keys())) if records else [],
        }


def _read_csv_column(path: str, field: str) -> list[str]:
    rows: list[str] = []
    with Path(path).open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            value = row.get(field)
            if value:
                rows.append(value)
    return rows


def _write_csv(path: Path, records: list[dict[str, Any]]) -> None:
    if not records:
        with path.open("w", encoding="utf-8", newline="") as fp:
            writer = csv.writer(fp)
            writer.writerow(["empty"])
        return

    all_columns: list[str] = []
    known = set()
    for record in records:
        for key in record.keys():
            if key not in known:
                known.add(key)
                all_columns.append(key)

    with path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=all_columns)
        writer.writeheader()
        for row in records:
            writer.writerow({k: row.get(k) for k in all_columns})
