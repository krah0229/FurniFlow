"""The listing format, plus the tool definition that tells Claude how to fill it in."""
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
    price: float | None = Field(default=None, ge=0)  # None means free
    photos: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    needs_review_reasons: list[str] = Field(default_factory=list)


SAVE_LISTING_TOOL = {
    "name": "save_listing",
    "description": "Say what kind of post this is and, if someone is offering an item, save a draft listing for it.",
    "input_schema": {
        "type": "object",
        "properties": {
            "post_type": {"type": "string", "enum": POST_TYPES,
                          "description": "offer = someone is giving away an item; reply = a question or interest; "
                                         "taken = the item is gone; request = someone wants an item; other."},
            "title": {"type": "string", "description": "Plain listing title, 70 characters or fewer, no emojis."},
            "category": {"type": "string", "enum": CATEGORIES},
            "condition": {"type": "string", "enum": CONDITIONS},
            "description": {"type": "string",
                            "description": "2 to 4 plain sentences. Only facts from the post or the photos."},
            "pickup_area": {"type": "string", "description": "Suburb or neighbourhood only. No street or unit number."},
            "dimensions": {"type": "string", "description": "Only if the post states them."},
            "price": {"type": "number", "minimum": 0,
                      "description": "Only if the post states a price. Just the number, no currency symbol. "
                                     "Leave it out for free items."},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "needs_review_reasons": {"type": "array", "items": {"type": "string"},
                                     "description": "Reasons a person should double-check this draft."},
        },
        "required": ["post_type", "confidence"],
    },
}
