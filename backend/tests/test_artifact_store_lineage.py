from dcap.models.common import ArtifactType
from dcap.models.task import OutputBinding
from dcap.runtime.artifact_store import RuntimeArtifactStore


def test_publish_outputs_should_enrich_data_reference_metadata() -> None:
    store = RuntimeArtifactStore()
    refs = store.publish_outputs(
        node_id="sto_node",
        output_bindings=[OutputBinding(output_key="table_out", artifact_type=ArtifactType.TABLE)],
        output_values={
            "table_out": {
                "storage_id": "store_123",
                "csv_path": "runs/collection/news.csv",
                "table_name": "news_article",
            }
        },
    )

    assert len(refs) == 1
    ref = refs[0]
    assert ref.storage_id == "store_123"
    assert ref.path == "runs/collection/news.csv"
    assert ref.table_name == "news_article"
