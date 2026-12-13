"""Data models produced by the ingestion agent."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Message:
    """One chat message with any attached photo filenames."""

    timestamp: datetime
    sender: str
    text: str
    attachments: tuple[str, ...] = ()


@dataclass
class Post:
    """A burst of messages from one sender, treated as one furniture post."""

    sender: str
    start: datetime
    end: datetime
    text: str
    photos: list[str] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)
