from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from dcap.models.ids import IDFactory
from dcap.models.task import TaskNodeConfig
from dcap.storage.db import DatabaseClient
from dcap.storage.migration import preview_migration
from dcap.storage.models import (
    DataType,
    FieldMapping,
    ModelField,
    StorageNodeParameters,
    StorageRunResult,
    TableModel,
    normalize_storage_parameters,
)


class StoragePipeline:
    async def run(self, node: TaskNodeConfig, inputs: dict[str, Any]) -> dict[str, Any]:
        params: StorageNodeParameters = normalize_storage_parameters(node.parameters, node.node_id)
        config = params.storage

        source_meta = inputs.get(config.source_input_key)
        csv_path = _resolve_csv_path(source_meta)
        rows = _read_csv_rows(csv_path)

        model = _build_effective_model(config.model, rows)
        mapped_rows = _apply_mapping(rows, model=model, mapping=config.mapping)

        migration_sql: list[str] = []
        if config.migration.enabled and config.migration.previous_model is not None:
            migration_sql = preview_migration(config.migration.previous_model, model)

        client = DatabaseClient(database_url=config.database_url, schema_name=config.schema_name)
        if config.migration.auto_apply and migration_sql:
            client.execute_statements(migration_sql)
        client.ensure_table(model)
        inserted, failed = client.insert_rows(model=model, rows=mapped_rows, batch_size=config.batch_size)

        result = StorageRunResult(
            storage_id=IDFactory.store_target_id(),
            table_name=model.table_name,
            model_id=model.model_id,
            model_version=model.version,
            inserted_rows=inserted,
            failed_rows=failed,
            migration_statements=migration_sql,
        )

        outputs: dict[str, Any] = {}
        for output in node.output_bindings:
            outputs[output.output_key] = {
                "table_name": result.table_name,
                "model_id": result.model_id,
                "model_version": result.model_version,
                "inserted_rows": result.inserted_rows,
                "failed_rows": result.failed_rows,
                "storage_id": result.storage_id,
            }
        if not outputs:
            outputs["storage_output"] = result.model_dump(mode="json")
        return outputs


def _resolve_csv_path(source_meta: Any) -> str:
    if isinstance(source_meta, str):
        return source_meta
    if isinstance(source_meta, dict) and source_meta.get("csv_path"):
        return str(source_meta["csv_path"])
    raise ValueError("storage node requires source csv input")


def _read_csv_rows(csv_path: str) -> list[dict[str, Any]]:
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"csv file not found: {csv_path}")

    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        return [dict(row) for row in reader]


def _build_effective_model(model: TableModel, rows: list[dict[str, Any]]) -> TableModel:
    if model.fields:
        return model
    if not rows:
        return model

    inferred = [
        ModelField(name=key, data_type=DataType.TEXT, nullable=True)
        for key in rows[0].keys()
    ]
    return TableModel(
        model_id=model.model_id,
        table_name=model.table_name,
        version=model.version,
        fields=inferred,
    )


def _apply_mapping(rows: list[dict[str, Any]], model: TableModel, mapping: list[FieldMapping]) -> list[dict[str, Any]]:
    if not rows:
        return []

    if not mapping:
        target_fields = {field.name for field in model.fields}
        if not target_fields:
            return rows
        return [{field: row.get(field) for field in target_fields} for row in rows]

    output_rows: list[dict[str, Any]] = []
    for row in rows:
        mapped: dict[str, Any] = {}
        for rule in mapping:
            value = row.get(rule.csv_field)
            if value in (None, ""):
                value = rule.default_value
            if rule.required and value in (None, ""):
                raise ValueError(f"required csv field missing: {rule.csv_field}")
            mapped[rule.model_field] = value
        output_rows.append(mapped)

    return output_rows
