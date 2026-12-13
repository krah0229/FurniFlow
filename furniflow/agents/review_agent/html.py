"""HTML rendering for the review pages. Everything user-controlled goes through html.escape."""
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
    """Wrap body HTML in the shared layout."""
    tabs = "".join(
        f'<a class="{"on" if s == active else ""}" href="/?status={s}">{s.capitalize()}</a>' for s in STATUSES
    )
    return (f"<!doctype html><html><head><meta charset='utf-8'><title>{escape(title)}</title>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'><style>{CSS}</style></head>"
            f"<body><header><strong>FurniFlow review</strong>{tabs}</header><main>{body}</main></body></html>")


def _photo_url(name: str) -> str:
    return "/media/" + quote(name)


def render_index(items: list[ReviewItem], counts: dict[str, int], status: str, error: str = "") -> str:
    """List page: one card per listing for the chosen status."""
    cards = []
    for item in items:
        l = item.listing
        thumb = (f'<img class="thumb" src="{_photo_url(l.photos[0])}" alt="">' if l.photos
                 else '<div class="thumb"></div>')
        reasons = "".join(f'<span class="badge warn">{escape(r)}</span>' for r in l.needs_review_reasons)
        cards.append(
            f'<div class="card">{thumb}<div><h3 style="margin:0 0 6px"><a href="/item/{quote(l.post_id)}">'
            f'{escape(l.title)}</a></h3><span class="badge {escape(item.status)}">{escape(item.status)}</span>'
            f'<span class="badge">{escape(l.category)}</span><span class="badge">{escape(l.condition)}</span>'
            f'<span class="badge">confidence {l.confidence:.0%}</span>{"<span class=badge>edited</span>" if item.edited else ""}'
            f'<div style="margin-top:8px">{reasons}</div></div></div>')
    summary = " · ".join(f"{counts.get(s, 0)} {s}" for s in STATUSES)
    err = f'<div class="error">{escape(error)}</div>' if error else ""
    empty = "" if cards else f"<p>No {escape(status)} listings.</p>"
    return page("FurniFlow review", f"{err}<p>{summary}</p>{''.join(cards)}{empty}", active=status)


def _options(values: list[str], current: str) -> str:
    return "".join(f'<option value="{escape(v)}"{" selected" if v == current else ""}>{escape(v)}</option>'
                   for v in values)


def render_item(item: ReviewItem, error: str = "", values: dict[str, str] | None = None) -> str:
    """Edit page for one listing. values overrides the stored fields (used after a failed save)."""
    l = item.listing
    v = {"title": l.title, "category": l.category, "condition": l.condition, "description": l.description,
         "pickup_area": l.pickup_area or "", "dimensions": l.dimensions or ""}
    v.update(values or {})
    photos = "".join(f'<img src="{_photo_url(p)}" alt="">' for p in l.photos) or "<p>No photos.</p>"
    reasons = "".join(f'<span class="badge warn">{escape(r)}</span>' for r in l.needs_review_reasons)
    err = f'<div class="error">{escape(error)}</div>' if error else ""
    body = f"""{err}<p><a href="/?status={escape(item.status)}">&larr; Back</a>
<span class="badge {escape(item.status)}">{escape(item.status)}</span> confidence {l.confidence:.0%}</p>
<div class="photos">{photos}</div><div>{reasons}</div>
<form method="post" action="/item/{quote(l.post_id)}">
<label>Title <input name="title" maxlength="200" value="{escape(v['title'])}"></label>
<label>Category <select name="category">{_options(CATEGORIES, v['category'])}</select></label>
<label>Condition <select name="condition">{_options(CONDITIONS, v['condition'])}</select></label>
<label>Description <textarea name="description">{escape(v['description'])}</textarea></label>
<label>Pickup area (suburb only) <input name="pickup_area" value="{escape(v['pickup_area'])}"></label>
<label>Dimensions <input name="dimensions" value="{escape(v['dimensions'])}"></label>
<button class="plain" name="action" value="save">Save</button>
<button class="ok" name="action" value="approve">Save &amp; approve</button>
<button class="no" name="action" value="reject">Reject</button>
<button class="plain" name="action" value="reset">Back to pending</button>
</form>"""
    return page(l.title, body)
