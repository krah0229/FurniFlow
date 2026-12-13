"""Remove personal details (emails, links, phone numbers, names) from post text."""
from __future__ import annotations

import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_URL = re.compile(r"https?://\S+|www\.\S+", re.I)
_PHONE = re.compile(r"(?<![\w])\+?\d[\d\s\-().]{5,}\d(?![\w])")


def _redact_phone(match: re.Match) -> str:
    """Only hide it if it has at least 7 digits, so sizes like "120 x 60 x 75 cm" are left alone."""
    digits = sum(c.isdigit() for c in match.group(0))
    return "[phone]" if digits >= 7 else match.group(0)


def redact_pii(text: str, names: tuple[str, ...] = ()) -> str:
    """Replace emails, links, phone numbers and any given names with placeholders like [phone]."""
    text = _EMAIL.sub("[email]", text)
    text = _URL.sub("[link]", text)
    text = _PHONE.sub(_redact_phone, text)
    for name in names:
        for part in {name, *name.split()}:  # the full name and each word of it
            if len(part) >= 3:
                text = re.sub(rf"\b{re.escape(part)}\b", "[name]", text, flags=re.I)
    return text
