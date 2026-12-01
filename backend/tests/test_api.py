from time import sleep

import pytest
from fastapi.testclient import TestClient

from app.exhibit_resources import CONTENT
from app.main import app
from app.registry import REGISTRY, catalog as registered_catalog

@pytest.fixture
def client():
    with TestClient(app) as session:
        yield session


def finish(client, job):
    for _ in range(150):
        result = client.get(f"/api/runs/{job['run_id']}").json()
        if result["status"] in {"completed", "failed", "cancelled"}:
            return result
        sleep(.01)
    raise AssertionError("experiment did not finish")


def test_catalog_and_source(client):
    health = client.get("/api/health").json()
    catalog = client.get("/api/catalog").json()
    assert catalog == registered_catalog()
    assert health["exhibit_count"] == len(catalog["exhibits"]) == len(REGISTRY)
    assert {exhibit["id"] for exhibit in catalog["exhibits"]} == set(REGISTRY)
    previews = client.get("/api/previews").json()
    assert set(previews) == set(REGISTRY)
    for exhibit in catalog["exhibits"]:
        identifier = exhibit["id"]
        assert previews[identifier][0]["kind"] == exhibit["preview"]
        assert client.get(f"/api/exhibits/{identifier}").json()["params"]
        response = client.get(f"/api/exhibits/{identifier}/knowledge")
        assert response.status_code == 200, response.text
        markdown = (CONTENT / f"{identifier}.md").read_text(encoding="utf-8")
        assert markdown.strip(), identifier
        assert response.json() == {"markdown": markdown, "source": REGISTRY[identifier].source()}


def test_comparison_and_reported_validation(client):
    response = client.post("/api/exhibits/sorting/compare", json={
        "variants": [{"method": "bubble"}, {"method": "merge"}], "seed": 11,
    })
    assert response.status_code == 202, response.text
    comparison = finish(client, response.json())
    assert comparison["status"] == "completed", comparison
    runs = comparison["result"]["runs"]
    assert [r["params"]["method"] for r in runs] == ["bubble", "merge"]
    schema_version = client.get("/api/health").json()["schema_version"]
    assert all(r["seed"] == 11 and r["events"] and r["schema_version"] == schema_version for r in runs)
    assert client.post("/api/exhibits/sorting/runs", json={"seed": -1}).status_code == 422
    invalid_param = client.post("/api/exhibits/sorting/runs", json={"params": {"unknown": True}})
    assert invalid_param.status_code == 422
    assert invalid_param.json()["error"]["code"] == "invalid_input"
    assert client.get("/api/runs/unknown").json()["error"]["code"] == "not_found"
    assert client.delete("/api/runs/unknown").json()["error"]["code"] == "not_found"
    cancelled = client.delete(f"/api/runs/{comparison['run_id']}")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "completed"
    invalid = client.post("/api/exhibits/sorting/runs", json={"params": {"values": "word"}}).json()
    assert finish(client, invalid)["error"]["code"] == "invalid_input"


def test_request_bounds(client):
    assert client.post("/api/exhibits/sorting/runs", content=b"x" * 300_001).status_code == 413
    assert client.post("/api/exhibits/sorting/runs", json={}, headers={"Origin": "https://example.com"}).status_code == 403


def test_jobs_belong_to_the_running_app_lifespan():
    with TestClient(app) as client:
        started = client.post("/api/exhibits/sorting/runs", json={})
        run_id = started.json()["run_id"]
        assert finish(client, started.json())["status"] == "completed"

    with TestClient(app) as restarted:
        assert restarted.get(f"/api/runs/{run_id}").status_code == 404
