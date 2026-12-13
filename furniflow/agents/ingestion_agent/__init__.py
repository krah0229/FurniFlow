"""Ingestion agent: WhatsApp export -> grouped posts."""
from .grouping import group_posts
from .models import Message, Post
from .whatsapp_parser import parse_chat_file, parse_chat_text


def load_posts(path: str, dayfirst: bool = True, max_gap_minutes: int = 10) -> list[Post]:
    """Parse an exported chat file and return grouped posts."""
    return group_posts(parse_chat_file(path, dayfirst=dayfirst), max_gap_minutes)


__all__ = ["Message", "Post", "group_posts", "load_posts", "parse_chat_file", "parse_chat_text"]
