from __future__ import annotations

from typing import Any

from dcap.analysis.models import (
    AnalysisRunResult,
    PythonExecuteRequest,
    SQLExportRequest,
    SQLQueryRequest,
    normalize_analysis_parameters,
)
from dcap.analysis.toolkit import AnalysisToolkit
from dcap.models.common import ArtifactType
from dcap.models.task import TaskNodeConfig


class AnalysisPipeline:
    def __init__(self, workspace_root: str) -> None:
        self._toolkit = AnalysisToolkit(workspace_root=workspace_root)

    async def run(self, node: TaskNodeConfig, inputs: dict[str, Any]) -> dict[str, Any]:
        params = normalize_analysis_parameters(node.parameters, node.node_id)
        sql_config = params.sql
        assert not isinstance(sql_config, str)
        assert sql_config is not None

        table_name = _resolve_table_name(inputs.get(sql_config.source_input_key))
        query = _inject_table_name(sql_config.query, table_name)

        query_result = self._toolkit.query(
            SQLQueryRequest(
                database_url=sql_config.database_url,
                query=query,
                max_rows=sql_config.max_rows,
                offset=sql_config.offset,
            )
        )

        export_result = None
        needs_excel = any(binding.artifact_type == ArtifactType.EXCEL for binding in node.output_bindings)
        if needs_excel and params.export.enabled:
            export_result = self._toolkit.export_query_result(
                SQLExportRequest(
                    query_result=query_result,
                    output_dir=params.export.output_dir,
                    file_name=params.export.file_name,
                )
            )

        python_result = None
        if params.python.enabled and params.python.bootstrap_code:
            python_result = self._toolkit.execute_python(
                PythonExecuteRequest(
                    code=params.python.bootstrap_code,
                    variables={"table_name": table_name},
                    result_rows=query_result.rows,
                    result_columns=query_result.columns,
                    allowed_modules=params.python.allowed_modules,
                )
            )

        run_result = AnalysisRunResult(
            query_result=query_result,
            export_result=export_result,
            python_result=python_result,
        )

        outputs: dict[str, Any] = {}
        for binding in node.output_bindings:
            if binding.artifact_type == ArtifactType.QUERY_RESULT:
                outputs[binding.output_key] = run_result.query_result.model_dump(mode="json")
            elif binding.artifact_type == ArtifactType.EXCEL:
                outputs[binding.output_key] = (
                    run_result.export_result.model_dump(mode="json") if run_result.export_result else None
                )
            else:
                outputs[binding.output_key] = run_result.model_dump(mode="json")

        if not outputs:
            outputs["analysis_output"] = run_result.model_dump(mode="json")

        return outputs


def _resolve_table_name(source: Any) -> str | None:
    if isinstance(source, dict):
        table_name = source.get("table_name")
        return str(table_name) if table_name else None
    if isinstance(source, str):
        return source
    return None


def _inject_table_name(sql: str, table_name: str | None) -> str:
    if not table_name:
        return sql
    return sql.replace("{table_name}", table_name).replace("{{table_name}}", table_name)
