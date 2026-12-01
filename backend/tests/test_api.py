from time import sleep

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def finish(job):
    for _ in range(150):
        result = client.get(f"/api/runs/{job['run_id']}").json()
        if result["status"] in {"completed", "failed", "cancelled"}:
            return result
        sleep(.01)
    raise AssertionError("experiment did not finish")


def test_catalog_and_source():
    health = client.get("/api/health").json()
    catalog = client.get("/api/catalog").json()
    assert len(catalog["galleries"]) == 6
    assert health["exhibit_count"] == len(catalog["exhibits"]) == 26
    previews = client.get("/api/previews").json()
    for exhibit in catalog["exhibits"]:
        identifier = exhibit["id"]
        assert previews[identifier][0]["kind"] == exhibit["preview"]
        assert client.get(f"/api/exhibits/{identifier}").json()["params"]
        knowledge = client.get(f"/api/exhibits/{identifier}/knowledge").json()
        assert knowledge["markdown"].strip() and knowledge["source"]["text"].strip()


def test_comparison_and_reported_validation():
    response = client.post("/api/exhibits/sorting/compare", json={
        "variants": [{"method": "bubble"}, {"method": "merge"}], "seed": 11,
    })
    assert response.status_code == 202, response.text
    comparison = finish(response.json())
    assert comparison["status"] == "completed", comparison
    runs = comparison["result"]["runs"]
    assert [r["params"]["method"] for r in runs] == ["bubble", "merge"]
    assert all(r["seed"] == 11 and r["events"] for r in runs)
    assert client.post("/api/exhibits/sorting/runs", json={"seed": -1}).status_code == 422
    assert client.post("/api/exhibits/sorting/runs", json={"params": {"unknown": True}}).status_code == 422
    assert client.get("/api/runs/unknown").json()["error"]["code"] == "not_found"
    assert client.delete("/api/runs/unknown").json()["error"]["code"] == "not_found"
    cancelled = client.delete(f"/api/runs/{comparison['run_id']}")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "completed"
    invalid = client.post("/api/exhibits/sorting/runs", json={"params": {"values": "word"}}).json()
    assert finish(invalid)["error"]["code"] == "invalid_input"


def test_request_bounds():
    assert client.post("/api/exhibits/sorting/runs", content=b"x" * 300_001).status_code == 413
    assert client.post("/api/exhibits/sorting/runs", json={}, headers={"Origin": "https://example.com"}).status_code == 403


def test_learning_paths_and_relationships_reference_registered_exhibits():
    catalog = client.get("/api/catalog").json()
    exhibit_ids = {item["id"] for item in catalog["exhibits"]}
    paths = catalog["learning_paths"]
    assert len({path["id"] for path in paths}) == len(paths) == 4
    assert set().union(*(set(path["steps"]) for path in paths)) == exhibit_ids
    for path in paths:
        assert len(path["steps"]) == len(set(path["steps"]))
    details = {identifier: client.get(f"/api/exhibits/{identifier}").json() for identifier in exhibit_ids}
    for identifier, detail in details.items():
        relations = detail["relationships"]
        assert set(relations) == {"prerequisites", "next_steps", "comparisons", "applications"}
        assert any(relations.values())
        for targets in relations.values():
            assert set(targets) <= exhibit_ids - {identifier}
            assert len(set(targets)) == len(targets)
        for prerequisite in relations["prerequisites"]:
            assert identifier in details[prerequisite]["relationships"]["next_steps"]
    transformer = details["transformer"]["relationships"]
    assert "self-attention" in transformer["prerequisites"] and "rope" in transformer["next_steps"]


def test_completed_trace_is_gzipped_and_semantically_identical():
    submitted = client.post("/api/exhibits/mlp/runs", json={}).json()
    path = f"/api/runs/{submitted['run_id']}"
    finished = finish(submitted)
    compressed = client.get(path, headers={"Accept-Encoding": "gzip"})
    plain = client.get(path, headers={"Accept-Encoding": "identity"})
    assert compressed.headers["Content-Encoding"] == "gzip"
    assert int(compressed.headers["Content-Length"]) < int(plain.headers["Content-Length"]) / 2
    assert compressed.json() == plain.json() == finished
