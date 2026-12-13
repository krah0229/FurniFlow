# FurniFlow

LLM + vision pipeline that turns WhatsApp free/second-hand furniture chats into structured, marketplace-ready listings (Carousell / Facebook Marketplace).

> **Status: beta prototype.** WhatsApp ingestion is export-based and posting is semi-manual with a human review step. Not a finished product.

## Architecture

```
WhatsApp export (.txt + photos)
        |
  ingestion_agent   groups messages + photos into one post per item
        |
  extraction_agent  Claude (vision + text) -> structured listing JSON
        |
  review_agent      web page to edit / approve drafts
        |
  posting_agent     ready-to-post package (later: Playwright pre-fill)
```

## Layout

```
furniflow/
  pipeline.py            orchestrates the agents
  agents/
    ingestion_agent/
    extraction_agent/
    review_agent/
    posting_agent/
tests/
data/                    gitignored: real exports and photos
```

## Status

- [x] Ingestion agent (Android and iOS export formats)
- [x] Extraction agent (Claude tool use, PII redaction; tested with a mocked client)
- [x] Review agent (local web page: edit, approve, reject)
- [ ] Posting agent

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your API key
pytest
```

## Try the extraction agent

```bash
python -m furniflow.agents.extraction_agent data/chat.txt --media-dir data/media --out data/listings.json
```
Needs `ANTHROPIC_API_KEY` in `.env`. Phone numbers, emails, links and sender names are removed before anything is sent to the model.

## Review the drafts

```bash
python -m furniflow.agents.review_agent --listings data/listings.json --media-dir data/media
```
Opens a page at http://127.0.0.1:8000 (your computer only) where you edit each draft, then approve or reject it. Approved listings are available at `/api/approved` for the posting agent. Progress is saved in `data/review.json`.

## Data and privacy

Real chat exports go in `data/` (gitignored). Test fixtures contain invented people only.
