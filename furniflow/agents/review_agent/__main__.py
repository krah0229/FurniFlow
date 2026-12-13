"""CLI: python -m furniflow.agents.review_agent --listings data/listings.json --media-dir data/media"""
import argparse
from pathlib import Path

import uvicorn

from .app import create_app
from .store import ReviewStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Review and approve draft listings in your browser.")
    parser.add_argument("--listings", help="listings.json from the extraction agent (imported once)")
    parser.add_argument("--media-dir", default="data/media", help="folder containing the photos")
    parser.add_argument("--store", default="data/review.json", help="where review progress is saved")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    store = ReviewStore(args.store)
    if args.listings:
        if not Path(args.listings).is_file():
            raise SystemExit(f"No listings file at {args.listings}. Create it first with: "
                             "python -m furniflow prepare data/chat.txt")
        print(f"Imported {store.import_listings(args.listings)} new listing(s)")
    print(f"Open http://127.0.0.1:{args.port}")
    uvicorn.run(create_app(store, args.media_dir), host="127.0.0.1", port=args.port)  # local only


if __name__ == "__main__":
    main()
