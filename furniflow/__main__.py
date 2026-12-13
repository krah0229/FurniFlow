"""FurniFlow command line.

    python -m furniflow prepare data/chat.txt     extract drafts from a WhatsApp export
    python -m furniflow review                    approve or edit drafts in your browser
    python -m furniflow export                    write upload-ready folders for approved items
"""
import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="furniflow", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", default="data", help="working folder (default: data)")
    sub = parser.add_subparsers(dest="command", required=True)

    prep = sub.add_parser("prepare", help="extract draft listings from a chat export")
    prep.add_argument("chat", help="exported WhatsApp chat .txt")
    prep.add_argument("--media-dir", help="photo folder (default: <data-dir>/media)")
    prep.add_argument("--us-dates", action="store_true", help="dates are MM/DD/YYYY")

    rev = sub.add_parser("review", help="open the review page")
    rev.add_argument("--port", type=int, default=8000)

    exp = sub.add_parser("export", help="write upload-ready folders for approved listings")
    exp.add_argument("--price", type=float, help="asking price (default: free)")
    exp.add_argument("--force", action="store_true", help="re-export items already exported")

    args = parser.parse_args()
    media = getattr(args, "media_dir", None) or f"{args.data_dir}/media"

    if args.command == "prepare":
        from dotenv import load_dotenv

        from .pipeline import prepare_review

        load_dotenv()
        found, added = prepare_review(args.chat, media, args.data_dir, dayfirst=not args.us_dates)
        print(f"Extracted {found} listing(s); {added} new in the review queue. Next: python -m furniflow review")
    elif args.command == "review":
        import uvicorn

        from .agents.review_agent import ReviewStore, create_app

        store = ReviewStore(f"{args.data_dir}/review.json")
        print(f"Open http://127.0.0.1:{args.port}")
        uvicorn.run(create_app(store, media), host="127.0.0.1", port=args.port)
    else:
        from .pipeline import export_ready

        report = export_ready(args.data_dir, price=args.price, force=args.force)
        print(f"Exported {len(report.exported)} listing(s); {report.skipped_already_exported} already exported.")
        for problem in report.problems:
            print(f"  warning: {problem}")
        print(f"Open {args.data_dir}/export/INDEX.md for the checklist.")


if __name__ == "__main__":
    main()
