"""Safety and data-handling checks a reviewer will look for.

Invented senders only, no credential-shaped strings, no network access while
extracting, and no absolute workspace paths in the output.
"""

from __future__ import annotations

import re
import socket
from pathlib import Path

import pytest

from pcb_mail.cli import main

ROOT = Path(__file__).parent.parent
FIXTURES = Path(__file__).parent / "fixtures"

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
SECRET = re.compile(r"(api[_-]?key|secret|token|password|passwd)\s*[:=]\s*\S+", re.IGNORECASE)
ALLOWED_DOMAINS = ("example.com", "example-buyer.com", "example-pcb.com", "example-fab.com")


def _fixture_text() -> str:
    parts = []
    for path in FIXTURES.rglob("*"):
        if path.is_file() and path.suffix in {".eml", ".txt", ".json"}:
            parts.append(path.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


def test_only_reserved_example_domains_are_used() -> None:
    for address in EMAIL.findall(_fixture_text()):
        assert address.endswith(ALLOWED_DOMAINS), address


def test_no_credential_shaped_strings() -> None:
    text = _fixture_text()
    for path in (ROOT / "pcb_mail").glob("*.py"):
        text += path.read_text(encoding="utf-8")
    assert not SECRET.search(text)


def test_extraction_does_not_touch_the_network(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def guard(*args: object, **kwargs: object) -> None:
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", guard)
    monkeypatch.setattr(socket, "create_connection", guard)
    assert main(["--input", str(FIXTURES / "t01-thickness-change"), "--out", str(tmp_path / "out.json")]) == 0


def test_output_has_no_absolute_paths(tmp_path: Path) -> None:
    out = tmp_path / "out.json"
    main(["--input", str(FIXTURES / "t01-thickness-change"), "--out", str(out)])
    text = out.read_text(encoding="utf-8")
    assert str(ROOT) not in text
    assert "/workspace" not in text


def test_the_extractor_reads_no_environment_or_network_client() -> None:
    source = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "pcb_mail").glob("*.py"))
    for module in ("os.environ", "import requests", "http.client", "urllib.request", "subprocess"):
        assert module not in source, module
