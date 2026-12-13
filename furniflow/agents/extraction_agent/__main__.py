"""CLI: python -m furniflow.agents.extraction_agent CHAT.txt --media-dir DIR --out data/listings.json"""
import argparse

from dotenv import load_dotenv

from .extractor import run_extraction


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract listing drafts from a WhatsApp chat export.")
    parser.add_argument("chat", help="exported chat .txt file")
    parser.add_argument("--media-dir", help="folder containing the exported photos")
    parser.add_argument("--out", default="data/listings.json")
    parser.add_argument("--us-dates", action="store_true", help="dates are MM/DD/YYYY")
    args = parser.parse_args()
    load_dotenv()
    listings = run_extraction(args.chat, args.media_dir, args.out, dayfirst=not args.us_dates)
    print(f"Wrote {len(listings)} listing(s) to {args.out}")


if __name__ == "__main__":
    main()
