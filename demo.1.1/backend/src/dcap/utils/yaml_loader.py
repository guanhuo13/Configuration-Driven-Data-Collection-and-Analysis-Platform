from pathlib import Path
from typing import Any

import yaml

from dcap.models.task import WorkflowConfig


def load_workflow_from_yaml(path: str | Path) -> WorkflowConfig:
    file_path = Path(path)
    payload: dict[str, Any] = yaml.safe_load(file_path.read_text(encoding="utf-8"))
    return WorkflowConfig.model_validate(payload)


def dump_workflow_to_yaml(path: str | Path, workflow: WorkflowConfig) -> None:
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    payload = workflow.model_dump(mode="json")
    file_path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")
