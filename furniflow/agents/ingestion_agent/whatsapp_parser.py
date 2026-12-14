"""Read a WhatsApp "Export chat" text file (Android or iPhone) into a list of messages."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from .models import Message


class ChatFormatError(ValueError):
    """Raised when a chat file has text in it but no messages could be read from it."""


# The two export formats look like this:
#   Android: 12/12/2026, 2:05 pm - Sender: text
#   iPhone:  [12/12/2026, 14:05:33] Sender: text
_ANDROID = re.compile(r"^(\d{1,2}/\d{1,2}/\d{2,4}), (\d{1,2}:\d{2}(?::\d{2})?(?: ?[AaPp][Mm])?) - (.*)$")
_IOS = re.compile(r"^\[(\d{1,2}/\d{1,2}/\d{2,4}), (\d{1,2}:\d{2}(?::\d{2})?(?: ?[AaPp][Mm])?)\] (.*)$")

# How an attachment shows up in the text: "IMG.jpg (file attached)" on Android, "<attached: IMG.jpg>" on iPhone.
_ANDROID_ATTACH = re.compile(r"([\w\-. ]+\.\w+) \(file attached\)")
_IOS_ATTACH = re.compile(r"<attached: ([^>]+)>")
_OMITTED = re.compile(r"<Media omitted>|image omitted", re.I)

# Only these file types count as photos. Videos, voice notes and documents are dropped.
_PHOTO_TYPES = (".jpg", ".jpeg", ".png", ".webp", ".heic")
# Stickers are .webp files too (STK-... on Android, ...-STICKER-... on iPhone), so the name has to be checked.
_STICKER = re.compile(r"STK-|STICKER", re.I)

# Things WhatsApp leaves in the text that aren't real content.
_DELETED = re.compile(r"^(?:you deleted this message|this message was deleted)\.?$", re.I)
_EDITED = re.compile(r"\s*<This message was edited>", re.I)

# iPhone exports put the encryption notice under the group's name, so it looks like a normal message.
_SYSTEM_TEXT = re.compile(r"^Messages and calls are end-to-end encrypted", re.I)

# Hidden characters WhatsApp adds: direction marks (U+200E, U+200F, U+202A, U+202C) and the byte order mark (U+FEFF).
_INVISIBLE = "\u200e\u200f\u202a\u202c\ufeff"


def _clean(line: str) -> str:
    """Remove the hidden characters and swap odd spaces (U+202F, U+00A0) for normal ones."""
    for ch in _INVISIBLE:
        line = line.replace(ch, "")
    return line.replace("\u202f", " ").replace("\u00a0", " ").rstrip("\r\n")


def _parse_timestamp(date_s: str, time_s: str, dayfirst: bool) -> datetime:
    """Turn the date and time text from a chat line into a datetime."""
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
    """Split "Sender: text" into its two parts. Returns None for system messages, which have no sender."""
    if ": " not in rest:
        return None
    sender, text = rest.split(": ", 1)
    return sender.strip(), text


def _is_photo(name: str) -> bool:
    """True for photo files. Stickers and other file types don't count."""
    return name.lower().endswith(_PHOTO_TYPES) and not _STICKER.search(name)


def _extract_attachments(text: str) -> tuple[str, tuple[str, ...]]:
    """Take the attachment file names out of the text. Returns (text left over, photo file names).

    Videos, voice notes, stickers and documents are removed from the text but not kept as photos.
    """
    files = [f.strip() for f in _ANDROID_ATTACH.findall(text) + _IOS_ATTACH.findall(text)]
    for pattern in (_ANDROID_ATTACH, _IOS_ATTACH, _OMITTED, _EDITED):
        text = pattern.sub("", text)
    return text.strip(), tuple(f for f in files if _is_photo(f))


def parse_chat_text(raw: str, dayfirst: bool = True) -> list[Message]:
    """Parse the text of an exported chat into messages, oldest first.

    System messages (people joining, the encryption notice, subject changes) are skipped.
    A line that doesn't start with a timestamp is the next line of the previous message.
    Use dayfirst=False for US-style MM/DD/YYYY dates.
    """
    entries: list[list | None] = []  # each entry is [timestamp, sender, lines]; None marks a system message
    for raw_line in raw.splitlines():
        line = _clean(raw_line)
        match = _ANDROID.match(line) or _IOS.match(line)
        if match:
            date_s, time_s, rest = match.groups()
            split = _split_sender(rest)
            if split is None:
                entries.append(None)  # system message, so any lines that follow it are ignored too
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
        if _DELETED.match(text):
            continue
        if text or attachments:
            messages.append(Message(timestamp, sender, text, attachments))
    return messages


def parse_chat_file(path: str | Path, dayfirst: bool = True) -> list[Message]:
    """Read an exported chat .txt file and parse it.

    Raises ChatFormatError if the file has text in it but no message could be read.
    """
    raw = Path(path).read_text(encoding="utf-8-sig")
    messages = parse_chat_text(raw, dayfirst=dayfirst)
    if raw.strip() and not messages:
        raise ChatFormatError(
            f"Couldn't read any messages from {path}. Is it a WhatsApp 'Export chat' .txt file? "
            "Lines should start like '12/12/2026, 9:15 am - Name: text'. "
            "Other date styles (like 12.12.2026 or 2026-12-12) aren't supported yet.")
    return messages
