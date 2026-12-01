"""Knowledge and previews derived from the registered exhibits."""

from functools import lru_cache
from pathlib import Path

from .core import Exhibit
from .engine import execute
from .registry import REGISTRY


CONTENT = Path(__file__).resolve().parents[2] / "content" / "exhibits"


def read_knowledge(exhibit: Exhibit) -> dict:
    path = CONTENT / f"{exhibit.id}.md"
    return {"markdown": path.read_text(encoding="utf-8"), "source": exhibit.source()}


@lru_cache(maxsize=1)
def previews(seed: int) -> dict[str, list[dict]]:
    result = {}
    for exhibit in REGISTRY.values():
        events = execute(exhibit, {}, seed)["events"]
        if exhibit.preview_frame_limit is not None:
            events = events[:exhibit.preview_frame_limit(len(events))]
        matches = (
            visual
            for event in reversed(events)
            for visual in event["state"].get("views", ())
            if visual["kind"] == exhibit.preview
        )
        match = next(matches, None)
        result[exhibit.id] = [] if match is None else [match]
    return result
