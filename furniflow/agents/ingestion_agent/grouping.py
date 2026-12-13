"""Group consecutive messages from one sender into furniture posts."""
from __future__ import annotations

from datetime import timedelta

from .models import Message, Post


def group_posts(messages: list[Message], max_gap_minutes: int = 10) -> list[Post]:
    """Group messages into Posts.

    A new post starts when the sender changes or more than max_gap_minutes
    pass since the sender's previous message. Posts with no photos and no
    text are dropped.
    """
    gap = timedelta(minutes=max_gap_minutes)
    posts: list[Post] = []
    current: Post | None = None
    for msg in sorted(messages, key=lambda m: m.timestamp):
        if current and msg.sender == current.sender and msg.timestamp - current.end <= gap:
            current.end = msg.timestamp
            current.messages.append(msg)
            current.photos.extend(msg.attachments)
            if msg.text:
                current.text = f"{current.text}\n{msg.text}".strip()
        else:
            current = Post(msg.sender, msg.timestamp, msg.timestamp, msg.text,
                           list(msg.attachments), [msg])
            posts.append(current)
    return [p for p in posts if p.text or p.photos]
