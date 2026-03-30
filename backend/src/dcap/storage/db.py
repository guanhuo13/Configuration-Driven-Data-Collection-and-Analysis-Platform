from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dcap.storage.migration import qualify_table, quote_ident, to_postgres_type, to_sqlite_type
from dcap.storage.models import DataType, TableModel


@dataclass
class DatabaseDialect:
    name: str


class DatabaseClient:
    def __init__(self, database_url: str, schema_name: str | None = None) -> None:
        self.database_url = database_url
        self.schema_name = schema_name
        self.dialect = self._detect_dialect(database_url)

    def execute_statements(self, statements: list[str]) -> None:
        if not statements:
            return
        with self._connect() as conn:
            cursor = conn.cursor()
            for statement in statements:
                cursor.execute(statement)
            conn.commit()

    def ensure_table(self, model: TableModel) -> None:
        table = qualify_table(model.table_name, self.schema_name if self.dialect.name == "postgres" else None)
        columns = []
        pk_fields = [field for field in model.fields if field.primary_key]

        for field in model.fields:
            type_sql = to_postgres_type(field.data_type) if self.dialect.name == "postgres" else to_sqlite_type(field.data_type)
            nullable_sql = "" if field.nullable or field.primary_key else " NOT NULL"
            default_sql = f" DEFAULT {field.default}" if field.default is not None else ""
            columns.append(f"{quote_ident(field.name)} {type_sql}{nullable_sql}{default_sql}")

        if pk_fields:
            pk_sql = ", ".join(quote_ident(field.name) for field in pk_fields)
            columns.append(f"PRIMARY KEY ({pk_sql})")

        if not columns:
            columns.append('"id" TEXT')

        create_sql = f"CREATE TABLE IF NOT EXISTS {table} ({', '.join(columns)});"
        self.execute_statements([create_sql])

    def insert_rows(self, model: TableModel, rows: list[dict[str, Any]], batch_size: int = 500) -> tuple[int, int]:
        if not rows:
            return 0, 0

        fields = [field.name for field in model.fields]
        if not fields:
            fields = list(rows[0].keys())

        table = qualify_table(model.table_name, self.schema_name if self.dialect.name == "postgres" else None)
        columns_sql = ", ".join(quote_ident(item) for item in fields)
        placeholders = ", ".join(["%s" if self.dialect.name == "postgres" else "?"] * len(fields))
        insert_sql = f"INSERT INTO {table} ({columns_sql}) VALUES ({placeholders})"

        inserted = 0
        failed = 0

        with self._connect() as conn:
            cursor = conn.cursor()
            for idx in range(0, len(rows), batch_size):
                chunk = rows[idx : idx + batch_size]
                values = []
                for row in chunk:
                    try:
                        values.append(tuple(self._coerce_value(row.get(field), model, field) for field in fields))
                    except Exception:
                        failed += 1
                if not values:
                    continue
                cursor.executemany(insert_sql, values)
                inserted += len(values)
            conn.commit()

        return inserted, failed

    @contextmanager
    def _connect(self):
        if self.dialect.name == "sqlite":
            db_path = self.database_url.replace("sqlite:///", "", 1)
            if db_path != ":memory:":
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(db_path)
            try:
                yield conn
            finally:
                conn.close()
            return

        if self.dialect.name == "postgres":
            try:
                import psycopg
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError("postgres mode requires psycopg package") from exc

            conn = psycopg.connect(self.database_url)
            try:
                yield conn
            finally:
                conn.close()
            return

        raise RuntimeError(f"unsupported database url: {self.database_url}")

    def _coerce_value(self, value: Any, model: TableModel, field_name: str) -> Any:
        field_map = {field.name: field for field in model.fields}
        field = field_map.get(field_name)
        if field is None:
            return value

        if value in (None, ""):
            return None

        if field.data_type == DataType.INTEGER:
            return int(value)
        if field.data_type == DataType.FLOAT:
            return float(value)
        if field.data_type == DataType.BOOLEAN:
            text = str(value).strip().lower()
            return 1 if text in ("1", "true", "yes", "y") else 0
        if field.data_type == DataType.JSON:
            if isinstance(value, str):
                return value
            return json.dumps(value, ensure_ascii=False)
        return value

    def _detect_dialect(self, database_url: str) -> DatabaseDialect:
        if database_url.startswith("sqlite:///"):
            return DatabaseDialect(name="sqlite")
        if database_url.startswith("postgresql://") or database_url.startswith("postgres://"):
            return DatabaseDialect(name="postgres")
        raise RuntimeError("database url must start with sqlite:/// or postgresql://")
