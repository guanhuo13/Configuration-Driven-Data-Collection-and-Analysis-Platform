import csv
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field

from dcap.app_state import config_tree_store, database_doc_store, schema_registry
from dcap.models.ids import IDFactory
from dcap.storage.db import DatabaseClient
from dcap.storage.migration import preview_migration
from dcap.storage.models import (
    MigrationApplyRequest,
    MigrationPreviewRequest,
    MigrationPreviewResponse,
    StorageModelValidateResponse,
    StoragePrecheckRequest,
    StoragePrecheckResponse,
    TableModel,
)
from dcap.storage.precheck import precheck_storage

router = APIRouter()


class StorageIdBundle(BaseModel):
    storage_id: str
    ingestion_id: str


class ConfigFolderCreateRequest(BaseModel):
    parent_path: str | None = None
    folder_name: str = Field(min_length=1)


class StorageConfigSaveRequest(BaseModel):
    folder_path: str | None = None
    ingestion_id: str = Field(min_length=1)
    config: dict[str, Any] = Field(default_factory=dict)


class ConfigFolderRenameRequest(BaseModel):
    folder_path: str = Field(min_length=1)
    new_name: str = Field(min_length=1)


class ConfigFolderDeleteRequest(BaseModel):
    folder_path: str = Field(min_length=1)


class StorageConfigDeleteRequest(BaseModel):
    config_path: str = Field(min_length=1)


class CollectionConfigCsvResponse(BaseModel):
    collection_id: str
    config_path: str
    csv_path: str
    exists: bool


class CsvPreviewRequest(BaseModel):
    csv_path: str = Field(min_length=1)
    limit: int = Field(default=20, ge=1, le=200)


class CsvPreviewResponse(BaseModel):
    csv_path: str
    headers: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)


class DatabaseCreateRequest(BaseModel):
    directory_path: str = Field(min_length=1)
    database_name: str = Field(min_length=1)


class DatabaseCreateResponse(BaseModel):
    database_name: str
    database_path: str
    doc_path: str


class DatabaseDirectoryResponse(BaseModel):
    directory_path: str


class DatabaseFileResponse(BaseModel):
    file_path: str


class DatabaseModelSaveRequest(BaseModel):
    database_name: str = Field(min_length=1)
    model_id: str = Field(min_length=1)
    config: dict[str, Any] = Field(default_factory=dict)


class DatabaseModelLoadResponse(BaseModel):
    path: str
    config: dict[str, Any]


class DatabaseDocDeleteRequest(BaseModel):
    kind: str = Field(pattern="^(database|model)$")
    database_name: str = Field(min_length=1)
    model_id: str | None = None


class ConfigLoadResponse(BaseModel):
    path: str
    config: dict[str, Any]


@router.post("/storage/model/validate", response_model=StorageModelValidateResponse)
def validate_storage_model(model: TableModel) -> StorageModelValidateResponse:
    errors: list[str] = []
    if not model.fields:
        errors.append("model fields cannot be empty")

    primary_keys = [field.name for field in model.fields if field.primary_key]
    if len(primary_keys) > 1:
        errors.append("only one primary key is supported in current stage")

    return StorageModelValidateResponse(valid=len(errors) == 0, errors=errors)


@router.post("/storage/model/save", response_model=dict)
def save_storage_model(model: TableModel) -> dict:
    saved_path = schema_registry.save_model(model)
    return {
        "model_id": model.model_id,
        "version": model.version,
        "path": str(saved_path),
    }


@router.get("/storage/model/{model_id}/versions", response_model=list[str])
def list_model_versions(model_id: str) -> list[str]:
    return schema_registry.list_versions(model_id)


@router.get("/storage/model/{model_id}/versions/{version}", response_model=TableModel)
def get_storage_model(model_id: str, version: str) -> TableModel:
    try:
        return schema_registry.load_model(model_id=model_id, version=version)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/storage/migration/preview", response_model=MigrationPreviewResponse)
def preview_storage_migration(payload: MigrationPreviewRequest) -> MigrationPreviewResponse:
    statements = preview_migration(payload.old_model, payload.new_model)
    return MigrationPreviewResponse(statements=statements)


@router.post("/storage/migration/apply", response_model=dict)
def apply_storage_migration(payload: MigrationApplyRequest) -> dict:
    client = DatabaseClient(database_url=payload.database_url)
    client.execute_statements(payload.statements)
    return {"applied": True, "statement_count": len(payload.statements)}


@router.post("/storage/precheck", response_model=StoragePrecheckResponse)
def run_storage_precheck(payload: StoragePrecheckRequest) -> StoragePrecheckResponse:
    return precheck_storage(csv_path=payload.csv_path, config=payload.config)


@router.post("/storage/ids/new", response_model=StorageIdBundle)
def generate_storage_ids() -> StorageIdBundle:
    return StorageIdBundle(
        storage_id=IDFactory.storage_id(),
        ingestion_id=IDFactory.ingestion_id(),
    )


@router.get("/storage/config/tree", response_model=list[dict[str, Any]])
def get_storage_config_tree(response: Response) -> list[dict[str, Any]]:
    response.headers["Cache-Control"] = "no-store"
    return config_tree_store.list_tree(scope="storage")


@router.post("/storage/config/folder", response_model=dict)
def create_storage_config_folder(payload: ConfigFolderCreateRequest) -> dict:
    try:
        folder_path = config_tree_store.create_folder(
            scope="storage",
            parent_path=payload.parent_path,
            name=payload.folder_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"created": True, "folder_path": folder_path}


@router.post("/storage/config/folder/rename", response_model=dict)
def rename_storage_config_folder(payload: ConfigFolderRenameRequest) -> dict:
    try:
        folder_path = config_tree_store.rename_folder(
            scope="storage",
            folder_path=payload.folder_path,
            new_name=payload.new_name,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"renamed": True, "folder_path": folder_path}


