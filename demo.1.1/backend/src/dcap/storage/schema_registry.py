from __future__ import annotations

from pathlib import Path

import yaml

from dcap.storage.models import TableModel


class FileSchemaRegistry:
    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def list_versions(self, model_id: str) -> list[str]:
        prefix = f"{model_id}_"
        versions: list[str] = []
        for file in self.root_dir.glob(f"{prefix}*.yaml"):
            name = file.stem
            version = name.replace(prefix, "", 1)
            versions.append(version)
        return sorted(versions)

    def save_model(self, model: TableModel) -> Path:
        target = self.root_dir / f"{model.model_id}_{model.version}.yaml"
        target.write_text(
            yaml.safe_dump(model.model_dump(mode="json"), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        return target

    def load_model(self, model_id: str, version: str) -> TableModel:
        target = self.root_dir / f"{model_id}_{version}.yaml"
        payload = yaml.safe_load(target.read_text(encoding="utf-8"))
        return TableModel.model_validate(payload)
