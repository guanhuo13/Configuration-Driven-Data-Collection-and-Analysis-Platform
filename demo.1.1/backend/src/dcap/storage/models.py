from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from dcap.compat import StrEnum


class DataType(StrEnum):
    INTEGER = "integer"
    STRING = "string"
    TEXT = "text"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATETIME = "datetime"
    DATE = "date"
    JSON = "json"


class ModelField(BaseModel):
    name: str = Field(min_length=1)
    data_type: DataType = DataType.STRING
    nullable: bool = True
    primary_key: bool = False
    default: str | None = None


class TableModel(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    model_id: str = Field(min_length=1)
    table_name: str = Field(min_length=1)
    version: str = Field(min_length=1)
    fields: list[ModelField] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_unique_fields(self) -> "TableModel":
        names = [item.name for item in self.fields]
        if len(names) != len(set(names)):
            raise ValueError("table model fields must be unique")
        return self


class FieldMapping(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    csv_field: str = Field(min_length=1)
    model_field: str = Field(min_length=1)
    required: bool = False
    default_value: Any | None = None


class MigrationConfig(BaseModel):
    enabled: bool = True
    auto_apply: bool = True
    previous_model: TableModel | None = None


class StorageConfig(BaseModel):
    database_url: str = "postgresql://dcap:dcap@127.0.0.1:5432/dcap"
    schema_name: str | None = None
    source_input_key: str = "source_csv"
    model: TableModel
    mapping: list[FieldMapping] = Field(default_factory=list)
    migration: MigrationConfig = Field(default_factory=MigrationConfig)
    batch_size: int = Field(default=500, ge=1, le=10000)


class StorageNodeParameters(BaseModel):
    storage: StorageConfig


class MigrationPreviewRequest(BaseModel):
    old_model: TableModel
    new_model: TableModel


class MigrationPreviewResponse(BaseModel):
    statements: list[str] = Field(default_factory=list)


class MigrationApplyRequest(BaseModel):
    database_url: str
    statements: list[str] = Field(default_factory=list)


class StorageModelValidateResponse(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)


class StoragePrecheckRequest(BaseModel):
    csv_path: str
    config: StorageConfig


class StoragePrecheckResponse(BaseModel):
    ok: bool
    headers: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class StorageRunResult(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    storage_id: str
    table_name: str
    model_id: str
    model_version: str
    inserted_rows: int
    failed_rows: int
    migration_statements: list[str] = Field(default_factory=list)


def normalize_storage_parameters(raw: dict[str, Any], node_id: str) -> StorageNodeParameters:
    if "storage" in raw:
        return StorageNodeParameters.model_validate(raw)

    table_name = str(raw.get("table_name", node_id))
    model_version = str(raw.get("model_version", "v1"))
    database_url = str(raw.get("database_url", "postgresql://dcap:dcap@127.0.0.1:5432/dcap"))
    source_input_key = str(raw.get("source_input_key", "source_csv"))
    fields = raw.get("fields", [])

    payload = {
        "storage": {
            "database_url": database_url,
            "schema_name": raw.get("schema_name"),
            "source_input_key": source_input_key,
            "model": {
                "model_id": f"{table_name}_model",
                "table_name": table_name,
                "version": model_version,
                "fields": fields,
            },
            "mapping": raw.get("mapping", []),
            "migration": raw.get("migration", {"enabled": True, "auto_apply": True}),
            "batch_size": raw.get("batch_size", 500),
        }
    }
    return StorageNodeParameters.model_validate(payload)


def ensure_parent(path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    return target
