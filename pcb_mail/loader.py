"""Load a customer mail thread and cut it into addressable paragraphs.

Accepted inputs: ``.eml`` (any charset, quoted-printable, base64, multipart,
text/html only), Outlook ``.msg``, and plain text (``.txt``, ``.md``).

Real threads are messy, so the loader is deliberately forgiving: an unknown
charset, a broken ``.eml`` or an OLE2 file that is not a message becomes a
warning and the next file is still read - a thread is never silently emptied.

What is removed before extraction: quoted history (``>``, ``On ... wrote:``,
``-----Original Message-----``, ``发件人：``), the RFC signature delimiter and
the closing signature block.  What is kept: every paragraph of the new text,
its 1-based paragraph number, and the mail's position in the thread.
"""

from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass, field
from datetime import datetime
from email import message_from_bytes
from email.message import Message
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

from .msg import MsgError, is_msg, read_msg

SUFFIXES = {".eml", ".msg", ".txt", ".md", ".text"}

FALLBACK_CHARSETS = ("utf-8", "utf-8-sig", "gb18030", "big5", "cp1252", "latin-1", "euc-kr")

QUOTE_START = re.compile(
    r"^(?:>|On\s.+(?:wrote|at)\s*:?\s*$|-{2,}\s*Original Message\s*-*$|_{10,}$|"
    r"From:\s|发件人\s*[:：]|在\s*.+写道\s*[:：]?\s*$|-----原始邮件-----)",
    re.IGNORECASE,
)
CLOSING = re.compile(
    r"^(?:--\s*$|best\s+regards|kind\s+regards|regards|best\s+wishes|sincerely|"
    r"thanks(?:,|\s|$)|thank\s+you(?:,|\s|$)|cheers|此致|顺祝商祺|顺颂商祺|祝好|敬礼|"
    r"mit\s+freundlichen|cordialement|saludos)",
    re.IGNORECASE,
)
SIGNATURE_LIKE = re.compile(
    r"^(?:tel\b|phone|mobile|fax|e-?mail|www\.|https?://|@|\+?[0-9][0-9 ()-]{6,}$|"
    r"procurement|purchasing|engineer|engineering|manager|sales|director|"
    r"采购|工程|销售|经理|地址)",
    re.IGNORECASE,
)
REQUIREMENT_SHAPE = re.compile(
    r"\d+(?:\.\d+)?\s*(?:mm|mil|um|in|oz|%|\")|"
    r"thickness|copper|layer|finish|mask|legend|impedance|tolerance|IPC|FR-?4|via|test|"
    r"板厚|铜厚|层数|表面处理|阻焊|字符|阻抗|公差|验收|板材|过孔",
    re.IGNORECASE,
)


@dataclass
class Mail:
    file: str
    subject: str
    sender: str
    date: str
    index: int
    paragraphs: list[str] = field(default_factory=list)

    def body(self) -> str:
        return "\n".join(self.paragraphs)


def _decode(payload: bytes, charset: str | None) -> str:
    order = [charset] if charset else []
    order.extend(FALLBACK_CHARSETS)
    for name in order:
        if not name:
            continue
        try:
            return payload.decode(name)
        except (LookupError, UnicodeDecodeError):
            continue
    return payload.decode("utf-8", errors="replace")


def _html_to_text(markup: str) -> str:
    markup = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", markup)
    markup = re.sub(r"(?i)<(?:br|/p|/div|/tr|/li|/h[1-6])\s*/?>", "\n", markup)
    markup = re.sub(r"(?i)</t[dh]>", " ", markup)
    markup = re.sub(r"<[^>]+>", " ", markup)
    return html.unescape(markup).replace("\xa0", " ")


def _part_text(part: Message) -> str:
    payload = part.get_payload(decode=True)
    raw = payload if isinstance(payload, bytes) else str(part.get_payload() or "").encode("utf-8", "replace")
    text = _decode(raw, part.get_content_charset())
    if part.get_content_type() == "text/html":
        return _html_to_text(text)
    return text


def _body_text(message: Message) -> str:
    if not message.is_multipart():
        return _part_text(message)
    for part in message.walk():
        if part.get_content_type() == "text/plain" and not part.get_filename():
            text = _part_text(part)
            if text.strip():
                return text
    for part in message.walk():
        if part.get_content_type() == "text/html" and not part.get_filename():
            text = _part_text(part)
            if text.strip():
                return text
    return ""


def _drop_signature(lines: list[str]) -> list[str]:
    """Drop each closing phrase and the short lines that follow it.

    A signature can sit in the middle of a mail ("Thanks, John ... one more
    point: solder mask green"), so only the block that belongs to the closing
    phrase is removed, and a later paragraph with a requirement survives.
    """
    kept: list[str] = []
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if CLOSING.match(stripped) and len(stripped) <= 40:
            index += 1
            while index < len(lines):
                line = lines[index].strip()
                if not line or REQUIREMENT_SHAPE.search(line) or len(line) > 60:
                    break
                index += 1
            continue
        kept.append(lines[index])
        index += 1
    return kept


