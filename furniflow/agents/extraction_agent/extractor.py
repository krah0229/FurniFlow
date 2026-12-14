"""Extraction agent: sends each post to Claude and gets back a draft listing."""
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

MAX_PHOTOS = 4  # photos sent per post, to keep each call small
MAX_PHOTO_BYTES = 5 * 1024 * 1024
MEDIA_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
DEFAULT_MODEL = "claude-sonnet-5-5"


class ExtractionError(RuntimeError):
    """Raised when Claude's answer can't be turned into a usable result."""


@dataclass
class Extraction:
    """The result for one post. listing is only filled in when post_type is 'offer'."""

    post_id: str
    post_type: str
    listing: Listing | None = None


def make_post_id(post: Post) -> str:
    """Make an id from the post's start time, e.g. post-20261212-091500. It has no personal data in it."""
    return f"post-{post.start:%Y%m%d-%H%M%S}"


class ListingExtractor:
    """Calls Claude (text and photos) to get one listing per post."""

    def __init__(self, client: Any | None = None, model: str | None = None, max_tokens: int = 1024):
        if client is None:
            import anthropic  # imported here so the tests and docs work without an API key

            client = anthropic.Anthropic()
        self.client = client
        self.model = model or os.getenv("CLAUDE_MODEL", DEFAULT_MODEL)
        self.max_tokens = max_tokens

    def _image_blocks(self, post: Post, media_dir: Path | None) -> tuple[list[dict], list[str], list[str]]:
        """Load the post's photos. Returns (image blocks to send, photo names sent, problems found)."""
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
            problems.append(f"only the first {MAX_PHOTOS} of {len(post.photos)} photos were checked")
        return blocks, used, problems

    def extract(self, post: Post, media_dir: str | Path | None = None) -> Extraction:
        """Send one post to Claude. Returns what kind of post it is and, for an offer, a draft listing."""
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
            raise ExtractionError("the model did not call save_listing")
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
                price=data.get("price") or None,  # a missing price or 0 both mean free
                photos=used,
                confidence=data.get("confidence", 0.0),
                needs_review_reasons=[*data.get("needs_review_reasons", []), *problems],
            )
        except (KeyError, ValidationError) as exc:
            raise ExtractionError(f"the listing from the model was incomplete: {exc}") from exc
        if not used:
            listing.needs_review_reasons.append("no usable photos")
        return Extraction(post_id, post_type, listing)

    def extract_all(self, posts: list[Post], media_dir: str | Path | None = None) -> list[Extraction]:
        """Run every post through Claude. Posts that fail are logged and skipped."""
        pairs: list[tuple[Post, Extraction]] = []
        for post in posts:
            try:
                pairs.append((post, self.extract(post, media_dir)))
            except ExtractionError as exc:
                log.warning("skipping post at %s: %s", post.start, exc)
        flag_taken(pairs)
        return [result for _, result in pairs]


def flag_taken(pairs: list[tuple[Post, Extraction]]) -> None:
    """Add a note to the listing that a "taken" message is probably about.

    The chat export doesn't say which message a reply belongs to, so this is a guess:
    the same sender's latest earlier offer, or if they have none, the latest earlier offer from anyone.
    It only adds a note for the person reviewing. It never removes a listing.
    """
    for index, (post, result) in enumerate(pairs):
        if result.post_type != "taken":
            continue
        earlier = [(p, r) for p, r in pairs[:index] if r.listing is not None]
        candidates = [pair for pair in earlier if pair[0].sender == post.sender] or earlier
        if not candidates:
            continue
        offer = candidates[-1][1]
        note = f"a message on {post.start:%d %b at %H:%M} says an item was taken, check this one is still available"
        if note not in offer.listing.needs_review_reasons:
            offer.listing.needs_review_reasons.append(note)


def run_extraction(chat_path: str, media_dir: str | None, out_path: str,
                   extractor: ListingExtractor | None = None, dayfirst: bool = True) -> list[Listing]:
    """Read a chat export, make draft listings and save them to a JSON file."""
    posts = load_posts(chat_path, dayfirst=dayfirst)  # read the chat first, so a bad file fails before any API setup
    extractor = extractor or ListingExtractor()
    results = extractor.extract_all(posts, media_dir)
    listings = [r.listing for r in results if r.listing]
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps([l.model_dump() for l in listings], indent=2), encoding="utf-8")
    return listings
