# FurniFlow

![tests](https://github.com/krah0229/FurniFlow/actions/workflows/tests.yml/badge.svg)

FurniFlow reads an exported WhatsApp group chat where people post free furniture and turns each post into a draft listing for Carousell or Facebook Marketplace. A person checks every draft, then uploads it from a ready-made folder.

It's a prototype for my online furniture AI business, and a rebuild of an earlier version I used on my old laptop for e-commerce.

> **Status: beta prototype.** The chat comes from an exported file (no live WhatsApp link), a person approves every listing, and a person does the final upload. This rebuilt version has all its tests passing, but the Claude step has only been tested with a fake client so far. I haven't run it on a real chat yet.

![Walkthrough of demo mode: review list, edit page, approving, and the export step](docs/images/demo.gif)

*Demo mode: an invented chat, with pre-written answers instead of Claude. Everything else is the real app.*

## Try the demo

You don't need an API key or any real data. Demo mode runs the real app on an invented chat with illustrated placeholder pictures. The only thing replaced is the Claude step, which uses pre-written answers, so the demo listings are **not** written by an AI.

```bash
python -m furniflow demo                                # makes the demo data in data/demo
python -m furniflow --data-dir data/demo review         # opens the review page at http://127.0.0.1:8000
python -m furniflow --data-dir data/demo export         # after you approve some listings
```

(Set it up first, see [Setup](#setup).)

## Screenshots

These come from demo mode.

**The review list.** Each draft gets warnings when something needs a second look: a price in the post, a later "taken" message, or missing photos.

![The pending list with warnings](docs/images/01-review-list.png)

**Editing a listing.** Fix anything Claude got wrong, including the price (leave it blank if free), then approve.

![The edit page for the bookshelf listing](docs/images/02-edit-listing.png)

**A safety check.** A listing with no photos can't be approved.

![The error shown when approving a listing with no photos](docs/images/03-approve-blocked.png)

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

This is `facebook.txt` for the bookshelf in the demo:

```
FACEBOOK - paste each line into the matching field
------------------------------------------------------------
Title: Wooden bookshelf with 5 shelves
Price: 15
Category: shelf (choose the closest category)
Condition: Used - Fair
Location: Clementi

Description:
Wooden bookshelf with five shelves. The post says it is a bit wobbly.

Pick-up: Clementi.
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

## Using it on a real chat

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

## Tests

There are 100+ automated tests. They cover the chat parser (including stickers, videos and bad date formats), the Claude step with a fake client, the review page and the export. GitHub Actions runs them on every push with Python 3.11 and 3.14.

```bash
python -m pytest -q
```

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
- **"Taken" and reply messages** aren't linked to their item reliably, because the export doesn't say which message a reply belongs to. The warning is a guess.
- **Only photos are used.** Videos, voice notes and stickers are ignored, and HEIC photos (some iPhone exports) are flagged on the review page instead of being sent to Claude.
- **Chat formats.** It reads Android and iPhone exports with dates like 12/12/2026. Other styles, like 12.12.2026, give an error message.
- **Marketplace wording** for condition and category is my best guess. Check it against the real upload form the first time.
- **One person at a time.** The review progress is kept in a single JSON file.

## Ideas for next

- Run it on a small real chat and improve the prompt from what goes wrong.
- Handle posts that offer more than one item.
- Check the marketplace field wording against the real forms.

## Project layout

```
furniflow/
  __main__.py            command line (prepare, review, export, demo)
  pipeline.py            joins the agents together
  demo.py, demo_art.py   demo mode (invented chat, pre-written answers, drawn pictures)
  agents/
    ingestion_agent/     chat file -> posts
    extraction_agent/    posts -> draft listings (Claude)
    review_agent/        review web page
    posting_agent/       approved listings -> upload folders
tests/                   unit tests and invented example chats
docs/images/             screenshots and the demo GIF
.github/workflows/       runs the tests on every push
data/                    your chats, photos and results (gitignored)
```

## How it was built

I built this with Claude as a coding assistant. `CLAUDE.md` has the rules I gave it for working in this repo. The screenshots and GIF were captured from demo mode, which uses invented data.

## License

MIT. See [LICENSE](LICENSE).
