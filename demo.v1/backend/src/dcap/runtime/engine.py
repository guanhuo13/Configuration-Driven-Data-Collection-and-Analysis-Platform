import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone

from dcap.models.common import NodeStatus, RunStatus
from dcap.models.execution import NodeLogEntry, RunListItem, RunSubmitResult, WorkflowRunRecord
from dcap.models.lineage import LineageEvent
from dcap.models.task import TaskNodeConfig, WorkflowConfig
from dcap.models.ids import IDFactory
from dcap.runtime.artifact_store import RuntimeArtifactStore
from dcap.runtime.handlers import NodeHandlerRegistry
from dcap.runtime.run_store import InMemoryRunStore
from dcap.services.dag import DAGValidator
from dcap.services.lineage_logger import JsonLineageLogger


@dataclass
class NodeExecutionOutcome:
    node_id: str
    status: NodeStatus
    attempts: int
    input_refs: list
    output_refs: list
    error: str | None = None


class WorkflowExecutionEngine:
    def __init__(
        self,
        lineage_logger: JsonLineageLogger,
        run_store: InMemoryRunStore,
        handler_registry: NodeHandlerRegistry,
    ) -> None:
        self._lineage_logger = lineage_logger
        self._run_store = run_store
        self._handler_registry = handler_registry
        self._background_tasks: dict[str, asyncio.Task] = {}

    async def execute_sync(self, workflow: WorkflowConfig) -> dict:
        validation = DAGValidator(workflow).validate()
        if not validation.valid:
            return {
                "accepted": False,
                "reason": "workflow validation failed",
                "errors": validation.errors,
                "warnings": validation.warnings,
            }

        run_id = self._lineage_logger.start_run(workflow.workflow_id)
        self._run_store.create_run(run_id, workflow)
        await self._run_workflow(run_id=run_id, workflow=workflow, topo_order=validation.topological_order)
        run_record = self._run_store.get_run(run_id)
        return {
            "accepted": True,
            "run_id": run_id,
            "status": run_record.status.value if run_record else RunStatus.FAILED.value,
            "node_status": {
                node_id: item.status.value for node_id, item in (run_record.node_records.items() if run_record else {})
            },
            "warnings": validation.warnings,
        }

    async def submit(self, workflow: WorkflowConfig) -> RunSubmitResult:
        validation = DAGValidator(workflow).validate()
        if not validation.valid:
            return RunSubmitResult(
                accepted=False,
                message="workflow validation failed",
                errors=validation.errors,
            )

        run_id = self._lineage_logger.start_run(workflow.workflow_id)
        self._run_store.create_run(run_id, workflow)
        task = asyncio.create_task(self._run_workflow(run_id=run_id, workflow=workflow, topo_order=validation.topological_order))
        self._background_tasks[run_id] = task
        task.add_done_callback(lambda _: self._background_tasks.pop(run_id, None))

        return RunSubmitResult(
            accepted=True,
            run_id=run_id,
            message="workflow submitted",
        )

    async def cancel(self, run_id: str) -> bool:
        ok = self._run_store.request_cancel(run_id)
        if not ok:
            return False

        task = self._background_tasks.get(run_id)
        if task and not task.done():
            task.cancel()
        return True

    def get_run(self, run_id: str) -> WorkflowRunRecord | None:
        return self._run_store.get_run(run_id)

    def list_runs(self) -> list[RunListItem]:
        return [
            RunListItem(
                run_id=run.run_id,
                workflow_id=run.workflow_id,
                workflow_name=run.workflow_name,
                status=run.status,
                created_at=run.created_at,
                ended_at=run.ended_at,
            )
            for run in self._run_store.list_runs()
        ]

    def list_logs(self, run_id: str, node_id: str | None = None) -> list[NodeLogEntry]:
        return self._run_store.list_node_logs(run_id, node_id)

    async def _run_workflow(self, run_id: str, workflow: WorkflowConfig, topo_order: list[str]) -> None:
        node_index = {node.node_id: node for node in workflow.nodes}
        dependents: dict[str, list[str]] = {node_id: [] for node_id in node_index}
        remaining_deps = {node.node_id: len(node.depends_on) for node in workflow.nodes}
        artifact_store = RuntimeArtifactStore()
        final_failed = False

        for node in workflow.nodes:
            for upstream in node.depends_on:
                dependents[upstream].append(node.node_id)

        ready_queue: asyncio.Queue[str] = asyncio.Queue()
        for node_id, dep_count in remaining_deps.items():
            if dep_count == 0:
                await ready_queue.put(node_id)
                self._run_store.set_node_status(run_id, node_id, NodeStatus.READY)

        self._run_store.mark_run_started(run_id)
        active_tasks: dict[asyncio.Task, str] = {}

        try:
            while not ready_queue.empty() or active_tasks:
                if self._run_store.is_cancel_requested(run_id):
                    await self._cancel_active_tasks(active_tasks)
                    self._mark_unfinished_as_cancelled(run_id)
                    self._run_store.finalize_run(run_id, RunStatus.CANCELLED)
                    return

                while (
                    len(active_tasks) < workflow.execution.max_concurrency
                    and not ready_queue.empty()
                ):
                    node_id = await ready_queue.get()
                    node = node_index[node_id]
                    task = asyncio.create_task(self._execute_node(run_id, workflow, node, artifact_store))
                    active_tasks[task] = node_id

                if not active_tasks:
                    break

                done, _pending = await asyncio.wait(active_tasks.keys(), return_when=asyncio.FIRST_COMPLETED)

                for done_task in done:
                    node_id = active_tasks.pop(done_task)
                    outcome = done_task.result()
                    if outcome.status == NodeStatus.SUCCESS:
                        for child in dependents[node_id]:
                            remaining_deps[child] -= 1
                            if remaining_deps[child] == 0:
                                await ready_queue.put(child)
                                self._run_store.set_node_status(run_id, child, NodeStatus.READY)
                    elif outcome.status == NodeStatus.CANCELLED:
                        self._mark_unfinished_as_cancelled(run_id)
                        self._run_store.finalize_run(run_id, RunStatus.CANCELLED)
                        return
                    else:
                        final_failed = True
                        if (
                            workflow.execution.failure_policy.value == "fail_fast"
                            and not node_index[node_id].execution.continue_on_error
                        ):
                            self._run_store.request_cancel(run_id)
                            await self._cancel_active_tasks(active_tasks)
                            self._mark_unfinished_as_cancelled(run_id)
                            self._run_store.finalize_run(run_id, RunStatus.FAILED)
                            return

            final_status = RunStatus.FAILED if final_failed else RunStatus.SUCCESS
            self._run_store.finalize_run(run_id, final_status)

        except asyncio.CancelledError:
            await self._cancel_active_tasks(active_tasks)
            self._mark_unfinished_as_cancelled(run_id)
            self._run_store.finalize_run(run_id, RunStatus.CANCELLED)
            raise

    async def _execute_node(
        self,
        run_id: str,
        workflow: WorkflowConfig,
        node: TaskNodeConfig,
        artifact_store: RuntimeArtifactStore,
    ) -> NodeExecutionOutcome:
        max_attempts = node.execution.max_retries + 1
        backoff = node.execution.retry_backoff_seconds
        input_refs: list = []

        for attempt in range(1, max_attempts + 1):
            if self._run_store.is_cancel_requested(run_id):
                self._run_store.set_node_status(run_id, node.node_id, NodeStatus.CANCELLED, attempts=attempt)
                self._append_log(
                    run_id,
                    node.node_id,
                    NodeStatus.CANCELLED,
                    "node cancelled before execution",
                    attempt,
                )
                self._lineage_logger.log_event(
                    run_id,
                    LineageEvent(
                        run_id=run_id,
                        workflow_id=workflow.workflow_id,
                        node_id=node.node_id,
                        node_type=node.node_type,
                        status=NodeStatus.CANCELLED,
                        message="node cancelled before execution",
                    ),
                )
                return NodeExecutionOutcome(
                    node_id=node.node_id,
                    status=NodeStatus.CANCELLED,
                    attempts=attempt,
                    input_refs=[],
                    output_refs=[],
                )

            self._run_store.set_node_status(run_id, node.node_id, NodeStatus.RUNNING, attempts=attempt)
            self._append_log(run_id, node.node_id, NodeStatus.RUNNING, "node started", attempt)

            try:
                input_values, input_refs = artifact_store.resolve_inputs(node.input_bindings)
                self._lineage_logger.log_event(
                    run_id,
                    LineageEvent(
                        run_id=run_id,
                        workflow_id=workflow.workflow_id,
                        node_id=node.node_id,
                        node_type=node.node_type,
                        status=NodeStatus.RUNNING,
                        inputs=input_refs,
                        message=f"node started (attempt={attempt})",
                    ),
                )

                execution_coro = self._handler_registry.run(node=node, inputs=input_values, attempt=attempt)
                if node.execution.timeout_seconds is not None:
                    output_values = await asyncio.wait_for(execution_coro, timeout=node.execution.timeout_seconds)
                else:
                    output_values = await execution_coro

                output_refs = artifact_store.publish_outputs(node.node_id, node.output_bindings, output_values)
                self._run_store.set_node_status(run_id, node.node_id, NodeStatus.SUCCESS, attempts=attempt)
                self._append_log(run_id, node.node_id, NodeStatus.SUCCESS, "node finished", attempt)
                self._lineage_logger.log_event(
                    run_id,
                    LineageEvent(
                        run_id=run_id,
                        workflow_id=workflow.workflow_id,
                        node_id=node.node_id,
                        node_type=node.node_type,
                        status=NodeStatus.SUCCESS,
                        inputs=input_refs,
                        outputs=output_refs,
                        message=f"node finished (attempt={attempt})",
                    ),
                )
                return NodeExecutionOutcome(
                    node_id=node.node_id,
                    status=NodeStatus.SUCCESS,
                    attempts=attempt,
                    input_refs=input_refs,
                    output_refs=output_refs,
                )
            except Exception as exc:  # noqa: BLE001
                error_message = str(exc)
                if attempt < max_attempts:
                    self._run_store.set_node_status(
                        run_id,
                        node.node_id,
                        NodeStatus.RETRYING,
                        attempts=attempt,
                        error=error_message,
                    )
                    self._append_log(
                        run_id,
                        node.node_id,
                        NodeStatus.RETRYING,
                        f"node retrying after error: {error_message}",
                        attempt,
                    )
                    self._lineage_logger.log_event(
                        run_id,
                        LineageEvent(
                            run_id=run_id,
                            workflow_id=workflow.workflow_id,
                            node_id=node.node_id,
                            node_type=node.node_type,
                            status=NodeStatus.RETRYING,
                            inputs=input_refs,
                            message=f"node retrying (attempt={attempt}) error={error_message}",
                        ),
                    )
                    await asyncio.sleep(backoff * attempt)
                    continue

                self._run_store.set_node_status(
                    run_id,
                    node.node_id,
                    NodeStatus.FAILED,
                    attempts=attempt,
                    error=error_message,
                )
                self._append_log(
                    run_id,
                    node.node_id,
                    NodeStatus.FAILED,
                    f"node failed: {error_message}",
                    attempt,
                )
                self._lineage_logger.log_event(
                    run_id,
                    LineageEvent(
                        run_id=run_id,
                        workflow_id=workflow.workflow_id,
                        node_id=node.node_id,
                        node_type=node.node_type,
                        status=NodeStatus.FAILED,
                        inputs=input_refs,
                        message=f"node failed (attempt={attempt}) error={error_message}",
                    ),
                )
                return NodeExecutionOutcome(
                    node_id=node.node_id,
                    status=NodeStatus.FAILED,
                    attempts=attempt,
                    input_refs=input_refs,
                    output_refs=[],
                    error=error_message,
                )

        return NodeExecutionOutcome(
            node_id=node.node_id,
            status=NodeStatus.FAILED,
            attempts=max_attempts,
            input_refs=input_refs,
            output_refs=[],
            error="node failed with unknown error",
        )

    def _mark_unfinished_as_cancelled(self, run_id: str) -> None:
        record = self._run_store.get_run(run_id)
        if record is None:
            return
        for node_id, node_record in record.node_records.items():
            if node_record.status in (NodeStatus.WAITING, NodeStatus.READY, NodeStatus.RUNNING, NodeStatus.RETRYING):
                self._run_store.set_node_status(run_id, node_id, NodeStatus.CANCELLED, attempts=node_record.attempts)
                self._append_log(run_id, node_id, NodeStatus.CANCELLED, "node cancelled", node_record.attempts)

    async def _cancel_active_tasks(self, active_tasks: dict[asyncio.Task, str]) -> None:
        if not active_tasks:
            return
        for task in list(active_tasks.keys()):
            task.cancel()
        await asyncio.gather(*active_tasks.keys(), return_exceptions=True)
        active_tasks.clear()

    def _append_log(self, run_id: str, node_id: str, status: NodeStatus, message: str, attempt: int) -> None:
        self._run_store.append_node_log(
            run_id,
            NodeLogEntry(
                run_id=run_id,
                node_id=node_id,
                status=status,
                message=message,
                attempt=attempt,
                occurred_at=datetime.now(timezone.utc),
            ),
        )
