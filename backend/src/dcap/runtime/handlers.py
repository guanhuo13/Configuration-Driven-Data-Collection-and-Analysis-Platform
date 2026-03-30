import asyncio
from typing import Any

from dcap.analysis.pipeline import AnalysisPipeline
from dcap.collection.anti_bot_store import GlobalAntiBotStore
from dcap.collection.pipeline import CollectionPipeline
from dcap.models.common import NodeType
from dcap.models.task import TaskNodeConfig
from dcap.storage.pipeline import StoragePipeline


class NodeHandlerRegistry:
    def __init__(self, anti_bot_store: GlobalAntiBotStore | None = None, workspace_root: str = ".") -> None:
        self._anti_bot_store = anti_bot_store or GlobalAntiBotStore()
        self._collection_pipeline = CollectionPipeline()
        self._storage_pipeline = StoragePipeline()
        self._analysis_pipeline = AnalysisPipeline(workspace_root=workspace_root)

    async def run(self, node: TaskNodeConfig, inputs: dict[str, Any], attempt: int) -> dict[str, Any]:
        if node.node_type == NodeType.COLLECTION:
            return await self._collection_pipeline.run(
                node=node,
                inputs=inputs,
                global_anti_bot=self._anti_bot_store.get(),
            )

        if node.node_type == NodeType.STORAGE and self._should_run_storage_pipeline(node):
            return await self._storage_pipeline.run(node=node, inputs=inputs)

        if node.node_type == NodeType.ANALYSIS and self._should_run_analysis_pipeline(node):
            return await self._analysis_pipeline.run(node=node, inputs=inputs)

        # 非采集节点暂时仍使用占位执行器，后续由入库和分析模块替换。
        sleep_ms = int(node.parameters.get("mock_duration_ms", 0))
        if sleep_ms > 0:
            await asyncio.sleep(sleep_ms / 1000)

        fail_attempts = int(node.parameters.get("mock_fail_attempts", 0))
        if attempt <= fail_attempts:
            raise RuntimeError(f"mock failure on attempt {attempt}")

        if node.output_bindings:
            return {
                output.output_key: {
                    "producer": node.node_id,
                    "attempt": attempt,
                    "inputs": inputs,
                }
                for output in node.output_bindings
            }
        return {}

    def _should_run_storage_pipeline(self, node: TaskNodeConfig) -> bool:
        keys = {"storage", "table_name", "model", "mapping", "migration", "database_url"}
        return any(key in node.parameters for key in keys)

    def _should_run_analysis_pipeline(self, node: TaskNodeConfig) -> bool:
        keys = {"analysis", "sql", "export", "python", "database_url", "source_input_key"}
        return any(key in node.parameters for key in keys)
