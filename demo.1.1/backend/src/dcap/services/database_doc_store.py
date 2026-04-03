from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class DatabaseDocStore:
    def __init__(self, root: Path) -> None:
        self._root = root
        self._root.mkdir(parents=True, exist_ok=True)

    def select_directory_windows(self) -> str:
        command = [
            "powershell",
            "-NoProfile",
            "-STA",
            "-Command",
            "$app=New-Object -ComObject Shell.Application;"
            "$folder=$app.BrowseForFolder(0,'选择数据库创建目录',0,0);"
            "if($folder){$folder.Self.Path}",
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        path = (result.stdout or "").strip()
        if not path:
            raise RuntimeError("未选择目录")
        return path

    def select_database_file_windows(self) -> str:
        command = [
            "powershell",
            "-NoProfile",
            "-STA",
            "-Command",
            "Add-Type -AssemblyName System.Windows.Forms;"
            "$dialog=New-Object System.Windows.Forms.OpenFileDialog;"
            "$dialog.Filter='SQLite Database (*.db;*.sqlite;*.sqlite3)|*.db;*.sqlite;*.sqlite3|All Files (*.*)|*.*';"
            "$dialog.Multiselect=$false;"
            "if($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK){$dialog.FileName}",
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        path = (result.stdout or "").strip()
        if not path:
            raise RuntimeError("未选择数据库文件")
        target = Path(path)
        if not target.exists() or not target.is_file():
            raise RuntimeError("选择的数据库文件不存在")
        return str(target.resolve())

    def create_database(self, directory_path: str, database_name: str) -> dict[str, str]:
        safe_name = self._sanitize_name(database_name)
        if not safe_name:
            raise ValueError("database_name cannot be empty")

        db_file_name = safe_name if safe_name.lower().endswith(".db") else f"{safe_name}.db"
        base_dir = Path(directory_path).expanduser().resolve()
        base_dir.mkdir(parents=True, exist_ok=True)

        db_path = (base_dir / db_file_name).resolve()
        sqlite3.connect(str(db_path)).close()

        db_key = Path(safe_name).stem
        db_doc_dir = self._database_dir(db_key)
        db_doc_dir.mkdir(parents=True, exist_ok=True)
        (db_doc_dir / "models").mkdir(parents=True, exist_ok=True)

        metadata = {
            "database_name": db_key,
            "database_file_name": db_file_name,
            "database_path": str(db_path),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        (db_doc_dir / "meta.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

        return {
            "database_name": db_key,
            "database_path": str(db_path),
            "doc_path": str(db_doc_dir),
        }

    def list_databases(self) -> list[dict[str, str]]:
        items: list[dict[str, str]] = []
        for folder in sorted(self._root.iterdir(), key=lambda p: p.name.lower()):
            if not folder.is_dir():
                continue
            meta_path = folder / "meta.json"
            if not meta_path.exists():
                continue
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            items.append(
                {
                    "database_name": str(meta.get("database_name") or folder.name),
                    "database_path": str(meta.get("database_path") or ""),
                    "doc_path": str(folder),
                }
            )
        return items

    def save_model_config(self, database_name: str, model_id: str, payload: dict[str, Any]) -> str:
        db_dir = self._database_dir(database_name)
        if not db_dir.exists() or not db_dir.is_dir():
            raise FileNotFoundError(f"database doc not found: {database_name}")

        safe_model = self._sanitize_name(model_id)
        if not safe_model:
            raise ValueError("model_id cannot be empty")

        model_path = db_dir / "models" / f"{safe_model}.json"
        model_path.parent.mkdir(parents=True, exist_ok=True)
        model_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(model_path)

    def load_model_config(self, database_name: str, model_id: str) -> dict[str, Any]:
        model_path = self._database_dir(database_name) / "models" / f"{self._sanitize_name(model_id)}.json"
        if not model_path.exists() or not model_path.is_file():
            raise FileNotFoundError(f"model doc not found: {database_name}/{model_id}")
        payload = json.loads(model_path.read_text(encoding="utf-8"))
        return {"path": str(model_path), "config": payload}

    def build_tree(self) -> list[dict[str, Any]]:
        nodes: list[dict[str, Any]] = []
        for item in self.list_databases():
            db_name = item["database_name"]
            db_dir = self._database_dir(db_name)
            models_dir = db_dir / "models"
            db_path = str(item.get("database_path") or "")
            node_path = str(db_dir)
            if db_path:
                try:
                    candidate = Path(db_path)
                    if candidate.exists():
                        node_path = str(candidate)
                except OSError:
                    node_path = str(db_dir)
            children: list[dict[str, Any]] = []
            if models_dir.exists() and models_dir.is_dir():
                for model_file in sorted(models_dir.glob("*.json"), key=lambda p: p.name.lower()):
                    model_id = model_file.stem
                    children.append(
                        {
                            "key": f"db/{db_name}/model/{model_id}",
                            "title": model_id,
                            "kind": "model",
                            "database_name": db_name,
                            "model_id": model_id,
                            "path": str(model_file.resolve()),
                            "doc_path": str(model_file.parent.resolve()),
                            "isLeaf": True,
                        }
                    )

            nodes.append(
                {
                    "key": f"db/{db_name}",
                    "title": db_name,
                    "kind": "database",
                    "database_name": db_name,
                    "database_path": db_path,
                    "path": node_path,
                    "doc_path": str(db_dir),
                    "isLeaf": False,
                    "children": children,
                }
            )
        return nodes

    def delete_node(self, kind: str, database_name: str, model_id: str | None = None) -> dict[str, str]:
        if kind == "database":
            db_dir = self._database_dir(database_name)
            if not db_dir.exists() or not db_dir.is_dir():
                raise FileNotFoundError(f"database doc not found: {database_name}")

            meta_path = db_dir / "meta.json"
            db_file_path = ""
            if meta_path.exists():
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                db_file_path = str(meta.get("database_path") or "")

            deleted_doc_path = str(db_dir)
            shutil.rmtree(db_dir)

            deleted_db_path = ""
            if db_file_path:
                db_file = Path(db_file_path)
                if db_file.exists() and db_file.is_file():
                    db_file.unlink()
                    deleted_db_path = str(db_file)

            return {
                "deleted_kind": "database",
                "deleted_path": deleted_doc_path,
                "deleted_database_file": deleted_db_path,
            }

        if kind == "model":
            if not model_id:
                raise ValueError("model_id is required when deleting model node")

            models_dir = self._database_dir(database_name) / "models"
            safe_model = self._sanitize_name(model_id)
            candidates: list[Path] = []
            if safe_model.lower().endswith(".json"):
                candidates.append(models_dir / safe_model)
                candidates.append(models_dir / f"{Path(safe_model).stem}.json")
            else:
                candidates.append(models_dir / f"{safe_model}.json")

            model_file = next((candidate for candidate in candidates if candidate.exists() and candidate.is_file()), candidates[0])
            if not model_file.exists() or not model_file.is_file():
                raise FileNotFoundError(f"model doc not found: {database_name}/{model_id}")
            deleted_path = str(model_file)
            model_file.unlink()
            return {
                "deleted_kind": "model",
                "deleted_path": deleted_path,
                "deleted_database_file": "",
            }

        raise ValueError("kind must be database or model")

    def _database_dir(self, database_name: str) -> Path:
        safe_name = self._sanitize_name(database_name)
        if not safe_name:
            raise ValueError("database_name cannot be empty")
        return (self._root / safe_name).resolve()

    def _sanitize_name(self, name: str) -> str:
        return name.strip().replace("\\", "_").replace("/", "_")
