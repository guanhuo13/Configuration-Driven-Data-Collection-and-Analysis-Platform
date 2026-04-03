from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any


class ConfigTreeStore:
    def __init__(self, ui_root: Path) -> None:
        self._ui_root = ui_root
        self._ui_root.mkdir(parents=True, exist_ok=True)

    def list_tree(self, scope: str) -> list[dict[str, Any]]:
        root = self._scope_root(scope)
        return self._build_tree_nodes(root, base=root)

    def create_folder(self, scope: str, parent_path: str | None, name: str) -> str:
        safe_name = self._sanitize_name(name)
        if not safe_name:
            raise ValueError("folder name cannot be empty")

        parent = self._resolve_under_scope(scope, parent_path)
        if parent.exists() and not parent.is_dir():
            raise ValueError("parent path must be a folder")
        parent.mkdir(parents=True, exist_ok=True)

        target = parent / safe_name
        target.mkdir(parents=True, exist_ok=True)
        return self._to_relative_posix(self._scope_root(scope), target)

    def rename_folder(self, scope: str, folder_path: str, new_name: str) -> str:
        safe_name = self._sanitize_name(new_name)
        if not safe_name:
            raise ValueError("new folder name cannot be empty")

        target = self._resolve_under_scope(scope, folder_path)
        if not target.exists() or not target.is_dir():
            raise FileNotFoundError(f"folder not found: {folder_path}")

        root = self._scope_root(scope)
        if target == root:
            raise ValueError("scope root folder cannot be renamed")

        new_path = target.parent / safe_name
        if new_path.exists():
            raise ValueError(f"target folder already exists: {safe_name}")

        target.rename(new_path)
        return self._to_relative_posix(root, new_path)

    def delete_folder(self, scope: str, folder_path: str) -> str:
        target = self._resolve_under_scope(scope, folder_path)
        if not target.exists() or not target.is_dir():
            raise FileNotFoundError(f"folder not found: {folder_path}")

        root = self._scope_root(scope)
        if target == root:
            raise ValueError("scope root folder cannot be deleted")

        deleted_path = str(target)
        shutil.rmtree(target)
        return deleted_path

    def save_config(
        self,
        scope: str,
        folder_path: str | None,
        config_id: str,
        payload: dict[str, Any],
    ) -> str:
        safe_id = self._sanitize_name(config_id)
        if not safe_id:
            raise ValueError("config_id cannot be empty")

        folder = self._resolve_under_scope(scope, folder_path)
        if folder.exists() and not folder.is_dir():
            raise ValueError("folder_path must be a folder")
        folder.mkdir(parents=True, exist_ok=True)

        file_path = folder / f"{safe_id}.json"
        file_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return self._to_relative_posix(self._scope_root(scope), file_path)

    def load_config(self, scope: str, config_path: str) -> dict[str, Any]:
        target = self._resolve_under_scope(scope, config_path)
        if not target.exists() or not target.is_file():
            raise FileNotFoundError(f"config file not found: {config_path}")
        return json.loads(target.read_text(encoding="utf-8"))

    def delete_config(self, scope: str, config_path: str) -> str:
        target = self._resolve_under_scope(scope, config_path)
        if not target.exists() or not target.is_file():
            raise FileNotFoundError(f"config file not found: {config_path}")
        if target.suffix.lower() != ".json":
            raise ValueError("only .json config files can be deleted")
        deleted_path = str(target)
        target.unlink()
        return deleted_path

    def find_config_by_id(self, scope: str, config_id: str) -> tuple[str, dict[str, Any]]:
        safe_id = self._sanitize_name(config_id)
        if not safe_id:
            raise ValueError("config_id cannot be empty")

        root = self._scope_root(scope)
        candidates = sorted(root.rglob(f"{safe_id}.json"), key=lambda p: p.as_posix())
        if not candidates:
            raise FileNotFoundError(f"config not found by id: {config_id}")

        target = candidates[0]
        relative = self._to_relative_posix(root, target)
        payload = json.loads(target.read_text(encoding="utf-8"))
        return relative, payload

    def _scope_root(self, scope: str) -> Path:
        if scope not in {"collection", "storage"}:
            raise ValueError("scope must be collection or storage")

        root = (self._ui_root / scope).resolve()
        root.mkdir(parents=True, exist_ok=True)
        return root

    def _resolve_under_scope(self, scope: str, relative: str | None) -> Path:
        root = self._scope_root(scope)
        path = (relative or "").strip()
        candidate = (root / path).resolve()
        try:
            candidate.relative_to(root)
        except ValueError as exc:
            raise ValueError("invalid relative path") from exc
        return candidate

    def _build_tree_nodes(self, folder: Path, base: Path) -> list[dict[str, Any]]:
        nodes: list[dict[str, Any]] = []
        for item in sorted(folder.iterdir(), key=lambda p: (p.is_file(), p.name.lower())):
            rel = self._to_relative_posix(base, item)
            if item.is_dir():
                nodes.append(
                    {
                        "key": rel,
                        "title": item.name,
                        "path": str(item.resolve()),
                        "kind": "folder",
                        "isLeaf": False,
                        "children": self._build_tree_nodes(item, base),
                    }
                )
            elif item.is_file() and item.suffix.lower() == ".json":
                nodes.append(
                    {
                        "key": rel,
                        "title": item.stem,
                        "path": str(item.resolve()),
                        "kind": "config",
                        "isLeaf": True,
                    }
                )
        return nodes

    def _sanitize_name(self, name: str) -> str:
        return name.strip().replace("\\", "_").replace("/", "_")

    def _to_relative_posix(self, base: Path, target: Path) -> str:
        rel = target.relative_to(base)
        return rel.as_posix()
