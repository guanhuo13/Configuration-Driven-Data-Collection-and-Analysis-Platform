from fastapi import APIRouter, HTTPException, Query

from dcap.app_state import lineage_query_service
from dcap.models.lineage_graph import LineageGraphResponse, LineageRunSummary

router = APIRouter()


@router.get("/lineage/runs", response_model=list[LineageRunSummary])
def list_lineage_runs(limit: int = Query(default=50, ge=1, le=500)) -> list[LineageRunSummary]:
    return lineage_query_service.list_runs(limit=limit)


@router.get("/lineage/runs/{run_id}/graph", response_model=LineageGraphResponse)
def get_run_lineage_graph(run_id: str) -> LineageGraphResponse:
    try:
        return lineage_query_service.get_run_graph(run_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/lineage/datasets/{dataset_id}/graph", response_model=LineageGraphResponse)
def get_dataset_lineage_graph(dataset_id: str) -> LineageGraphResponse:
    graph = lineage_query_service.get_dataset_graph(dataset_id)
    if not graph.nodes:
        raise HTTPException(status_code=404, detail=f"dataset not found in lineage: {dataset_id}")
    return graph


@router.get("/lineage/tables/{table_name}/graph", response_model=LineageGraphResponse)
def get_table_lineage_graph(table_name: str) -> LineageGraphResponse:
    graph = lineage_query_service.get_table_graph(table_name)
    if not graph.nodes:
        raise HTTPException(status_code=404, detail=f"table not found in lineage: {table_name}")
    return graph
