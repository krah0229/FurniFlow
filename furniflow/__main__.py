"""FurniFlow command line.

    python -m furniflow prepare data/chat.txt   read a WhatsApp export and make draft listings
    python -m furniflow review                  check and approve the drafts in your browser
    python -m furniflow export                  make upload-ready folders for approved listings
"""
import argparse
import os
from pathlib import Path


def _prepare(args: argparse.Namespace, media: str) -> None:
    from dotenv import load_dotenv

    from .pipeline import prepare_review

    if not Path(args.chat).is_file():
        raise SystemExit(f"Can't find the chat file: {args.chat}")
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise SystemExit("No ANTHROPIC_API_KEY found. Copy .env.example to .env and put your key in it.")
    found, added = prepare_review(args.chat, media, args.data_dir, dayfirst=not args.us_dates)
    print(f"Found {found} listing(s), {added} of them new in the review queue.")
    print("Next: python -m furniflow review")


def _review(args: argparse.Namespace, media: str) -> None:
    import uvicorn

    from .agents.review_agent import ReviewStore, create_app

    review_file = Path(args.data_dir) / "review.json"
    if not review_file.is_file():
        raise SystemExit("Nothing to review yet. Run this first: python -m furniflow prepare data/chat.txt")
    print(f"Open http://127.0.0.1:{args.port} in your browser (Ctrl+C to stop)")
    uvicorn.run(create_app(ReviewStore(review_file), media), host="127.0.0.1", port=args.port)


def _export(args: argparse.Namespace) -> None:
    from .pipeline import export_ready

    report = export_ready(args.data_dir, price=args.price, force=args.force)
    print(f"Exported {len(report.exported)} listing(s), {report.skipped_already_exported} were already exported.")
    if not report.exported and not report.skipped_already_exported:
        print("Nothing is approved yet. Approve some listings first: python -m furniflow review")
    for problem in report.problems:
        print(f"  warning: {problem}")
    print(f"The checklist is in {args.data_dir}/export/INDEX.md")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="furniflow", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", default="data", help="folder for the working files (default: data)")
    sub = parser.add_subparsers(dest="command", required=True)

    prep = sub.add_parser("prepare", help="make draft listings from a chat export")
    prep.add_argument("chat", help="the exported WhatsApp chat (.txt)")
    prep.add_argument("--media-dir", help="folder with the photos (default: <data-dir>/media)")
    prep.add_argument("--us-dates", action="store_true", help="the chat uses MM/DD/YYYY dates")

    rev = sub.add_parser("review", help="open the review page")
    rev.add_argument("--port", type=int, default=8000)

    exp = sub.add_parser("export", help="make upload-ready folders for approved listings")
    exp.add_argument("--price", type=float, help="asking price (default: free)")
    exp.add_argument("--force", action="store_true", help="export everything again, even items already exported")

    args = parser.parse_args(argv)
    media = getattr(args, "media_dir", None) or f"{args.data_dir}/media"

    if args.command == "prepare":
        _prepare(args, media)
    elif args.command == "review":
        _review(args, media)
    else:
        _export(args)


if __name__ == "__main__":
    main()
