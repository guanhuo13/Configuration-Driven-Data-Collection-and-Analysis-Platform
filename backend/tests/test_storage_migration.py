from dcap.storage.migration import preview_migration
from dcap.storage.models import TableModel


def test_preview_migration_should_generate_add_drop_and_alter() -> None:
    old_model = TableModel.model_validate(
        {
            "model_id": "news_article",
            "table_name": "news_article",
            "version": "v1",
            "fields": [
                {"name": "id", "data_type": "integer", "primary_key": True, "nullable": False},
                {"name": "title", "data_type": "string", "nullable": False},
                {"name": "summary", "data_type": "text", "nullable": True},
            ],
        }
    )

    new_model = TableModel.model_validate(
        {
            "model_id": "news_article",
            "table_name": "news_article",
            "version": "v2",
            "fields": [
                {"name": "id", "data_type": "integer", "primary_key": True, "nullable": False},
                {"name": "title", "data_type": "text", "nullable": True},
                {"name": "published_at", "data_type": "datetime", "nullable": True},
            ],
        }
    )

    statements = preview_migration(old_model, new_model)
    sql_text = "\n".join(statements)

    assert 'ADD COLUMN "published_at" TIMESTAMP' in sql_text
    assert 'DROP COLUMN "summary"' in sql_text
    assert 'ALTER COLUMN "title" TYPE TEXT' in sql_text
    assert 'ALTER COLUMN "title" DROP NOT NULL' in sql_text
