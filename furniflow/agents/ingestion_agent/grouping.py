"""Group chat messages into posts (one post is usually one item)."""
from __future__ import annotations

from datetime import timedelta

from .models import Message, Post


def group_posts(messages: list[Message], max_gap_minutes: int = 10) -> list[Post]:
    """Group messages into posts.

    A new post starts when the sender changes, or when the same sender waits
    more than max_gap_minutes before their next message. Posts with no text
    and no photos are dropped.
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