@router.post("/storage/config/folder/delete", response_model=dict)
def delete_storage_config_folder(payload: ConfigFolderDeleteRequest) -> dict:
    try:
        deleted_path = config_tree_store.delete_folder(scope="storage", folder_path=payload.folder_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "deleted": True,
        "folder_path": payload.folder_path,
        "deleted_path": deleted_path,
        "exists_after": Path(deleted_path).exists(),
    }


@router.post("/storage/config/save", response_model=dict)
def save_storage_config(payload: StorageConfigSaveRequest) -> dict:
    try:
        config_path = config_tree_store.save_config(
            scope="storage",
            folder_path=payload.folder_path,
            config_id=payload.ingestion_id,
            payload=payload.config,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"saved": True, "config_path": config_path}


@router.get("/storage/config/load", response_model=ConfigLoadResponse)
def load_storage_config(path: str = Query(min_length=1)) -> ConfigLoadResponse:
    try:
        config = config_tree_store.load_config(scope="storage", config_path=path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return ConfigLoadResponse(path=path, config=config)


@router.post("/storage/config/delete", response_model=dict)
def delete_storage_config(payload: StorageConfigDeleteRequest) -> dict:
    try:
        deleted_path = config_tree_store.delete_config(scope="storage", config_path=payload.config_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "deleted": True,
        "config_path": payload.config_path,
        "deleted_path": deleted_path,
        "exists_after": Path(deleted_path).exists(),
    }


@router.get("/storage/collection-config/csv", response_model=CollectionConfigCsvResponse)
def resolve_collection_config_csv(collection_id: str = Query(min_length=1)) -> CollectionConfigCsvResponse:
    try:
        config_path, config = config_tree_store.find_config_by_id("collection", collection_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    storage = config.get("storage") if isinstance(config, dict) else None
    if not isinstance(storage, dict):
        raise HTTPException(status_code=400, detail="collection config missing storage section")

    storage_path = str(storage.get("storage_path") or "runs/collection")
    storage_name = str(storage.get("storage_name") or collection_id)
    csv_file_name = str(storage.get("csv_file_name") or f"{storage_name}.csv")
    csv_path = str(Path(storage_path) / csv_file_name)

    return CollectionConfigCsvResponse(
        collection_id=collection_id,
        config_path=config_path,
        csv_path=csv_path,
        exists=Path(csv_path).exists(),
    )


@router.post("/storage/csv/preview", response_model=CsvPreviewResponse)
def preview_storage_csv(payload: CsvPreviewRequest) -> CsvPreviewResponse:
    path = Path(payload.csv_path)
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail=f"csv file not found: {payload.csv_path}")

    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        rows: list[dict[str, Any]] = []
        for idx, row in enumerate(reader):
            if idx >= payload.limit:
                break
            rows.append(dict(row))
        headers = list(reader.fieldnames or [])

    return CsvPreviewResponse(csv_path=payload.csv_path, headers=headers, rows=rows)


@router.post("/storage/database/select-dir", response_model=DatabaseDirectoryResponse)
def select_database_directory() -> DatabaseDirectoryResponse:
    try:
        selected = database_doc_store.select_directory_windows()
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"failed to open system directory picker: {exc}") from exc

    return DatabaseDirectoryResponse(directory_path=selected)


@router.post("/storage/database/select-file", response_model=DatabaseFileResponse)
def select_database_file() -> DatabaseFileResponse:
    try:
        selected = database_doc_store.select_database_file_windows()
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"failed to open system file picker: {exc}") from exc

    return DatabaseFileResponse(file_path=selected)


@router.post("/storage/database/create", response_model=DatabaseCreateResponse)
def create_database_file(payload: DatabaseCreateRequest) -> DatabaseCreateResponse:
    try:
        created = database_doc_store.create_database(payload.directory_path, payload.database_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"create database failed: {exc}") from exc

    return DatabaseCreateResponse.model_validate(created)


@router.get("/storage/database-doc/tree", response_model=list[dict[str, Any]])
def get_database_doc_tree() -> list[dict[str, Any]]:
    return database_doc_store.build_tree()


@router.get("/storage/database-doc/databases", response_model=list[dict[str, str]])
def list_database_docs() -> list[dict[str, str]]:
    return database_doc_store.list_databases()


@router.post("/storage/database-doc/model/save", response_model=dict)
def save_database_doc_model(payload: DatabaseModelSaveRequest) -> dict:
    try:
        path = database_doc_store.save_model_config(payload.database_name, payload.model_id, payload.config)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "saved": True,
        "path": path,
    }


@router.get("/storage/database-doc/model/load", response_model=DatabaseModelLoadResponse)
def load_database_doc_model(
    database_name: str = Query(min_length=1),
    model_id: str = Query(min_length=1),
) -> DatabaseModelLoadResponse:
    try:
        loaded = database_doc_store.load_model_config(database_name, model_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return DatabaseModelLoadResponse.model_validate(loaded)


@router.post("/storage/database-doc/node/delete", response_model=dict)
def delete_database_doc_node(payload: DatabaseDocDeleteRequest) -> dict:
    try:
        result = database_doc_store.delete_node(
            kind=payload.kind,
            database_name=payload.database_name,
            model_id=payload.model_id,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    deleted_path = str(result.get("deleted_path") or "")
    deleted_database_file = str(result.get("deleted_database_file") or "")

    return {
        "deleted": True,
        "exists_after": Path(deleted_path).exists() if deleted_path else False,
        "database_file_exists_after": Path(deleted_database_file).exists() if deleted_database_file else False,
        **result,
    }
