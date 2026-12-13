# FurniFlow

Prototype for an online furniture AI business. It turns a WhatsApp group chat of free/second-hand furniture posts into draft marketplace listings (Carousell / Facebook Marketplace).

## Status
Beta prototype. Export-based WhatsApp ingestion and human-reviewed posting. Not a finished product.

## Pipeline
1. `furniflow/agents/ingestion_agent`: WhatsApp chat export (.txt + media) -> grouped posts (sender, time, text, photos)
2. `furniflow/agents/extraction_agent`: Claude API (vision + text) -> structured listing JSON
3. `furniflow/agents/review_agent`: small FastAPI page to edit and approve drafts
4. `furniflow/agents/posting_agent`: export a ready-to-post package (later: Playwright pre-fill)
`furniflow/pipeline.py` runs them in order.

## Rules
- Python 3.11+, type hints, small functions, docstrings on public functions.
- Never commit real chat data, photos, API keys or sessions. Test fixtures use fake people only.
- Strip phone numbers and personal names from generated listing text.
- Every feature gets a test in `tests/`. Run `pytest` before committing.
- Small commits, one branch per feature.
- No live WhatsApp linking or auto-posting until explicitly decided (ToS / ban risk).
- Commits are authored only by krah0229 (GitHub no-reply email). No co-author trailers or other names.
