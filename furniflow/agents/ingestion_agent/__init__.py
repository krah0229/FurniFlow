"""Ingestion agent: reads a WhatsApp chat export and groups it into posts."""
from .grouping import group_posts
from .models import Message, Post
from .whatsapp_parser import ChatFormatError, parse_chat_file, parse_chat_text


def load_posts(path: str, dayfirst: bool = True, max_gap_minutes: int = 10) -> list[Post]:
    """Read an exported chat file and return it as a list of posts."""
    return group_posts(parse_chat_file(path, dayfirst=dayfirst), max_gap_minutes)


__all__ = ["ChatFormatError", "Message", "Post", "group_posts", "load_posts", "parse_chat_file",
           "parse_chat_text"]
