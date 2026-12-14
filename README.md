# FurniFlow

![tests](https://github.com/krah0229/FurniFlow/actions/workflows/tests.yml/badge.svg)

FurniFlow reads an exported WhatsApp group chat where people post free furniture and turns each post into a draft listing for Carousell or Facebook Marketplace. A person checks every draft, then uploads it from a ready-made folder.

It's a prototype for my online furniture AI business, and it's also a portfolio project.

> **Status: beta prototype.** The chat comes from an exported file (no live WhatsApp link), a person approves every listing, and a person does the final upload. All the tests pass, but the Claude step has only been tested with a fake client so far. I haven't run it on a real chat yet.

## How it works

```mermaid
flowchart LR
    A[WhatsApp export<br/>chat .txt + photos] --> B[Ingestion<br/>group messages into posts]
    B --> C[Extraction<br/>Claude reads text + photos]
    C --> D[Review<br/>edit, approve or reject]
    D --> E[Posting<br/>folders ready to upload]
```

| Step | What it does | Code |
|---|---|---|
| Ingestion | Reads the chat file and groups messages from the same person (within 10 minutes) into one post | `furniflow/agents/ingestion_agent` |
| Extraction | Sends each post (photos + text) to Claude and gets back a draft listing. Phone numbers, emails, links and the sender's name are removed from the text first | `furniflow/agents/extraction_agent` |
| Review | A web page on your own computer where you fix the drafts, then approve or reject them | `furniflow/agents/review_agent` |
| Posting | Makes one folder per approved listing: numbered photos plus text to paste into each marketplace | `furniflow/agents/posting_agent` |

## What you get

After the export step each approved listing has its own folder:

```
data/export/
  INDEX.md                                    checklist with a tick box per marketplace
  wooden-study-desk-120cm_20261212-091500/
    photos/01.jpg, 02.jpg                     numbered in upload order (01 is the cover)
    carousell.txt
    facebook.txt
    listing.json
```

This is `facebook.txt` from the invented chat in `tests/fixtures`:

```
FACEBOOK - paste each line into the matching field
------------------------------------------------------------
Title: Wooden study desk 120cm
Price: Free (enter 0)
Category: desk (choose the closest category)
Condition: Used - Good
Location: Tampines

Description:
Solid wood study desk with a small scratch on the top. Free to collect.

Size: 120cm wide
Collection from Tampines.
Free to a good home. Collection only.
```

## Setup

You need Python 3.11 or newer.

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m pytest -q
```

If PowerShell won't run the activate script, run this once and try again:
`Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`

Mac or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m pytest -q
```

The tests use a fake Claude client, so they don't need an API key. To run on a real chat, open `.env` and put your Anthropic API key in it.

## Using it

1. In WhatsApp, open the group and choose **Export chat** (under **More** in the menu on Android). Pick **Include media**.
2. Put the chat file in `data/` as `chat.txt` and the photos in `data/media/`.
3. Run the three steps:

```bash
python -m furniflow prepare data/chat.txt   # Claude makes the draft listings
python -m furniflow review                  # opens the review page at http://127.0.0.1:8000
python -m furniflow export                  # makes the upload folders
```

Things to know:

- Dates are read as DD/MM/YYYY. Add `--us-dates` to `prepare` if your chat uses MM/DD/YYYY.
- Items are exported as free unless the listing has a price. Claude fills it in when the post states one, and you can change it on the review page (leave it blank for free). `--price 40` on `export` is a fallback for listings that have no price of their own.
- Items that were already exported are skipped next time. `--force` exports everything again, and also resets the ticks in `INDEX.md`.
- A listing needs at least one photo before you can approve it.
- If someone posts "taken" later in the chat, the draft it probably belongs to gets a warning on the review page. It's a guess based on who posted, so check it yourself.

## Privacy and using it responsibly

- Phone numbers, emails, links and the sender's name are removed from the text before it is sent to Claude, and phone numbers are removed again when the listing text is exported.
- Photos are sent to Claude as they are, so check that they don't show people or house numbers.
- Real chats, photos and API keys must never be committed. `data/` and `.env` are in `.gitignore`, and the test chats only have invented people.
- The review page only runs on your own computer (127.0.0.1).
- Ask the person who posted before you relist their item, and don't list things you don't have.

## Known limitations

- **Not tested on real data yet.** The extraction prompt and the category choices will probably need tweaking after the first real run.
- **Posting is manual.** As far as I know, Carousell has no public API for individual sellers and Facebook doesn't offer one for personal Marketplace listings. Automating the websites could get an account flagged, so I left the upload to a person.
- **One listing per post.** If a post has several items, you get one listing with a warning.
- **"Taken" and reply messages** aren't linked to their item reliably, because the export doesn't say which message a reply belongs to. See the note above.
- **HEIC photos** (some iPhone exports) aren't sent to Claude. They're flagged on the review page.
- **Marketplace wording** for condition and category is my best guess. Check it against the real upload form the first time.

## Ideas for next

- Run it on a small real chat and improve the prompt from what goes wrong.
- A demo mode with placeholder photos, so it can be shown without real chat data.
- Handle posts that offer more than one item.

## Project layout

```
furniflow/
  __main__.py            command line (prepare, review, export)
  pipeline.py            joins the agents together
  agents/
    ingestion_agent/     chat file -> posts
    extraction_agent/    posts -> draft listings (Claude)
    review_agent/        review web page
    posting_agent/       approved listings -> upload folders
tests/                   unit tests and invented example chats
.github/workflows/       runs the tests on every push
data/                    your chats, photos and results (gitignored)
```

## How it was built

I built this with Claude as a coding assistant. `CLAUDE.md` has the rules I gave it for working in this repo.
