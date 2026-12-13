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
- [x] Posting agent (upload-ready folders: numbered photos + paste-ready text)

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your API key
pytest
```

## Workflow

```bash
python -m furniflow prepare data/chat.txt     # 1. extract drafts (needs ANTHROPIC_API_KEY in .env)
python -m furniflow review                    # 2. edit and approve in your browser
python -m furniflow export                    # 3. write upload-ready folders
```

Photos go in `data/media/`. Step 3 creates `data/export/<item>/` with numbered photos, `carousell.txt`,
`facebook.txt` and a checklist in `data/export/INDEX.md`. Items already exported are skipped on later
runs (`--force` to redo, `--price 40` to set a price instead of free).

Marketplaces don't allow automated posting, so a person does the final upload. Each listing is
reviewed by a human first, and takes about a minute to post from its folder.

Each agent can also be run on its own, for example
`python -m furniflow.agents.extraction_agent` or `python -m furniflow.agents.review_agent`.
Phone numbers, emails, links and sender names are removed before anything is sent to the model.

## Data and privacy

Real chat exports go in `data/` (gitignored). Test fixtures contain invented people only.
