from __future__ import annotations

import io
import re
import sqlite3
import traceback
from contextlib import contextmanager, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

from dcap.analysis.models import (
    PythonExecuteRequest,
    PythonExecuteResponse,
    SQLExportQueryRequest,
    SQLExportQueryResponse,
    SQLExportRequest,
    SQLExportResponse,
    SQLQueryRequest,
    SQLQueryResponse,
)
from dcap.analysis.sql_guard import ensure_safe_readonly_sql


class AnalysisToolkit:
    def __init__(self, workspace_root: str) -> None:
        self.workspace_root = Path(workspace_root)

    def query(self, payload: SQLQueryRequest) -> SQLQueryResponse:
        ensure_safe_readonly_sql(payload.query)
        sql = self._apply_limit_offset(payload.query, payload.max_rows, payload.offset)

        start = perf_counter()
        with self._connect(payload.database_url) as conn:
            cursor = conn.cursor()
            cursor.execute(sql)
            rows_raw = cursor.fetchall()
            columns = [item[0] for item in (cursor.description or [])]

        rows = [dict(zip(columns, row)) for row in rows_raw] if columns else []
        elapsed_ms = int((perf_counter() - start) * 1000)
        return SQLQueryResponse(columns=columns, rows=rows, row_count=len(rows), elapsed_ms=elapsed_ms)

    def export_query_result(self, payload: SQLExportRequest) -> SQLExportResponse:
        try:
            from openpyxl import Workbook
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("Excel export requires openpyxl package") from exc

        output_dir = (self.workspace_root / payload.output_dir).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)

        filename = payload.file_name or f"query_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.xlsx"
        file_path = output_dir / filename

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "QueryResult"

        if payload.query_result.columns:
            sheet.append(payload.query_result.columns)
            for row in payload.query_result.rows:
                sheet.append([_normalize_excel_cell(row.get(col)) for col in payload.query_result.columns])

        workbook.save(file_path)
        return SQLExportResponse(file_path=str(file_path), row_count=payload.query_result.row_count)

    def export_by_query(self, payload: SQLExportQueryRequest) -> SQLExportQueryResponse:
        query_result = self.query(
            SQLQueryRequest(
                database_url=payload.database_url,
                query=payload.query,
                max_rows=payload.max_rows,
                offset=payload.offset,
            )
        )
        export = self.export_query_result(
            SQLExportRequest(
                query_result=query_result,
                output_dir=payload.output_dir,
                file_name=payload.file_name,
            )
        )
        return SQLExportQueryResponse(query_result=query_result, export=export)

    def execute_python(self, payload: PythonExecuteRequest) -> PythonExecuteResponse:
        allowed_modules = set(payload.allowed_modules)
        safe_builtins = _safe_builtins(allowed_modules)

        runtime_globals = {"__builtins__": safe_builtins}
        runtime_locals: dict[str, Any] = dict(payload.variables)
        runtime_locals["result_rows"] = payload.result_rows
        runtime_locals["result_columns"] = payload.result_columns

        try:
            import pandas as pd  # type: ignore

            runtime_locals["result_df"] = pd.DataFrame(payload.result_rows)
        except Exception:
            runtime_locals["result_df"] = payload.result_rows

        buffer = io.StringIO()
        try:
            with redirect_stdout(buffer):
                exec(compile(payload.code, "<analysis-cell>", "exec"), runtime_globals, runtime_locals)
            preview = runtime_locals.get("_result")
            return PythonExecuteResponse(
                success=True,
                stdout=buffer.getvalue(),
                result_preview=_preview_value(preview),
            )
        except Exception:  # noqa: BLE001
            return PythonExecuteResponse(
                success=False,
                stdout=buffer.getvalue(),
                error=traceback.format_exc(limit=2),
            )

    @contextmanager
    def _connect(self, database_url: str):
        if database_url.startswith("sqlite:///"):
            db_path = database_url.replace("sqlite:///", "", 1)
            conn = sqlite3.connect(db_path)
            try:
                yield conn
            finally:
                conn.close()
            return

        if database_url.startswith("postgresql://") or database_url.startswith("postgres://"):
            try:
                import psycopg
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError("postgres mode requires psycopg package") from exc

            conn = psycopg.connect(database_url)
            try:
                yield conn
            finally:
                conn.close()
            return

        raise RuntimeError("database url must start with sqlite:/// or postgresql://")

    def _apply_limit_offset(self, sql: str, max_rows: int, offset: int) -> str:
        query = sql.strip().rstrip(";")
        return f"SELECT * FROM ({query}) AS _q LIMIT {int(max_rows)} OFFSET {int(offset)}"


def _safe_builtins(allowed_modules: set[str]) -> dict[str, Any]:
    def _safe_import(name: str, globals=None, locals=None, fromlist=(), level=0):
        root = name.split(".", 1)[0]
        if root not in allowed_modules:
            raise ImportError(f"module not allowed: {name}")
        return __import__(name, globals, locals, fromlist, level)

    return {
        "print": print,
        "len": len,
        "min": min,
        "max": max,
        "sum": sum,
        "range": range,
        "enumerate": enumerate,
        "sorted": sorted,
        "list": list,
        "dict": dict,
        "set": set,
        "tuple": tuple,
        "str": str,
        "int": int,
        "float": float,
        "bool": bool,
        "abs": abs,
        "round": round,
        "zip": zip,
        "__import__": _safe_import,
    }


def _preview_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list):
        return value[:5]
    if isinstance(value, dict):
        return dict(list(value.items())[:10])
    text = repr(value)
    return text[:400]


_EXCEL_CELL_MAX_LEN = 32767
_ILLEGAL_EXCEL_CHAR_RE = re.compile(r"[\x00-\x08\x0B-\x0C\x0E-\x1F]")


def _normalize_excel_cell(value: Any) -> Any:
    if value is None or isinstance(value, (int, float, bool)):
        return value

    text = str(value)
    text = _ILLEGAL_EXCEL_CHAR_RE.sub("", text)
    if len(text) > _EXCEL_CELL_MAX_LEN:
        return text[:_EXCEL_CELL_MAX_LEN]
    return text
