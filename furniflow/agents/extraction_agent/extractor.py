"""Extraction agent: turns grouped chat posts into structured Listings via Claude."""
from __future__ import annotations

import base64
import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from ..ingestion_agent import Post, load_posts
from .prompts import SYSTEM_PROMPT
from .redact import redact_pii
from .schema import SAVE_LISTING_TOOL, Listing

log = logging.getLogger(__name__)

MAX_PHOTOS = 4
MAX_PHOTO_BYTES = 5 * 1024 * 1024
MEDIA_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
DEFAULT_MODEL = "claude-sonnet-5-5"


class ExtractionError(RuntimeError):
    """Raised when the model's answer can't be turned into a valid result."""


@dataclass
class Extraction:
    """Result for one post. listing is set only when post_type is 'offer'."""

    post_id: str
    post_type: str
    listing: Listing | None = None


def make_post_id(post: Post) -> str:
    """Stable id from the post's start time (contains no personal data)."""
    return f"post-{post.start:%Y%m%d-%H%M%S}"


class ListingExtractor:
    """Calls Claude (text + vision) to extract one listing per post."""

    def __init__(self, client: Any | None = None, model: str | None = None, max_tokens: int = 1024):
        if client is None:
            import anthropic  # imported lazily so tests and docs work without a key

            client = anthropic.Anthropic()
        self.client = client
        self.model = model or os.getenv("CLAUDE_MODEL", DEFAULT_MODEL)
        self.max_tokens = max_tokens

    def _image_blocks(self, post: Post, media_dir: Path | None) -> tuple[list[dict], list[str], list[str]]:
        """Return (image blocks, photo names actually sent, problems found)."""
        blocks: list[dict] = []
        used: list[str] = []
        problems: list[str] = []
        for name in post.photos[:MAX_PHOTOS]:
            path = (media_dir / name) if media_dir else None
            media_type = MEDIA_TYPES.get(Path(name).suffix.lower())
            if media_type is None:
                problems.append(f"unsupported photo format: {Path(name).suffix}")
            elif path is None or not path.is_file():
                problems.append(f"photo file not found: {name}")
            elif path.stat().st_size > MAX_PHOTO_BYTES:
                problems.append(f"photo too large: {name}")
            else:
                data = base64.standard_b64encode(path.read_bytes()).decode("ascii")
                blocks.append({"type": "image",
                               "source": {"type": "base64", "media_type": media_type, "data": data}})
                used.append(name)
        if len(post.photos) > MAX_PHOTOS:
            problems.append(f"only first {MAX_PHOTOS} of {len(post.photos)} photos analysed")
        return blocks, used, problems

    def extract(self, post: Post, media_dir: str | Path | None = None) -> Extraction:
        """Extract a listing (or classify the post) with one Claude call."""
        media = Path(media_dir) if media_dir else None
        images, used, problems = self._image_blocks(post, media)
        text = redact_pii(post.text, names=(post.sender,)) or "(no text, photos only)"
        content = [*images, {"type": "text", "text": f"Post text:\n{text}"}]
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=SYSTEM_PROMPT,
            tools=[SAVE_LISTING_TOOL],
            tool_choice={"type": "tool", "name": SAVE_LISTING_TOOL["name"]},
            messages=[{"role": "user", "content": content}],
        )
        data = next((b.input for b in response.content if getattr(b, "type", "") == "tool_use"), None)
        if not isinstance(data, dict):
            raise ExtractionError("model did not call save_listing")
        post_id, post_type = make_post_id(post), data.get("post_type", "other")
        if post_type != "offer":
            return Extraction(post_id, post_type)
        try:
            listing = Listing(
                post_id=post_id,
                title=redact_pii(data["title"], (post.sender,)),
                category=data["category"],
                condition=data.get("condition", "unknown"),
                description=redact_pii(data["description"], (post.sender,)),
                pickup_area=data.get("pickup_area"),
                dimensions=data.get("dimensions"),
                photos=used,
                confidence=data.get("confidence", 0.0),
                needs_review_reasons=[*data.get("needs_review_reasons", []), *problems],
            )
        except (KeyError, ValidationError) as exc:
            raise ExtractionError(f"incomplete listing from model: {exc}") from exc
        if not used:
            listing.needs_review_reasons.append("no usable photos")
        return Extraction(post_id, post_type, listing)

    def extract_all(self, posts: list[Post], media_dir: str | Path | None = None) -> list[Extraction]:
        """Extract every post, logging and skipping posts that fail."""
        results = []
        for post in posts:
            try:
                results.append(self.extract(post, media_dir))
            except ExtractionError as exc:
                log.warning("skipping post at %s: %s", post.start, exc)
        return results


def run_extraction(chat_path: str, media_dir: str | None, out_path: str,
                   extractor: ListingExtractor | None = None, dayfirst: bool = True) -> list[Listing]:
    """Parse a chat export, extract listings and write them to a JSON file."""
    extractor = extractor or ListingExtractor()
    results = extractor.extract_all(load_posts(chat_path, dayfirst=dayfirst), media_dir)
    listings = [r.listing for r in results if r.listing]
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps([l.model_dump() for l in listings], indent=2), encoding="utf-8")
    return listings
