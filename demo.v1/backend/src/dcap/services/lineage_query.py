from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from dcap.models.lineage import DataReference, LineageEvent
from dcap.models.lineage_graph import (
    LineageGraphEdge,
    LineageGraphNode,
    LineageGraphResponse,
    LineageRunSummary,
)


class LineageQueryService:
    def __init__(self, runs_root: Path) -> None:
        self._runs_root = runs_root
        self._runs_root.mkdir(parents=True, exist_ok=True)

    def list_runs(self, limit: int = 50) -> list[LineageRunSummary]:
        summaries: list[LineageRunSummary] = []
        for run_dir in self._iter_run_dirs()[:limit]:
            run_id = run_dir.name
            meta = self._read_meta(run_id)
            events = self._read_events(run_id)
            node_ids = {event.node_id for event in events}
            dataset_ids = {
                ref.dataset_id
                for event in events
                for ref in [*event.inputs, *event.outputs]
            }
            first_event_at = min((event.occurred_at for event in events), default=None)
            last_event_at = max((event.occurred_at for event in events), default=None)
            summaries.append(
                LineageRunSummary(
                    run_id=run_id,
                    workflow_id=meta.get("workflow_id") if meta else None,
                    event_count=len(events),
                    node_count=len(node_ids),
                    dataset_count=len(dataset_ids),
                    first_event_at=first_event_at,
                    last_event_at=last_event_at,
                )
            )
        return summaries

    def get_run_graph(self, run_id: str) -> LineageGraphResponse:
        run_dir = self._run_dir(run_id)
        if not run_dir.exists() or not run_dir.is_dir():
            raise FileNotFoundError(f"run not found: {run_id}")

        meta = self._read_meta(run_id)
        events = self._read_events(run_id)
        workflow_id = meta.get("workflow_id") if meta else None
        return self._build_graph(
            events=events,
            scope="run",
            scope_value=run_id,
            run_ids=[run_id],
            workflow_ids=[workflow_id] if workflow_id else [],
        )

    def get_dataset_graph(self, dataset_id: str, limit_runs: int = 200) -> LineageGraphResponse:
        selected: list[tuple[str, list[LineageEvent], str | None]] = []
        for run_dir in self._iter_run_dirs()[:limit_runs]:
            run_id = run_dir.name
            events = self._read_events(run_id)
            if any(self._event_contains_dataset(event, dataset_id) for event in events):
                meta = self._read_meta(run_id)
                selected.append((run_id, events, meta.get("workflow_id") if meta else None))

        all_events = [event for _run_id, events, _wf in selected for event in events]
        return self._build_graph(
            events=all_events,
            scope="dataset",
            scope_value=dataset_id,
            run_ids=[item[0] for item in selected],
            workflow_ids=[wf for _run_id, _events, wf in selected if wf],
        )

    def get_table_graph(self, table_name: str, limit_runs: int = 200) -> LineageGraphResponse:
        selected: list[tuple[str, list[LineageEvent], str | None]] = []
        for run_dir in self._iter_run_dirs()[:limit_runs]:
            run_id = run_dir.name
            events = self._read_events(run_id)
            if any(self._event_contains_table(event, table_name) for event in events):
                meta = self._read_meta(run_id)
                selected.append((run_id, events, meta.get("workflow_id") if meta else None))

        all_events = [event for _run_id, events, _wf in selected for event in events]
        return self._build_graph(
            events=all_events,
            scope="table",
            scope_value=table_name,
            run_ids=[item[0] for item in selected],
            workflow_ids=[wf for _run_id, _events, wf in selected if wf],
        )

    def _build_graph(
        self,
        events: list[LineageEvent],
        scope: str,
        scope_value: str,
        run_ids: list[str],
        workflow_ids: list[str],
    ) -> LineageGraphResponse:
        node_map: dict[str, LineageGraphNode] = {}
        edge_map: dict[str, LineageGraphEdge] = {}

        def add_node(node_id: str, label: str, node_kind: str, metadata: dict[str, Any]) -> None:
            existing = node_map.get(node_id)
            if existing is None:
                node_map[node_id] = LineageGraphNode(
                    node_id=node_id,
                    label=label,
                    node_kind=node_kind,
                    metadata=metadata,
                )
                return
            for key, value in metadata.items():
                if key not in existing.metadata and value is not None:
                    existing.metadata[key] = value

        def add_edge(source: str, target: str, relation: str, metadata: dict[str, Any] | None = None) -> None:
            edge_id = f"{source}|{relation}|{target}"
            if edge_id in edge_map:
                return
            edge_map[edge_id] = LineageGraphEdge(
                edge_id=edge_id,
                source=source,
                target=target,
                relation=relation,
                metadata=metadata or {},
            )

        for event in events:
            run_node_id = f"run:{event.run_id}"
            task_node_id = f"task:{event.run_id}:{event.node_id}"

            add_node(
                node_id=run_node_id,
                label=event.run_id,
                node_kind="run",
                metadata={"workflow_id": event.workflow_id},
            )
            add_node(
                node_id=task_node_id,
                label=event.node_id,
                node_kind="task",
                metadata={
                    "node_type": event.node_type.value,
                    "status": event.status.value,
                    "occurred_at": event.occurred_at.isoformat(),
                },
            )
            add_edge(run_node_id, task_node_id, "contains")

            for input_ref in event.inputs:
                dataset_node_id = f"dataset:{input_ref.dataset_id}"
                add_node(
                    node_id=dataset_node_id,
                    label=input_ref.dataset_id,
                    node_kind="dataset",
                    metadata=self._ref_metadata(input_ref),
                )
                add_edge(dataset_node_id, task_node_id, "consumed_by")

                if input_ref.producer_node_id:
                    producer_node_id = f"task:{event.run_id}:{input_ref.producer_node_id}"
                    add_node(
                        node_id=producer_node_id,
                        label=input_ref.producer_node_id,
                        node_kind="task",
                        metadata={"inferred": True},
                    )
                    add_edge(producer_node_id, task_node_id, "depends_on")

            for output_ref in event.outputs:
                dataset_node_id = f"dataset:{output_ref.dataset_id}"
                add_node(
                    node_id=dataset_node_id,
                    label=output_ref.dataset_id,
                    node_kind="dataset",
                    metadata=self._ref_metadata(output_ref),
                )
                add_edge(task_node_id, dataset_node_id, "produced")

        return LineageGraphResponse(
            scope=scope,
            scope_value=scope_value,
            run_ids=sorted(set(run_ids)),
            workflow_ids=sorted(set(workflow_ids)),
            nodes=list(node_map.values()),
            edges=list(edge_map.values()),
            event_count=len(events),
        )

    def _run_dir(self, run_id: str) -> Path:
        return self._runs_root / run_id

    def _iter_run_dirs(self) -> list[Path]:
        run_dirs = [
            item
            for item in self._runs_root.iterdir()
            if item.is_dir() and item.name.startswith("run_")
        ]
        run_dirs.sort(key=lambda item: item.name, reverse=True)
        return run_dirs

    def _read_meta(self, run_id: str) -> dict[str, Any]:
        meta_path = self._run_dir(run_id) / "meta.json"
        if not meta_path.exists():
            return {}
        try:
            return json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return {}

    def _read_events(self, run_id: str) -> list[LineageEvent]:
        events: list[LineageEvent] = []
        lineage_path = self._run_dir(run_id) / "lineage.jsonl"
        if not lineage_path.exists():
            return events

        with lineage_path.open("r", encoding="utf-8") as fp:
            for raw_line in fp:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    payload = json.loads(line)
                    events.append(LineageEvent.model_validate(payload))
                except Exception:  # noqa: BLE001
                    continue

        events.sort(key=lambda item: item.occurred_at)
        return events

    def _event_contains_dataset(self, event: LineageEvent, dataset_id: str) -> bool:
        refs: Iterable[DataReference] = [*event.inputs, *event.outputs]
        return any(ref.dataset_id == dataset_id for ref in refs)

    def _event_contains_table(self, event: LineageEvent, table_name: str) -> bool:
        refs: Iterable[DataReference] = [*event.inputs, *event.outputs]
        return any((ref.table_name or "") == table_name for ref in refs)

    def _ref_metadata(self, ref: DataReference) -> dict[str, Any]:
        return {
            "artifact_type": ref.artifact_type.value,
            "storage_id": ref.storage_id,
            "path": ref.path,
            "table_name": ref.table_name,
            "producer_node_id": ref.producer_node_id,
        }
