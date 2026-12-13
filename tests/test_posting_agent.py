"""Tests for the posting agent (making the upload-ready folders)."""
import json

import pytest

from furniflow.agents.extraction_agent.schema import Listing
from furniflow.agents.posting_agent import export_approved, listing_text, slugify
from furniflow.agents.review_agent import ReviewStore

PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489")


def make_listing(post_id="post-20261212-091500", photos=("a.jpg", "b.PNG"), **over):
    data = {"post_id": post_id, "title": "Wooden Study Desk, 120cm!", "category": "desk", "condition": "good",
            "description": "Solid desk. Call +65 5555 0101.", "pickup_area": "Tampines", "dimensions": "120cm wide",
            "photos": list(photos), "confidence": 0.9, "needs_review_reasons": []}
    data.update(over)
    return Listing.model_validate(data)


@pytest.fixture
def setup(tmp_path):
    media = tmp_path / "media"
    media.mkdir()
    (media / "a.jpg").write_bytes(PNG)
    (media / "b.PNG").write_bytes(PNG)
    src = tmp_path / "listings.json"
    items = [make_listing(), make_listing("post-20261212-110200", title="Grey sofa", photos=("a.jpg",))]
    src.write_text(json.dumps([i.model_dump() for i in items]))
    store = ReviewStore(tmp_path / "review.json")
    store.import_listings(src)
    return store, media, tmp_path / "export"


def test_slugify():
    assert slugify("Wooden Study Desk, 120cm!") == "wooden-study-desk-120cm"
    assert slugify("!!!") == "item"


def test_text_free_item_facebook_and_carousell():
    fb = listing_text(make_listing(), "facebook")
    assert "Title: Wooden Study Desk, 120cm!" in fb and "Price: Free (enter 0)" in fb
    assert "Condition: Used - Good" in fb and "Location: Tampines" in fb
    assert "Size: 120cm wide" in fb and "Free to a good home" in fb
    cs = listing_text(make_listing(condition="new"), "carousell")
    assert "Condition: New" in cs and "Meet-up location: Tampines" in cs
    assert "Condition: Used\n" in listing_text(make_listing(), "carousell")


def test_text_with_price_and_pii_removed():
    text = listing_text(make_listing(), "carousell", price=45)
    assert "Price: 45" in text and "Free to a good home" not in text
    assert "5555" not in text and "[phone]" in text


def test_unknown_platform():
    with pytest.raises(ValueError):
        listing_text(make_listing(), "ebay")


def test_export_only_approved(setup):
    store, media, out = setup
    store.set_status("post-20261212-091500", "approved")
    report = export_approved(store, media, out)
    assert len(report.exported) == 1
    folder = report.exported[0].folder
    assert folder.name == "wooden-study-desk-120cm_20261212-091500"
    assert sorted(p.name for p in (folder / "photos").iterdir()) == ["01.jpg", "02.png"]
    for name in ("carousell.txt", "facebook.txt", "listing.json"):
        assert (folder / name).is_file()
    index = (out / "INDEX.md").read_text()
    assert "Wooden Study Desk" in index and "Grey sofa" not in index


def test_rerun_skips_and_keeps_index_ticks(setup):
    store, media, out = setup
    store.set_status("post-20261212-091500", "approved")
    export_approved(store, media, out)
    index = out / "INDEX.md"
    index.write_text(index.read_text().replace("- [ ] Carousell", "- [x] Carousell"))
    store.set_status("post-20261212-110200", "approved")
    report = export_approved(store, media, out)
    assert len(report.exported) == 1 and report.skipped_already_exported == 1
    text = index.read_text()
    assert "[x] Carousell" in text and "Grey sofa" in text
    again = export_approved(store, media, out)
    assert again.exported == [] and again.skipped_already_exported == 2


def test_force_reexports_everything(setup):
    store, media, out = setup
    store.set_status("post-20261212-091500", "approved")
    export_approved(store, media, out)
    assert len(export_approved(store, media, out, force=True).exported) == 1


def test_missing_photo_reported(setup):
    store, media, out = setup
    (media / "b.PNG").unlink()
    store.set_status("post-20261212-091500", "approved")
    report = export_approved(store, media, out)
    assert report.exported[0].photos_copied == 1
    assert any("photo missing: b.PNG" in p for p in report.problems)
    assert "WARNING" in (out / "INDEX.md").read_text()
