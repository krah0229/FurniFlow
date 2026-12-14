# FurniFlow

A prototype for my online furniture AI business. It reads a WhatsApp group chat where people post free or second-hand furniture and makes draft marketplace listings (Carousell / Facebook Marketplace).

## Status
Beta prototype. The chat comes from an exported file (no live WhatsApp link), and a person reviews every listing and does the final upload. The extraction step has only been tested with a fake Claude client so far, not on a real chat.

## How it works
1. `furniflow/agents/ingestion_agent`: WhatsApp export (.txt + photos) -> posts (sender, time, text, photos)
2. `furniflow/agents/extraction_agent`: Claude API (text + photos) -> draft listing JSON
3. `furniflow/agents/review_agent`: small FastAPI page to edit and approve the drafts
4. `furniflow/agents/posting_agent`: approved listings -> folders with numbered photos and text to paste

`furniflow/pipeline.py` runs them in order. `furniflow/__main__.py` is the command line.

## Commands
- Run the tests: `python -m pytest -q` (they use a fake Claude client, so no API key is needed)
- Run the app: `python -m furniflow prepare data/chat.txt`, then `review`, then `export`
- Try it without an API key or real data: `python -m furniflow demo` (uses an invented chat and pre-written answers, so the listings are not from Claude)

## Rules
- Python 3.11 or newer. Use type hints and keep functions small. Public functions get a short docstring.
- Never commit real chat data, photos, API keys or login sessions. Test fixtures only use invented people.
- Remove phone numbers and personal names from anything sent to the API and from the listing text.
- Every feature gets a test in `tests/`. Run the tests before committing.
- Small commits, one branch per feature, merge with a pull request.
- No live WhatsApp linking and no automatic posting unless I decide otherwise (terms of service and account ban risk).
- Commits are authored only by krah0229 (GitHub no-reply email). No co-author trailers and no other names.
- Keep the wording of docs, comments and prompts plain, short and practical. Explain why, not just what.

## Working with me
I use Windows PowerShell. Give me numbered, copy-paste commands one block at a time, say what output to expect, and tell me if a test count doesn't match before I carry on.
