import json
from pathlib import Path

from dcap.models.common import ArtifactType, NodeStatus, NodeType
from dcap.models.lineage import DataReference, LineageEvent
from dcap.services.lineage_logger import JsonLineageLogger
from dcap.services.lineage_query import LineageQueryService


def _seed_run(runs_root: Path) -> tuple[str, str]:
    logger = JsonLineageLogger(runs_root)
    run_id = logger.start_run("flow_lineage_demo")

    ds_raw = DataReference(dataset_id="ds_raw_1", artifact_type=ArtifactType.CSV, storage_id="store_a", path="runs/collection/a.csv")
    ds_table = DataReference(
        dataset_id="ds_table_1",
        artifact_type=ArtifactType.TABLE,
        storage_id="store_b",
        table_name="news_article",
        producer_node_id="sto_news",
    )

    logger.log_event(
        run_id,
        LineageEvent(
            run_id=run_id,
            workflow_id="flow_lineage_demo",
            node_id="col_news",
            node_type=NodeType.COLLECTION,
            status=NodeStatus.SUCCESS,
            outputs=[ds_raw],
            message="collection done",
        ),
    )
    logger.log_event(
        run_id,
        LineageEvent(
            run_id=run_id,
            workflow_id="flow_lineage_demo",
            node_id="sto_news",
            node_type=NodeType.STORAGE,
            status=NodeStatus.SUCCESS,
            inputs=[ds_raw],
            outputs=[ds_table],
            message="storage done",
        ),
    )
    logger.log_event(
        run_id,
        LineageEvent(
            run_id=run_id,
            workflow_id="flow_lineage_demo",
            node_id="ana_news",
            node_type=NodeType.ANALYSIS,
            status=NodeStatus.SUCCESS,
            inputs=[ds_table],
            message="analysis done",
        ),
    )
    return run_id, "flow_lineage_demo"


def test_list_runs_should_include_seeded_run(tmp_path: Path) -> None:
    run_id, workflow_id = _seed_run(tmp_path / "runs")
    service = LineageQueryService(tmp_path / "runs")

    summaries = service.list_runs(limit=20)
    target = next(item for item in summaries if item.run_id == run_id)

    assert target.workflow_id == workflow_id
    assert target.event_count == 3
    assert target.node_count == 3
    assert target.dataset_count == 2


def test_get_run_graph_should_build_nodes_and_edges(tmp_path: Path) -> None:
    run_id, _workflow_id = _seed_run(tmp_path / "runs")
    service = LineageQueryService(tmp_path / "runs")

    graph = service.get_run_graph(run_id)

    assert graph.scope == "run"
    assert graph.scope_value == run_id
    assert graph.event_count == 3
    assert any(node.node_kind == "task" and node.label == "sto_news" for node in graph.nodes)
    assert any(node.node_kind == "dataset" and node.label == "ds_table_1" for node in graph.nodes)
    assert any(edge.relation == "produced" for edge in graph.edges)
    assert any(edge.relation == "consumed_by" for edge in graph.edges)


def test_dataset_and_table_graph_filters(tmp_path: Path) -> None:
    run_id, _workflow_id = _seed_run(tmp_path / "runs")
    service = LineageQueryService(tmp_path / "runs")

    ds_graph = service.get_dataset_graph("ds_table_1")
    tb_graph = service.get_table_graph("news_article")

    assert run_id in ds_graph.run_ids
    assert run_id in tb_graph.run_ids
    assert ds_graph.event_count >= 1
    assert tb_graph.event_count >= 1
