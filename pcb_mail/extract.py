"""Turn a mail thread into one row per production requirement.

The extractor works on a normalised copy of each sentence so that full-width
characters and the various micro signs match, but every quote and every value
is cut from the text the customer actually wrote.

Resolution rules (ticket, AC 4-5):

* the last concrete statement in force wins and each change is kept in
  ``change_log``;
* an explicit "per this email" / "ignore the drawing" claim is written to
  ``overrides`` together with what it overrides;
* if the last statement leaves the value open (TBD / 待定 / as per drawing) the
  previous concrete value is kept and the row is ``needs_review`` pointing at
  the open sentence;
* two different values in the same mail with no change marker are reported as
  ``needs_review`` instead of silently picking one.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

from .lexicon import (
    CHANGE_MARKER,
    COMMERCIAL,
    HEDGE,
    ITEM_BY_KEY,
    ITEMS,
    OPEN_VALUE,
    OVERRIDE_DRAWING,
    OVERRIDE_EMAIL,
    ItemSpec,
)
from .loader import Mail
from .normalize import normalise, squeeze

BOUNDARY = re.compile(r"(?<=[.!?])\s+|(?<=[。！？])")
QUOTE_LIMIT = 400


@dataclass
class Occurrence:
    key: str
    label: str
    value: str
    quote: str
    file: str
    mail_index: int
    paragraph: int
    char_start: int
    char_end: int
    status: str
    reason: str = ""
    override: str = ""
    override_quote: str = ""

    def source(self) -> dict[str, Any]:
        return {
            "file": self.file,
            "mail_number": self.mail_index + 1,
            "paragraph": self.paragraph,
            "char_start": self.char_start,
            "char_end": self.char_end,
        }


@dataclass
class Requirement:
    item: str
    label: str
    value: str
    status: str
    quote: str
    source: dict[str, Any]
    overrides: list[dict[str, Any]] = field(default_factory=list)
    change_log: list[dict[str, Any]] = field(default_factory=list)
    pending: str = ""
    note: str = ""
    all_statements: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "item": self.item,
            "label": self.label,
            "value": self.value,
            "status": self.status,
            "quote": self.quote,
            "source": self.source,
            "overrides": self.overrides,
            "change_log": self.change_log,
            "pending": self.pending,
            "note": self.note,
            "all_statements": self.all_statements,
        }


@dataclass
class ExtractionResult:
    requirements: list[Requirement]
    skipped_commercial: list[dict[str, Any]]
    stats: dict[str, Any]
    warnings: list[dict[str, Any]]


def split_sentences(paragraph: str) -> list[tuple[str, int]]:
    """Return ``(sentence, offset)`` pairs; offsets index into ``paragraph``."""
    parts: list[tuple[str, int]] = []
    start = 0
    for boundary in BOUNDARY.finditer(paragraph):
        piece = paragraph[start : boundary.start()]
        if piece.strip():
            lead = len(piece) - len(piece.lstrip())
            parts.append((piece.strip(), start + lead))
        start = boundary.end()
    piece = paragraph[start:]
    if piece.strip():
        lead = len(piece) - len(piece.lstrip())
        parts.append((piece.strip(), start + lead))
    return parts


def _value_after(spec: ItemSpec, sentence: str, keyword: re.Match[str]) -> tuple[re.Match[str], int] | None:
    base = keyword.start()
    window = sentence[base : keyword.end() + spec.after]
    match = spec.value.search(window)
    return (match, base) if match else None


def _value_before(spec: ItemSpec, sentence: str, keyword: re.Match[str]) -> tuple[re.Match[str], int] | None:
    base = max(0, keyword.start() - spec.before)
    matches = list(spec.value.finditer(sentence[base : keyword.start()]))
    return (matches[-1], base) if matches else None


def _prefer_new_value(spec: ItemSpec, text: str, match: re.Match[str], base: int) -> tuple[re.Match[str], int]:
    """``changed from HASL to ENIG``: the value after ``to`` is the one in force."""
    start = base + match.start()
    if not re.search(r"\bfrom\b", text[max(0, start - 16) : start], re.IGNORECASE):
        return match, base
    tail_start = base + match.end()
    tail = text[tail_start : tail_start + spec.after]
    later = spec.value.search(tail)
    if later is None:
        return match, base
    if re.search(r"\bto\b|->|=>", tail[: later.start()], re.IGNORECASE):
        return later, tail_start
    return match, base


def _open_phrase(sentence: str, keyword: re.Match[str], spec: ItemSpec) -> re.Match[str] | None:
    start = max(0, keyword.start() - spec.before)
    return OPEN_VALUE.search(sentence[start : keyword.end() + spec.after])


def _trim_quote(sentence: str) -> str:
    text = squeeze(sentence)
    return text if len(text) <= QUOTE_LIMIT else text[: QUOTE_LIMIT - 1] + "…"


def _override_kind(text: str) -> tuple[str, str]:
    """Return ``(what it overrides, the sentence that says so)``."""
    found = OVERRIDE_DRAWING.search(text)
    if found is not None:
        start = text.rfind(".", 0, found.start()) + 1
        stop = text.find(".", found.end())
        stop = len(text) if stop == -1 else stop + 1
        return "drawing", _trim_quote(text[start:stop])
    found = OVERRIDE_EMAIL.search(text)
    if found is not None:
        start = text.rfind(".", 0, found.start()) + 1
        stop = text.find(".", found.end())
        stop = len(text) if stop == -1 else stop + 1
        return "earlier mails", _trim_quote(text[start:stop])
    return "", ""


def _emit(
    spec: ItemSpec,
    sentence: str,
    match: re.Match[str],
    base: int,
    mail: Mail,
    paragraph: int,
    offset: int,
    quote: str,
    override: tuple[str, str],
    spans: list[tuple[int, int]],
    found: list[Occurrence],
) -> bool:
    start = base + match.start()
    stop = start + (match.end() - match.start())
    if any(start < other_stop and other_start < stop for other_start, other_stop in spans):
        return False
    value = spec.canon(match)
    for index, other in enumerate(found):
        if other.key != spec.key or other.paragraph != paragraph or other.file != mail.file:
            continue
        low_new, low_old = value.lower(), other.value.lower()
        if low_new in low_old or low_old in low_new:
            if len(low_new) > len(low_old):
                found.pop(index)
            else:
                return False
    spans.append((start, stop))
    status, reason = "confirmed", ""
    if HEDGE.search(sentence):
        status, reason = "needs_review", "hedged wording in the same sentence"
    found.append(
        Occurrence(
            key=spec.key,
            label=spec.label,
            value=value,
            quote=quote,
            file=mail.file,
            mail_index=mail.index,
            paragraph=paragraph,
            char_start=offset + start,
            char_end=offset + stop,
            status=status,
            reason=reason,
            override=override[0],
            override_quote=override[1],
        )
    )
    return True


CONNECTOR = re.compile(r",|;|、|，|/|\band\b|\bor\b|outer|inner|外层|内层|另", re.IGNORECASE)
NOT_A_NEW_VALUE = re.compile(r"\bfrom\b|\bold\b|\bprevious|\bwas\b|作废|void|ignore|取消|不再", re.IGNORECASE)


def _next_other_keyword(text: str, spec: ItemSpec, after: int) -> int:
    """Position of the next other item's name, so its value is not taken as a second one."""
    nearest = len(text)
    for other in ITEMS:
        if other.key == spec.key:
            continue
        for found in other.keyword.finditer(text, after):
            if other.guard is not None and other.guard.search(text[: found.start()]):
                continue
            nearest = min(nearest, found.start())
            break
    return nearest


