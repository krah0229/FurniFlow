"""Saves the draft listings and their review status in one JSON file."""
from __future__ import annotations

import json
import math
import os
import tempfile
from pathlib import Path

from pydantic import BaseModel

from ..extraction_agent.schema import CATEGORIES, CONDITIONS, Listing

STATUSES = ("pending", "approved", "rejected")
EDITABLE = ("title", "category", "condition", "price", "description", "pickup_area", "dimensions")
OPTIONAL = ("pickup_area", "dimensions")  # these two can be left blank
MAX_TITLE = 70


def _parse_price(text: str) -> float | None:
    """Turn what was typed in the price box into a number. Blank or 0 means free, which is stored as None."""
    cleaned = text.replace("$", "").replace(",", "").strip()
    if not cleaned:
        return None
    try:
        price = float(cleaned)
    except ValueError:
        raise ValueError("Price must be a number like 15 or 15.50. Leave it blank if it's free.") from None
    if not math.isfinite(price) or price < 0:
        raise ValueError("Price must be a number like 15 or 15.50. Leave it blank if it's free.")
    return round(price, 2) or None


class ReviewItem(BaseModel):
    """A listing plus where it is in the review (pending, approved or rejected)."""

    listing: Listing
    status: str = "pending"
    edited: bool = False


class ReviewStore:
    """Reads and writes the review items in one JSON file. Fine for one person and a small number of items."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def _read(self) -> list[ReviewItem]:
        if not self.path.is_file():
            return []
        return [ReviewItem.model_validate(d) for d in json.loads(self.path.read_text(encoding="utf-8"))]

    def _write(self, items: list[ReviewItem]) -> None:
        # Write to a temp file first and then swap it in, so a crash can't leave a half-written file.
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump([i.model_dump() for i in items], f, indent=2)
        os.replace(tmp, self.path)

    def import_listings(self, listings_path: str | Path) -> int:
        """Add listings from the extraction agent's JSON file. Returns how many were new.

        Ids that are already in the store are skipped, so your edits and approvals are kept.
        """
        items = self._read()
        known = {i.listing.post_id for i in items}
        new = [ReviewItem(listing=Listing.model_validate(d))
               for d in json.loads(Path(listings_path).read_text(encoding="utf-8"))
               if d["post_id"] not in known]
        self._write(items + new)
        return len(new)

    def all(self, status: str | None = None) -> list[ReviewItem]:
        """Every item, or only the ones with the given status."""
        items = self._read()
        return [i for i in items if status is None or i.status == status]

    def get(self, post_id: str) -> ReviewItem | None:
        """The item with this id, or None."""
        return next((i for i in self._read() if i.listing.post_id == post_id), None)

    def counts(self) -> dict[str, int]:
        """How many items there are in each status."""
        items = self._read()
        return {s: sum(i.status == s for i in items) for s in STATUSES}

    def _save_item(self, item: ReviewItem) -> None:
        items = self._read()
        for n, existing in enumerate(items):
            if existing.listing.post_id == item.listing.post_id:
                items[n] = item
                self._write(items)
                return
        raise KeyError(item.listing.post_id)

    def update(self, post_id: str, fields: dict[str, str]) -> ReviewItem:
        """Apply edits from the review form. Raises ValueError with a readable message if something is wrong."""
        item = self.get(post_id)
        if item is None:
            raise KeyError(post_id)
        data = item.listing.model_dump()
        for name in EDITABLE:
            if name not in fields:
                continue
            value = fields[name].strip()
            if name == "price":
                data[name] = _parse_price(value)
            elif name in OPTIONAL:
                data[name] = value or None
            elif not value:
                raise ValueError(f"{name.replace('_', ' ').capitalize()} can't be empty.")
            else:
                data[name] = value
        if len(data["title"]) > MAX_TITLE:
            raise ValueError(f"Title must be {MAX_TITLE} characters or fewer.")
        if data["category"] not in CATEGORIES:
            raise ValueError("Pick a category from the list.")
        if data["condition"] not in CONDITIONS:
            raise ValueError("Pick a condition from the list.")
        new_listing = Listing.model_validate(data)
        item.edited = item.edited or new_listing != item.listing
        item.listing = new_listing
        self._save_item(item)
        return item

    def set_status(self, post_id: str, status: str) -> ReviewItem:
        """Move an item to pending, approved or rejected. A listing needs at least one photo to be approved."""
        if status not in STATUSES:
            raise ValueError(f"Unknown status: {status}")
        item = self.get(post_id)
        if item is None:
            raise KeyError(post_id)
        if status == "approved" and not item.listing.photos:
            raise ValueError("Can't approve a listing with no photos.")
        item.status = status
        self._save_item(item)
        return item
