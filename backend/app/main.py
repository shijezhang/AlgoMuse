from asyncio import to_thread
from contextlib import asynccontextmanager
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .core import SCHEMA_VERSION, Exhibit, InputError, RunLimit
from .engine import JobStore
from .exhibit_resources import previews, read_knowledge
from .registry import REGISTRY, catalog
from .schemas import (
    DEFAULT_SEED, CatalogResponse, CompareRequest, ErrorDetail, ErrorResponse, ExhibitDetail, Health, JobResponse, KnowledgeResponse,
    Previews, RunRequest,
)


@asynccontextmanager
async def lifespan(_app):
    jobs = JobStore()
    try:
        yield {"jobs": jobs}
    finally:
        await to_thread(jobs.close)


def request_jobs(request: Request) -> JobStore:
    return request.state.jobs


Jobs = Annotated[JobStore, Depends(request_jobs)]
_LOOPBACK_HOSTS = ("localhost", "127.0.0.1")
app = FastAPI(title="Algorithm Museum", version="1.0.0", lifespan=lifespan, responses={
    400: {"description": "Invalid Host header", "content": {"text/plain": {"schema": {"type": "string"}}}},
})
app.add_middleware(TrustedHostMiddleware, allowed_hosts=[*_LOOPBACK_HOSTS, "testserver"])


def error(status: int, code: str, message: str) -> JSONResponse:
    payload = ErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(payload.model_dump(), status_code=status)


def error_responses(*statuses: int) -> dict:
    return {status: {"model": ErrorResponse} for status in statuses}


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
                } and url.hostname in _LOOPBACK_HOSTS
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
    return error(422, exc.code, str(exc))


@app.exception_handler(RunLimit)
async def run_limit(_request, exc):
    return error(429, exc.code, str(exc))


def exhibit_or_404(exhibit_id: str) -> Exhibit:
    exhibit = REGISTRY.get(exhibit_id)
    if exhibit is None:
        raise HTTPException(404, "找不到该算法展品。")
    return exhibit


@app.get("/api/health", response_model=Health)
def health() -> dict:
    return {"status": "ok", "schema_version": SCHEMA_VERSION, "exhibit_count": len(REGISTRY)}


@app.get("/api/catalog", response_model=CatalogResponse)
def get_catalog() -> dict:
    return catalog()


@app.get("/api/exhibits/{exhibit_id}", response_model=ExhibitDetail, responses=error_responses(404, 422))
def exhibit_detail(exhibit_id: str) -> dict:
    return exhibit_or_404(exhibit_id).metadata(detail=True)


@app.get("/api/exhibits/{exhibit_id}/knowledge", response_model=KnowledgeResponse, responses=error_responses(404, 422))
def exhibit_knowledge(exhibit_id: str) -> dict:
    return read_knowledge(exhibit_or_404(exhibit_id))


@app.get("/api/previews", response_model=Previews)
def get_previews() -> Previews:
    return previews(DEFAULT_SEED)


@app.post("/api/exhibits/{exhibit_id}/runs", status_code=202, response_model=JobResponse,
          responses=error_responses(403, 404, 413, 422, 429))
def start_run(exhibit_id: str, request: RunRequest, jobs: Jobs) -> dict:
    return jobs.submit(exhibit_or_404(exhibit_id), [request.params], request.seed)


@app.post("/api/exhibits/{exhibit_id}/compare", status_code=202, response_model=JobResponse,
          responses=error_responses(403, 404, 413, 422, 429))
def compare(exhibit_id: str, request: CompareRequest, jobs: Jobs) -> dict:
    return jobs.submit(exhibit_or_404(exhibit_id), request.variants, request.seed)


@app.get("/api/runs/{run_id}", response_model=JobResponse, responses=error_responses(404, 422))
def run_status(run_id: str, jobs: Jobs) -> dict:
    job = jobs.get(run_id)
    if job is None:
        raise HTTPException(404, "找不到该实验，记录可能已过期。")
    return job


@app.delete("/api/runs/{run_id}", response_model=JobResponse, responses=error_responses(403, 404, 422))
def cancel_run(run_id: str, jobs: Jobs) -> dict:
    job = jobs.get(run_id, cancel=True)
    if job is None:
        raise HTTPException(404, "找不到该实验，记录可能已过期。")
    return job
