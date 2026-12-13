"""Loader regressions: encodings, HTML, quoting styles, .msg, broken files."""

from __future__ import annotations

from datetime import UTC, datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from conftest import write_mail
from msgfile import build_msg

from pcb_mail.loader import english_share, load_mails, strip_quoted_and_signature
from pcb_mail.msg import MsgError, read_msg


def test_fullwidth_mail_keeps_paragraph_numbers(tmp_path: Path) -> None:
    write_mail(tmp_path, "a.eml", "第一段要求。\n\n第二段要求。\n")
    mails = load_mails(tmp_path)
    assert mails[0].paragraphs == ["第一段要求。", "第二段要求。"]


def test_unknown_charset_falls_back_without_crashing(tmp_path: Path) -> None:
    path = tmp_path / "x.eml"
    path.write_bytes(
        b"From: a@example-buyer.com\nSubject: t\nDate: Mon, 2 Nov 2026 09:00:00 +0000\n"
        b"Content-Type: text/plain; charset=\"x-not-a-charset\"\n\nBoard thickness 1.6 mm\n"
    )
    mails = load_mails(tmp_path)
    assert mails and "1.6 mm" in mails[0].body()


def test_iso_8859_1_plus_minus_is_decoded(tmp_path: Path) -> None:
    message = EmailMessage()
    message["From"] = "a@example-buyer.com"
    message["Subject"] = "t"
    message["Date"] = "Mon, 2 Nov 2026 09:00:00 +0100"
    message.set_content("Tolerance ±0.15 mm.", charset="iso-8859-1")
    (tmp_path / "latin.eml").write_bytes(message.as_bytes())
    assert "±0.15 mm" in load_mails(tmp_path)[0].body()


def test_html_entities_are_unescaped(tmp_path: Path) -> None:
    message = EmailMessage()
    message["From"] = "a@example-buyer.com"
    message["Subject"] = "t"
    message["Date"] = "Mon, 2 Nov 2026 09:00:00 +0000"
    message.set_content("<p>Board thickness&nbsp;1.6&nbsp;mm</p><p>R&amp;D agreed</p>", subtype="html")
    (tmp_path / "h.eml").write_bytes(message.as_bytes())
    body = load_mails(tmp_path)[0].body()
    assert "Board thickness 1.6 mm" in body
    assert "R&D" in body


def test_three_quoting_styles_are_dropped() -> None:
    for cut in (
        "> Board thickness 1.6 mm\n",
        "On Mon, 2 Nov 2026 at 09:00, John wrote:\nBoard thickness 1.6 mm\n",
        "-----Original Message-----\nFrom: John\nBoard thickness 1.6 mm\n",
        "发件人：John\n板厚 1.6 mm\n",
    ):
        paragraphs = strip_quoted_and_signature(f"New requirement 2.0 mm\n\n{cut}")
        assert not any("1.6 mm" in paragraph for paragraph in paragraphs), cut


def test_signature_is_dropped_but_a_later_requirement_is_kept() -> None:
    text = "Board thickness 1.6 mm.\n\nThanks,\nJohn\nDirector\n\nOne more point: solder mask green.\n"
    paragraphs = strip_quoted_and_signature(text)
    joined = " ".join(paragraphs)
    assert "Director" not in joined
    assert "solder mask green" in joined


def test_table_block_is_split_per_line() -> None:
    text = "Item            Requirement\nBoard thickness 1.6 mm\nCopper          1 oz\nLayers          6\n"
    paragraphs = strip_quoted_and_signature(text)
    assert paragraphs == ["Item            Requirement", "Board thickness 1.6 mm", "Copper          1 oz", "Layers          6"]


def test_mails_are_ordered_by_date_not_by_file_name(tmp_path: Path) -> None:
    write_mail(tmp_path, "b.eml", "second\n", date="Wed, 4 Nov 2026 09:00:00 +0000")
    write_mail(tmp_path, "a.eml", "first\n", date="Mon, 2 Nov 2026 09:00:00 +0000")
    mails = load_mails(tmp_path)
    assert [mail.paragraphs[0] for mail in mails] == ["first", "second"]


def test_plain_text_date_can_come_from_a_header_line(tmp_path: Path) -> None:
    (tmp_path / "export.txt").write_text("Date: Fri, 6 Nov 2026 09:00:00 +0000\n\nThickness 1.6 mm\n", encoding="utf-8")
    (tmp_path / "01-2026-11-02.eml").write_text(
        "From: a@example-buyer.com\nSubject: s\nDate: Mon, 2 Nov 2026 09:00:00 +0000\n\nfirst\n", encoding="utf-8"
    )
    mails = load_mails(tmp_path)
    assert mails[0].file == "01-2026-11-02.eml"
    assert mails[-1].file == "export.txt"


def test_duplicate_mails_are_dropped_and_warned(tmp_path: Path) -> None:
    write_mail(tmp_path, "a.eml", "Board thickness 1.6 mm\n")
    write_mail(tmp_path, "b.eml", "Board thickness 1.6 mm\n")
    warnings: list[dict[str, Any]] = []
    mails = load_mails(tmp_path, warnings)
    assert len(mails) == 1
    assert any("duplicate" in str(warning["reason"]) for warning in warnings)


def test_broken_file_is_warned_and_does_not_stop_the_thread(tmp_path: Path) -> None:
    (tmp_path / "bad.eml").write_bytes(b"\x00\x01binary\xff" * 30)
    write_mail(tmp_path, "good.eml", "Board thickness 1.6 mm\n")
    warnings: list[dict[str, Any]] = []
    mails = load_mails(tmp_path, warnings)
    assert any(mail.file == "good.eml" for mail in mails)
    assert warnings


def test_msg_file_is_read(tmp_path: Path) -> None:
    blob = build_msg("PO-1", "Lucas <l@example-buyer.com>", "Board thickness 1.2 mm\n", datetime(2026, 11, 2, 9, tzinfo=UTC))
    (tmp_path / "a.msg").write_bytes(blob)
    mails = load_mails(tmp_path)
    assert mails[0].subject == "PO-1"
    assert mails[0].paragraphs == ["Board thickness 1.2 mm"]


def test_broken_msg_is_warned(tmp_path: Path) -> None:
    (tmp_path / "a.msg").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 600)
    warnings: list[dict[str, Any]] = []
    load_mails(tmp_path, warnings)
    assert warnings and "msg" in str(warnings[0]["reason"])


def test_read_msg_rejects_a_non_ole_file() -> None:
    try:
        read_msg(b"not a compound file")
    except MsgError as error:
        assert "OLE2" in str(error)
    else:  # pragma: no cover - the parser must refuse this
        raise AssertionError("non-OLE input was accepted")


def test_english_share_counts_latin_script_mails(tmp_path: Path) -> None:
    write_mail(tmp_path, "a.eml", "Board thickness 1.6 mm\n")
    write_mail(tmp_path, "b.eml", "板厚１.６ｍｍ，层数４层。\n", date="Tue, 3 Nov 2026 09:00:00 +0000")
    write_mail(tmp_path, "c.eml", "Solder mask green\n", date="Wed, 4 Nov 2026 09:00:00 +0000")
    assert english_share(load_mails(tmp_path)) == round(2 / 3, 3)
