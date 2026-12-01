from pathlib import Path

from app.registry import GALLERIES, REGISTRY


def test_registered_exhibits_and_markdown_have_the_same_ids():
    content = Path(__file__).resolve().parents[2] / "content" / "exhibits"
    assert {path.stem for path in content.glob("*.md") if path.is_file()} == set(REGISTRY)


def test_gallery_roadmaps_only_reference_distinct_exhibits_in_the_same_gallery():
    gallery_ids = [gallery["id"] for gallery in GALLERIES]
    assert len(gallery_ids) == len(set(gallery_ids))

    for gallery in GALLERIES:
        roadmap = gallery["roadmap"]
        assert len(roadmap) == len(set(roadmap)), gallery["id"]
        members = {exhibit.id for exhibit in REGISTRY.values() if exhibit.gallery == gallery["id"]}
        assert set(roadmap) <= members, gallery["id"]
