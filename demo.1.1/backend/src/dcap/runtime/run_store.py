from datetime import datetime, timezone
from threading import RLock

from dcap.models.common import NodeStatus, RunStatus
from dcap.models.execution import NodeLogEntry, NodeRunRecord, WorkflowRunRecord
from dcap.models.task import WorkflowConfig


class InMemoryRunStore:
    def __init__(self) -> None:
        self._lock = RLock()
        self._runs: dict[str, WorkflowRunRecord] = {}
        self._logs: dict[str, list[NodeLogEntry]] = {}

    def create_run(self, run_id: str, workflow: WorkflowConfig) -> WorkflowRunRecord:
        with self._lock:
            record = WorkflowRunRecord(
                run_id=run_id,
                workflow_id=workflow.workflow_id,
                workflow_name=workflow.name,
                status=RunStatus.PENDING,
                failure_policy=workflow.execution.failure_policy.value,
                node_records={
                    node.node_id: NodeRunRecord(node_id=node.node_id, status=NodeStatus.WAITING)
                    for node in workflow.nodes
                },
            )
            self._runs[run_id] = record
            self._logs[run_id] = []
            return record.model_copy(deep=True)

    def mark_run_started(self, run_id: str) -> None:
        with self._lock:
            run = self._runs[run_id]
            run.status = RunStatus.RUNNING
            run.started_at = datetime.now(timezone.utc)

    def request_cancel(self, run_id: str) -> bool:
        with self._lock:
            run = self._runs.get(run_id)
            if run is None:
                return False
            run.cancellation_requested = True
            return True

    def is_cancel_requested(self, run_id: str) -> bool:
        with self._lock:
            run = self._runs.get(run_id)
            return bool(run and run.cancellation_requested)

    def set_node_status(
        self,
        run_id: str,
        node_id: str,
        status: NodeStatus,
        *,
        attempts: int | None = None,
        error: str | None = None,
    ) -> None:
        now = datetime.now(timezone.utc)
        with self._lock:
            run = self._runs[run_id]
            node_record = run.node_records[node_id]
            node_record.status = status
            if attempts is not None:
                node_record.attempts = attempts
            if status == NodeStatus.RUNNING and node_record.started_at is None:
                node_record.started_at = now
            if status in (NodeStatus.SUCCESS, NodeStatus.FAILED, NodeStatus.CANCELLED):
                node_record.ended_at = now
                if node_record.started_at is not None:
                    delta = now - node_record.started_at
                    node_record.duration_ms = int(delta.total_seconds() * 1000)
            if error:
                node_record.error = error

    def append_node_log(self, run_id: str, entry: NodeLogEntry) -> None:
        with self._lock:
            self._logs[run_id].append(entry)

    def list_node_logs(self, run_id: str, node_id: str | None = None) -> list[NodeLogEntry]:
        with self._lock:
            entries = self._logs.get(run_id, [])
            if node_id is None:
                return [entry.model_copy(deep=True) for entry in entries]
            return [entry.model_copy(deep=True) for entry in entries if entry.node_id == node_id]

    def finalize_run(self, run_id: str, status: RunStatus) -> None:
        now = datetime.now(timezone.utc)
        with self._lock:
            run = self._runs[run_id]
            run.status = status
            run.ended_at = now
            if run.started_at is None:
                run.started_at = run.created_at
            run.duration_ms = int((now - run.started_at).total_seconds() * 1000)

    def get_run(self, run_id: str) -> WorkflowRunRecord | None:
        with self._lock:
            run = self._runs.get(run_id)
            return None if run is None else run.model_copy(deep=True)

    def list_runs(self) -> list[WorkflowRunRecord]:
        with self._lock:
            return [self._runs[run_id].model_copy(deep=True) for run_id in sorted(self._runs.keys(), reverse=True)]
