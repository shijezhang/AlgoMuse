"""API response schemas. Exhibit-specific tensor states remain open JSON objects."""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field


DEFAULT_SEED = 42
Seed = Annotated[int, Field(strict=True, ge=0, le=2**32 - 1)]
ParamValue = str | int | float | bool
Previews = dict[str, list[dict[str, Any]]]


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    params: dict[str, Any] = Field(default_factory=dict, max_length=40)
    seed: Seed = DEFAULT_SEED


class CompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variants: list[dict[str, Any]] = Field(min_length=2, max_length=3)
    seed: Seed = DEFAULT_SEED


class Health(BaseModel):
    status: Literal["ok"]
    schema_version: str
    exhibit_count: int


class ExhibitSummary(BaseModel):
    id: str
    gallery: str
    title: str
    english: str
    description: str
    difficulty: str
    tags: list[str]
    preview: str


class GallerySummary(BaseModel):
    id: str
    title: str
    english: str
    accent: str
    icon: str
    description: str
    roadmap: list[str]


class CatalogResponse(BaseModel):
    galleries: list[GallerySummary]
    exhibits: list[ExhibitSummary]


class ParameterSchema(BaseModel):
    key: str
    label: str
    kind: str
    default: ParamValue
    help: str
    min: float | None
    max: float | None
    step: float | None
    options: dict[str, str]


class ExhibitDetail(ExhibitSummary):
    params: list[ParameterSchema]
    presets: dict[str, dict[str, ParamValue]]
    compare_key: str | None


class SourceFile(BaseModel):
    file: str
    text: str


class KnowledgeResponse(BaseModel):
    markdown: str
    source: SourceFile


class CodeReference(BaseModel):
    file: str
    line: int


class TraceEvent(BaseModel):
    step: int
    phase: str
    event_type: str
    state: dict[str, Any]
    metrics: dict[str, Any]
    explanation: str
    code_reference: CodeReference


class RunResponse(BaseModel):
    schema_version: str
    algorithm_id: str
    run_id: str
    seed: int
    params: dict[str, ParamValue]
    events: list[TraceEvent]
    result: dict[str, Any]
    elapsed_ms: float


class ComparisonResponse(BaseModel):
    runs: list[RunResponse]


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class JobResponse(BaseModel):
    run_id: str
    algorithm_id: str
    status: Literal["queued", "running", "completed", "failed", "cancelled"]
    result: RunResponse | ComparisonResponse | None
    error: ErrorDetail | None
