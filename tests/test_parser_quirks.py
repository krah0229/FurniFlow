"""Tests for things real WhatsApp exports contain: stickers, videos, deleted messages and other formats."""
import pytest

from furniflow.__main__ import main
from furniflow.agents.ingestion_agent import ChatFormatError, parse_chat_file, parse_chat_text

ANDROID = """12/12/2026, 9:15 am - Mei: Free desk
12/12/2026, 9:16 am - Mei: IMG-20261212-WA0001.jpg (file attached)
12/12/2026, 9:17 am - Mei: STK-20261212-WA0002.webp (file attached)
12/12/2026, 9:18 am - Mei: VID-20261212-WA0003.mp4 (file attached)
12/12/2026, 9:19 am - Mei: PTT-20261212-WA0004.opus (file attached)
"""


def test_android_keeps_photos_but_not_stickers_videos_or_voice_notes():
    msgs = parse_chat_text(ANDROID)
    # the sticker, video and voice note messages are left with nothing in them, so they are dropped
    assert [m.text for m in msgs] == ["Free desk", ""]
    assert [m.attachments for m in msgs] == [(), ("IMG-20261212-WA0001.jpg",)]


def test_ios_stickers_and_videos_are_not_photos():
    raw = ("[13/12/2026, 10:10:30] Alex: <attached: 00000012-PHOTO-2026-12-13-10-10-41.jpg>\n"
           "[13/12/2026, 10:10:50] Alex: <attached: 00000013-STICKER-2026-12-13-10-10-50.webp>\n"
           "[13/12/2026, 10:11:00] Alex: <attached: 00000014-VIDEO-2026-12-13-10-11-00.mp4>\n")
    msgs = parse_chat_text(raw)
    assert len(msgs) == 1
    assert msgs[0].attachments == ("00000012-PHOTO-2026-12-13-10-10-41.jpg",)


@pytest.mark.parametrize("text", ["This message was deleted", "This message was deleted.", "You deleted this message"])
def test_deleted_messages_are_skipped(text):
    assert parse_chat_text(f"12/12/2026, 9:15 am - Mei: {text}") == []


def test_edited_marker_is_removed():
    msgs = parse_chat_text("12/12/2026, 9:15 am - Mei: Free desk <This message was edited>")
    assert msgs[0].text == "Free desk"


def test_unreadable_date_format_gives_a_clear_error(tmp_path):
    chat = tmp_path / "chat.txt"
    chat.write_text("12.12.2026, 09:15 - Mei: hi\n", encoding="utf-8")
    with pytest.raises(ChatFormatError) as exc:
        parse_chat_file(chat)
    assert "Couldn't read any messages" in str(exc.value)


def test_empty_file_is_not_an_error(tmp_path):
    chat = tmp_path / "chat.txt"
    chat.write_text("", encoding="utf-8")
    assert parse_chat_file(chat) == []


def test_prepare_shows_the_format_error_without_a_traceback(tmp_path, monkeypatch):
    chat = tmp_path / "chat.txt"
    chat.write_text("2026-12-12, 9:15 am - Mei: hi\n", encoding="utf-8")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)  # don't load a real .env
    with pytest.raises(SystemExit) as exc:
        main(["--data-dir", str(tmp_path), "prepare", str(chat)])
    assert "Couldn't read any messages" in str(exc.value)
