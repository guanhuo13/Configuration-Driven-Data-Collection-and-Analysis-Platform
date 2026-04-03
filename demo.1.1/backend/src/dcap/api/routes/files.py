from __future__ import annotations

import os
import subprocess
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse

from dcap.core.settings import get_settings

router = APIRouter()

_EXCEL_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _json_response(success: bool, message: str, data: dict | None = None) -> dict:
    return {
        "success": success,
        "message": message,
        "data": data or {},
    }


def _resolve_under_base(base_dir: Path, raw_path: str) -> Path:
    incoming = Path(raw_path)
    candidate = incoming if incoming.is_absolute() else (base_dir / incoming)
    resolved = candidate.resolve()
    try:
        resolved.relative_to(base_dir)
    except ValueError as exc:
        raise ValueError("path must be under BASE_DIR") from exc
    return resolved


def _open_directory(target: Path) -> Path:
    if target.is_file():
        subprocess.Popen(["explorer", f"/select,{target}"], shell=False)
        return target.parent

    subprocess.Popen(["explorer", str(target)], shell=False)
    return target


@router.delete("/files")
def delete_file(path: str = Query(min_length=1)) -> JSONResponse:
    base_dir = Path(get_settings().workspace_root).resolve()

    try:
        target = _resolve_under_base(base_dir, path)
    except ValueError as exc:
        return JSONResponse(
            status_code=400,
            content=_json_response(False, str(exc), {"path": path, "base_dir": str(base_dir)}),
        )

    if not target.exists() or not target.is_file():
        return JSONResponse(
            status_code=404,
            content=_json_response(False, "file not found", {"path": str(target)}),
        )

    try:
        os.remove(target)
    except FileNotFoundError:
        return JSONResponse(
            status_code=404,
            content=_json_response(False, "file not found", {"path": str(target)}),
        )
    except OSError as exc:
        return JSONResponse(
            status_code=500,
            content=_json_response(False, f"delete failed: {exc}", {"path": str(target)}),
        )

    return JSONResponse(
        status_code=200,
        content=_json_response(True, "file deleted", {"path": str(target)}),
    )


@router.post("/files/open-dir")
def open_directory(path: str = Query(min_length=1)) -> JSONResponse:
    base_dir = Path(get_settings().workspace_root).resolve()
    incoming = Path(path)

    try:
        if incoming.is_absolute():
            target = incoming.resolve()
        else:
            target = _resolve_under_base(base_dir, path)
    except ValueError as exc:
        return JSONResponse(
            status_code=400,
            content=_json_response(False, str(exc), {"path": path, "base_dir": str(base_dir)}),
        )

    if not target.exists():
        return JSONResponse(
            status_code=404,
            content=_json_response(False, "path not found", {"path": str(target)}),
        )

    try:
        opened_dir = _open_directory(target)
    except OSError as exc:
        return JSONResponse(
            status_code=500,
            content=_json_response(False, f"open directory failed: {exc}", {"path": str(target)}),
        )

    return JSONResponse(
        status_code=200,
        content=_json_response(
            True,
            "directory opened",
            {"path": str(target), "opened_dir": str(opened_dir)},
        ),
    )


@router.get("/files/download")
def download_file(path: str = Query(min_length=1)) -> FileResponse:
    base_dir = Path(get_settings().workspace_root).resolve()
    try:
        target = _resolve_under_base(base_dir, path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail=f"file not found: {target}")

    media_type = _EXCEL_MEDIA_TYPE if target.suffix.lower() == ".xlsx" else "application/octet-stream"
    return FileResponse(path=target, media_type=media_type, filename=target.name)
