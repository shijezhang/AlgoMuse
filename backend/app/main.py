from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .core import Exhibit, InputError, RunLimit
from .engine import JobStore, execute
from .registry import REGISTRY, catalog
from .learning import relationships
from .schemas import CatalogResponse, ExhibitDetail, Health, JobResponse, KnowledgeResponse

app = FastAPI(title="Algorithm Museum", version="2.0.0")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
jobs = JobStore()
CONTENT = Path(__file__).resolve().parents[2] / "content" / "exhibits"
Seed = Annotated[int, Field(strict=True, ge=0, le=2**32 - 1)]


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    params: dict[str, Any] = Field(default_factory=dict, max_length=40)
    seed: Seed = 42


class CompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variants: list[dict[str, Any]] = Field(min_length=2, max_length=3)
    seed: Seed = 42


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


class LocalInputMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        method = scope["method"]
        origin = Headers(scope=scope).get("origin")
        if method in {"POST", "DELETE"} and origin:
            try:
                url = urlsplit(origin)
                local = url.scheme == "http" and url.netloc in {
                    url.hostname, f"{url.hostname}:{url.port}"
                } and url.hostname in {"127.0.0.1", "localhost"}
            except ValueError:
                local = False
            if not local:
                await error(403, "invalid_origin", "实验只接受本地页面发起的请求。")(scope, receive, send)
                return
        if method != "POST":
            await self.app(scope, receive, send)
            return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > 300_000:
                await error(413, "body_limit", "请求体超过 300 KB。")(scope, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body"):
                break
        replayed = False

        async def replay():
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)


app.add_middleware(LocalInputMiddleware)
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=3)


@app.exception_handler(HTTPException)
async def http_error(_request, exc):
    code = "not_found" if exc.status_code == 404 else "http_error"
    return error(exc.status_code, code, str(exc.detail))


@app.exception_handler(RequestValidationError)
async def request_error(_request, exc):
    fields = "、".join(".".join(str(key) for key in item["loc"][1:]) for item in exc.errors())
    return error(422, "invalid_request", f"请求字段无效：{fields or '请求体'}。")


@app.exception_handler(InputError)
async def input_error(_request, exc):
    return error(422, "invalid_input", str(exc))


@app.exception_handler(RunLimit)
async def run_limit(_request, exc):
    return error(429, "run_limit", str(exc))


def exhibit_or_404(exhibit_id: str) -> Exhibit:
    if exhibit_id not in REGISTRY:
        raise HTTPException(404, "找不到该算法展品。")
    return REGISTRY[exhibit_id]


@app.get("/api/health", response_model=Health)
def health() -> dict:
    return {"status": "ok", "schema_version": "1.0", "exhibit_count": len(REGISTRY)}


@app.get("/api/catalog", response_model=CatalogResponse)
def get_catalog() -> dict:
    return catalog()


@app.get("/api/exhibits/{exhibit_id}", response_model=ExhibitDetail)
def exhibit_detail(exhibit_id: str) -> dict:
    return {**exhibit_or_404(exhibit_id).metadata(detail=True), "relationships": relationships(exhibit_id)}


@app.get("/api/exhibits/{exhibit_id}/knowledge", response_model=KnowledgeResponse)
def exhibit_knowledge(exhibit_id: str) -> dict:
    exhibit = exhibit_or_404(exhibit_id)
    path = CONTENT / f"{exhibit.id}.md"
    return {"markdown": path.read_text(encoding="utf-8"), "source": exhibit.source()}


@lru_cache(maxsize=len(REGISTRY))
def preview(exhibit_id: str) -> list:
    run = execute(exhibit_or_404(exhibit_id), {}, 42)
    key = exhibit_or_404(exhibit_id).preview
    events = run["events"]
    if exhibit_id == "sorting" and len(events) > 8:
        events = events[: len(events) // 6]
    for event in reversed(events):
        for visual in event["state"].get("views", []):
            if visual["kind"] == key:
                return [visual]
    return []


@app.get("/api/previews")
def get_previews() -> dict:
    return {key: preview(key) for key in REGISTRY}


@app.post("/api/exhibits/{exhibit_id}/runs", status_code=202, response_model=JobResponse)
def start_run(exhibit_id: str, request: RunRequest) -> dict:
    return jobs.submit(exhibit_or_404(exhibit_id), [request.params], request.seed)


@app.post("/api/exhibits/{exhibit_id}/compare", status_code=202, response_model=JobResponse)
def compare(exhibit_id: str, request: CompareRequest) -> dict:
    return jobs.submit(exhibit_or_404(exhibit_id), request.variants, request.seed)


@app.get("/api/runs/{run_id}", response_model=JobResponse)
def run_status(run_id: str) -> dict:
    job = jobs.get(run_id)
    if job is None:
        raise HTTPException(404, "找不到该实验，记录可能已过期。")
    return job


@app.delete("/api/runs/{run_id}", response_model=JobResponse)
def cancel_run(run_id: str) -> dict:
    job = jobs.get(run_id, cancel=True)
    if job is None:
        raise HTTPException(404, "找不到该实验，记录可能已过期。")
    return job
