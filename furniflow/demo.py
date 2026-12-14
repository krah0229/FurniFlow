"""Demo mode: runs FurniFlow on an invented chat, with no API key and no real data.

Everything runs for real (reading the chat, removing personal details, loading photos,
flagging "taken" posts, the review queue and the export) except the Claude step.
DemoClient gives back pre-written answers instead of calling Claude, so the listings in
demo mode are NOT written by an AI. The people and photos are invented too.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from types import SimpleNamespace

from .agents.extraction_agent import ListingExtractor
from .demo_art import draw_bookshelf, draw_desk, draw_desk_closeup, draw_sofa
from .pipeline import prepare_review

MARKER = ".furniflow-demo"  # this file shows that a folder was made by demo mode, so it's safe to wipe

DEMO_CHAT = """12/12/2026, 8:00 am - Messages and calls are end-to-end encrypted. Only people in this chat can read, listen to, or share them.
12/12/2026, 9:15 am - Mei Lin: Free study desk, solid wood, small scratch on top. About 120cm wide.
Pickup Tampines, weekends only
12/12/2026, 9:15 am - Mei Lin: IMG-20261212-WA0001.png (file attached)
12/12/2026, 9:16 am - Mei Lin: IMG-20261212-WA0002.png (file attached)
12/12/2026, 9:30 am - Jordan Tan: Is it still available?
12/12/2026, 11:02 am - Priya N: Giving away grey 3 seater sofa, no stains. Near Bishan MRT. Message me on +65 5555 0123
12/12/2026, 11:03 am - Priya N: IMG-20261212-WA0003.png (file attached)
12/12/2026, 11:20 am - Priya N: STK-20261212-WA0004.webp (file attached)
12/12/2026, 11:40 am - Sam Ortiz: Old wooden bookshelf, 5 shelves, a bit wobbly. $15 or nearest offer. Clementi
12/12/2026, 11:41 am - Sam Ortiz: IMG-20261212-WA0005.png (file attached)
12/12/2026, 1:05 pm - Alex Wong: Free plastic stool, Jurong West. DM me
12/12/2026, 2:20 pm - Mei Lin: Desk taken, thanks all!
"""

# The pre-written "Claude" answers, one for each post in DEMO_CHAT, in order.
ANSWERS = [
    {"post_type": "offer", "title": "Wooden study desk 120cm", "category": "desk", "condition": "good",
     "description": "Solid wood study desk with a small scratch on the top. About 120cm wide, free to collect.",
     "pickup_area": "Tampines", "dimensions": "about 120cm wide", "confidence": 0.92},
    {"post_type": "reply", "confidence": 0.9},
    {"post_type": "offer", "title": "Grey 3-seater sofa", "category": "sofa", "condition": "good",
     "description": "Grey three-seater sofa. The post says it has no stains.",
     "pickup_area": "Bishan", "confidence": 0.86},
    {"post_type": "offer", "title": "Wooden bookshelf with 5 shelves", "category": "shelf", "condition": "fair",
     "description": "Wooden bookshelf with five shelves. The post says it is a bit wobbly.",
     "pickup_area": "Clementi", "price": 15, "confidence": 0.8,
     "needs_review_reasons": ["price mentioned: $15 or nearest offer"]},
    {"post_type": "offer", "title": "Plastic stool", "category": "chair", "condition": "unknown",
     "description": "A plastic stool, free to collect. The post doesn't say anything about its condition.",
     "pickup_area": "Jurong West", "confidence": 0.6, "needs_review_reasons": ["the post has no photos"]},
    {"post_type": "taken", "confidence": 0.95},
]

# The pictures the demo chat points to. Sticker file WA0004 isn't here on purpose: stickers are ignored.
PICTURES = {
    "IMG-20261212-WA0001.png": draw_desk,
    "IMG-20261212-WA0002.png": draw_desk_closeup,
    "IMG-20261212-WA0003.png": draw_sofa,
    "IMG-20261212-WA0005.png": draw_bookshelf,
}


class DemoClient:
    """Stands in for the Claude client. It gives back one pre-written answer per post, in order."""

    def __init__(self) -> None:
        self.messages = self  # the extractor calls client.messages.create(...)
        self._answers = iter(ANSWERS)

    def create(self, **kwargs):
        try:
            answer = next(self._answers)
        except StopIteration:
            raise RuntimeError("The demo chat has more posts than demo answers.") from None
        block = SimpleNamespace(type="tool_use", name="save_listing", input=dict(answer))
        return SimpleNamespace(content=[block])


def prepare_demo(demo_dir: str | Path) -> tuple[int, int]:
    """Make fresh demo data in demo_dir and put the demo listings in the review queue.

    Returns (listings found, listings added to the queue). Any earlier demo data in the folder is replaced.
    Raises FileExistsError if the folder exists and wasn't made by demo mode, so nothing of yours is deleted.
    """
    demo_dir = Path(demo_dir)
    if demo_dir.exists():
        if not (demo_dir / MARKER).exists():
            raise FileExistsError(f"{demo_dir} already exists and wasn't made by demo mode, so I won't touch it.")
        shutil.rmtree(demo_dir)
    media = demo_dir / "media"
    media.mkdir(parents=True)
    (demo_dir / MARKER).write_text("Made by 'python -m furniflow demo'. Safe to delete.\n", encoding="utf-8")
    (demo_dir / "chat.txt").write_text(DEMO_CHAT, encoding="utf-8")
    for name, draw in PICTURES.items():
        draw(media / name)
    extractor = ListingExtractor(client=DemoClient())
    return prepare_review(str(demo_dir / "chat.txt"), str(media), str(demo_dir), extractor=extractor)
