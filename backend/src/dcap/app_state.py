from pathlib import Path

from dcap.collection.anti_bot_store import GlobalAntiBotStore
from dcap.core.settings import get_settings
from dcap.runtime.engine import WorkflowExecutionEngine
from dcap.runtime.handlers import NodeHandlerRegistry
from dcap.runtime.run_store import InMemoryRunStore
from dcap.services.config_tree_store import ConfigTreeStore
from dcap.services.database_doc_store import DatabaseDocStore
from dcap.services.lineage_logger import JsonLineageLogger
from dcap.services.lineage_query import LineageQueryService
from dcap.storage.schema_registry import FileSchemaRegistry

settings = get_settings()
lineage_logger = JsonLineageLogger(Path(settings.workspace_root) / "runs")
lineage_query_service = LineageQueryService(Path(settings.workspace_root) / "runs")
run_store = InMemoryRunStore()
anti_bot_store = GlobalAntiBotStore(Path(settings.workspace_root) / "configs" / "runtime" / "global_anti_bot.json")
config_tree_store = ConfigTreeStore(Path(settings.workspace_root) / "configs" / "node_configs")
database_doc_store = DatabaseDocStore(Path(settings.workspace_root) / "configs" / "database_docs")
schema_registry = FileSchemaRegistry(Path(settings.workspace_root) / "configs" / "schema")
handler_registry = NodeHandlerRegistry(anti_bot_store=anti_bot_store, workspace_root=settings.workspace_root)
engine = WorkflowExecutionEngine(
    lineage_logger=lineage_logger,
    run_store=run_store,
    handler_registry=handler_registry,
)
