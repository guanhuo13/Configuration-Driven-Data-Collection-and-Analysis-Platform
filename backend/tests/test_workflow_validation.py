from dcap.models.task import WorkflowConfig
from dcap.services.dag import DAGValidator


def test_example_workflow_should_pass() -> None:
    payload = {
        "workflow_id": "flow_test_1",
        "name": "test-flow",
        "nodes": [
            {
                "node_id": "n1",
                "node_type": "collection",
                "name": "collection",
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
                "name": "storage",
                "depends_on": ["n1"],
                "input_bindings": [
                    {
                        "input_key": "in_csv",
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
    result = DAGValidator(workflow).validate()
    assert result.valid is True
    assert result.errors == []
    assert result.topological_order == ["n1", "n2"]


def test_cycle_should_fail() -> None:
    payload = {
        "workflow_id": "flow_test_2",
        "name": "test-cycle",
        "nodes": [
            {
                "node_id": "n1",
                "node_type": "collection",
                "name": "collection",
                "depends_on": ["n2"],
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
                "name": "storage",
                "depends_on": ["n1"],
                "input_bindings": [
                    {
                        "input_key": "in_csv",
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
    result = DAGValidator(workflow).validate()
    assert result.valid is False
    assert "cycle" in result.errors[0]
