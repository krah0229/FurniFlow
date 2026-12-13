"""FastAPI app for the review agent: edit and approve/reject draft listings."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qs, quote

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse

from .html import render_index, render_item
from .store import EDITABLE, STATUSES, ReviewStore

ACTION_STATUS = {"approve": "approved", "reject": "rejected", "reset": "pending"}


def create_app(store: ReviewStore, media_dir: str | Path | None = None) -> FastAPI:
    """Build the review app around a store and the folder holding the photos."""
    app = FastAPI(title="FurniFlow review")
    media = Path(media_dir).resolve() if media_dir else None

    @app.get("/", response_class=HTMLResponse)
    def index(status: str = "pending", error: str = ""):
        if status not in STATUSES:
            status = "pending"
        return render_index(store.all(status), store.counts(), status, error)

    @app.get("/item/{post_id}", response_class=HTMLResponse)
    def item_page(post_id: str):
        item = store.get(post_id)
        if item is None:
            raise HTTPException(404, "Listing not found")
        return render_item(item)

    @app.post("/item/{post_id}", response_class=HTMLResponse)
    async def item_submit(post_id: str, request: Request):
        item = store.get(post_id)
        if item is None:
            raise HTTPException(404, "Listing not found")
        form = {k: v[-1] for k, v in parse_qs((await request.body()).decode("utf-8"),
                                              keep_blank_values=True).items()}
        action = form.get("action", "save")
        try:
            if action in ("save", "approve"):
                store.update(post_id, {k: form[k] for k in EDITABLE if k in form})
            if action in ACTION_STATUS:
                store.set_status(post_id, ACTION_STATUS[action])
        except ValueError as exc:
            return HTMLResponse(render_item(store.get(post_id), str(exc), values=form), status_code=400)
        target = f"/item/{quote(post_id)}" if action == "save" else "/"
        return RedirectResponse(target, status_code=303)

    @app.get("/media/{name}")
    def media_file(name: str):
        if media is None or Path(name).name != name:
            raise HTTPException(404)
        path = (media / name).resolve()
        if path.parent != media or not path.is_file():
            raise HTTPException(404)
        return FileResponse(path)

    @app.get("/api/approved")
    def approved():
        """Approved listings as JSON, for the posting agent."""
        return JSONResponse([i.listing.model_dump() for i in store.all("approved")])

    return app
