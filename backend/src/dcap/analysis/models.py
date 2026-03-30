from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SQLQueryConfig(BaseModel):
    database_url: str = "postgresql://dcap:dcap@127.0.0.1:5432/dcap"
    query: str = "SELECT 1 AS value"
    source_input_key: str = "table_input"
    max_rows: int = Field(default=1000, ge=1, le=50000)
    offset: int = Field(default=0, ge=0)


class ExcelExportConfig(BaseModel):
    enabled: bool = True
    output_dir: str = "runs/analysis"
    file_name: str | None = None


class PythonRuntimeConfig(BaseModel):
    enabled: bool = False
    bootstrap_code: str | None = None
    allowed_modules: list[str] = Field(default_factory=lambda: ["math", "statistics", "json", "datetime"])


class AnalysisNodeParameters(BaseModel):
    analysis: SQLQueryConfig | None = None
    sql: SQLQueryConfig | str | None = None
    export: ExcelExportConfig = Field(default_factory=ExcelExportConfig)
    python: PythonRuntimeConfig = Field(default_factory=PythonRuntimeConfig)


class SQLQueryRequest(BaseModel):
    database_url: str
    query: str
    max_rows: int = Field(default=1000, ge=1, le=50000)
    offset: int = Field(default=0, ge=0)


class SQLQueryResponse(BaseModel):
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    elapsed_ms: int = 0


class SQLExportRequest(BaseModel):
    query_result: SQLQueryResponse
    output_dir: str = "runs/analysis"
    file_name: str | None = None


class SQLExportResponse(BaseModel):
    file_path: str
    row_count: int
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PythonExecuteRequest(BaseModel):
    code: str
    variables: dict[str, Any] = Field(default_factory=dict)
    result_rows: list[dict[str, Any]] = Field(default_factory=list)
    result_columns: list[str] = Field(default_factory=list)
    allowed_modules: list[str] = Field(default_factory=lambda: ["math", "statistics", "json", "datetime"])


class PythonExecuteResponse(BaseModel):
    success: bool
    stdout: str = ""
    error: str | None = None
    result_preview: Any | None = None


class SQLExportQueryRequest(BaseModel):
    database_url: str
    query: str
    max_rows: int = Field(default=1000, ge=1, le=50000)
    offset: int = Field(default=0, ge=0)
    output_dir: str = "runs/analysis"
    file_name: str | None = None


class SQLExportQueryResponse(BaseModel):
    query_result: SQLQueryResponse
    export: SQLExportResponse


class AnalysisRunResult(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    query_result: SQLQueryResponse
    export_result: SQLExportResponse | None = None
    python_result: PythonExecuteResponse | None = None


def normalize_analysis_parameters(raw: dict[str, Any], node_id: str) -> AnalysisNodeParameters:
    payload = dict(raw)

    if isinstance(payload.get("sql"), str):
        payload["sql"] = {
            "query": payload["sql"],
            "database_url": payload.get("database_url", "postgresql://dcap:dcap@127.0.0.1:5432/dcap"),
            "source_input_key": payload.get("source_input_key", "table_input"),
            "max_rows": payload.get("max_rows", 1000),
            "offset": payload.get("offset", 0),
        }

    if payload.get("analysis") and not payload.get("sql"):
        payload["sql"] = payload["analysis"]

    if not payload.get("sql"):
        payload["sql"] = {
            "query": "SELECT 1 AS value",
            "database_url": payload.get("database_url", "postgresql://dcap:dcap@127.0.0.1:5432/dcap"),
            "source_input_key": payload.get("source_input_key", "table_input"),
            "max_rows": payload.get("max_rows", 1000),
            "offset": payload.get("offset", 0),
        }

    payload.setdefault("export", {})
    payload.setdefault("python", {})
    return AnalysisNodeParameters.model_validate(payload)
