"""Tests for the extraction agent. A fake client stands in for the Claude API."""
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from furniflow.agents.extraction_agent import ExtractionError, ListingExtractor, redact_pii, run_extraction
from furniflow.agents.ingestion_agent import Post

FIXTURES = Path(__file__).parent / "fixtures"
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489")


class FakeClient:
    """Mimics client.messages.create and records what was sent."""

    def __init__(self, tool_input):
        self.tool_input = tool_input
        self.calls = []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        block = SimpleNamespace(type="tool_use", name="save_listing", input=self.tool_input)
        return SimpleNamespace(content=[block])


OFFER = {"post_type": "offer", "title": "Wooden study desk 120cm", "category": "desk", "condition": "good",
         "description": "Solid wood desk with a small scratch on top.", "pickup_area": "Tampines",
         "dimensions": "120cm wide", "confidence": 0.9}


def make_post(text="Free desk, call +65 5555 0101", photos=("a.jpg",), sender="Mei Lin"):
    t = datetime(2026, 12, 12, 9, 15)
    return Post(sender, t, t, text, list(photos), [])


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


def test_run_extraction_writes_json(tmp_path):
    out = tmp_path / "out" / "listings.json"
    extractor = ListingExtractor(client=FakeClient(OFFER))
    listings = run_extraction(str(FIXTURES / "android_chat.txt"), str(tmp_path), str(out), extractor)
    data = json.loads(out.read_text())
    assert len(listings) == len(data) > 0
    assert data[0]["category"] == "desk"
