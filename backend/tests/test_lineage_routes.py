from fastapi.testclient import TestClient

from dcap.main import create_app


def test_lineage_runs_endpoint_should_return_ok() -> None:
    client = TestClient(create_app())
    response = client.get("/api/v1/lineage/runs")

    assert response.status_code == 200
    assert isinstance(response.json(), list)
