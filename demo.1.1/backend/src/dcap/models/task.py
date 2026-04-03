from typing import Any

from pydantic import BaseModel, Field, model_validator

from dcap.models.common import ArtifactType, FailurePolicy, NodeType


class NodeExecutionPolicy(BaseModel):
    max_retries: int = Field(default=0, ge=0, le=10)
    retry_backoff_seconds: float = Field(default=1.0, ge=0.0, le=3600.0)
    timeout_seconds: float | None = Field(default=None, gt=0.0, le=86400.0)
    continue_on_error: bool = False


class WorkflowExecutionPolicy(BaseModel):
    max_concurrency: int = Field(default=4, ge=1, le=128)
    failure_policy: FailurePolicy = FailurePolicy.FAIL_FAST


class InputBinding(BaseModel):
    input_key: str = Field(min_length=1)
    artifact_type: ArtifactType
    source_node_id: str | None = None
    source_output_key: str | None = None
    literal_value: Any | None = None

    @model_validator(mode="after")
    def validate_binding_mode(self) -> "InputBinding":
        has_source = bool(self.source_node_id and self.source_output_key)
        has_literal = self.literal_value is not None
        if has_source == has_literal:
            raise ValueError(
                "Each input binding must choose exactly one mode: source reference or literal value"
            )
        return self


class OutputBinding(BaseModel):
    output_key: str = Field(min_length=1)
    artifact_type: ArtifactType
    description: str = ""


class TaskNodeConfig(BaseModel):
    node_id: str = Field(min_length=1)
    node_type: NodeType
    name: str = Field(min_length=1)
    depends_on: list[str] = Field(default_factory=list)
    input_bindings: list[InputBinding] = Field(default_factory=list)
    output_bindings: list[OutputBinding] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)
    execution: NodeExecutionPolicy = Field(default_factory=NodeExecutionPolicy)

    @model_validator(mode="after")
    def validate_dependencies(self) -> "TaskNodeConfig":
        if len(set(self.depends_on)) != len(self.depends_on):
            raise ValueError(f"Node {self.node_id} has duplicated dependencies")
        return self


class WorkflowConfig(BaseModel):
    workflow_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    nodes: list[TaskNodeConfig] = Field(min_length=1)
    global_parameters: dict[str, Any] = Field(default_factory=dict)
    execution: WorkflowExecutionPolicy = Field(default_factory=WorkflowExecutionPolicy)

    @model_validator(mode="after")
    def validate_nodes(self) -> "WorkflowConfig":
        node_ids = [node.node_id for node in self.nodes]
        unique_node_ids = set(node_ids)
        if len(unique_node_ids) != len(node_ids):
            raise ValueError("workflow contains duplicated node_id")

        missing_dependencies: list[str] = []
        for node in self.nodes:
            for dep in node.depends_on:
                if dep not in unique_node_ids:
                    missing_dependencies.append(f"{node.node_id}->{dep}")

        if missing_dependencies:
            joined = ", ".join(missing_dependencies)
            raise ValueError(f"workflow has missing dependencies: {joined}")

        return self


class WorkflowValidationResult(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    topological_order: list[str] = Field(default_factory=list)
