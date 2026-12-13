"""Tests for the ingestion agent (reading the chat file and grouping it into posts)."""
from datetime import datetime
from pathlib import Path

from furniflow.agents.ingestion_agent import group_posts, load_posts, parse_chat_file, parse_chat_text

FIXTURES = Path(__file__).parent / "fixtures"


def test_android_skips_system_messages_and_joins_multiline():
    msgs = parse_chat_file(FIXTURES / "android_chat.txt")
    assert all("encrypted" not in m.text and "created group" not in m.text for m in msgs)
    desk = msgs[0]
    assert desk.sender == "Mei Lin"
    assert desk.text.endswith("Pickup Tampines, weekends only")
    assert "\n" in desk.text


def test_android_attachments_and_timestamps():
    msgs = parse_chat_file(FIXTURES / "android_chat.txt")
    photos = [a for m in msgs for a in m.attachments]
    assert photos == ["IMG-20261212-WA0001.jpg", "IMG-20261212-WA0002.jpg", "IMG-20261212-WA0003.jpg"]
    assert msgs[0].timestamp == datetime(2026, 12, 12, 9, 15)
    assert msgs[-1].timestamp == datetime(2026, 12, 12, 14, 20)  # 2:20 pm


def test_media_omitted_is_dropped():
    msgs = parse_chat_file(FIXTURES / "android_chat.txt")
    assert not any(m.sender == "Jordan Tan" and not m.text for m in msgs)


def test_ios_format_with_invisible_marks():
    msgs = parse_chat_file(FIXTURES / "ios_chat.txt")
    assert msgs[0].sender == "Alex Wong"
    assert msgs[1].attachments == ("00000012-PHOTO-2026-12-13-10-10-41.jpg",)
    assert msgs[-1].timestamp == datetime(2026, 12, 13, 13, 45, 10)


def test_dayfirst_flag():
    raw = "03/04/2026, 9:00 - Sam: hello"
    assert parse_chat_text(raw, dayfirst=True)[0].timestamp.month == 4
    assert parse_chat_text(raw, dayfirst=False)[0].timestamp.month == 3


def test_two_digit_year_and_pm():
    raw = "1/2/26, 11:05 PM - Sam: hello"
    assert parse_chat_text(raw)[0].timestamp == datetime(2026, 2, 1, 23, 5)


def test_narrow_no_break_space_before_pm():
    # newer Android exports put U+202F between the time and "pm"
    raw = "1/2/26, 11:05\u202fPM - Sam: hello"
    assert parse_chat_text(raw)[0].timestamp == datetime(2026, 2, 1, 23, 5)


def test_grouping_by_sender_and_gap():
    posts = load_posts(str(FIXTURES / "android_chat.txt"))
    desk, reply, sofa, taken = posts[0], posts[1], posts[2], posts[-1]
    assert desk.sender == "Mei Lin" and len(desk.photos) == 2 and len(desk.messages) == 3
    assert reply.sender == "Jordan Tan"
    assert sofa.sender == "Priya N" and len(sofa.photos) == 1
    assert taken.text == "Desk taken, thanks all!"  # more than 10 minutes later, so a new post


def test_grouping_gap_is_configurable():
    msgs = parse_chat_text("1/1/2026, 9:00 - A: one\n1/1/2026, 9:20 - A: two")
    assert len(group_posts(msgs, max_gap_minutes=10)) == 2
    assert len(group_posts(msgs, max_gap_minutes=30)) == 1
