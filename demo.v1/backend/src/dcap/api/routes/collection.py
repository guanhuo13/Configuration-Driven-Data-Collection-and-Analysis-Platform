from typing import Any

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field

from dcap.app_state import anti_bot_store, config_tree_store
from dcap.collection.curl_parser import parse_curl_command
from dcap.collection.models import AntiBotConfig
from dcap.models.ids import IDFactory

router = APIRouter()


class ParseCurlRequest(BaseModel):
    curl_command: str = Field(min_length=1)


class ParseCurlResponse(BaseModel):
    method: str
    url: str
    headers: dict[str, str]
    params: dict[str, Any]
    body: Any | None = None
    cookies: dict[str, str]


class CollectionIdBundle(BaseModel):
    collection_id: str
    call_id: str
    extract_id: str
    storage_id: str


class ConfigFolderCreateRequest(BaseModel):
    parent_path: str | None = None
    folder_name: str = Field(min_length=1)


class CollectionConfigSaveRequest(BaseModel):
    folder_path: str | None = None
    collection_id: str = Field(min_length=1)
    config: dict[str, Any] = Field(default_factory=dict)


class ConfigFolderRenameRequest(BaseModel):
    folder_path: str = Field(min_length=1)
    new_name: str = Field(min_length=1)


class ConfigFolderDeleteRequest(BaseModel):
    folder_path: str = Field(min_length=1)


class CollectionConfigDeleteRequest(BaseModel):
    config_path: str = Field(min_length=1)


class ConfigLoadResponse(BaseModel):
    path: str
    config: dict[str, Any]


@router.post("/collection/parse-curl", response_model=ParseCurlResponse)
def parse_curl(payload: ParseCurlRequest) -> ParseCurlResponse:
    call = parse_curl_command(payload.curl_command)
    return ParseCurlResponse(
        method=call.method,
        url=call.url or "",
        headers=call.headers,
        params=call.params,
        body=call.body,
        cookies=call.cookies,
    )


@router.get("/collection/anti-bot/config", response_model=AntiBotConfig)
def get_anti_bot_config() -> AntiBotConfig:
    return anti_bot_store.get()


@router.post("/collection/anti-bot/config", response_model=AntiBotConfig)
def update_anti_bot_config(config: AntiBotConfig) -> AntiBotConfig:
    return anti_bot_store.update(config)


@router.post("/collection/ids/new", response_model=CollectionIdBundle)
def generate_collection_ids() -> CollectionIdBundle:
    return CollectionIdBundle(
        collection_id=IDFactory.collection_id(),
        call_id=IDFactory.call_id(),
        extract_id=IDFactory.extract_id(),
        storage_id=IDFactory.storage_id(),
    )


@router.get("/collection/config/tree", response_model=list[dict[str, Any]])
def get_collection_config_tree(response: Response) -> list[dict[str, Any]]:
    response.headers["Cache-Control"] = "no-store"
    return config_tree_store.list_tree(scope="collection")


@router.post("/collection/config/folder", response_model=dict)
def create_collection_config_folder(payload: ConfigFolderCreateRequest) -> dict:
    try:
        folder_path = config_tree_store.create_folder(
            scope="collection",
            parent_path=payload.parent_path,
            name=payload.folder_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"created": True, "folder_path": folder_path}


@router.post("/collection/config/folder/rename", response_model=dict)
def rename_collection_config_folder(payload: ConfigFolderRenameRequest) -> dict:
    try:
        folder_path = config_tree_store.rename_folder(
            scope="collection",
            folder_path=payload.folder_path,
            new_name=payload.new_name,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"renamed": True, "folder_path": folder_path}


@router.post("/collection/config/folder/delete", response_model=dict)
def delete_collection_config_folder(payload: ConfigFolderDeleteRequest) -> dict:
    try:
        deleted_path = config_tree_store.delete_folder(scope="collection", folder_path=payload.folder_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "deleted": True,
        "folder_path": payload.folder_path,
        "deleted_path": deleted_path,
        "exists_after": False,
    }


@router.post("/collection/config/save", response_model=dict)
def save_collection_config(payload: CollectionConfigSaveRequest) -> dict:
    try:
        config_path = config_tree_store.save_config(
            scope="collection",
            folder_path=payload.folder_path,
            config_id=payload.collection_id,
            payload=payload.config,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"saved": True, "config_path": config_path}


@router.get("/collection/config/load", response_model=ConfigLoadResponse)
def load_collection_config(path: str = Query(min_length=1)) -> ConfigLoadResponse:
    try:
        config = config_tree_store.load_config(scope="collection", config_path=path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return ConfigLoadResponse(path=path, config=config)


@router.post("/collection/config/delete", response_model=dict)
def delete_collection_config(payload: CollectionConfigDeleteRequest) -> dict:
    try:
        deleted_path = config_tree_store.delete_config(scope="collection", config_path=payload.config_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "deleted": True,
        "config_path": payload.config_path,
        "deleted_path": deleted_path,
        "exists_after": False,
    }
