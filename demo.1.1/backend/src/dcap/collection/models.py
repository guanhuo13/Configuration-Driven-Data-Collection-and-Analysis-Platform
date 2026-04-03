from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from dcap.compat import StrEnum


class CallInputMode(StrEnum):
    URL = "url"
    CURL = "curl"


class ExtractMode(StrEnum):
    API = "api"
    STATIC = "static"
    DYNAMIC = "dynamic"


class ParseMethod(StrEnum):
    JSON_PATH = "json_path"
    XPATH = "xpath"
    CSS = "css"


class ProxyMode(StrEnum):
    RANDOM = "random"
    ROUND_ROBIN = "round_robin"


class CallConfig(BaseModel):
    input_mode: CallInputMode = CallInputMode.URL
    url: str | None = None
    curl_command: str | None = None
    method: str = "GET"
    headers: dict[str, str] = Field(default_factory=dict)
    params: dict[str, Any] = Field(default_factory=dict)
    body: Any | None = None
    cookies: dict[str, str] = Field(default_factory=dict)
    timeout_seconds: float = Field(default=20.0, ge=1.0, le=300.0)
    verify_tls: bool = True


class StorageConfig(BaseModel):
    storage_name: str = "collection_output"
    storage_path: str = "runs/collection"
    csv_file_name: str | None = None
    raw_dump_enabled: bool = True


class ExtractRule(BaseModel):
    field: str = Field(min_length=1)
    selector: str | None = None
    json_path: str | None = None
    attr: str | None = None


class ExtractConfig(BaseModel):
    mode: ExtractMode = ExtractMode.API
    parser: ParseMethod = ParseMethod.JSON_PATH
    item_selector: str | None = None
    rules: list[ExtractRule] = Field(default_factory=list)


class DetailFollowConfig(BaseModel):
    enabled: bool = False
    source_input_key: str = "detail_source"
    source_url_field: str = "url"


class AntiBotConfig(BaseModel):
    proxy_pool: list[str] = Field(default_factory=list)
    proxy_mode: ProxyMode = ProxyMode.RANDOM
    request_retry_count: int = Field(default=0, ge=0, le=10)
    request_retry_backoff_seconds: float = Field(default=0.5, ge=0.0, le=60.0)
    random_delay_min_ms: int = Field(default=0, ge=0, le=60000)
    random_delay_max_ms: int = Field(default=0, ge=0, le=60000)
    user_agent_pool: list[str] = Field(default_factory=list)
    spoof_headers: dict[str, str] = Field(default_factory=dict)


class BrowserConfig(BaseModel):
    enabled: bool = False
    headless: bool = True
    wait_until: str = "networkidle"
    wait_timeout_ms: int = Field(default=30000, ge=1000, le=180000)
    wait_after_load_ms: int = Field(default=0, ge=0, le=120000)


class CollectionNodeParameters(BaseModel):
    call: CallConfig = Field(default_factory=CallConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    extract: ExtractConfig = Field(default_factory=ExtractConfig)
    anti_bot_enabled: bool = False
    anti_bot: AntiBotConfig = Field(default_factory=AntiBotConfig)
    detail_follow: DetailFollowConfig = Field(default_factory=DetailFollowConfig)
    browser: BrowserConfig = Field(default_factory=BrowserConfig)


def normalize_collection_parameters(raw: dict[str, Any], node_id: str) -> CollectionNodeParameters:
    if "call" in raw or "storage" in raw or "extract" in raw:
        payload = dict(raw)
        if "anti_bot_enabled" not in payload:
            payload["anti_bot_enabled"] = "anti_bot" in payload
        payload.setdefault("storage", {})
        payload["storage"].setdefault("storage_name", node_id)
        return CollectionNodeParameters.model_validate(payload)

    mode = str(raw.get("mode", "api"))
    parser = str(raw.get("parser", "json_path"))

    payload = {
        "call": {
            "input_mode": "url",
            "url": raw.get("url"),
            "method": raw.get("method", "GET"),
            "headers": raw.get("headers", {}),
            "params": raw.get("params", {}),
            "body": raw.get("body"),
            "cookies": raw.get("cookies", {}),
            "timeout_seconds": raw.get("timeout_seconds", 20),
        },
        "storage": {
            "storage_name": raw.get("storage_name", node_id),
            "storage_path": raw.get("storage_path", "runs/collection"),
            "csv_file_name": raw.get("csv_file_name"),
            "raw_dump_enabled": raw.get("raw_dump_enabled", True),
        },
        "extract": {
            "mode": mode,
            "parser": parser,
            "item_selector": raw.get("item_selector"),
            "rules": raw.get("extract_rules", []),
        },
        "anti_bot_enabled": bool(raw.get("anti_bot")),
        "anti_bot": raw.get("anti_bot", {}),
        "detail_follow": raw.get("detail_follow", {}),
        "browser": raw.get("browser", {}),
    }
    return CollectionNodeParameters.model_validate(payload)


def ensure_storage_path(path: str) -> Path:
    storage_path = Path(path)
    storage_path.mkdir(parents=True, exist_ok=True)
    return storage_path
