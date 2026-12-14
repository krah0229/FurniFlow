"""Tests for per-listing prices: extraction, the review form, the export text and the demo."""
import json
from datetime import datetime
from types import SimpleNamespace

import pytest

from furniflow.agents.extraction_agent import ExtractionError, Listing, ListingExtractor
from furniflow.agents.ingestion_agent import Post
from furniflow.agents.posting_agent import export_approved, listing_text
from furniflow.agents.review_agent import ReviewStore, create_app
from furniflow.demo import prepare_demo
from furniflow.pipeline import export_ready

from .asgi_helper import request

PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489")
POST_ID = "post-20261212-091500"


def make_listing(**fields) -> Listing:
    base = dict(post_id=POST_ID, title="Wooden desk", category="desk", description="A solid desk.",
                pickup_area="Tampines", photos=["a.png"], confidence=0.9)
    return Listing(**{**base, **fields})


def make_store(tmp_path, **fields) -> ReviewStore:
    listings = tmp_path / "listings.json"
    listings.write_text(json.dumps([make_listing(**fields).model_dump()]), encoding="utf-8")
    store = ReviewStore(tmp_path / "review.json")
    store.import_listings(listings)
    return store


def extract_with(answer) -> Listing:
    """Run one post through the extractor with a fake client that answers with `answer`."""
    block = SimpleNamespace(type="tool_use", name="save_listing", input=answer)
    client = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: SimpleNamespace(content=[block])))
    time = datetime(2026, 12, 12, 9, 15)
    return ListingExtractor(client=client).extract(Post("Mei Lin", time, time, "Desk", [], [])).listing


OFFER = {"post_type": "offer", "title": "Desk", "category": "desk", "description": "A desk.", "confidence": 0.9}


# --- extraction ---

def test_a_price_stated_in_the_post_is_kept():
    assert extract_with({**OFFER, "price": 15}).price == 15


def test_no_price_means_free():
    assert extract_with(OFFER).price is None


def test_a_price_of_zero_means_free():
    assert extract_with({**OFFER, "price": 0}).price is None


def test_a_negative_price_is_rejected():
    with pytest.raises(ExtractionError):
        extract_with({**OFFER, "price": -5})


# --- the review store ---

@pytest.mark.parametrize("typed, expected", [("15", 15.0), ("$15.50", 15.5), ("1,200", 1200.0),
                                             ("", None), ("  ", None), ("0", None)])
def test_price_box_is_turned_into_a_number(tmp_path, typed, expected):
    store = make_store(tmp_path)
    assert store.update(POST_ID, {"price": typed}).listing.price == expected


@pytest.mark.parametrize("typed", ["abc", "-5", "nan", "inf", "15 dollars"])
def test_bad_prices_are_rejected_with_a_readable_message(tmp_path, typed):
    store = make_store(tmp_path)
    with pytest.raises(ValueError, match="Price must be a number"):
        store.update(POST_ID, {"price": typed})


def test_a_price_can_be_cleared_back_to_free(tmp_path):
    store = make_store(tmp_path, price=20)
    assert store.update(POST_ID, {"price": ""}).listing.price is None


# --- the review page ---

def test_edit_page_shows_the_price_and_saves_a_new_one(tmp_path):
    store = make_store(tmp_path, price=15)
    app = create_app(store, tmp_path)
    status, _, body = request(app, "GET", f"/item/{POST_ID}")
    assert status == 200 and b'name="price"' in body and b'value="15"' in body
    form = {"action": "save", "title": "Wooden desk", "category": "desk", "condition": "good",
            "price": "25", "description": "A solid desk."}
    status, _, _ = request(app, "POST", f"/item/{POST_ID}", form=form)
    assert status == 303 and store.get(POST_ID).listing.price == 25


def test_bad_price_shows_an_error_and_keeps_what_was_typed(tmp_path):
    app = create_app(make_store(tmp_path), tmp_path)
    form = {"action": "approve", "title": "Wooden desk", "category": "desk", "condition": "good",
            "price": "lots", "description": "A solid desk."}
    status, _, body = request(app, "POST", f"/item/{POST_ID}", form=form)
    assert status == 400 and b"Price must be a number" in body and b'value="lots"' in body


def test_list_page_shows_a_price_badge_only_when_there_is_a_price(tmp_path):
    with_price = request(create_app(make_store(tmp_path, price=15), tmp_path), "GET", "/")[2]
    assert b"price 15" in with_price
    other = tmp_path / "other"
    other.mkdir()
    assert b"price " not in request(create_app(make_store(other), other), "GET", "/")[2]


# --- the export text ---

def test_listing_price_is_used_in_the_export_text():
    text = listing_text(make_listing(price=15), "facebook")
    assert "Price: 15" in text and "Pick-up: Tampines." in text and "Free to a good home" not in text


def test_free_listing_says_free():
    text = listing_text(make_listing(), "carousell")
    assert "Price: Free (enter 0)" in text and "Free to a good home" in text


def test_default_price_is_used_when_the_listing_has_none():
    assert "Price: 40" in listing_text(make_listing(), "facebook", price=40)


def test_listing_price_wins_over_the_default_price():
    assert "Price: 15" in listing_text(make_listing(price=15), "facebook", price=40)


def test_export_run_uses_each_listings_own_price(tmp_path):
    store = make_store(tmp_path, price=15)
    store.set_status(POST_ID, "approved")
    media = tmp_path / "media"
    media.mkdir()
    (media / "a.png").write_bytes(PNG)
    report = export_approved(store, media, tmp_path / "export")
    assert "Price: 15" in (report.exported[0].folder / "facebook.txt").read_text(encoding="utf-8")


# --- the demo ---

def test_demo_bookshelf_has_its_price_and_exports_with_it(tmp_path):
    demo = tmp_path / "demo"
    prepare_demo(demo)
    store = ReviewStore(demo / "review.json")
    shelf = next(i.listing for i in store.all() if i.listing.category == "shelf")
    assert shelf.price == 15
    store.set_status(shelf.post_id, "approved")
    folder = export_ready(str(demo)).exported[0].folder
    assert "Price: 15" in (folder / "carousell.txt").read_text(encoding="utf-8")
