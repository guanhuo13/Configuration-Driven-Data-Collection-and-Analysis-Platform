from datetime import datetime, timezone

from pydantic import BaseModel, Field

from dcap.models.common import ArtifactType, NodeStatus, NodeType
from dcap.models.ids import IDFactory


class DataReference(BaseModel):
    dataset_id: str
    artifact_type: ArtifactType
    storage_id: str | None = None
    path: str | None = None
    table_name: str | None = None
    producer_node_id: str | None = None


class LineageEvent(BaseModel):
    event_id: str = Field(default_factory=IDFactory.event_id)
    run_id: str
    workflow_id: str
    node_id: str
    node_type: NodeType
    status: NodeStatus
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    inputs: list[DataReference] = Field(default_factory=list)
    outputs: list[DataReference] = Field(default_factory=list)
    message: str = ""
