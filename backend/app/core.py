"""Shared exhibit configuration and the bounded trace protocol."""

from __future__ import annotations

import inspect
import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from threading import Event
from time import monotonic
from typing import Any, Callable, Literal

import numpy as np


SCHEMA_VERSION = "1.0"
_RUN_DATA_LIMIT = 8_000_000
ParamKind = Literal["text", "textarea", "grid", "points", "image", "number", "integer", "boolean", "select"]
ParamValue = str | int | float | bool


class InputError(ValueError):
    """A user-correctable experiment configuration error."""

    code = "invalid_input"


class RunCancelled(Exception):
    pass


class RunLimit(Exception):
    code = "run_limit"


@dataclass(frozen=True)
class Param:
    key: str
    label: str
    kind: ParamKind
    default: ParamValue
    help: str
    min: float | None = None
    max: float | None = None
    step: float | None = None
    options: dict[str, str] = field(default_factory=dict)

    def validate(self, value: Any) -> ParamValue:
        if self.kind == "boolean" and type(value) is bool:
            return value
        if self.kind == "select" and isinstance(value, str) and value in self.options:
            return value
        if self.kind in {"text", "textarea", "grid", "points", "image"} and isinstance(value, str):
            limit = 90_000 if self.kind == "image" else 8_192
            if len(value) <= limit:
                return value
        if self.kind in {"number", "integer"} and type(value) in {int, float}:
            if abs(value) < 1e100 and (self.kind == "number" or type(value) is int):
                if (self.min is None or value >= self.min) and (self.max is None or value <= self.max):
                    return value
        bounds = f"，允许范围 {self.min} 至 {self.max}" if self.min is not None else ""
        raise InputError(f"「{self.label}」的值无效{bounds}。")


@dataclass(frozen=True)
class Exhibit:
    id: str
    gallery: str
    title: str
    english: str
    description: str
    difficulty: str
    tags: list[str]
    params: list[Param]
    run: Callable[[dict[str, ParamValue], Trace], dict[str, Any]]
    presets: dict[str, dict[str, ParamValue]] = field(default_factory=dict)
    compare_key: str | None = None
    preview: str = "line"
    preview_frame_limit: Callable[[int], int] | None = None

    def config(self, supplied: dict[str, Any]) -> dict[str, ParamValue]:
        extra = set(supplied) - {p.key for p in self.params}
        if extra:
            raise InputError(f"未知参数：{', '.join(sorted(extra))}。")
        return {p.key: p.validate(supplied.get(p.key, p.default)) for p in self.params}

    def metadata(self, detail: bool = False) -> dict[str, Any]:
        output = {key: getattr(self, key) for key in (
            "id", "gallery", "title", "english", "description", "difficulty", "preview"
        )}
        output["tags"] = self.tags.copy()
        if detail:
            output.update(
                params=[asdict(p) for p in self.params],
                presets={name: params.copy() for name, params in self.presets.items()},
                compare_key=self.compare_key,
            )
        return output

    def source(self) -> dict[str, str]:
        path = Path(inspect.getfile(self.run))
        return {"file": path.name, "text": path.read_text(encoding="utf-8")}


def _json_value(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"Unsupported trace data: {type(value).__name__}")


def _snapshot(value: Any) -> tuple[Any, int]:
    payload = json.dumps(value, ensure_ascii=False, default=_json_value, allow_nan=False, separators=(",", ":"))
    return json.loads(payload), len(payload.encode())


class Trace:
    def __init__(self, seed: int, cancel: Event | None = None, timeout: float = 8):
        self.rng = np.random.default_rng(seed)
        self.cancel = cancel if cancel is not None else Event()
        self.deadline = monotonic() + timeout
        self.events: list[dict[str, Any]] = []
        self.bytes = 0

    def check(self) -> None:
        if self.cancel.is_set():
            raise RunCancelled()
        if monotonic() > self.deadline:
            raise RunLimit("实验超过 8 秒执行上限。请减小输入规模。")

    def emit(
        self, phase: str, explanation: str, state: dict | None = None, metrics: dict | None = None,
        *, event_type: str = "state",
    ) -> None:
        self.check()
        caller = inspect.currentframe().f_back
        event, size = _snapshot({
            "step": len(self.events), "phase": phase, "event_type": event_type,
            "state": state if state is not None else {},
            "metrics": metrics if metrics is not None else {}, "explanation": explanation,
            "code_reference": {"file": Path(caller.f_code.co_filename).name, "line": caller.f_lineno},
        })
        if len(self.events) >= 2_000 or self.bytes + size > _RUN_DATA_LIMIT:
            raise RunLimit("实验超出 2,000 帧或 8 MB 轨迹上限。请减小输入规模。")
        self.events.append(event)
        self.bytes += size

    def snapshot_result(self, value: dict[str, Any]) -> dict[str, Any]:
        result, size = _snapshot(value)
        if self.bytes + size > _RUN_DATA_LIMIT:
            raise RunLimit("实验数据超过 8 MB。请减小输入规模。")
        return result


def view(kind: str, title: str, **data: Any) -> dict[str, Any]:
    return {"kind": kind, "title": title, **data}


def softmax(x: np.ndarray, axis: int = -1) -> np.ndarray:
    shifted = x - np.max(x, axis=axis, keepdims=True)
    exp = np.exp(shifted)
    return exp / exp.sum(axis=axis, keepdims=True)


def numbers(text: str, limit: int, *, integer: bool = False, bound: float = 1_000) -> list:
    parts = text.replace("，", " ").replace(",", " ").split()
    if not 1 <= len(parts) <= limit:
        raise InputError(f"输入需要 1–{limit} 个数值，以空格或逗号分隔。")
    try:
        values = [(int(part) if integer else float(part)) for part in parts]
    except (ValueError, OverflowError) as error:
        raise InputError("输入包含无法解析的数字。") from error
    if any(abs(v) > bound or (isinstance(v, float) and not math.isfinite(v)) for v in values):
        raise InputError(f"数值必须有限且绝对值不超过 {bound:g}。")
    return values


def matrix(text: str, rows: int, cols: int, *, bound: float = 1_000) -> np.ndarray:
    lines = text.replace(";", "\n").splitlines()
    parsed = [numbers(line, cols, bound=bound) for line in lines if line.strip()]
    if not 1 <= len(parsed) <= rows or len({len(line) for line in parsed}) != 1:
        raise InputError(f"请输入最多 {rows} 行 × {cols} 列的矩形矩阵。")
    return np.array(parsed, dtype=float)
