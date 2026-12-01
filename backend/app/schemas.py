"""API response schemas. Exhibit-specific tensor states remain open JSON objects."""

from typing import Any, Literal

from pydantic import BaseModel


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


class LearningPath(BaseModel):
    id: str
    title: str
    description: str
    steps: list[str]


class CatalogResponse(BaseModel):
    galleries: list[GallerySummary]
    exhibits: list[ExhibitSummary]
    learning_paths: list[LearningPath]


class ParameterSchema(BaseModel):
    key: str
    label: str
    kind: str
    default: str | int | float | bool
    help: str
    min: float | None
    max: float | None
    step: float | None
    options: dict[str, str]


class Relationships(BaseModel):
    prerequisites: list[str]
    next_steps: list[str]
    comparisons: list[str]
    applications: list[str]


class ExhibitDetail(ExhibitSummary):
    params: list[ParameterSchema]
    presets: dict[str, dict[str, Any]]
    compare_key: str | None
    compare_options: list[str]
    relationships: Relationships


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
    params: dict[str, Any]
    events: list[TraceEvent]
    result: dict[str, Any]
    elapsed_ms: float


class ComparisonResponse(BaseModel):
    runs: list[RunResponse]


class ErrorDetail(BaseModel):
    code: str
    message: str


class JobResponse(BaseModel):
    run_id: str
    algorithm_id: str
    status: Literal["queued", "running", "completed", "failed", "cancelled"]
    result: RunResponse | ComparisonResponse | None
    error: ErrorDetail | None
