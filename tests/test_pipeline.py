"""Runs the whole pipeline from a chat file to an export folder, using a fake Claude client."""
import json
from pathlib import Path

from furniflow.agents.extraction_agent import ListingExtractor
from furniflow.agents.review_agent import ReviewStore
from furniflow.pipeline import export_ready, prepare_review

from .test_extraction_agent import OFFER, FakeClient

FIXTURES = Path(__file__).parent / "fixtures"
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489")


def test_chat_to_export(tmp_path):
    media = tmp_path / "media"
    media.mkdir()
    for name in ("IMG-20261212-WA0001.jpg", "IMG-20261212-WA0002.jpg", "IMG-20261212-WA0003.jpg"):
        (media / name).write_bytes(PNG)
    extractor = ListingExtractor(client=FakeClient(OFFER))

    found, added = prepare_review(str(FIXTURES / "android_chat.txt"), str(media), str(tmp_path), extractor)
    assert found == added > 0
    assert prepare_review(str(FIXTURES / "android_chat.txt"), str(media), str(tmp_path), extractor)[1] == 0

    store = ReviewStore(tmp_path / "review.json")
    assert export_ready(str(tmp_path), media_dir=str(media)).exported == []  # nothing approved yet
    first = store.all()[0]
    store.set_status(first.listing.post_id, "approved")
    report = export_ready(str(tmp_path), media_dir=str(media))
    assert len(report.exported) == 1
    assert (tmp_path / "export" / "INDEX.md").is_file()
    assert json.loads((report.exported[0].folder / "listing.json").read_text())["category"] == "desk"
