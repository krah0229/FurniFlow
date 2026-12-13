"""Small data classes used by the ingestion agent."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Message:
    """One chat message. attachments holds the photo file names."""

    timestamp: datetime
    sender: str
    text: str
    attachments: tuple[str, ...] = ()


@dataclass
class Post:
    """Messages from one person sent close together. We treat them as one furniture post."""

    sender: str
    start: datetime
    end: datetime
    text: str
    photos: list[str] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)
