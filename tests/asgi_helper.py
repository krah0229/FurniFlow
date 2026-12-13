"""A tiny test client that calls the web app directly, so we don't need httpx."""
import asyncio
from urllib.parse import urlencode


async def _call(app, method, path, body, headers):
    path, _, query = path.partition("?")
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method,
             "scheme": "http", "path": path, "raw_path": path.encode(), "query_string": query.encode(),
             "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
             "server": ("test", 80), "client": ("test", 1), "root_path": ""}
    sent = False

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        # A real browser stays connected until the response is finished, so wait here.
        # Newer Starlette versions treat an instant "disconnect" as a closed connection
        # and send an empty file, which is what broke the media test before.
        await asyncio.Event().wait()

    out = {"status": None, "headers": {}, "body": b""}

    async def send(message):
        if message["type"] == "http.response.start":
            out["status"] = message["status"]
            out["headers"] = {k.decode().lower(): v.decode() for k, v in message["headers"]}
        elif message["type"] == "http.response.body":
            out["body"] += message.get("body", b"")

    await app(scope, receive, send)
    return out["status"], out["headers"], out["body"]


def request(app, method, path, form=None):
    """Make a request and return (status, headers, body bytes). form is a dict sent as a form post."""
    body = urlencode(form).encode() if form else b""
    headers = {"content-type": "application/x-www-form-urlencoded"} if form else {}
    return asyncio.run(_call(app, method, path, body, headers))
