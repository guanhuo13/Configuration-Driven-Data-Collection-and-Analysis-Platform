from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from dcap.main import create_app


def test_delete_file_success() -> None:
    client = TestClient(create_app())

    runs_dir = Path("runs")
    runs_dir.mkdir(parents=True, exist_ok=True)
    file_path = runs_dir / f"delete_me_{uuid4().hex}.txt"
    file_path.write_text("hello", encoding="utf-8")

    response = client.delete("/api/files", params={"path": str(file_path.as_posix())})

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["data"]["path"].endswith(file_path.name)
    assert file_path.exists() is False


def test_delete_file_should_block_path_traversal() -> None:
    client = TestClient(create_app())

    response = client.delete("/api/files", params={"path": "../README.md"})

    assert response.status_code == 400
    payload = response.json()
    assert payload["success"] is False


def test_delete_file_not_found() -> None:
    client = TestClient(create_app())

    response = client.delete("/api/files", params={"path": f"runs/not_exists_{uuid4().hex}.txt"})

    assert response.status_code == 404
    payload = response.json()
    assert payload["success"] is False