def strip_quoted_and_signature(text: str) -> list[str]:
    """Drop quoted history and the signature block, keep the new paragraphs."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    kept: list[str] = []
    for line in lines:
        if QUOTE_START.match(line.strip()):
            break
        kept.append(line.strip())
    return _paragraphs(_drop_signature(kept))


def _paragraphs(lines: list[str]) -> list[str]:
    blocks: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        if line.strip():
            current.append(line)
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)

    paragraphs: list[str] = []
    for block in blocks:
        tabular = sum(1 for line in block if re.search(r"\s{2,}|\t", line.strip()))
        if len(block) >= 3 and tabular >= max(2, len(block) // 2):
            paragraphs.extend(line.strip() for line in block)
        else:
            paragraphs.append(_join(block))
    return paragraphs


def _join(lines: list[str]) -> str:
    text = " ".join(line.strip() for line in lines)
    return re.sub(r"\s{2,}", " ", text).strip()


def _sort_key(mail: Mail) -> tuple[int, float, int]:
    try:
        moment = parsedate_to_datetime(mail.date)
        return (0, moment.timestamp(), mail.index)
    except (TypeError, ValueError, IndexError):
        pass
    try:
        return (0, datetime.fromisoformat(mail.date).timestamp(), mail.index)
    except (TypeError, ValueError):
        return (1, 0.0, mail.index)


def _parse_file(path: Path, warnings: list[dict[str, Any]]) -> tuple[str, str, str, str]:
    """Return ``(subject, sender, date, text)`` for one file, warning instead of raising."""
    suffix = path.suffix.lower()
    try:
        raw = path.read_bytes()
    except OSError as error:
        warnings.append({"file": path.name, "reason": f"unreadable: {error.__class__.__name__}"})
        return (path.stem, "", "", "")

    if suffix == ".msg" or (is_msg(raw) and suffix != ".eml"):
        try:
            outlook = read_msg(raw)
        except MsgError as error:
            warnings.append({"file": path.name, "reason": f"unreadable .msg: {error}"})
            return (path.stem, "", "", "")
        return (outlook.subject, outlook.sender, outlook.date, outlook.body or outlook.html)

    if suffix == ".eml" or raw.lstrip()[:5].lower() == b"from:":
        try:
            message = message_from_bytes(raw)
            subject = str(message.get("Subject") or "")
            sender = str(message.get("From") or "")
            date = str(message.get("Date") or "")
            text = _body_text(message)
            if not subject and not sender and not date:
                warnings.append(
                    {"file": path.name, "reason": "no mail headers found; the file was read as plain text"}
                )
            return (subject or path.stem, sender, date, text)
        except Exception as error:
            warnings.append({"file": path.name, "reason": f"unreadable .eml: {error.__class__.__name__}"})
            text = _decode(raw, None)
            return (path.stem, "", "", text)

    text = _decode(raw, None)
    lines = text.splitlines()
    date = ""
    if lines and re.match(r"^\s*date\s*[:：]", lines[0], re.IGNORECASE):
        date = lines[0].split(":", 1)[1].strip()
        text = "\n".join(lines[1:])
    else:
        stamped = re.match(r"^(\d{4})-(\d{2})-(\d{2})", path.name)
        if stamped:
            date = f"{stamped.group(1)}-{stamped.group(2)}-{stamped.group(3)}T09:00:00+00:00"
    return (path.stem, "", date, text)


def load_mails(path: Path, warnings: list[dict[str, Any]] | None = None, recursive: bool = False) -> list[Mail]:
    """Load one mail file, or a folder of them, ordered by their date header."""
    notes = warnings if warnings is not None else []
    if path.is_dir():
        candidates = path.rglob("*") if recursive else path.glob("*")
        files = sorted(item for item in candidates if item.is_file() and item.suffix.lower() in SUFFIXES)
    elif path.is_file():
        files = [path]
    else:
        return []

    mails: list[Mail] = []
    seen: set[str] = set()
    for index, file in enumerate(files):
        subject, sender, date, text = _parse_file(file, notes)
        paragraphs = strip_quoted_and_signature(text)
        digest = hashlib.sha1(
            ("\x00".join([subject.strip().lower(), date.strip(), " ".join(paragraphs)])).encode("utf-8", "replace")
        ).hexdigest()
        if digest in seen:
            notes.append({"file": file.name, "reason": "duplicate of an earlier mail in the thread"})
            continue
        seen.add(digest)
        mails.append(
            Mail(file=file.name, subject=subject, sender=sender, date=date, index=index, paragraphs=paragraphs)
        )

    mails.sort(key=_sort_key)
    for position, mail in enumerate(mails):
        mail.index = position
    return mails


def english_share(mails: list[Mail]) -> float:
    """Share of mails whose body is mostly Latin script (AC 2: at least 70%)."""
    if not mails:
        return 0.0
    latin = 0
    for mail in mails:
        body = mail.body()
        cjk = len(re.findall(r"[\u3000-\u9fff\uff00-\uffef]", body))
        latin_chars = len(re.findall(r"[A-Za-z]", body))
        if latin_chars >= cjk:
            latin += 1
    return round(latin / len(mails), 3)