def _extra_values(
    spec: ItemSpec, text: str, keyword: re.Match[str], primary: tuple[re.Match[str], int]
) -> list[tuple[re.Match[str], int]]:
    """Further values of the same item, only inside an enumeration.

    "1 oz outer, 0.5 oz inner" lists two values of one item; "1.6 mm and the
    legend white" does not.  A second value is accepted only when a connector
    precedes it, the next other item's name has not arrived yet, and the value
    is not marked as the one being replaced ("changed from", "作废").
    """
    primary_end = primary[1] + primary[0].end()
    base = keyword.end()
    limit = min(base + spec.after + 40, _next_other_keyword(text, spec, base))
    extras: list[tuple[re.Match[str], int]] = []
    for match in spec.value.finditer(text[base:limit]):
        start = base + match.start()
        if start < primary_end:
            continue
        before = text[max(0, start - 24) : start]
        if not CONNECTOR.search(before) or NOT_A_NEW_VALUE.search(before):
            continue
        after = text[start + (match.end() - match.start()) : start + (match.end() - match.start()) + 12]
        if NOT_A_NEW_VALUE.search(after):
            continue
        if re.search(r"±|\+/-|\+-|tolerance|公差", before, re.IGNORECASE):
            continue
        extras.append((match, base))
        if len(extras) >= 3:
            break
    return extras


