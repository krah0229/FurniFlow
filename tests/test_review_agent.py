"""Tests for the review agent: the store rules, safe HTML and the web routes."""
import json

import pytest

from furniflow.agents.review_agent import ReviewStore, create_app
from furniflow.agents.review_agent.html import render_item

from .asgi_helper import request

PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489")


def listing(post_id="post-1", photos=("a.jpg",), title="Wooden desk"):
    return {"post_id": post_id, "title": title, "category": "desk", "condition": "good",
            "description": "Solid desk.", "pickup_area": "Tampines", "dimensions": None,
            "photos": list(photos), "confidence": 0.9, "needs_review_reasons": ["price mentioned"]}


@pytest.fixture
def store(tmp_path):
    src = tmp_path / "listings.json"
    src.write_text(json.dumps([listing("post-1"), listing("post-2", photos=(), title="Sofa")]))
    s = ReviewStore(tmp_path / "review.json")
    s.import_listings(src)
    return s


@pytest.fixture
def app(store, tmp_path):
    media = tmp_path / "media"
    media.mkdir()
    (media / "a.jpg").write_bytes(PNG)
    (tmp_path / "secret.txt").write_text("secret")
    return create_app(store, media)


def test_import_is_idempotent_and_keeps_edits(store, tmp_path):
    store.update("post-1", {"title": "Edited desk"})
    assert store.import_listings(tmp_path / "listings.json") == 0
    assert store.get("post-1").listing.title == "Edited desk"
    assert store.get("post-1").edited is True
    assert store.counts() == {"pending": 2, "approved": 0, "rejected": 0}


@pytest.mark.parametrize("fields", [{"title": ""}, {"title": "x" * 71}, {"category": "spaceship"},
                                    {"condition": "shiny"}, {"description": "  "}])
def test_invalid_edits_rejected(store, fields):
    with pytest.raises(ValueError):
        store.update("post-1", fields)
    assert store.get("post-1").listing.title == "Wooden desk"


def test_optional_fields_can_be_cleared(store):
    store.update("post-1", {"pickup_area": " "})
    assert store.get("post-1").listing.pickup_area is None


def test_cannot_approve_without_photos(store):
    with pytest.raises(ValueError):
        store.set_status("post-2", "approved")
    assert store.set_status("post-1", "approved").status == "approved"


def test_unknown_id_raises(store):
    with pytest.raises(KeyError):
        store.update("nope", {"title": "x"})


def test_html_is_escaped(store):
    store.update("post-1", {"title": "<script>alert(1)</script>"})
    html = render_item(store.get("post-1"))
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html


def test_index_and_item_pages(app):
    status, _, body = request(app, "GET", "/")
    assert status == 200 and b"Wooden desk" in body and b"price mentioned" in body
    status, _, body = request(app, "GET", "/item/post-1")
    assert status == 200 and b'name="title"' in body and b"/media/a.jpg" in body
    assert request(app, "GET", "/item/missing")[0] == 404


def test_approve_flow_and_api(app, store):
    form = {"title": "Oak desk", "category": "desk", "condition": "good", "description": "Nice.",
            "pickup_area": "Bedok", "dimensions": "", "action": "approve"}
    status, headers, _ = request(app, "POST", "/item/post-1", form)
    assert status == 303 and headers["location"] == "/"
    approved = json.loads(request(app, "GET", "/api/approved")[2])
    assert [a["title"] for a in approved] == ["Oak desk"]
    assert store.get("post-1").status == "approved"


def test_invalid_submit_shows_error_and_keeps_input(app, store):
    form = {"title": "", "category": "desk", "condition": "good", "description": "Nice.", "action": "save"}
    status, _, body = request(app, "POST", "/item/post-1", form)
    assert status == 400 and b"Title" in body and b"be empty" in body
    assert store.get("post-1").listing.title == "Wooden desk"


def test_reject_and_reset(app, store):
    request(app, "POST", "/item/post-1", {"action": "reject"})
    assert store.get("post-1").status == "rejected"
    request(app, "POST", "/item/post-1", {"action": "reset"})
    assert store.get("post-1").status == "pending"


def test_approving_without_photos_is_blocked_with_message(app, store):
    status, _, body = request(app, "POST", "/item/post-2", {"action": "approve", "title": "Sofa",
                              "category": "desk", "condition": "good", "description": "d"})
    assert status == 400 and b"no photos" in body and store.get("post-2").status == "pending"


def test_media_served_and_traversal_blocked(app):
    status, _, body = request(app, "GET", "/media/a.jpg")
    assert status == 200 and body == PNG
    assert request(app, "GET", "/media/..")[0] == 404
    assert request(app, "GET", "/media/missing.jpg")[0] == 404
