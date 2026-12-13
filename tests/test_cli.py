"""Tests for the friendly error messages in the command line."""
from pathlib import Path

import pytest

from furniflow.__main__ import main

FIXTURES = Path(__file__).parent / "fixtures"


def test_prepare_with_missing_chat_file(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(["--data-dir", str(tmp_path), "prepare", str(tmp_path / "nope.txt")])
    assert "Can't find the chat file" in str(exc.value)


def test_prepare_without_api_key(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    # stop it from loading a real .env file, which could put a key back
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)
    with pytest.raises(SystemExit) as exc:
        main(["--data-dir", str(tmp_path), "prepare", str(FIXTURES / "android_chat.txt")])
    assert "ANTHROPIC_API_KEY" in str(exc.value)


def test_review_before_prepare(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(["--data-dir", str(tmp_path), "review"])
    assert "Nothing to review yet" in str(exc.value)


def test_export_with_nothing_approved_says_so(tmp_path, capsys):
    main(["--data-dir", str(tmp_path), "export"])
    out = capsys.readouterr().out
    assert "Exported 0 listing(s)" in out and "Nothing is approved yet" in out