def scan_sentence(
    spec: ItemSpec,
    sentence: str,
    mail: Mail,
    paragraph: int,
    offset: int,
    found: list[Occurrence],
    paragraph_override: tuple[str, str] = ("", ""),
) -> bool:
    norm = normalise(sentence)
    quote = _trim_quote(sentence)
    sentence_override = _override_kind(sentence)
    override = sentence_override if sentence_override[0] else paragraph_override
    produced = False
    spans: list[tuple[int, int]] = []
    for keyword in spec.keyword.finditer(norm):
        if spec.guard is not None and spec.guard.search(norm[: keyword.start()]):
            continue
        hit = _value_after(spec, norm, keyword) or _value_before(spec, norm, keyword)
        if hit is not None:
            primary = _prefer_new_value(spec, norm, *hit)
            candidates = [primary, *_extra_values(spec, norm, keyword, primary)]
            for match, base in candidates:
                if _emit(spec, sentence, match, base, mail, paragraph, offset, quote, override, spans, found):
                    produced = True
            continue
        if not spec.open_allowed:
            continue
        opened = _open_phrase(norm, keyword, spec)
        if opened is None:
            continue
        found.append(
            Occurrence(
                key=spec.key,
                label=spec.label,
                value="TBD",
                quote=quote,
                file=mail.file,
                mail_index=mail.index,
                paragraph=paragraph,
                char_start=offset + keyword.start(),
                char_end=offset + keyword.end(),
                status="needs_review",
                reason=f"value not fixed in this mail ({squeeze(opened.group(0))})",
                override=override[0],
                override_quote=override[1],
            )
        )
        produced = True
    return produced


def _bare_correction(sentence: str) -> bool:
    """A short sentence that only restates a value ("Correction: 1.6 mm")."""
    return len(sentence) <= 90 and bool(CHANGE_MARKER.search(sentence))


def _attribute(sentence: str, mail: Mail, paragraph: int, offset: int, key: str) -> Occurrence | None:
    """Attribute a value-only correction to the single item named just before it.

    The row is reported as ``needs_review``: the item name is inferred from the
    preceding sentence, so the engineer confirms it.
    """
    spec = ITEM_BY_KEY[key]
    match = spec.value.search(normalise(sentence))
    if match is None:
        return None
    value = spec.canon(match)
    if spec.key == "layer_count" and value.isdigit():
        return None
    return Occurrence(
        key=spec.key,
        label=spec.label,
        value=value,
        quote=_trim_quote(sentence),
        file=mail.file,
        mail_index=mail.index,
        paragraph=paragraph,
        char_start=offset + match.start(),
        char_end=offset + match.end(),
        status="needs_review",
        reason=f"value-only sentence; item attributed from the preceding sentence ({spec.label})",
    )


def scan_occurrences(
    mails: list[Mail],
) -> tuple[list[Occurrence], list[dict[str, Any]], list[dict[str, Any]]]:
    occurrences: list[Occurrence] = []
    skipped: list[dict[str, Any]] = []
    directives: list[dict[str, Any]] = []
    for mail in mails:
        context: list[str] = []
        for paragraph_number, paragraph in enumerate(mail.paragraphs, 1):
            produced_here = False
            paragraph_override = _override_kind(paragraph)
            for sentence, offset in split_sentences(paragraph):
                before = len(occurrences)
                for spec in ITEMS:
                    scan_sentence(
                        spec, sentence, mail, paragraph_number, offset, occurrences, paragraph_override
                    )
                fresh = occurrences[before:]
                keys = {occurrence.key for occurrence in fresh}
                if len(keys) == 1:
                    context = [next(iter(keys))]
                elif not keys:
                    if context and _bare_correction(sentence):
                        attributed = _attribute(sentence, mail, paragraph_number, offset, context[0])
                        if attributed is not None:
                            occurrences.append(attributed)
                            fresh = [attributed]
                    context = []
                else:
                    context = []
                if fresh:
                    produced_here = True
            if not produced_here and COMMERCIAL.search(paragraph):
                skipped.append(
                    {
                        "file": mail.file,
                        "mail_number": mail.index + 1,
                        "paragraph": paragraph_number,
                        "quote": _trim_quote(paragraph),
                        "reason": "price, quantity, schedule or payment - not a production requirement",
                    }
                )
            for sentence, _offset in split_sentences(paragraph):
                directive = OVERRIDE_EMAIL.search(sentence)
                if directive and not any(
                    occurrence.file == mail.file and occurrence.paragraph == paragraph_number
                    for occurrence in occurrences
                ):
                    directives.append(
                        {
                            "mail_index": mail.index,
                            "file": mail.file,
                            "mail_number": mail.index + 1,
                            "paragraph": paragraph_number,
                            "quote": _trim_quote(sentence),
                            "phrase": squeeze(directive.group(0)),
                        }
                    )
    return occurrences, skipped, directives


