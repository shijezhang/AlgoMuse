from dataclasses import replace

from app import exhibit_resources
from app.exhibit_resources import CONTENT
from app.registry import REGISTRY, catalog


def test_registered_exhibits_and_markdown_have_the_same_ids():
    assert {path.stem for path in CONTENT.glob("*.md") if path.is_file()} == set(REGISTRY)


def test_gallery_roadmaps_only_reference_distinct_exhibits_in_the_same_gallery():
    galleries = catalog()["galleries"]
    gallery_ids = [gallery["id"] for gallery in galleries]
    assert len(gallery_ids) == len(set(gallery_ids))

    for gallery in galleries:
        roadmap = gallery["roadmap"]
        assert len(roadmap) == len(set(roadmap)), gallery["id"]
        members = {exhibit.id for exhibit in REGISTRY.values() if exhibit.gallery == gallery["id"]}
        assert set(roadmap) <= members, gallery["id"]


def test_exhibit_metadata_does_not_expose_registration_containers():
    exhibit = replace(REGISTRY["sorting"], tags=["tag"], presets={"short": {"method": "bubble"}})
    summary = exhibit.metadata()
    detail = exhibit.metadata(detail=True)
    summary["tags"].clear()
    detail["presets"]["short"]["method"] = "merge"

    assert exhibit.metadata()["tags"] == ["tag"]
    assert exhibit.metadata(detail=True)["presets"] == {"short": {"method": "bubble"}}


def test_preview_cache_keeps_the_entire_catalog_when_it_grows(monkeypatch):
    exhibit = REGISTRY["sorting"]
    registry = {f"sort-{index}": replace(exhibit, id=f"sort-{index}") for index in range(26)}
    executed = []

    def execute(exhibit, params, seed):
        assert params == {} and seed == 42
        executed.append(exhibit.id)
        visual = {"kind": "bars", "title": exhibit.id, "values": [3, 1]}
        return {"events": [{"state": {"views": [visual]}}]}

    monkeypatch.setattr(exhibit_resources, "REGISTRY", registry)
    monkeypatch.setattr(exhibit_resources, "execute", execute)
    exhibit_resources.previews.cache_clear()
    try:
        expected = {key: [{"kind": "bars", "title": key, "values": [3, 1]}] for key in registry}
        assert exhibit_resources.previews(42) == expected
        assert exhibit_resources.previews(42) == expected
        assert executed == list(registry)
    finally:
        exhibit_resources.previews.cache_clear()
