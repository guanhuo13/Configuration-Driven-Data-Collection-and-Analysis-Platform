from __future__ import annotations

from dcap.storage.models import DataType, ModelField, TableModel


def preview_migration(old_model: TableModel, new_model: TableModel) -> list[str]:
    if old_model.table_name != new_model.table_name:
        raise ValueError("migration preview requires same table name")

    table = quote_ident(new_model.table_name)
    old_fields = {field.name: field for field in old_model.fields}
    new_fields = {field.name: field for field in new_model.fields}

    statements: list[str] = []

    for name, field in new_fields.items():
        if name not in old_fields:
            statements.append(f"ALTER TABLE {table} ADD COLUMN {build_column_sql(field)};")

    for name in old_fields:
        if name not in new_fields:
            statements.append(f"ALTER TABLE {table} DROP COLUMN {quote_ident(name)};")

    for name, new_field in new_fields.items():
        old_field = old_fields.get(name)
        if old_field is None:
            continue
        statements.extend(_diff_field(table, old_field, new_field))

    return statements


def _diff_field(table: str, old: ModelField, new: ModelField) -> list[str]:
    statements: list[str] = []
    column = quote_ident(new.name)

    if old.data_type != new.data_type:
        statements.append(
            f"ALTER TABLE {table} ALTER COLUMN {column} TYPE {to_postgres_type(new.data_type)};"
        )

    if old.nullable != new.nullable:
        if new.nullable:
            statements.append(f"ALTER TABLE {table} ALTER COLUMN {column} DROP NOT NULL;")
        else:
            statements.append(f"ALTER TABLE {table} ALTER COLUMN {column} SET NOT NULL;")

    if old.default != new.default:
        if new.default is None:
            statements.append(f"ALTER TABLE {table} ALTER COLUMN {column} DROP DEFAULT;")
        else:
            statements.append(f"ALTER TABLE {table} ALTER COLUMN {column} SET DEFAULT {new.default};")

    return statements


def build_create_table_sql(model: TableModel, dialect: str) -> str:
    table = qualify_table(model.table_name, None)
    columns = [build_column_sql(field, dialect=dialect) for field in model.fields]

    primary_keys = [quote_ident(field.name) for field in model.fields if field.primary_key]
    if primary_keys:
        columns.append(f"PRIMARY KEY ({', '.join(primary_keys)})")

    if not columns:
        columns.append('"id" TEXT')

    body = ", ".join(columns)
    return f"CREATE TABLE IF NOT EXISTS {table} ({body});"


def build_column_sql(field: ModelField, dialect: str = "postgres") -> str:
    type_sql = to_postgres_type(field.data_type) if dialect == "postgres" else to_sqlite_type(field.data_type)
    nullable_sql = "" if field.nullable or field.primary_key else " NOT NULL"
    default_sql = f" DEFAULT {field.default}" if field.default is not None else ""
    return f"{quote_ident(field.name)} {type_sql}{nullable_sql}{default_sql}"


def qualify_table(table_name: str, schema_name: str | None) -> str:
    if schema_name:
        return f"{quote_ident(schema_name)}.{quote_ident(table_name)}"
    return quote_ident(table_name)


def quote_ident(name: str) -> str:
    safe = name.replace('"', '""')
    return f'"{safe}"'


def to_postgres_type(data_type: DataType) -> str:
    mapping = {
        DataType.INTEGER: "INTEGER",
        DataType.STRING: "VARCHAR(255)",
        DataType.TEXT: "TEXT",
        DataType.FLOAT: "DOUBLE PRECISION",
        DataType.BOOLEAN: "BOOLEAN",
        DataType.DATETIME: "TIMESTAMP",
        DataType.DATE: "DATE",
        DataType.JSON: "JSONB",
    }
    return mapping[data_type]


def to_sqlite_type(data_type: DataType) -> str:
    mapping = {
        DataType.INTEGER: "INTEGER",
        DataType.STRING: "TEXT",
        DataType.TEXT: "TEXT",
        DataType.FLOAT: "REAL",
        DataType.BOOLEAN: "INTEGER",
        DataType.DATETIME: "TEXT",
        DataType.DATE: "TEXT",
        DataType.JSON: "TEXT",
    }
    return mapping[data_type]
