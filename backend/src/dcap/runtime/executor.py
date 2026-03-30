from dcap.models.task import WorkflowConfig
from dcap.runtime.engine import WorkflowExecutionEngine
from dcap.runtime.handlers import NodeHandlerRegistry
from dcap.runtime.run_store import InMemoryRunStore
from dcap.services.lineage_logger import JsonLineageLogger


class SingleHostAsyncExecutor:
    def __init__(self, lineage_logger: JsonLineageLogger) -> None:
        self._engine = WorkflowExecutionEngine(
            lineage_logger=lineage_logger,
            run_store=InMemoryRunStore(),
            handler_registry=NodeHandlerRegistry(),
        )

    async def execute(self, workflow: WorkflowConfig) -> dict:
        return await self._engine.execute_sync(workflow)
