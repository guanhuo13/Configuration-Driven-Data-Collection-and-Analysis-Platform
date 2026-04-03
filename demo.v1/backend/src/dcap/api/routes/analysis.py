from fastapi import APIRouter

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
from dcap.analysis.toolkit import AnalysisToolkit
from dcap.core.settings import get_settings

router = APIRouter()
settings = get_settings()
toolkit = AnalysisToolkit(workspace_root=settings.workspace_root)


@router.post("/analysis/sql/query", response_model=SQLQueryResponse)
def analysis_sql_query(payload: SQLQueryRequest) -> SQLQueryResponse:
    return toolkit.query(payload)


@router.post("/analysis/sql/export", response_model=SQLExportResponse)
def analysis_sql_export(payload: SQLExportRequest) -> SQLExportResponse:
    return toolkit.export_query_result(payload)


@router.post("/analysis/sql/export-by-query", response_model=SQLExportQueryResponse)
def analysis_sql_export_by_query(payload: SQLExportQueryRequest) -> SQLExportQueryResponse:
    return toolkit.export_by_query(payload)


@router.post("/analysis/python/execute", response_model=PythonExecuteResponse)
def analysis_python_execute(payload: PythonExecuteRequest) -> PythonExecuteResponse:
    return toolkit.execute_python(payload)