def _supersede_reason(current: str) -> bool:
    return bool(CHANGE_MARKER.search(current))


def resolve(occurrences: list[Occurrence], directives: list[dict[str, Any]]) -> list[Requirement]:
    by_item: dict[str, list[Occurrence]] = {}
    for occurrence in occurrences:
        by_item.setdefault(occurrence.key, []).append(occurrence)

    requirements: list[Requirement] = []
    for key in sorted(by_item, key=lambda item_key: [spec.key for spec in ITEMS].index(item_key)):
        group = sorted(by_item[key], key=lambda o: (o.mail_index, o.paragraph, o.char_start))
        concrete = [occurrence for occurrence in group if occurrence.value != "TBD"]
        last = group[-1]
        note = ""
        if last.value == "TBD":
            anchor = concrete[-1] if concrete else last
            status = "needs_review"
            pending = last.quote
            note = f"value still open in mail {last.mail_index + 1}: {last.reason}"
        else:
            anchor = last
            status = last.status
            pending = ""
            note = last.reason

        change_log: list[dict[str, Any]] = []
        for previous, current in pairwise(concrete):
            if previous.value.strip().lower() == current.value.strip().lower():
                continue
            change_log.append(
                {
                    "from": previous.value,
                    "to": current.value,
                    "from_source": previous.source(),
                    "to_source": current.source(),
                    "quote": current.quote,
                    "explicit": _supersede_reason(current.quote),
                }
            )

        # Two different values in the same mail with no change marker: a human
        # has to say which one applies, so the row is flagged instead of guessed.
        for previous, current in pairwise(concrete):
            if previous.mail_index != current.mail_index:
                continue
            if previous.value.strip().lower() == current.value.strip().lower():
                continue
            if _supersede_reason(current.quote):
                continue
            status = "needs_review"
            note = (
                f"two different values in mail {current.mail_index + 1} "
                f"({previous.value} / {current.value}) with no change marker"
            )

        overrides: list[dict[str, Any]] = []
        seen_quotes: set[str] = set()
        for occurrence in group:
            if not occurrence.override or (occurrence.override_quote or occurrence.quote) in seen_quotes:
                continue
            seen_quotes.add(occurrence.override_quote or occurrence.quote)
            overrides.append(
                {
                    "supersedes": occurrence.override,
                    "quote": occurrence.override_quote or occurrence.quote,
                    "source": occurrence.source(),
                    "note": "customer states this mail takes precedence",
                }
            )
        first_mail = group[0].mail_index
        for directive in directives:
            mail_index = directive["mail_index"]
            quote = str(directive["quote"])
            if not isinstance(mail_index, int) or mail_index < first_mail or quote in seen_quotes:
                continue
            seen_quotes.add(quote)
            overrides.append(
                {
                    "supersedes": "earlier mails",
                    "quote": quote,
                    "source": {
                        "file": directive["file"],
                        "mail_number": directive["mail_number"],
                        "paragraph": directive["paragraph"],
                    },
                    "note": "whole-mail precedence statement",
                }
            )

        requirements.append(
            Requirement(
                item=key,
                label=anchor.label,
                value=anchor.value,
                status=status,
                quote=anchor.quote,
                source=anchor.source(),
                overrides=overrides,
                change_log=change_log,
                pending=pending,
                note=note,
                all_statements=[
                    {
                        "value": occurrence.value,
                        "status": occurrence.status,
                        "quote": occurrence.quote,
                        "source": occurrence.source(),
                    }
                    for occurrence in group
                ],
            )
        )
    return requirements


def extract(mails: list[Mail], warnings: list[dict[str, Any]] | None = None) -> ExtractionResult:
    occurrences, skipped, directives = scan_occurrences(mails)
    requirements = resolve(occurrences, directives)
    stats: dict[str, Any] = {
        "mails": len(mails),
        "paragraphs": sum(len(mail.paragraphs) for mail in mails),
        "statements": len(occurrences),
        "requirements": len(requirements),
        "confirmed": sum(1 for requirement in requirements if requirement.status == "confirmed"),
        "needs_review": sum(1 for requirement in requirements if requirement.status == "needs_review"),
        "with_changes": sum(1 for requirement in requirements if requirement.change_log),
        "with_overrides": sum(1 for requirement in requirements if requirement.overrides),
        "skipped_commercial": len(skipped),
    }
    return ExtractionResult(
        requirements=requirements,
        skipped_commercial=skipped,
        stats=stats,
        warnings=list(warnings or []),
    )
