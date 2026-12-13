"""Tests for the extraction agent. A fake client stands in for the Claude API, so no key is needed."""
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from furniflow.agents.extraction_agent import (Extraction, ExtractionError, Listing, ListingExtractor,
                                               flag_taken, redact_pii, run_extraction)
from furniflow.agents.ingestion_agent import Post, load_posts

FIXTURES = Path(__file__).parent / "fixtures"
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489")


class FakeClient:
    """Pretends to be the Claude client. It always answers with tool_input and remembers what it was sent."""

    def __init__(self, tool_input):
        self.tool_input = tool_input
        self.calls = []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        block = SimpleNamespace(type="tool_use", name="save_listing", input=self.tool_input)
        return SimpleNamespace(content=[block])


class SequenceClient(FakeClient):
    """Like FakeClient, but gives a different answer on each call (one per post)."""

    def __init__(self, answers):
        super().__init__(None)
        self.answers = list(answers)

    def create(self, **kwargs):
        self.tool_input = self.answers.pop(0)
        return super().create(**kwargs)


OFFER = {"post_type": "offer", "title": "Wooden study desk 120cm", "category": "desk", "condition": "good",
         "description": "Solid wood desk with a small scratch on top.", "pickup_area": "Tampines",
         "dimensions": "120cm wide", "confidence": 0.9}


def make_post(text="Free desk, call +65 5555 0101", photos=("a.jpg",), sender="Mei Lin", hour=9):
    t = datetime(2026, 12, 12, hour, 15)
    return Post(sender, t, t, text, list(photos), [])


def make_extraction(post_type, post_id, title="Desk"):
    """An Extraction for the flag_taken tests. Only offers get a listing."""
    listing = None
    if post_type == "offer":
        listing = Listing(post_id=post_id, title=title, category="desk", description="A desk.", confidence=0.9)
    return Extraction(post_id, post_type, listing)


def test_redact_pii():
    out = redact_pii("Call +65 5555 0101 or mei@example.com, see https://x.co/a. Mei Lin here",
                     names=("Mei Lin",))
    assert "5555" not in out and "example.com" not in out and "x.co" not in out
    assert "Mei" not in out and "Lin" not in out


def test_redact_keeps_dimensions():
    assert redact_pii("120 x 60 x 75 cm, 3 seater") == "120 x 60 x 75 cm, 3 seater"


def test_offer_becomes_listing_and_sends_redacted_text_and_image(tmp_path):
    (tmp_path / "a.jpg").write_bytes(PNG)
    client = FakeClient(OFFER)
    result = ListingExtractor(client=client).extract(make_post(), tmp_path)
    assert result.post_type == "offer" and result.listing.title.startswith("Wooden")
    assert result.listing.photos == ["a.jpg"] and result.listing.post_id == "post-20261212-091500"
    content = client.calls[0]["messages"][0]["content"]
    assert content[0]["type"] == "image" and content[-1]["type"] == "text"
    sent = content[-1]["text"]
    assert "5555" not in sent and "Mei" not in sent
    assert client.calls[0]["tool_choice"] == {"type": "tool", "name": "save_listing"}


def test_missing_photo_is_flagged_not_fatal(tmp_path):
    result = ListingExtractor(client=FakeClient(OFFER)).extract(make_post(), tmp_path)
    reasons = result.listing.needs_review_reasons
    assert result.listing.photos == [] and "no usable photos" in reasons
    assert any("not found" in r for r in reasons)


def test_unsupported_photo_format_flagged(tmp_path):
    (tmp_path / "a.heic").write_bytes(b"x")
    result = ListingExtractor(client=FakeClient(OFFER)).extract(make_post(photos=("a.heic",)), tmp_path)
    assert any("unsupported" in r for r in result.listing.needs_review_reasons)


@pytest.mark.parametrize("kind", ["reply", "taken", "request", "other"])
def test_non_offers_have_no_listing(kind):
    result = ListingExtractor(client=FakeClient({"post_type": kind, "confidence": 0.8})).extract(make_post())
    assert result.post_type == kind and result.listing is None


def test_offer_without_title_raises():
    bad = {"post_type": "offer", "category": "desk", "description": "x", "confidence": 0.5}
    with pytest.raises(ExtractionError):
        ListingExtractor(client=FakeClient(bad)).extract(make_post())


def test_no_tool_call_raises():
    client = SimpleNamespace(messages=SimpleNamespace(
        create=lambda **kw: SimpleNamespace(content=[SimpleNamespace(type="text", text="hi")])))
    with pytest.raises(ExtractionError):
        ListingExtractor(client=client).extract(make_post())


def test_extract_all_skips_failures():
    bad = {"post_type": "offer", "confidence": 0.5}
    assert ListingExtractor(client=FakeClient(bad)).extract_all([make_post()]) == []


def test_taken_flags_the_same_senders_latest_offer():
    pairs = [
        (make_post(sender="Mei Lin", hour=9), make_extraction("offer", "post-1", "Desk")),
        (make_post(sender="Priya N", hour=11), make_extraction("offer", "post-2", "Sofa")),
        (make_post(sender="Mei Lin", hour=14), make_extraction("taken", "post-3")),
    ]
    flag_taken(pairs)
    assert any("taken" in r for r in pairs[0][1].listing.needs_review_reasons)
    assert pairs[1][1].listing.needs_review_reasons == []


def test_taken_falls_back_to_latest_offer_from_anyone():
    pairs = [
        (make_post(sender="Mei Lin", hour=9), make_extraction("offer", "post-1")),
        (make_post(sender="Priya N", hour=11), make_extraction("offer", "post-2")),
        (make_post(sender="Jordan Tan", hour=14), make_extraction("taken", "post-3")),
    ]
    flag_taken(pairs)
    assert pairs[0][1].listing.needs_review_reasons == []
    assert any("taken" in r for r in pairs[1][1].listing.needs_review_reasons)


def test_taken_with_no_earlier_offer_does_nothing():
    pairs = [(make_post(hour=9), make_extraction("taken", "post-1"))]
    flag_taken(pairs)  # should not crash


def test_same_taken_note_is_not_added_twice():
    pairs = [
        (make_post(hour=9), make_extraction("offer", "post-1")),
        (make_post(hour=14), make_extraction("taken", "post-2")),
    ]
    flag_taken(pairs)
    flag_taken(pairs)
    assert len(pairs[0][1].listing.needs_review_reasons) == 1


def test_extract_all_flags_the_desk_in_the_fixture_chat(tmp_path):
    # the fixture has 4 posts: desk offer, reply, sofa offer, then "Desk taken" from the same sender as the desk
    sofa = dict(OFFER, title="Grey 3-seater sofa", category="sofa")
    client = SequenceClient([OFFER, {"post_type": "reply", "confidence": 0.8}, sofa,
                             {"post_type": "taken", "confidence": 0.9}])
    results = ListingExtractor(client=client).extract_all(load_posts(str(FIXTURES / "android_chat.txt")), tmp_path)
    desk, sofa_result = results[0].listing, results[2].listing
    assert any("taken" in r for r in desk.needs_review_reasons)
    assert not any("taken" in r for r in sofa_result.needs_review_reasons)


def test_run_extraction_writes_json(tmp_path):
    out = tmp_path / "out" / "listings.json"
    extractor = ListingExtractor(client=FakeClient(OFFER))
    listings = run_extraction(str(FIXTURES / "android_chat.txt"), str(tmp_path), str(out), extractor)
    data = json.loads(out.read_text())
    assert len(listings) == len(data) > 0
    assert data[0]["category"] == "desk"
