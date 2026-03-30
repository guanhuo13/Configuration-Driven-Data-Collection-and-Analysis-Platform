from fastapi import APIRouter, HTTPException

from dcap.app_state import engine
from dcap.core.settings import get_settings
from dcap.models.execution import NodeLogEntry, RunListItem, RunSubmitResult, WorkflowRunRecord
from dcap.models.task import WorkflowConfig, WorkflowValidationResult
from dcap.services.dag import DAGValidator

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/workspace-root", response_model=dict)
def workspace_root() -> dict[str, str]:
    return {"workspace_root": get_settings().workspace_root}


@router.post("/workflow/validate", response_model=WorkflowValidationResult)
def validate_workflow(workflow: WorkflowConfig) -> WorkflowValidationResult:
    validator = DAGValidator(workflow)
    return validator.validate()


@router.post("/workflow/dry-run", response_model=dict)
async def dry_run_workflow(workflow: WorkflowConfig) -> dict:
    return await engine.execute_sync(workflow)


@router.post("/workflow/execute", response_model=RunSubmitResult)
async def execute_workflow(workflow: WorkflowConfig) -> RunSubmitResult:
    return await engine.submit(workflow)


@router.get("/workflow/runs", response_model=list[RunListItem])
def list_runs() -> list[RunListItem]:
    return engine.list_runs()


@router.get("/workflow/runs/{run_id}", response_model=WorkflowRunRecord)
def get_run(run_id: str) -> WorkflowRunRecord:
    record = engine.get_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="run not found")
    return record


@router.get("/workflow/runs/{run_id}/logs", response_model=list[NodeLogEntry])
def get_run_logs(run_id: str, node_id: str | None = None) -> list[NodeLogEntry]:
    record = engine.get_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="run not found")
    return engine.list_logs(run_id=run_id, node_id=node_id)


@router.post("/workflow/runs/{run_id}/cancel", response_model=dict)
async def cancel_run(run_id: str) -> dict:
    cancelled = await engine.cancel(run_id)
    if not cancelled:
        raise HTTPException(status_code=404, detail="run not found")
    return {"run_id": run_id, "cancel_requested": True}
