"""Posting agent: turns approved listings into folders that are ready to upload from.

FurniFlow doesn't post anything itself. For each listing it makes a folder with numbered
photos and the text to paste for each marketplace, so a person can upload it in about a minute.
"""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from ..extraction_agent.redact import redact_pii
from ..extraction_agent.schema import Listing
from ..review_agent.store import ReviewStore

PLATFORMS = ("carousell", "facebook")
EXPORTED_FILE = ".exported.json"  # remembers which listings were already exported

# Suggested values for the marketplace condition field. These are my best guesses,
# so check them against the real upload form.
_FACEBOOK_CONDITION = {"new": "New", "like_new": "Used - Like New", "good": "Used - Good",
                       "fair": "Used - Fair", "worn": "Used - Fair", "unknown": "Used - Good"}
_CAROUSELL_CONDITION = {"new": "New"}  # anything else is shown as "Used"


@dataclass
class ExportedListing:
    """What was written for one listing."""

    post_id: str
    folder: Path
    photos_copied: int
    problems: list[str] = field(default_factory=list)


@dataclass
class ExportReport:
    """A summary of one export run."""

    exported: list[ExportedListing] = field(default_factory=list)
    skipped_already_exported: int = 0

    @property
    def problems(self) -> list[str]:
        """Every problem from this run, each starting with the listing's id."""
        return [f"{e.post_id}: {p}" for e in self.exported for p in e.problems]


def slugify(text: str, max_len: int = 40) -> str:
    """Make a title safe to use as a folder name: lowercase, with hyphens instead of spaces and symbols."""
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:max_len].strip("-")
    return slug or "item"


def folder_name(listing: Listing) -> str:
    """The title slug plus the date and time from the post id, so two folders never clash."""
    return f"{slugify(listing.title)}_{listing.post_id.removeprefix('post-')}"


def _price_text(price: float | None) -> str:
    return "Free (enter 0)" if not price else f"{price:g}"


def _body(listing: Listing, price: float | None) -> str:
    """The description, plus size, pickup area and "free" lines underneath it."""
    extras = []
    if listing.dimensions:
        extras.append(f"Size: {listing.dimensions}")
    if listing.pickup_area:
        extras.append(f"Collection from {listing.pickup_area}." if not price
                      else f"Pick-up: {listing.pickup_area}.")
    if not price:
        extras.append("Free to a good home. Collection only.")
    description = redact_pii(listing.description).strip()  # hide phone numbers again, just in case
    return description + ("\n\n" + "\n".join(extras) if extras else "")


def listing_text(listing: Listing, platform: str, price: float | None = None) -> str:
    """The text to paste for one marketplace, with the fields in the same order as its upload form.

    The listing's own price is used if it has one. Otherwise price (the default for the run) is used,
    and if that is empty too the item is free.
    """
    if platform not in PLATFORMS:
        raise ValueError(f"Unknown platform: {platform}")
    price = listing.price or price
    if platform == "facebook":
        condition = _FACEBOOK_CONDITION.get(listing.condition, "Used - Good")
        location_label = "Location"
    else:
        condition = _CAROUSELL_CONDITION.get(listing.condition, "Used")
        location_label = "Meet-up location"
    return (f"{platform.upper()} - paste each line into the matching field\n"
            f"{'-' * 60}\n"
            f"Title: {listing.title}\n"
            f"Price: {_price_text(price)}\n"
            f"Category: {listing.category} (choose the closest category)\n"
            f"Condition: {condition}\n"
            f"{location_label}: {listing.pickup_area or '(add suburb)'}\n"
            f"\nDescription:\n{_body(listing, price)}\n")


def export_listing(listing: Listing, media_dir: Path, out_dir: Path, price: float | None = None) -> ExportedListing:
    """Write one listing's folder: numbered photos, a text file for each marketplace and listing.json."""
    folder = out_dir / folder_name(listing)
    photos_dir = folder / "photos"
    if folder.exists():
        shutil.rmtree(folder)  # start fresh so old photos don't get mixed in
    photos_dir.mkdir(parents=True)
    result = ExportedListing(listing.post_id, folder, 0)
    for number, name in enumerate(listing.photos, start=1):
        src = media_dir / name
        if not src.is_file():
            result.problems.append(f"photo missing: {name}")
            continue
        shutil.copyfile(src, photos_dir / f"{number:02d}{src.suffix.lower()}")
        result.photos_copied += 1
    for platform in PLATFORMS:
        (folder / f"{platform}.txt").write_text(listing_text(listing, platform, price), encoding="utf-8")
    (folder / "listing.json").write_text(json.dumps(listing.model_dump(), indent=2), encoding="utf-8")
    return result


def _write_index(out_dir: Path, items: list[tuple[Listing, ExportedListing]], append: bool) -> None:
    """Write INDEX.md, the checklist. On normal runs new items are added at the end so the boxes you ticked stay ticked."""
    index = out_dir / "INDEX.md"
    if not items and index.exists():
        return
    lines = []
    if not (append and index.exists()):
        lines = ["# Ready to post", "", "Tick each box as you upload. Photos are numbered in upload order "
                 "(01 is the cover photo).", ""]
    for listing, exp in items:
        lines += [f"## {listing.title}", f"- Folder: `{exp.folder.name}` ({exp.photos_copied} photos)",
                  "- [ ] Carousell  [ ] Facebook"]
        lines += [f"- WARNING: {p}" for p in exp.problems]
        lines.append("")
    mode = "a" if append and index.exists() else "w"
    with index.open(mode, encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def export_approved(store: ReviewStore, media_dir: str | Path, out_dir: str | Path,
                    price: float | None = None, force: bool = False) -> ExportReport:
    """Export every approved listing that hasn't been exported yet. With force=True, export all of them again."""
    media_dir, out_dir = Path(media_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    done_path = out_dir / EXPORTED_FILE
    done = set(json.loads(done_path.read_text(encoding="utf-8"))) if done_path.is_file() and not force else set()
    report = ExportReport()
    for item in store.all("approved"):
        if item.listing.post_id in done:
            report.skipped_already_exported += 1
            continue
        report.exported.append(export_listing(item.listing, media_dir, out_dir, price))
        done.add(item.listing.post_id)
    done_path.write_text(json.dumps(sorted(done)), encoding="utf-8")
    approved = {i.listing.post_id: i.listing for i in store.all("approved")}
    _write_index(out_dir, [(approved[e.post_id], e) for e in report.exported], append=not force)
    return report
