"""Structured listing schema and the Claude tool definition that produces it."""
from __future__ import annotations

from pydantic import BaseModel, Field

CATEGORIES = ["sofa", "chair", "table", "desk", "bed", "mattress", "wardrobe", "shelf",
              "storage", "appliance", "lighting", "decor", "outdoor", "other"]
CONDITIONS = ["new", "like_new", "good", "fair", "worn", "unknown"]
POST_TYPES = ["offer", "reply", "taken", "request", "other"]


class Listing(BaseModel):
    """A draft marketplace listing for one furniture item."""

    post_id: str
    title: str
    category: str
    condition: str = "unknown"
    description: str
    pickup_area: str | None = None
    dimensions: str | None = None
    photos: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    needs_review_reasons: list[str] = Field(default_factory=list)


SAVE_LISTING_TOOL = {
    "name": "save_listing",
    "description": "Record what this chat post is, and, if it offers an item, the draft listing.",
    "input_schema": {
        "type": "object",
        "properties": {
            "post_type": {"type": "string", "enum": POST_TYPES,
                          "description": "offer = someone giving away an item; reply = question/interest; "
                                         "taken = item is gone; request = someone wants an item; other."},
            "title": {"type": "string", "description": "Plain listing title, max 70 characters, no emojis."},
            "category": {"type": "string", "enum": CATEGORIES},
            "condition": {"type": "string", "enum": CONDITIONS},
            "description": {"type": "string", "description": "2-4 plain sentences. Only facts from the post or photos."},
            "pickup_area": {"type": "string", "description": "Suburb or neighbourhood only, no street or unit."},
            "dimensions": {"type": "string", "description": "Only if stated in the post."},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "needs_review_reasons": {"type": "array", "items": {"type": "string"},
                                     "description": "Why a human should check this draft."},
        },
        "required": ["post_type", "confidence"],
    },
}
