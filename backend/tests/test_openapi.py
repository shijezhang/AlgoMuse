from fastapi.testclient import TestClient

from app.main import app
from app.schemas import ErrorResponse


def test_openapi_describes_previews_and_existing_error_responses():
    with TestClient(app) as client:
        schema = client.get("/openapi.json").json()
        invalid_host = client.get("/api/health", headers={"host": "example.invalid"})
        invalid_seed = client.post("/api/exhibits/sorting/runs", json={"seed": -1})
    paths = schema["paths"]
    preview = paths["/api/previews"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
    assert preview["type"] == "object"
    assert preview["additionalProperties"]["type"] == "array"
    view = preview["additionalProperties"]["items"]
    assert view["discriminator"]["propertyName"] == "kind"
    assert view == schema["components"]["schemas"]["TraceState"]["properties"]["views"]["items"]

    error_ref = {"$ref": "#/components/schemas/ErrorResponse"}
    for path in ("/api/exhibits/{exhibit_id}/runs", "/api/exhibits/{exhibit_id}/compare"):
        responses = paths[path]["post"]["responses"]
        for status in ("403", "404", "413", "422", "429"):
            assert responses[status]["content"]["application/json"]["schema"] == error_ref
    for operations in paths.values():
        for operation in operations.values():
            assert operation["responses"]["400"]["content"]["text/plain"]["schema"] == {"type": "string"}
            if "422" in operation["responses"]:
                assert operation["responses"]["422"]["content"]["application/json"]["schema"] == error_ref

    assert invalid_host.status_code == 400
    assert invalid_host.headers["content-type"].startswith("text/plain")
    assert invalid_seed.status_code == 422
    assert ErrorResponse.model_validate(invalid_seed.json()).error.code == "invalid_request"
