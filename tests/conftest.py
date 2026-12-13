"""Shared helpers for the test-suite."""

from __future__ import annotations

from pathlib import Path

import pytest

from pcb_mail.extract import Requirement, extract
from pcb_mail.loader import Mail, load_mails


@pytest.fixture()
def fixtures() -> Path:
    return Path(__file__).parent / "fixtures"


def write_mail(folder: Path, name: str, body: str, date: str = "Mon, 2 Nov 2026 09:00:00 +0000") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(
        "From: Buyer <buyer@example-buyer.com>\n"
        "To: engineering@example-pcb.com\n"
        "Subject: test\n"
        f"Date: {date}\n"
        'Content-Type: text/plain; charset="utf-8"\n\n' + body,
        encoding="utf-8",
    )
    return path


def requirement_by_item(requirements: list[Requirement], item: str) -> Requirement:
    for requirement in requirements:
        if requirement.item == item:
            return requirement
    raise AssertionError(f"{item} was not extracted; got {[r.item for r in requirements]}")


def extract_text(tmp_path: Path, body: str, name: str = "mail-01.eml") -> list[Requirement]:
    write_mail(tmp_path, name, body)
    return extract(load_mails(tmp_path)).requirements


def one_mail(body: str) -> Mail:
    return Mail(file="mail-01.eml", subject="s", sender="a@example.com", date="", index=0, paragraphs=[body])
