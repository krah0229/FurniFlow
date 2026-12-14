"""Builds the HTML for the review pages. Anything that came from the chat goes through html.escape."""
from __future__ import annotations

from html import escape
from urllib.parse import quote

from ..extraction_agent.schema import CATEGORIES, CONDITIONS
from .store import STATUSES, ReviewItem

CSS = """
body{font-family:system-ui,sans-serif;margin:0;background:#f6f7f9;color:#1c1e21}
header{background:#1c1e21;color:#fff;padding:14px 24px;display:flex;gap:24px;align-items:center}
header a{color:#cbd5e1;text-decoration:none} header a.on{color:#fff;font-weight:600}
main{max-width:980px;margin:24px auto;padding:0 16px}
.card{background:#fff;border:1px solid #e3e5e8;border-radius:10px;padding:14px;margin-bottom:12px;display:flex;gap:14px}
.card img.thumb{width:96px;height:96px;object-fit:cover;border-radius:8px;background:#e3e5e8}
.badge{display:inline-block;font-size:12px;padding:2px 8px;border-radius:999px;background:#e3e5e8;margin-right:6px}
.pending{background:#fde68a}.approved{background:#bbf7d0}.rejected{background:#fecaca}.warn{background:#fed7aa}
.photos img{height:160px;border-radius:8px;margin:0 8px 8px 0}
label{display:block;margin-top:12px;font-weight:600} input,select,textarea{width:100%;padding:8px;box-sizing:border-box;font:inherit}
textarea{min-height:110px} .error{background:#fecaca;padding:10px;border-radius:8px;margin-bottom:12px}
button{padding:9px 16px;border:0;border-radius:8px;font:inherit;cursor:pointer;margin:14px 8px 0 0}
.ok{background:#16a34a;color:#fff}.no{background:#dc2626;color:#fff}.plain{background:#e3e5e8}
"""


def page(title: str, body: str, active: str = "") -> str:
    """Put the body inside the shared page layout (a header with the status tabs)."""
    tabs = "".join(
        f'<a class="{"on" if s == active else ""}" href="/?status={s}">{s.capitalize()}</a>' for s in STATUSES
    )
    return (f"<!doctype html><html><head><meta charset='utf-8'><title>{escape(title)}</title>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'><style>{CSS}</style></head>"
            f"<body><header><strong>FurniFlow review</strong>{tabs}</header><main>{body}</main></body></html>")


def _photo_url(name: str) -> str:
    return "/media/" + quote(name)


def render_index(items: list[ReviewItem], counts: dict[str, int], status: str, error: str = "") -> str:
    """The list page: one card for each listing with the chosen status."""
    cards = []
    for item in items:
        listing = item.listing
        if listing.photos:
            thumb = f'<img class="thumb" src="{_photo_url(listing.photos[0])}" alt="">'
        else:
            thumb = '<div class="thumb"></div>'
        reasons = "".join(f'<span class="badge warn">{escape(r)}</span>' for r in listing.needs_review_reasons)
        edited = '<span class="badge">edited</span>' if item.edited else ""
        price = f'<span class="badge">price {listing.price:g}</span>' if listing.price else ""
        badges = (f'<span class="badge {escape(item.status)}">{escape(item.status)}</span>'
                  f'<span class="badge">{escape(listing.category)}</span>'
                  f'<span class="badge">{escape(listing.condition)}</span>{price}'
                  f'<span class="badge">confidence {listing.confidence:.0%}</span>{edited}')
        cards.append(
            f'<div class="card">{thumb}<div>'
            f'<h3 style="margin:0 0 6px"><a href="/item/{quote(listing.post_id)}">{escape(listing.title)}</a></h3>'
            f'{badges}<div style="margin-top:8px">{reasons}</div></div></div>')
    summary = " · ".join(f"{counts.get(s, 0)} {s}" for s in STATUSES)
    err = f'<div class="error">{escape(error)}</div>' if error else ""
    empty = "" if cards else f"<p>No {escape(status)} listings.</p>"
    return page("FurniFlow review", f"{err}<p>{summary}</p>{''.join(cards)}{empty}", active=status)


def _options(values: list[str], current: str) -> str:
    """The <option> tags for a dropdown, with the current value selected."""
    return "".join(f'<option value="{escape(v)}"{" selected" if v == current else ""}>{escape(v)}</option>'
                   for v in values)


def render_item(item: ReviewItem, error: str = "", values: dict[str, str] | None = None) -> str:
    """The edit page for one listing.

    values replaces the saved fields. It is used to show what the user typed after a failed save.
    """
    listing = item.listing
    v = {"title": listing.title, "category": listing.category, "condition": listing.condition,
         "price": f"{listing.price:g}" if listing.price else "",
         "description": listing.description, "pickup_area": listing.pickup_area or "",
         "dimensions": listing.dimensions or ""}
    v.update(values or {})
    photos = "".join(f'<img src="{_photo_url(p)}" alt="">' for p in listing.photos) or "<p>No photos.</p>"
    reasons = "".join(f'<span class="badge warn">{escape(r)}</span>' for r in listing.needs_review_reasons)
    err = f'<div class="error">{escape(error)}</div>' if error else ""
    body = f"""{err}<p><a href="/?status={escape(item.status)}">&larr; Back</a>
<span class="badge {escape(item.status)}">{escape(item.status)}</span> confidence {listing.confidence:.0%}</p>
<div class="photos">{photos}</div><div>{reasons}</div>
<form method="post" action="/item/{quote(listing.post_id)}">
<label>Title <input name="title" maxlength="200" value="{escape(v['title'])}"></label>
<label>Category <select name="category">{_options(CATEGORIES, v['category'])}</select></label>
<label>Condition <select name="condition">{_options(CONDITIONS, v['condition'])}</select></label>
<label>Price (leave blank if free) <input name="price" inputmode="decimal" value="{escape(v['price'])}"></label>
<label>Description <textarea name="description">{escape(v['description'])}</textarea></label>
<label>Pickup area (suburb only) <input name="pickup_area" value="{escape(v['pickup_area'])}"></label>
<label>Dimensions <input name="dimensions" value="{escape(v['dimensions'])}"></label>
<button class="plain" name="action" value="save">Save</button>
<button class="ok" name="action" value="approve">Save &amp; approve</button>
<button class="no" name="action" value="reject">Reject</button>
<button class="plain" name="action" value="reset">Back to pending</button>
</form>"""
    return page(listing.title, body)
