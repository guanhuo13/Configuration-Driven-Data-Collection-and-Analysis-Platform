from __future__ import annotations

import csv
from pathlib import Path

from dcap.storage.models import StorageConfig, StoragePrecheckResponse


def precheck_storage(csv_path: str, config: StorageConfig) -> StoragePrecheckResponse:
    path = Path(csv_path)
    if not path.exists():
        return StoragePrecheckResponse(ok=False, errors=[f"csv not found: {csv_path}"])

    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        headers = reader.fieldnames or []

    errors: list[str] = []
    warnings: list[str] = []

    model_fields = {field.name for field in config.model.fields}
    csv_fields = set(headers)

    if config.mapping:
        for mapping in config.mapping:
            if mapping.csv_field not in csv_fields:
                errors.append(f"mapping source field missing: {mapping.csv_field}")
            if mapping.model_field not in model_fields and model_fields:
                errors.append(f"mapping target field missing in model: {mapping.model_field}")
    else:
        for field_name in model_fields:
            if field_name not in csv_fields:
                warnings.append(f"model field not found in csv: {field_name}")

    return StoragePrecheckResponse(
        ok=len(errors) == 0,
        headers=headers,
        errors=errors,
        warnings=warnings,
    )
