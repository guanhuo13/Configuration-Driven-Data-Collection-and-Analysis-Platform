from dataclasses import dataclass
from typing import Any

from dcap.models.ids import IDFactory
from dcap.models.lineage import DataReference
from dcap.models.task import InputBinding, OutputBinding


@dataclass
class ArtifactValue:
    reference: DataReference
    value: Any


class RuntimeArtifactStore:
    def __init__(self) -> None:
        self._outputs: dict[str, dict[str, ArtifactValue]] = {}

    def publish_outputs(
        self,
        node_id: str,
        output_bindings: list[OutputBinding],
        output_values: dict[str, Any],
    ) -> list[DataReference]:
        node_outputs: dict[str, ArtifactValue] = {}
        refs: list[DataReference] = []

        for output in output_bindings:
            value = output_values.get(output.output_key)
            hints = _extract_reference_hints(value)
            reference = DataReference(
                dataset_id=IDFactory.dataset_id(),
                artifact_type=output.artifact_type,
                storage_id=hints.get("storage_id"),
                path=hints.get("path"),
                table_name=hints.get("table_name"),
                producer_node_id=node_id,
            )
            node_outputs[output.output_key] = ArtifactValue(reference=reference, value=value)
            refs.append(reference)

        self._outputs[node_id] = node_outputs
        return refs

    def resolve_inputs(self, bindings: list[InputBinding]) -> tuple[dict[str, Any], list[DataReference]]:
        values: dict[str, Any] = {}
        refs: list[DataReference] = []

        for binding in bindings:
            if binding.literal_value is not None:
                values[binding.input_key] = binding.literal_value
                continue

            assert binding.source_node_id is not None
            assert binding.source_output_key is not None

            source_node = self._outputs.get(binding.source_node_id, {})
            source_artifact = source_node.get(binding.source_output_key)
            if source_artifact is None:
                raise KeyError(
                    f"missing upstream artifact for {binding.source_node_id}.{binding.source_output_key}"
                )

            values[binding.input_key] = source_artifact.value
            refs.append(source_artifact.reference)

        return values, refs


def _extract_reference_hints(value: Any) -> dict[str, str | None]:
    if not isinstance(value, dict):
        return {"storage_id": None, "path": None, "table_name": None}

    storage_id = _pick_first_string(value, ["storage_id", "store_id"])
    path = _pick_first_string(value, ["path", "csv_path", "raw_path", "file_path"])
    table_name = _pick_first_string(value, ["table_name"])

    return {
        "storage_id": storage_id,
        "path": path,
        "table_name": table_name,
    }


def _pick_first_string(source: dict[str, Any], keys: list[str]) -> str | None:
    for key in keys:
        value = source.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return None
