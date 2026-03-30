from datetime import datetime, timezone

from pydantic import BaseModel, Field

from dcap.models.common import NodeStatus, RunStatus


class NodeRunRecord(BaseModel):
    node_id: str
    status: NodeStatus = NodeStatus.WAITING
    attempts: int = 0
    started_at: datetime | None = None
    ended_at: datetime | None = None
    duration_ms: int | None = None
    error: str | None = None


class WorkflowRunRecord(BaseModel):
    run_id: str
    workflow_id: str
    workflow_name: str
    status: RunStatus = RunStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: datetime | None = None
    ended_at: datetime | None = None
    duration_ms: int | None = None
    failure_policy: str
    cancellation_requested: bool = False
    node_records: dict[str, NodeRunRecord] = Field(default_factory=dict)


class RunSubmitResult(BaseModel):
    accepted: bool
    run_id: str | None = None
    message: str = ""
    errors: list[str] = Field(default_factory=list)


class RunListItem(BaseModel):
    run_id: str
    workflow_id: str
    workflow_name: str
    status: RunStatus
    created_at: datetime
    ended_at: datetime | None = None


class NodeLogEntry(BaseModel):
    run_id: str
    node_id: str
    status: NodeStatus
    message: str
    attempt: int = 0
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
