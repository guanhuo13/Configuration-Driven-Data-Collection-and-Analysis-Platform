import asyncio
from pathlib import Path

from dcap.models.task import WorkflowConfig
from dcap.runtime.engine import WorkflowExecutionEngine
from dcap.runtime.handlers import NodeHandlerRegistry
from dcap.runtime.run_store import InMemoryRunStore
from dcap.services.lineage_logger import JsonLineageLogger


def _build_engine(tmp_path: Path) -> WorkflowExecutionEngine:
    logger = JsonLineageLogger(tmp_path / "runs")
    store = InMemoryRunStore()
    handlers = NodeHandlerRegistry()
    return WorkflowExecutionEngine(lineage_logger=logger, run_store=store, handler_registry=handlers)


def test_execute_sync_success(tmp_path: Path) -> None:
    payload = {
        "workflow_id": "flow_exec_success",
        "name": "execution-success",
        "execution": {"max_concurrency": 2, "failure_policy": "fail_fast"},
        "nodes": [
            {
                "node_id": "n1",
                    "node_type": "storage",
                    "name": "stage-a",
                "depends_on": [],
                "input_bindings": [
                    {
                        "input_key": "seed",
                        "artifact_type": "raw_http",
                        "literal_value": "https://example.com",
                    }
                ],
                "output_bindings": [{"output_key": "o1", "artifact_type": "csv"}],
                "parameters": {},
            },
            {
                "node_id": "n2",
                "node_type": "storage",
                "name": "store",
                "depends_on": ["n1"],
                "input_bindings": [
                    {
                        "input_key": "source",
                        "artifact_type": "csv",
                        "source_node_id": "n1",
                        "source_output_key": "o1",
                    }
                ],
                "output_bindings": [{"output_key": "table", "artifact_type": "table"}],
                "parameters": {},
            },
        ],
        "global_parameters": {},
    }

    workflow = WorkflowConfig.model_validate(payload)
    engine = _build_engine(tmp_path)
    result = asyncio.run(engine.execute_sync(workflow))

    assert result["accepted"] is True
    assert result["status"] == "success"
    assert result["node_status"] == {"n1": "success", "n2": "success"}


def test_retry_then_success(tmp_path: Path) -> None:
    payload = {
        "workflow_id": "flow_retry_success",
        "name": "retry-success",
        "nodes": [
            {
                "node_id": "n1",
                    "node_type": "storage",
                    "name": "stage-a",
                "depends_on": [],
                "input_bindings": [
                    {
                        "input_key": "seed",
                        "artifact_type": "raw_http",
                        "literal_value": "https://example.com",
                    }
                ],
                "output_bindings": [{"output_key": "o1", "artifact_type": "csv"}],
                "parameters": {"mock_fail_attempts": 1},
                "execution": {"max_retries": 1, "retry_backoff_seconds": 0.0},
            }
        ],
        "global_parameters": {},
    }

    workflow = WorkflowConfig.model_validate(payload)
    engine = _build_engine(tmp_path)
    result = asyncio.run(engine.execute_sync(workflow))
    run_id = result["run_id"]
    record = engine.get_run(run_id)

    assert result["status"] == "success"
    assert record is not None
    assert record.node_records["n1"].attempts == 2


def test_fail_fast_should_cancel_waiting_nodes(tmp_path: Path) -> None:
    payload = {
        "workflow_id": "flow_fail_fast",
        "name": "fail-fast",
        "execution": {"max_concurrency": 2, "failure_policy": "fail_fast"},
        "nodes": [
            {
                "node_id": "n1",
                    "node_type": "storage",
                    "name": "stage-a",
                "depends_on": [],
                "input_bindings": [
                    {
                        "input_key": "seed",
                        "artifact_type": "raw_http",
                        "literal_value": "https://example.com",
                    }
                ],
                "output_bindings": [{"output_key": "o1", "artifact_type": "csv"}],
                "parameters": {"mock_fail_attempts": 3},
                "execution": {"max_retries": 0},
            },
            {
                "node_id": "n2",
                "node_type": "storage",
                "name": "store",
                "depends_on": ["n1"],
                "input_bindings": [
                    {
                        "input_key": "source",
                        "artifact_type": "csv",
                        "source_node_id": "n1",
                        "source_output_key": "o1",
                    }
                ],
                "output_bindings": [{"output_key": "table", "artifact_type": "table"}],
                "parameters": {},
            },
        ],
        "global_parameters": {},
    }

    workflow = WorkflowConfig.model_validate(payload)
    engine = _build_engine(tmp_path)
    result = asyncio.run(engine.execute_sync(workflow))
    run_id = result["run_id"]
    record = engine.get_run(run_id)

    assert result["status"] == "failed"
    assert record is not None
    assert record.node_records["n1"].status.value == "failed"
    assert record.node_records["n2"].status.value == "cancelled"
