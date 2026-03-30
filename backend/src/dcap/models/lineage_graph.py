from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class LineageGraphNode(BaseModel):
    node_id: str
    label: str
    node_kind: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class LineageGraphEdge(BaseModel):
    edge_id: str
    source: str
    target: str
    relation: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class LineageGraphResponse(BaseModel):
    scope: str
    scope_value: str
    run_ids: list[str] = Field(default_factory=list)
    workflow_ids: list[str] = Field(default_factory=list)
    nodes: list[LineageGraphNode] = Field(default_factory=list)
    edges: list[LineageGraphEdge] = Field(default_factory=list)
    event_count: int = 0
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class LineageRunSummary(BaseModel):
    run_id: str
    workflow_id: str | None = None
    event_count: int = 0
    node_count: int = 0
    dataset_count: int = 0
    first_event_at: datetime | None = None
    last_event_at: datetime | None = None
