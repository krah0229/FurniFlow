"""Parse WhatsApp 'Export chat' text files (Android and iOS) into Messages."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from .models import Message

# Android: 12/12/2026, 2:05 pm - Sender: text
_ANDROID = re.compile(r"^(\d{1,2}/\d{1,2}/\d{2,4}), (\d{1,2}:\d{2}(?::\d{2})?(?: ?[AaPp][Mm])?) - (.*)$")
# iOS: [12/12/2026, 14:05:33] Sender: text
_IOS = re.compile(r"^\[(\d{1,2}/\d{1,2}/\d{2,4}), (\d{1,2}:\d{2}(?::\d{2})?(?: ?[AaPp][Mm])?)\] (.*)$")

_ANDROID_ATTACH = re.compile(r"([\w\-. ]+\.(?:jpe?g|png|webp|heic)) \(file attached\)", re.I)
_IOS_ATTACH = re.compile(r"<attached: ([^>]+\.(?:jpe?g|png|webp|heic))>", re.I)
_OMITTED = re.compile(r"<Media omitted>|image omitted", re.I)

# iOS exports attribute the encryption notice to the group name, so it looks like a message.
_SYSTEM_TEXT = re.compile(r"^Messages and calls are end-to-end encrypted", re.I)

_INVISIBLE = "‎‏‪‬﻿"


def _clean(line: str) -> str:
    """Remove invisible direction marks and normalise odd spaces."""
    for ch in _INVISIBLE:
        line = line.replace(ch, "")
    return line.replace(" ", " ").replace(" ", " ").rstrip("\r\n")


def _parse_timestamp(date_s: str, time_s: str, dayfirst: bool) -> datetime:
    """Parse the date/time strings from a chat line."""
    d1, d2, year = date_s.split("/")
    day, month = (d1, d2) if dayfirst else (d2, d1)
    year_fmt = "%Y" if len(year) == 4 else "%y"
    time_s = time_s.strip().upper().replace(" ", "")
    has_ampm = time_s.endswith(("AM", "PM"))
    has_seconds = time_s.count(":") == 2
    time_fmt = ("%I:%M:%S%p" if has_seconds else "%I:%M%p") if has_ampm else (
        "%H:%M:%S" if has_seconds else "%H:%M"
    )
    return datetime.strptime(f"{day}/{month}/{year} {time_s}", f"%d/%m/{year_fmt} {time_fmt}")


def _split_sender(rest: str) -> tuple[str, str] | None:
    """Split 'Sender: text'. Return None for system messages (no sender)."""
    if ": " not in rest:
        return None
    sender, text = rest.split(": ", 1)
    return sender.strip(), text


def _extract_attachments(text: str) -> tuple[str, tuple[str, ...]]:
    """Pull photo filenames out of the text; return (remaining text, filenames)."""
    files = _ANDROID_ATTACH.findall(text) + _IOS_ATTACH.findall(text)
    text = _ANDROID_ATTACH.sub("", text)
    text = _IOS_ATTACH.sub("", text)
    text = _OMITTED.sub("", text)
    return text.strip(), tuple(f.strip() for f in files)


def parse_chat_text(raw: str, dayfirst: bool = True) -> list[Message]:
    """Parse the text of an exported chat into Messages, oldest first.

    System messages (joins, encryption notice, subject changes) are skipped.
    Lines that don't start with a timestamp continue the previous message.
    Set dayfirst=False for US-style MM/DD/YYYY exports.
    """
    entries: list[list] = []  # [timestamp, sender, text lines]
    for raw_line in raw.splitlines():
        line = _clean(raw_line)
        match = _ANDROID.match(line) or _IOS.match(line)
        if match:
            date_s, time_s, rest = match.groups()
            split = _split_sender(rest)
            if split is None:
                entries.append(None)  # system message: swallow its continuation lines
                continue
            sender, text = split
            if _SYSTEM_TEXT.match(text.strip()):
                entries.append(None)
                continue
            entries.append([_parse_timestamp(date_s, time_s, dayfirst), sender, [text]])
        elif entries and entries[-1] is not None:
            entries[-1][2].append(line)

    messages = []
    for entry in entries:
        if entry is None:
            continue
        timestamp, sender, lines = entry
        text, attachments = _extract_attachments("\n".join(lines))
        if text or attachments:
            messages.append(Message(timestamp, sender, text, attachments))
    return messages


def parse_chat_file(path: str | Path, dayfirst: bool = True) -> list[Message]:
    """Read an exported chat .txt file and parse it."""
    return parse_chat_text(Path(path).read_text(encoding="utf-8-sig"), dayfirst=dayfirst)
