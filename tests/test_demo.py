"""Tests for demo mode (the invented chat, the placeholder pictures and the pre-written answers)."""
import json

import pytest

from furniflow.__main__ import main
from furniflow.agents.review_agent import ReviewStore
from furniflow.demo import MARKER, prepare_demo
from furniflow.pipeline import export_ready

PNG_SIGNATURE = bytes([0x89]) + b"PNG\r\n" + bytes([0x1A]) + b"\n"


def listings_by_category(demo_dir):
    return {i.listing.category: i.listing for i in ReviewStore(demo_dir / "review.json").all()}


def test_demo_makes_four_listings(tmp_path):
    demo = tmp_path / "demo"
    assert prepare_demo(demo) == (4, 4)
    assert set(listings_by_category(demo)) == {"desk", "sofa", "shelf", "chair"}


def test_demo_pictures_are_real_png_files(tmp_path):
    prepare_demo(tmp_path / "demo")
    pictures = list((tmp_path / "demo" / "media").glob("*.png"))
    assert len(pictures) == 4
    for picture in pictures:
        data = picture.read_bytes()
        assert data.startswith(PNG_SIGNATURE) and len(data) > 1000


def test_demo_shows_the_review_warnings(tmp_path):
    demo = tmp_path / "demo"
    prepare_demo(demo)
    listings = listings_by_category(demo)
    assert any("taken" in r for r in listings["desk"].needs_review_reasons)  # Mei posted "Desk taken"
    assert any("price" in r for r in listings["shelf"].needs_review_reasons)
    assert "no usable photos" in listings["chair"].needs_review_reasons
    assert len(listings["desk"].photos) == 2
    assert len(listings["sofa"].photos) == 1  # the sticker next to it is not a photo


def test_demo_listings_have_no_phone_number(tmp_path):
    demo = tmp_path / "demo"
    prepare_demo(demo)
    assert "5555" not in (demo / "listings.json").read_text(encoding="utf-8")


def test_demo_stool_cannot_be_approved_without_photos(tmp_path):
    demo = tmp_path / "demo"
    prepare_demo(demo)
    store = ReviewStore(demo / "review.json")
    with pytest.raises(ValueError):
        store.set_status(listings_by_category(demo)["chair"].post_id, "approved")


def test_demo_can_be_exported(tmp_path):
    demo = tmp_path / "demo"
    prepare_demo(demo)
    store = ReviewStore(demo / "review.json")
    store.set_status(listings_by_category(demo)["desk"].post_id, "approved")
    report = export_ready(str(demo))
    assert len(report.exported) == 1 and report.exported[0].photos_copied == 2
    assert (report.exported[0].folder / "photos" / "01.png").is_file()


def test_demo_can_be_run_again(tmp_path):
    demo = tmp_path / "demo"
    prepare_demo(demo)
    ReviewStore(demo / "review.json").set_status(listings_by_category(demo)["desk"].post_id, "approved")
    assert prepare_demo(demo) == (4, 4)  # starts fresh, so the approval is gone
    assert ReviewStore(demo / "review.json").counts()["approved"] == 0


def test_demo_will_not_overwrite_a_folder_it_did_not_make(tmp_path):
    demo = tmp_path / "demo"
    demo.mkdir()
    (demo / "my-notes.txt").write_text("keep me", encoding="utf-8")
    with pytest.raises(FileExistsError):
        prepare_demo(demo)
    assert (demo / "my-notes.txt").read_text(encoding="utf-8") == "keep me"


def test_demo_command_prints_the_next_steps(tmp_path, capsys):
    main(["--data-dir", str(tmp_path), "demo"])
    out = capsys.readouterr().out
    assert "4 listing(s)" in out and "Claude is not called" in out
    assert "review" in out and "export" in out
    assert (tmp_path / "demo" / MARKER).is_file()


def test_demo_command_refuses_a_folder_that_is_not_demo_data(tmp_path):
    (tmp_path / "demo").mkdir()
    with pytest.raises(SystemExit) as exc:
        main(["--data-dir", str(tmp_path), "demo"])
    assert "won't touch it" in str(exc.value)


def test_review_says_when_it_is_demo_data(tmp_path, capsys, monkeypatch):
    main(["--data-dir", str(tmp_path), "demo"])
    capsys.readouterr()
    monkeypatch.setattr("uvicorn.run", lambda *args, **kwargs: None)  # don't start a real server
    main(["--data-dir", str(tmp_path / "demo"), "review"])
    assert "demo data" in capsys.readouterr().out


def test_demo_listing_file_is_valid_json(tmp_path):
    prepare_demo(tmp_path / "demo")
    data = json.loads((tmp_path / "demo" / "listings.json").read_text(encoding="utf-8"))
    assert [d["category"] for d in data] == ["desk", "sofa", "shelf", "chair"]
