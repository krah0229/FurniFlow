"""The pipeline: the agents joined together in order.

chat export -> prepare_review (ingestion + extraction) -> you review -> export_ready (posting)
The review step is manual on purpose. A person approves every listing before anything is exported.
"""
from __future__ import annotations

from pathlib import Path

from .agents.extraction_agent import ListingExtractor, run_extraction
from .agents.posting_agent import ExportReport, export_approved
from .agents.review_agent import ReviewStore


def prepare_review(chat_path: str, media_dir: str, data_dir: str = "data",
                   extractor: ListingExtractor | None = None, dayfirst: bool = True) -> tuple[int, int]:
    """Read the chat, make draft listings and add them to the review queue.

    Returns (listings found, listings that were new in the queue).
    """
    data = Path(data_dir)
    listings_path = data / "listings.json"
    listings = run_extraction(chat_path, media_dir, str(listings_path), extractor, dayfirst)
    added = ReviewStore(data / "review.json").import_listings(listings_path)
    return len(listings), added


def export_ready(data_dir: str = "data", media_dir: str | None = None, out_dir: str | None = None,
                 price: float | None = None, force: bool = False) -> ExportReport:
    """Make upload-ready folders for the approved listings."""
    data = Path(data_dir)
    return export_approved(ReviewStore(data / "review.json"), media_dir or data / "media",
                           out_dir or data / "export", price=price, force=force)
